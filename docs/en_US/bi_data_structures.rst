BI data structures and the Firebird local stores
================================================

Status: implemented in the design store and tested (2026-11-29). Owner decisions
recorded in ``AGENTS.md`` (amendment of 2026-11-29) and
``bi_ui_specification.rst`` section 12. This page is the detailed design of the
data the BI module needs. It does not cover the screens (see
``bi_ui_specification.rst``) or the HTTP routes and surfaces, which are the next
stage.

1. Where data lives
-------------------

All local application files are Firebird databases. SQLite is no longer used for
ScratchRobin's own data; it remains a supported target engine for users'
databases.

.. list-table::
   :header-rows: 1
   :widths: 24 30 46

   * - File
     - Holds
     - Notes
   * - ``designs.fdb``
     - DDN designs, versions, save points, acceptance, elements, bindings,
       resource identities, assets, Git links, the BI library (collections,
       placement, tags, trash), reviewed outward effects and device tokens
     - The versioned, authoritative design store. Replaces SQLite ``designs.db``.
   * - ``user_configuration.fdb``
     - Application configuration and the encrypted vault
     - Existing; unchanged by this work.
   * - ``bi_results.fdb``
     - Result sets and refresh sets
     - New. Derived data only: every row can be rebuilt by running the question
       again, so it is purged and backed up separately from designs.

Query language: PSQL (Firebird procedural SQL) is used for the store's own
triggers and procedures until ScratchBirdSQL replaces it. The shared structured
query model of BI questions and the visual SQL builder is unchanged by this: it
is translated per target engine, and is not yet expressed in SBsql.

Not yet moved: pgAdmin's own configuration database (``cdeadmin.db``,
SQLAlchemy). It holds server registrations, users and the first-pass BI tables
(alerts, embeds, dashboards, semantic models, report delivery). The owner has
deferred it ("later"); it needs a Firebird SQLAlchemy dialect and rebuilt
migrations and is a separate project.

2. The design store (``designs.fdb``)
-------------------------------------

Schema version 3 (adds ``library_bookmark``), created and upgraded by ``design_store/schema.py``. A store
created at an earlier version gains new tables on open; existing tables are not
touched.

Conventions

* Identifiers are UUIDv7 text (``VARCHAR(36)``). Times are ISO-8601 UTC text.
* ``ddn_text``, ``loss_report`` and other JSON or large text are ``BLOB SUB_TYPE
  TEXT`` (Firebird ``VARCHAR`` stops at 32 KB). Attachments are ``BLOB SUB_TYPE
  BINARY``.
* New files use a 16 KiB page so compound unique keys over UTF-8 text fit the
  index key limit.
* Saved versions are immutable. A PSQL trigger raises the exception
  ``design_version_immutable`` on any change other than ``status``; this replaces
  the SQLite trigger.
* Foreign keys use ``ON DELETE CASCADE`` where the child cannot outlive the
  parent, and no action otherwise (Firebird has no ``RESTRICT``).

Tables carried over unchanged in meaning: ``design``, ``design_version``,
``acceptance``, ``element``, ``binding``, ``catalog_binding_notice``,
``resource_identity``, ``design_dependency``, ``target_deployment``,
``git_link``, ``asset_blob``, ``design_asset``, ``bi_outward_effect``,
``bi_device_token_registry``. The last two used to be created lazily by
``bi_ddn``; they now belong to the one schema. Plus ``store_meta`` (key/value:
schema version, legacy import state).

3. The BI library
-----------------

Decisions: both a collection hierarchy and cross-cutting tags; a Metabase-style
trash with a typed permanent delete; the hierarchy lives in the design store.

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Table
     - Columns and rules
   * - ``library_collection``
     - ``id``, ``project_id``, ``parent_id`` (self reference, null = root),
       ``name``, ``description``, ``kind`` (``shared`` or ``personal``),
       ``owner_user_id``, ``sort_order``, created/updated by and at, trash fields
       ``trashed_at``, ``trashed_by``, ``trashed_with``. A name is unique among the
       live siblings of one parent (enforced by the service, because Firebird
       treats nulls as distinct).
   * - ``library_item``
     - One row per design that has been filed, trashed or pinned:
       ``design_id`` (primary key, cascades with the design), ``project_id``,
       ``collection_id`` (null = root), ``sort_order``, ``pinned``, and the trash
       fields ``trashed_at``, ``trashed_by``, ``trashed_from`` (the collection to
       return to), ``trashed_with`` (the collection trash it went with). A design
       with no row is simply unfiled and shows at the root.
   * - ``library_tag``
     - ``id``, ``project_id``, ``name`` (unique per project), created by and at.
   * - ``library_item_tag``
     - ``design_id``, ``tag_id`` (primary key together; both cascade).
   * - ``library_bookmark``
     - ``design_id``, ``user_id`` (primary key together; cascades with the design),
       ``created_at``. A bookmark is personal: any viewer may set their own, and
       item listings report ``bookmarked`` for the calling user only.

Library state is not design state. Filing, tagging, pinning and trashing never
create a design version and never change DDN. Only the permanent delete reaches
the design, through ``DesignStore.delete_design``, which already removes its
versions, bindings and unreferenced blobs.

Trash rules (``design_store/library.py``)

* Trashing an item stores where it came from. Restoring returns it there, or to
  the root if that collection is gone or itself trashed.
* Trashing a collection trashes it, every sub-collection and every item in them
  as one group (``trashed_with`` is the collection that was trashed). Restoring a
  collection restores only what went with it; a sub-collection restored alone
  returns to the root while its parent stays in the trash.
* A restore that would create a duplicate sibling name is refused.
* Permanent delete requires the item or collection to be in the trash already
  and the exact title or name to be typed. It cannot be undone.
* There is no automatic purge of the trash; a retention period is an open
  decision.

4. Result and refresh sets (``bi_results.fdb``)
-----------------------------------------------

``design_store/result_store.py``. The file holds only derived data.

* ``result_set``: one execution of one question version for one set of parameter
  values: ``design_id``, ``design_version``, ``params_sha256`` (the lookup key),
  ``params_json``, target ``engine``/``endpoint_id``/``database_target_id``,
  ``columns_json``, ``total_rows``, ``byte_size``, ``truncated``, ``state``
  (``running``, ``complete``, ``failed``, ``expired``), ``expires_at``, and the
  ``refresh_run_id`` that made it.
* ``result_chunk``: the rows as JSON in chunks of 1,000, so a page can be read
  without loading the set.
* ``refresh_set``: a named group of questions refreshed together; ``enabled``
  (off by default, as scheduling is a reviewed outward effect), ``schedule_json``,
  ``retention_days``.
* ``refresh_member``: a question in a set, following the **active** version or
  **pinned** to one, with its parameter values.
* ``refresh_run``: one execution of a set (``queued``, ``running``, ``complete``,
  ``partial``, ``failed``, ``cancelled``), who or what triggered it, and any error.

Rules: a newer complete result for the same key marks the older ones expired;
rows are capped (default 1,000,000) and a capped result is flagged ``truncated``;
``purge`` removes expired results and then the oldest until a byte budget
(default 512 MiB) is met; a running result is never purged. The file contains
query output, so it is created with owner-only permissions and holds no
credentials; access control stays with the design and the viewer.

5. SQLite-to-Firebird port: what changed
----------------------------------------

* The store opens through ``design_store/firebird_connection.py``, which reuses
  the runtime discovery and per-folder lock directory of ``user_config_db`` so
  several processes can open the same embedded files.
* ``INSERT ... ON CONFLICT`` became an update-then-insert helper; ``LIMIT``
  became ``ROWS``/``FIRST``; ``BEGIN IMMEDIATE`` was dropped (a process lock
  serialises writers; Firebird's own record versioning protects across
  processes).
* **Search.** SQLite FTS5 has no Firebird equivalent. ``DesignStore.search`` now
  matches every word, case-insensitively, against the design title, key, element
  names, and the note and DDN text of the head version (``CONTAINING``). Older
  versions are no longer searched, and matching is by substring rather than by
  word prefix.
* Column size limits now exist (for example ``endpoint_id`` 100 characters,
  ``target_ref`` and ``resource_id`` 400); a longer value is refused rather than
  silently cut.
* ``row_count`` is a Firebird reserved word, so the result tables use
  ``total_rows`` and ``chunk_rows``.
* A legacy SQLite file at the store path is refused with a message that names the
  fix, and is never opened as the store.

6. Moving existing data
-----------------------

``design_store/legacy_import.py``. When a ``designs.fdb`` is created beside a
``designs.db``, the old file is read (read only, never changed or removed) and
every row is copied in dependency order with identifiers, versions and bindings
preserved. A report is written to ``designs.fdb.legacy-import.json``; rows that
cannot be stored are listed there with the reason and are never altered. The
import runs once (recorded in ``store_meta``).

Tried on a copy of the seeded store in ``~/.cdeadmin`` (611 designs, 14,090
elements, 9,379 bindings, 2,939 resource identities): all rows were copied in
about one minute except 35 ``acceptance`` rows whose design version does not
exist in the old file (a defect of the old data, which SQLite did not enforce).
The report lists them.

7. Library HTTP routes
----------------------

``design_store/library_routes.py``, registered on the design-store blueprint (so
the same login, project access and error mapping apply). Base path
``/cdeadmin/api/projects/<project_id>/library``. Eight routes; the pinned startup
route count moved from 1505 to 1513.

.. list-table::
   :header-rows: 1
   :widths: 40 14 46

   * - Route
     - Access
     - Purpose
   * - ``GET collections`` (``?tree=1``, ``?include_trashed=1``)
     - viewer
     - List collections or the nested tree, each with its live item count.
   * - ``POST collections``
     - editor
     - Create (``name``, ``parent_id``, ``description``, ``kind``).
   * - ``PATCH collections/<id>``
     - editor
     - Rename, re-describe or move (``parent_id`` empty = root).
   * - ``POST collections/<id>/trash`` and ``/restore``
     - editor
     - Trash or restore a collection with what went with it.
   * - ``DELETE collections/<id>``
     - manager
     - Permanent delete of a trashed collection; body ``confirm_name``.
   * - ``GET items`` (``?collection=``, ``?kind=``, ``?tag=``, ``?trashed=1``)
     - viewer
     - List items; an empty ``collection`` means the root.
   * - ``POST items/<design_id>/<action>``
     - editor
     - ``place`` (``collection_id``), ``pin``, ``trash``, ``restore``, ``tag``,
       ``untag`` (``tag``), ``duplicate`` (a draft copy with fresh element
       identities, filed beside the original), ``bookmark`` (``on``; viewer
       access). Item listings also carry each item's ``tags``.
   * - ``DELETE items/<design_id>``
     - manager
     - Permanent delete of a trashed item; body ``confirm_title``.
   * - ``GET tags``, ``PATCH tags/<name>``, ``DELETE tags/<name>``
     - viewer / editor
     - List with item counts, rename, delete.

A collection or design in a URL must belong to the project in the URL; otherwise
the answer is 404. A repeated name among siblings, a restore that would collide,
or an action on something in the wrong state is 409; a wrong typed confirmation
or unknown action is 400.

8. Not done yet
---------------

* The Library surface exists (``BILibrarySurface.jsx``) as the application
  ``bi-library``, opened from the Tools and View menus. Its Library and View tabs
  are on the shared Tabbed Icon Bar (``libraryTib.js``). The three new icons
  (``move_to``, ``pin``, ``tag``) await licence review and use stand-in icons.
  "Open in new tab" is not provided: the shell has no new-tab concept for
  designs. Search is a toggle that shows a search box, because the bar has no
  text-field control.
* The other BI surfaces (``bi_ui_specification.rst``).
* Moving pgAdmin's ``cdeadmin.db`` (deferred by the owner).
* The seed and upgrade scripts in ``tools/reference_engine_demos`` open the
  Firebird store but have not been run end to end against their data; they also
  write to ``cdeadmin.db``.
* A trash retention period and a result-set policy per question.
* Per-project quotas for ``bi_results.fdb``.
