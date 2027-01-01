BI data structures and the Firebird local stores
================================================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked that day: the form reference codes this page cites exist, and the source files and `cde_` table names it names exist in the repository. This page describes the first-pass BI that the Analytics module supersedes (`docs/ANALYTICS_MODULE.md`, AD-15: those surfaces are retired once the owner accepts the conversion report). The behaviour described was not re-run.*

Status: implemented in the design store and tested (2026-11-29). Owner decisions
recorded in ``AGENTS.md`` (amendment of 2026-11-29) and
``analytics_ui_specification.rst`` section 12. This page is the detailed design of the
data the BI module needs. It does not cover the screens (see
``analytics_ui_specification.rst``) or the HTTP routes and surfaces, which are the next
stage.

1. Where data lives
-------------------

All local application files are Firebird databases. SQLite is no longer used for
ScratchBird Studio's own data; it remains a supported target engine for users'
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

Schema version 4 (adds ``library_bookmark`` and ``library_trash_limit``), created and upgraded by ``design_store/schema.py``. A store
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
   * - ``library_trash_limit``
     - ``project_id``, ``user_id`` (``0`` = project default), ``limit_bytes``,
       ``updated_by``, ``updated_at``; primary key ``(project_id, user_id)``.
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
* The trash has no timed purge. Instead each user has a trash allowance
  (owner decision, 2026-11-29): it counts the bytes of saved design text of the
  items that user trashed (trashing a collection charges the user who did it),
  never the live items. A trash action that would exceed it is refused (409)
  and nothing is deleted automatically. The user restores items to free space,
  or empties their trash (permanent; typed ``EMPTY``). A manager may empty
  another user's trash. The limit is the user's own limit in the project, else
  the project default, else 256 MiB; a project owner sets either
  (``library_trash_limit``, user ``0`` = project default). The Library's
  "Trash limits..." dialog (managers and owners) lists each user's usage, empties
  a user's trash (two clicks) and, for owners, sets the limits; the item table
  has a Size column that fills in for trashed items.

4. Result and refresh sets (``bi_results.fdb``)
-----------------------------------------------

``design_store/result_store.py``. The file holds only derived data.

* ``result_set``: one execution of one question version for one set of parameter
  values: ``design_id``, ``design_version``, ``params_sha256`` (the lookup key),
  ``params_json``, target ``engine``/``endpoint_id``/``database_target_id``,
  ``columns_json``, ``total_rows``, ``byte_size``, ``truncated``, ``state``
  (``running``, ``complete``, ``failed``, ``expired``), ``expires_at``, and the
  ``refresh_run_id`` that made it.
* ``result_limit``: a per-user allowance (user ``0`` = the default, 256 MiB), like the
  trash allowance (owner decision, 2026-11-29). It counts the bytes of the user's own
  complete results (``created_by``); a result that would not fit is refused whole
  (``ResultQuotaExceeded``) and never partly stored, and an equal result that a new
  one replaces is not counted twice. Nothing is deleted automatically: the user
  clears their own results (``clear_results``) to free space. Results with no owner
  are not limited. There are no HTTP routes for results yet, so limits are set
  through the service until those routes exist.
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
``/cdeadmin/api/projects/<project_id>/library``. Eleven routes; the pinned startup
route count moved from 1505 to 1516.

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
   * - ``GET trash`` (``?all=1``)
     - viewer (``all``: manager)
     - Your trash usage and limit; with ``all``, every user's.
   * - ``POST trash/empty``
     - editor (another user: manager)
     - Permanently delete what a user trashed; body ``confirm`` = ``EMPTY``.
   * - ``PUT trash/limit``
     - owner
     - Set a user's allowance (``user_id``) or the project default (omit it);
       ``limit_bytes`` null removes the override.
   * - ``GET tags``, ``PATCH tags/<name>``, ``DELETE tags/<name>``
     - viewer / editor
     - List with item counts, rename, delete.

A collection or design in a URL must belong to the project in the URL; otherwise
the answer is 404. A repeated name among siblings, a restore that would collide,
or an action on something in the wrong state is 409; a wrong typed confirmation
or unknown action is 400.

7a. Result allowance HTTP routes
--------------------------------

Saved results belong to the user who ran the question, so the allowance (the
``result_limit`` rows of ``bi_results.fdb``) is per user and not per project. The
routes are under ``/cdeadmin/api/results``. In desktop mode the one user
administers; in server mode an administrator is a user with the Administrator
role.

.. list-table::
   :header-rows: 1

   * - Route
     - Who
     - Effect
   * - ``GET usage`` (``?user_id=``)
     - you; another user: administrator
     - Bytes used, the allowance that applies and the result count.
   * - ``PUT limit``
     - administrator
     - Set a user's allowance (``user_id``) or the default for everyone (omit
       it); ``limit_bytes`` null removes the override; a negative number is 400.
   * - ``DELETE`` (body ``confirm`` = ``CLEAR``)
     - you; another user (``user_id``): administrator
     - Delete the user's saved results (never one still running) and report the
       bytes freed.

8. Not done yet
---------------

* The Library surface exists (``BILibrarySurface.jsx``) as the application
  ``bi-library``, opened from the Tools and View menus. Its Library and View tabs
  are on the shared Tabbed Icon Bar (``libraryTib.js``). The Move to, Pin and Tag
  icons are original ScratchBird Studio glyphs under the PostgreSQL Licence
  (``action.move_to``, ``action.pin``, ``action.tag``).
  "Open in new tab" is not provided: the shell has no new-tab concept for
  designs. Search is a toggle that shows a search box, because the bar has no
  text-field control.
* The other BI surfaces (``analytics_ui_specification.rst``).
* The result allowance has HTTP routes (section 7a) but no screen yet.
* The three demo scripts in ``tools/reference_engine_demos`` were run end to end
  against scratch copies (184 projects, 610 designs). The upgrade script needed
  a fix: Firebird enforces the keys from acceptance, dependency, deployment and
  asset rows to saved versions, which SQLite did not, so it now sets those rows
  aside, rewrites the versions, and puts back the rows whose version still
  exists (counts verified identical). They now read and write the Firebird
  configuration store (``cdeadmin.fdb``) as well; the generator's container
  steps and the polyglot seed were not run.
* A result-set policy per question.
* Per-project quotas for ``bi_results.fdb``.
