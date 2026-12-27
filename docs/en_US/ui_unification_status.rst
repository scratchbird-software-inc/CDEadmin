.. _ui_unification_status:

UI unification status
=====================

.. note::

   Documentation last reviewed: 19 December 2026. The phase table, both family
   tables and the lint counts were regenerated from the descriptor files and the
   validator on that date. The change log below is history: its entries record
   what was true when each was written. The current summary is
   :doc:`implementation_status`.


Tracker for :doc:`ui_unified_design`. Updated by whoever moves a form, operation
or panel; counts are produced by ``python3 tools/validate_ui_descriptors.py --counts``
(``make ui-descriptors-check``). This page records progress; it never certifies
acceptance on its own.

Owner-approved shared dashboard integration (2026-10-26): MySQL and Firebird
endpoint/database openers declare their existing DDN viewer in ``tools.json``.
The shared dashboard pane consumes this metadata without engine branches or
interactive SQL-session gating. Collector policy and layout editing remain
separate; object-family form acceptance is unchanged. See design Decision18.

Phase status
------------

.. list-table::
   :header-rows: 1
   :widths: 8 40 14 38

   * - Phase
     - Package
     - Status
     - Gate evidence
   * - 0
     - Freeze and inventory
     - in progress
     - This page; baseline counts below; panel disposition in design section 6.11
   * - 1
     - Foundations: schemas, family skeletons, validator, lint rules
     - done
     - ``ui_descriptors/schema``, ``ui_descriptors/families`` (10), validator in ``make check``; ESLint import boundary covers ``cdeadmin_ui/objects`` and the tree glue; family render harness in ``regression/javascript/families``
   * - 2
     - Shell: tree, object editor, operation dialog, menu model
     - in progress
     - ``cdeadmin_ui/objects``: ObjectEditor (canonical tabs, SQL tab = provider plan), OperationDialog, FieldControl, RecordGrid, KeyValueEditor, menu model; descriptor service ``/cdeadmin/api/ui/descriptors``; tree activation opens the family editor when the engine declares one (legacy workspace fallback). Second increment: ``options.json`` per engine feeds selects and reference pickers (dialect lists + catalog lists from the endpoint's resources); descriptor entries (Edit, Create, tier 2/3 operations in the OperationDialog) merged into the tree context menu with legacy duplicates retired; Statistics / Dependencies / Indexes / Triggers tabs read the inspected resource. Third increment: Data tab opens the provider row grid; variant switches are ``ui_only`` and default from the kind; record pre-fill primitives (dotted keys, derive/filter/pluck/pattern rules, ``record_children`` for inventories that list columns as separate resources). Fourth increment: the in-panel Resource Explorer (flat object tree, filter, breadcrumb, context menu) is gone; the Resources tab hands off to the Object Explorer tree and keeps only catalog refresh/paging. Remaining: PostgreSQL routing
   * - 3
     - Engine descriptors (the six beta engines)
     - done for forms; operations partly open
     - All 10 families are ``complete`` or recorded ``n/a`` for PostgreSQL, MySQL, MariaDB, Firebird, DuckDB and SQLite, and for the seven parity engines (tables below, regenerated 2026-12-19 from ``ui_descriptors/<engine>/forms``). The descriptor round-trip tests passed in the 2026-12-19 six-engine run (PostgreSQL 1,913, MySQL 2,842, MariaDB 565, Firebird 11,649, SQLite 1,370, DuckDB 1,065 passed; failures and skips are listed in :doc:`implementation_status` and the engine pages). Operations in ``operations.json``: PostgreSQL 81 (76 complete, 5 blocked on host tools), MySQL 123 (121 complete, 2 draft), MariaDB 94, Firebird 44, SQLite 214 (204 complete, 10 blocked), DuckDB 35. Open: the two MySQL drafts and the blocked host-level operations.
   * - 4
     - Operations, panels, menus
     - in progress
     - *2026-12-19: 110 hand-written engine panels remain in ``static/js/Dialogs`` (maximum 112); ``engine_branches_in_context_menu`` is 13.* ``tools.json`` per engine declares the tool/dashboard/registration openers; ``context_menu.py`` appends them through ``declared_tool_actions`` instead of ``engine_id`` branches (Firebird, DuckDB, SQLite migrated with a 480-scenario output snapshot unchanged; MySQL/MariaDB branches left to the MySQL stream). SQLite and DuckDB database operations (17) are ``complete`` by dialog-draft round trips (``tools/tests/test_ui_descriptor_operations_{sqlite,duckdb}.py``) and their legacy menu task lists are deleted; the tree serves them from ``operations.json`` through the OperationDialog, which now resolves database-node targets and sends typed confirmations as the draft's ``confirmation``. Branch count gated: 35 -> 14 (``engine_branches_in_context_menu``). Panel count below
   * - 5
     - PostgreSQL convergence, beta acceptance
     - in progress
     - Removal gate G-1 to G-7 in :doc:`ui_standard`. 2026-12-25: G-1 is met (all 30 recorded form gaps fixed or owner-accepted; see ui_standard). 2026-12-19, before that: G-1 (node types classified by test; the owner's acceptance of each recorded gap was not evidenced) and G-2 (every inherited menu action classified, no open gap; shortcut keys not covered) were partly met; 2026-12-26: G-2 is met on the owner's direction, with the exceptions recorded in ui_standard (the last menu pass used synthetic keys; keys are now stored per user on the server); G-3 (SQL Editor parity) was partly clicked through and open; G-4 (native tools, no vendor binary) is substantially done, with the unsupported options refused by name; G-5 (node-kind click-through) and G-7 (``verify_all.sh`` with the inherited tree off) were open on 2026-12-19; since then G-6 (2026-12-22) and G-5 and G-7 (2026-12-24) were met (see ui_standard). The inherited tree is still the default; the provider tree is a per-server opt-in.

Family descriptor status per engine
-----------------------------------

Values are the ``status`` of ``ui_descriptors/<engine>/forms/<family>.form.json`` with field count (f) and
recorded gaps (g): ``pending`` (skeleton only), ``draft`` (fields listed), ``complete`` (round trip verified
on the tested version). ``n/a`` = family omitted with a reason in ``omitted_families.json``.

.. list-table::
   :header-rows: 1

   * - Family
     - PostgreSQL
     - MySQL
     - MariaDB
     - Firebird
     - DuckDB
     - SQLite
   * - Table
     - complete (63f, 6g)
     - complete (34f, 9g)
     - complete (30f, 0g)
     - complete (12f, 1g)
     - complete (7f, 0g)
     - complete (41f, 1g)
   * - View
     - complete (29f, 2g)
     - complete (10f, 2g)
     - complete (10f, 0g)
     - complete (3f, 1g)
     - complete (5f, 0g)
     - complete (3f, 1g)
   * - Index
     - complete (25f, 2g)
     - complete (14f, 4g)
     - complete (16f, 0g)
     - complete (11f, 0g)
     - complete (7f, 0g)
     - complete (7f, 0g)
   * - Routine
     - complete (58f, 4g)
     - complete (31f, 4g)
     - complete (18f, 0g)
     - complete (10f, 0g)
     - complete (7f, 0g)
     - n/a
   * - Trigger
     - complete (30f, 3g)
     - complete (11f, 1g)
     - complete (12f, 0g)
     - complete (8f, 0g)
     - n/a
     - complete (8f, 0g)
   * - Sequence
     - complete (25f, 0g)
     - n/a
     - complete (20f, 0g)
     - complete (9f, 0g)
     - complete (16f, 0g)
     - n/a
   * - Type
     - complete (51f, 4g)
     - n/a
     - n/a
     - complete (17f, 0g)
     - complete (13f, 0g)
     - n/a
   * - Role
     - complete (21f, 2g)
     - complete (45f, 6g)
     - complete (22f, 2g)
     - complete (14f, 1g)
     - n/a
     - n/a
   * - Database
     - complete (34f, 2g)
     - complete (6f, 1g)
     - complete (6f, 0g)
     - complete (12f, 0g)
     - complete (12f, 0g)
     - complete (9f, 0g)
   * - Server
     - complete (46f, 5g)
     - complete (48f, 1g)
     - complete (38f, 0g)
     - complete (53f, 0g)
     - complete (10f, 0g)
     - complete (17f, 0g)

Regenerated 2026-12-19. A family with several forms shows their summed field and gap counts and the number of forms.

Parity engines (added 2026-11-04)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Generated from ``ui_descriptors/<engine>/forms`` and ``omitted_families.json`` on 2026-11-04;
same notation as above. The owner added these engines to beta on 2026-10-30. Statuses are as
the descriptor files record them; ``complete`` was set by the stream that built each form.
The Server forms were drafted on 2026-11-04 and round-tripped the same day on the pinned demos
(see the two change log entries of that date); registration for these engines now opens them,
with the legacy dialog as the fallback.

.. list-table::
   :header-rows: 1

   * - Family
     - Dolt
     - TiDB
     - Vitess
     - CockroachDB
     - YugabyteDB
     - immudb
     - XTDB
   * - Table
     - complete (7f, 0g)
     - complete (9f, 0g)
     - complete (17f, 0g)
     - complete (13f, 4g)
     - complete (19f, 8g)
     - complete (5f, 4g)
     - complete (6f, 1g)
   * - View
     - complete (3f, 0g)
     - complete (3f, 0g)
     - complete (3f, 0g)
     - complete (6f, 4g)
     - complete (11f, 2g)
     - n/a
     - n/a
   * - Index
     - complete (5f, 0g)
     - complete (6f, 0g)
     - complete (5f, 0g)
     - complete (11f, 2g)
     - complete (13f, 3g)
     - complete (3f, 2g)
     - n/a
   * - Routine
     - complete (10f, 1g)
     - n/a
     - complete (5f, 0g)
     - complete (12f, 4g)
     - complete (24f, 5g)
     - n/a
     - n/a
   * - Trigger
     - complete (8f, 0g)
     - n/a
     - n/a
     - complete (7f, 2g)
     - complete (14f, 3g)
     - n/a
     - n/a
   * - Sequence
     - n/a
     - complete (8f, 0g)
     - complete (5f, 0g)
     - complete (11f, 4g)
     - complete (12f, 1g)
     - n/a
     - n/a
   * - Type
     - n/a
     - n/a
     - n/a
     - complete (7f, 3g)
     - complete (15f, 4g)
     - n/a
     - n/a
   * - Role
     - complete (6f, 1g)
     - complete (6f, 2g)
     - n/a
     - complete (9f, 5g)
     - complete (10f, 3g)
     - complete (11f, 3g)
     - complete (3f, 3g)
   * - Database
     - complete (4f, 0g)
     - complete (4f, 0g)
     - n/a
     - complete (7f, 3g)
     - complete (14f, 4g)
     - complete (55f, 3g)
     - complete (5f, 2g)
   * - Server
     - complete (49f, 1g)
     - complete (64f, 0g)
     - complete (70f, 1g)
     - complete (68f, 0g)
     - complete (96f, 0g)
     - complete (67f, 0g)
     - complete (44f, 0g)

Regenerated 2026-12-19 from the same sources; the 2026-11-04 introduction above is history.

Lint counts (baseline 2026-10-25, current 2026-12-19)
-----------------------------------------------------

Reported by the validator (``tools/validate_ui_descriptors.py --counts``). The recorded maximums in ``tools/ui_lint_maximums.json`` have not been lowered to these current counts (for example ``@mui`` imports: maximum 242, current 178). Each should only go down; the phase that retires a
count sets its maximum to zero in the enforcement file.

.. list-table::
   :header-rows: 1
   :widths: 40 20 12 28

   * - Count
     - Baseline
     - Current (2026-12-19)
     - Retired by
   * - ``json`` controls in provider form code
     - 305
     - 299
     - Phase 3 (per engine)
   * - Direct ``@mui`` imports in UI code
     - 244
     - 178
     - Phase 2 (shell) and 4 (panels)
   * - Engine-literal branches in UI code
     - 111
     - 106
     - Phase 2 and 4
   * - Hand-written engine panels in ``static/js/Dialogs``
     - 113
     - 110
     - Phase 4 (target: tool panels only, about 70)
   * - ``ProviderWorkspaceContent.jsx`` lines
     - 8528 (8230 after the in-panel Resource Explorer was removed, 2026-10-25;
       6543 after ``SemanticModelWorkspace`` was retired, 2026-10-28)
     - 7321
     - Phase 5 (deleted)
   * - ``relational_admin.py`` lines
     - 8942
     - 9721
     - Phase 3 (``_form()`` and ``catalog()`` patching removed)

Change log
----------

One metadata search for every engine (2026-12-11)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``FirebirdMetadataSearch`` became ``MetadataSearch`` and is declared for MySQL,
MariaDB, SQLite and DuckDB as well. Hand-written engine panels in
``static/js/Dialogs``: 113 before, 112 after (the recorded maximum is lowered to
112). ``ProviderWorkspaceContent.jsx`` lines: 7317 before and after. The other
lint counts are unchanged.

MySQL forms complete; one form per family; host-fixed variants (2026-11-05)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

All eight MySQL forms are ``complete`` by live round trip on MySQL 9.7.0 (draft, provider
plan, apply, re-inspect, pre-fill, and alter where MySQL supports it).

- **One form per family.** The descriptor service serves one form per family, so MySQL's
  separate function and scheduled-event routine forms, and its user and privilege role forms,
  were never served: those kinds opened the procedure or role form. They are merged into one
  routine form (procedure, function, scheduled variants) and one role form (role, user,
  privilege variants), as MariaDB, Firebird and CockroachDB do. ``validate_ui_descriptors.py``
  now refuses a second form for a family, and a kind whose declared variant the form's
  variant select does not offer.
- **Variants the editor fixes.** The editor locks the variant a resource kind declares, in
  create mode too, and a kind without its own variant is offered only the variants no sibling
  kind declares (``kindForm``). Before, creating a view on MySQL, CockroachDB or YugabyteDB
  offered "Materialized", which the view create ignored. This applies to every engine.
- **Views, indexes, triggers.** View aliases and materialized views; index rename and
  visibility in alter; trigger fields pre-fill and lock what MySQL cannot alter.
- **Routines.** Procedures and functions alter comment, SQL security and data access; the
  rest pre-fills and shows locked. Events pre-fill and edit every option, including the
  schedule now read from ``SHOW CREATE EVENT``.
- **Roles and users.** Every account option pre-fills and edits: locking, password expiry
  and history, current-password policy, failed-login lock, limits, TLS, comment, a password
  change with a retained secondary password, and second-factor add and drop. A comment and
  attributes given together now merge (``COMMENT 'x'`` is ``ATTRIBUTE '{"comment":"x"}'``)
  instead of being refused. Attributes do not pre-fill: MySQL merges them and removes a key
  only for JSON null, which the key-value control cannot send (recorded as a gap). Privileges
  show read-only; grant and revoke stay typed operations.
- **Server.** Registration goes through the descriptor form, as for the other engines, with
  the generic registration fields and the contract's passwordless option. The legacy dialog
  remains the fallback (MySQL is not in ``LEGACY_REGISTRATION_RETIRED``).
- **Table.** A table now reopens and edits. Options pre-fill from ``information_schema.TABLES``
  and ``SHOW CREATE TABLE``; columns from their catalog facts; constraints with key columns,
  references, actions and check expressions (new MySQL inventory facts). The Columns grid
  adds, drops and renames columns; table options compile to one ``ALTER TABLE`` (before, an
  alter draft's options validated and were then dropped). The foreign-key grid's cells were
  named for a mapping the shell does not do, so foreign keys could not be created from the
  form; they are now named as the compiler reads them. Changing an existing column's type,
  nullability or default, and constraint changes, remain gaps (they show locked).

PostgreSQL forms stay ``draft``: phase 5 has not started.

*Correction, 2026-12-17:* this line is stale. ``tools/validate_ui_descriptors.py`` reports all 42 PostgreSQL
family forms ``complete`` (52 kinds, 81 operations), and ``tools/tests/test_ui_descriptor_operations_postgresql.py``
(70 tests, live effects) passed on 2026-12-17 against the disposable server ``sr-live-pg``, PostgreSQL 18.3
(Debian 18.3-1.pgdg13+1, ``postgres --version`` in the container). That closes the "16.15, not 18.3" gap for
the operations below; it does not change the five ``blocked`` host operations or the G-3, G-5, G-6 and G-7
gates.

Descriptor check passes; typed grids in CockroachDB and YugabyteDB contracts (2026-11-04)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``make ui-descriptors-check`` passes with no errors. Nineteen were fixed first: CockroachDB and
YugabyteDB partition operations spelled ``visible_when`` with the provider contracts'
``field_id`` key, so the shell ignored the rules, and the YugabyteDB rule form's code fields
had no language. The last was ``json_controls_in_provider_forms`` at 312 over its maximum of
301, from eleven raw JSON fields added on 2026-11-01. They are typed grids now, with the
columns of the descriptors that already offered grids: CockroachDB list and range partitions
and split points, YugabyteDB partition values (control-plane operations), and YugabyteDB
event-trigger tags, publication tables, aggregate inputs, foreign options and foreign-table
columns (object forms). The control-plane contract layer gains a ``grid`` control that admits
rows keyed by its declared columns, bare values for a one-column grid, and JSON text from older
text forms, which is parsed before the provider compiles. The count is 301, at its maximum.
Live family round trips on the pinned demos: CockroachDB 26.1.3 25 of 25; YugabyteDB
2025.2.2.2 table create, control-plane operations, native partitions, event triggers, rules,
collations and publications, aggregates, operators and casts, and foreign servers, mappings
and tables passed.

MySQL Connector/Python compression negotiation (2026-11-04)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Supersedes "the connection hangs" for compression in the entries below. Dolt 1.86.6 and Vitess
23.0.3 do not advertise protocol compression (no ``CLIENT_COMPRESS`` in their greeting); TiDB
8.5.6 does. Connector/Python 26.7 switched to the compressed protocol whenever compression was
requested, so the handshake waited without a timeout. ``mysql_connections`` now requests
compression only when the server offers it, as libmysqlclient does. Live: Dolt and Vitess
connect through the provider with compression requested and run uncompressed; TiDB still
compresses (``Compression`` ON). The Dolt and Vitess Server forms still do not offer the field,
because those servers do not support it; their gap reasons now say so.

MySQL Connector/Python connection attributes (2026-11-04)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Supersedes "connection attributes not offered" in the entry below. Connector/Python 26.7 packs
each attribute length and their total into one byte, counted in characters; with the observer
attribute the MySQL-family connection adds, any user attribute failed the handshake.
``mysql_connections`` now installs a length-encoded, byte-counted encoder (the handshake
response format) when the installed one fails on a long attribute; for attributes of up to 250
ASCII bytes the bytes are unchanged. Dolt, TiDB and Vitess offer connection attributes again;
their round trips passed with one set, and the MySQL 9.7.0 demo stored a 300-byte non-ASCII
attribute intact. The server still bounds attributes by
``performance_schema_session_connect_attrs_size`` (512 bytes on the demo), shared with the
connector's and CDEadmin's own; the field's help says so, because truncation makes the native
session observer refuse the session. MySQL's own Server form is unchanged (MySQL stream).

Parity engine Server forms complete; empty typed values; registration route fixes (2026-11-04, later)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Supersedes the statuses in the entry below. The seven parity Server forms are ``complete``: each
was round-tripped on its pinned demo (Dolt 1.86.6, TiDB 8.5.6, Vitess 23.0.3, CockroachDB 26.1.3,
YugabyteDB 2025.2.2.2 for both YSQL and YCQL, immudb 1.11.0, XTDB 2.1.0): draft, servers-API
payload, route through the registration contract, live runtime identity through the provider.
Registration for these engines now opens the descriptor form, with the legacy dialog as the
fallback (``LEGACY_REGISTRATION_RETIRED`` is unchanged). Nothing was run in a browser.

* ``empty_as_null`` (design open decision 20, decided): a field sends ``null`` instead of an
  empty list, object or string, so the route key stays unset. Set on the MySQL-wire
  ``failover``, ``tls_versions`` and ``tls_ciphersuites`` fields; handled in the shell
  (``toBackendDraft``), its Python twin and the form schema.
* Provider fixes found by the round trips, each predating the forms (the legacy dialog builds
  the same routes): PostgreSQL-wire routes send libpq switches such as ``keepalives`` as 0/1
  (CockroachDB, YugabyteDB YSQL, immudb) and XTDB does the same; MySQL-wire routes drop the TLS
  verification defaults when SSL is disabled (Dolt, TiDB, Vitess); the XTDB client maps the
  servers API's ``user`` and ``connection_timeout`` and keeps its own username when ``user`` is
  empty; the CQL client maps ``connection_timeout`` (YugabyteDB YCQL, Cassandra).
* XTDB's form sends its database as the servers API's ``db``, which create and edit both write
  into the route (its contract field was overwritten on edit).
* Not offered, recorded in the forms' ``gaps``: connection attributes on Dolt, TiDB and Vitess
  (any attribute fails the connector, because the provider adds its own observer attribute;
  MySQL's draft form offers the field and was not tested) and protocol compression on Dolt and
  Vitess (the connection hangs).
* immudb's ``server`` kind is now in the ``server`` family so its form is reachable. A tree
  resource whose kind is in the ``server`` family no longer opens in the object editor (it
  edits the registration): this also removes the "Edit..." entry Firebird's inventory
  ``server`` resource had. immudb's server operations are unchanged.

The YCQL round trip used the demo's default Cassandra password: the demo container accepted
it and refused the password ``connection_profiles.template.json`` records, although
``dev.sh status`` reports it seeded. Gates: ``make ui-descriptors-check`` reports the same 20
earlier errors and unchanged lint counts.

(Note 2026-11-04: the YCQL demo was re-seeded with ``dev.sh seed yugabytedb_ycql``. It then
accepted the recorded password and refused the default, and the YCQL Server form round trip
passed with the template's settings.)

Parity engine Server forms drafted; MariaDB Type omission recorded (2026-11-04)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Seven Server forms were missing, one per parity engine, and none was recorded as omitted;
MariaDB had no Type form and no omission record. (An earlier count of five missing Server
forms was wrong.)

MariaDB Type: MariaDB 12.2.2 refuses ``CREATE TYPE``, ``CREATE DOMAIN`` and, with
``sql_mode=ORACLE``, ``CREATE TYPE ... AS OBJECT`` / ``AS VARRAY``; ``information_schema`` has
no type or domain table (live, 2026-11-04). The family is recorded in
``mariadb/omitted_families.json``; no form is offered.

Server forms: ``tools/draft_server_descriptors.py`` now covers the parity engines. Their fields
are placed by the registration contract's own groups (``GROUP_TABS``), and the four MySQL-wire
JSON fields use the MySQL form's typed controls. The YugabyteDB form serves the YSQL and YCQL
profiles behind a connection-kind select, because YCQL registrations resolve the
``yugabytedb`` bundle. The drafter no longer adds a second ``database`` field when the contract
declares one (XTDB). Each engine except immudb gained a ``server`` capability entry.

All seven stay ``draft``; registration keeps the legacy dialog. Mapping tests pass without a
server; the live round trips on the pinned demos (``tools/tests/test_ui_descriptor_server_forms.py``
with ``CDEADMIN_ROUNDTRIP_<ENGINE>``) failed, recorded in each form's ``gaps``:

* Dolt, TiDB, Vitess: an empty Failover grid reaches the connector as ``[]`` and is refused.
  Caused by the typed grid; design open decision 20.
* CockroachDB, YugabyteDB YSQL, immudb: the contract default ``keepalives=true`` reaches libpq
  as ``True`` and is refused. Predates the forms (the legacy route has the same default).
* XTDB: the servers API writes ``user`` and ``connection_timeout`` into the route and the XTDB
  client refuses them. Predates the form.
* immudb: the form is not reachable; its ``server`` kind is an engine object with its own
  operations, left unchanged.

The YCQL profile's live round trip was not run. These failures were found with the provider
clients against the demos, not through a registration in the running application.

Gates: ``make ui-descriptors-check`` reports the same 20 errors as before this change
(CockroachDB and YugabyteDB operations and the YugabyteDB rule form, plus
``json_controls_in_provider_forms`` 312 over its maximum of 301); lint counts are unchanged.
Descriptor service, server-form and endpoint-registration tests: 89 passed, 9 skipped (the live
tests without settings). Front-end family suite: 202 passed.

Parity engines join beta; create-only fields; existing-column edits (2026-10-30)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Owner direction: the parity engines are added to the list of beta engines.
Dolt, TiDB, Vitess and CockroachDB, which have descriptor folders, joined the
gate lists (``tools/validate_ui_descriptors.py``,
``tools/tests/test_ui_descriptor_service.py``, the family render fixtures);
YugabyteDB YSQL, immudb and XTDB join when their folders land. The render
gate's engine-bundle check now expects engine-object forms keyed
``engine_object:<kind>`` (TiDB and Vitess are the first beta engines with
them).

The editor now honours ``editable_after_create: false``: the field is locked
in alter mode, and a grid column is locked on rows loaded from the record
(new rows stay editable). It had been declared in the SQLite and Vitess table
forms but no renderer read it.

The alter-mode column diff (``diffColumns`` and its Python twin) now reports
changed cells on existing rows as ``alter_columns``. The shared table alter
refuses ``alter_columns`` and constraint-grid edits it cannot compile,
instead of ignoring them; see the correction in
:ref:`mysql_wire_parity`.

Front-end family suite: 158 passed (one earlier run failed the SQLite
registration test under load; it passed alone and on the rerun). ESLint could
not be run here: loading ``.eslintrc.js`` fails inside ``@eslint/eslintrc``
("Converting circular structure to JSON") before any file is checked. Lint
counts from ``make ui-descriptors-check`` are unchanged. (Corrected
2026-10-31: ``.eslintrc.js`` is a flat config. That error appears only in
legacy mode; ``yarn run linter`` passes ``-c .eslintrc.js`` and runs.)

Firebird diagram physical edits to reviewed plan (2026-10-29)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stream B3/B4 for Firebird: the relations diagram now publishes the physical-schema
vocabulary (indexes with unique/descending/inactive/COMPUTED BY/partial, PRIMARY KEY,
UNIQUE, CHECK, FOREIGN KEY with ON DELETE/ON UPDATE and constraint-backing indexes),
and edits to it flow through the hand-off into the existing reviewed plan and the
owned-transaction applier. Explicit-mapping renames are carried only for columns;
table, index and constraint renames return "not carried" with the Firebird 5.0 reason;
drops need ``drop`` plus the exact name and are flagged destructive. A replayed review
of an index or constraint creation now converges instead of blocking as "added outside
the baseline" (other objects keep that blocker). Code:
``workspace/firebird_physical.py``, ``firebird_lifecycle_plan.py``,
``firebird_schema_plan.py``, ``firebird_relational_review.py``. Live tests:
``tools/tests/test_firebird_physical_roundtrip.py`` (36 tests, Firebird 5.0.3.1683,
forward, edit, reverse, plan, apply, re-inspect, converged re-plan); gate scenario
``physical`` in ``tools/cdeadmin_firebird_ddn_exchange_gate.py``. Matrix per kind in
:doc:`ddn_physical_schema_vocabulary`.

BI signed embedding (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stream C4 embedding: a dashboard or question shown in an iframe on another site
to people without an account, through a short-lived HS256 token the embedding
site signs (Metabase-style). Off by default (``CDEADMIN_BI_EMBED_ENABLED``),
server mode only. Embeds run with the owner's delegated credentials (the alert
delegation machinery, BI-embed resolver id and AAD) under a distinct
``embedding`` principal; locked parameters and claims are inside the signature
and claims feed the semantic row policies; the cache key and result ownership
include the principal. Raw SQL is refused unless a server setting and
``assert_raw_sql_allowed`` allow it (never with claims). Unauthenticated
blueprint ``/cdeadmin/embed/`` with uniform 404s, ``frame-ancestors`` from the
embed's origins, no cookies, no CORS, per-IP and per-embed rate limits, row
caps and counts-only statistics. Migration ``cde_bi_embeds_v1``
(``cde_bi_embed``, ``_key``, ``_delegation``, ``_credential``, ``_jti``,
``_stat``); ``SCHEMA_VERSION`` not bumped. New actions ``bi_embed_*`` (catalog,
list, get, create, update, enable, disable, rotate, retire_key, revoke, delete,
mint, preview, check_token, stats). BI UI: Embed dialog on question and
dashboard pages. Tests: ``tools/tests/test_cdeadmin_bi_embedding.py``; Jest
``embeds`` and ``EmbedDialog`` specs on fixtures generated from the real
backend. See :doc:`analytics_embedding` (threat model, residual risks, decisions).

BI alerts and subscriptions (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stream C4 threshold alerts: alerts on saved questions (row count or column
aggregate against a number or the previous evaluation, results exist or empty;
edge triggered by default, optional every-evaluation, re-arm, mute with expiry)
and scheduled question or dashboard subscriptions (CSV, XLSX, PDF, SVG under the
export policy). They run on the existing report scheduler with the owner's
encrypted delegated credentials (BI-specific resolver id and AAD) and pause with
a recorded reason when the owner loses view access. Channels: in-app
notifications, report_delivery SMTP and S3, and a signed webhook (HMAC-SHA256,
host allow-list, DNS resolution with IP pinning, no redirects). Migration
``cde_bi_alerts_v1`` (``cde_bi_alert``, ``_delegation``, ``_credential``,
``_occurrence``, ``_event``, ``cde_bi_notification``); ``SCHEMA_VERSION`` not
bumped. New actions: ``bi_alert_*`` (catalog, schedule_preview, list, get,
create, update, delete, test, run_now, mute, unmute, rearm, pause, resume,
history) and ``bi_notification_list`` / ``bi_notification_read``. BI UI: Alerts
and Subscriptions section on question and dashboard pages with condition
builder, schedule picker with next-run preview, channel and recipient picker,
test evaluate, history and mute. Tests:
``tools/tests/test_cdeadmin_bi_alerts.py`` (fake clock); Jest ``alerts`` and
``AlertsPanel`` specs on fixtures generated from the real backend. See
:doc:`analytics_alerts` (security model and residual risks).

Semantic-model workspace retired (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stream C5: ``SemanticModelWorkspace`` and its private helpers
(``portableId``, ``emptySemanticModel``, ``semanticCrossFilter``,
``SemanticChartView``) are deleted from ``ProviderWorkspaceContent.jsx``. The
``semantic`` tab mounts the BI module's Models view
(``cdeadmin_ui/modules/bi/models/``, surface ``bi.models``), a descriptor and
``FieldControl``/``RecordGrid`` driven editor with revisions, compare, status
transitions, lineage, diagnostics and a cellset grid; raw JSON is only the
Advanced JSON tab. Embedded visualizations and dashboards migrate to saved
questions and BI dashboards through ``semantic_model_migrate`` (dry run by
default, idempotent, model unchanged); reports and schedules stay in the model,
run through ``report_scheduler`` and are read-only in the view. Capability map,
dropped capabilities, the subscription TODO and owner decisions are in
:doc:`analytics_models_view`. No shared schema, family renderer or MySQL descriptor was
edited. Counts from ``python3 tools/validate_ui_descriptors.py --counts``,
before/after: JSON controls 297/297, MUI imports 244/244, engine-literal UI
branches 111/111, engine panels in Dialogs 113/113, context-menu branches
14/14, ``ProviderWorkspaceContent.jsx`` lines 8230/6543. The MUI count is a
count of import statements, and every ``@mui`` import the deleted component used
is still used by other panels in the file, so it does not move. The maxima in
``tools/ui_lint_maximums.json`` are left as they are.

BI sharing and permissions (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stream C4 permissions: grants (view, edit, manage) for users or pgAdmin roles on
collections, saved questions and dashboards, per endpoint, with inheritance down
the collection tree and per-item overrides (``cde_bi_permissions_v1``:
``cde_bi_grant``, ``cde_bi_access_override``, ``cde_bi_audit``, revision
``actor_user_id``; ``SCHEMA_VERSION`` not bumped). Every ``bi_*`` entry point
goes through ``BIAccess.require``; no grants means owner-only as before. Shared
questions run with the runner's credentials and row policies, raw SQL is
redacted below edit, dashboard cards without question access answer
``no_access``. New actions: ``bi_access_get``, ``bi_grant_*``,
``bi_access_inherit``, ``bi_transfer_owner``, ``bi_shared_with_me``,
``bi_principal_search``, ``bi_audit_list``. BI UI: Share dialog, Shared with me
root, permission-aware controls, read-only banner, redacted-SQL notice, "No
access" card. Tests: ``tools/tests/test_cdeadmin_bi_permissions.py``; Jest
``sharing``, ``ShareDialog`` and ``SharedTool`` specs on fixtures generated from
the real backend. See :doc:`analytics_permissions` (residual risks included).

PostgreSQL maintenance actions (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The provider now plans and applies VACUUM, ANALYZE, REINDEX (table, index,
schema, database), CLUSTER, table TRUNCATE and REFRESH MATERIALIZED VIEW
(``providers/postgresql/maintenance.py``; ``compile_native_admin`` routes by
operation, so the other table/index/view actions stay ``legacy-preserved``).
Identifiers are always double-quoted from catalog identity and every option is
allow-listed with strict types (VACUUM FULL/FREEZE/ANALYZE/VERBOSE/PARALLEL n,
ANALYZE VERBOSE/SKIP_LOCKED, REINDEX CONCURRENTLY/VERBOSE, CLUSTER USING,
TRUNCATE RESTART IDENTITY/CASCADE with the typed table name, REFRESH
CONCURRENTLY/WITH [NO] DATA). VACUUM, REINDEX SCHEMA/DATABASE and any REINDEX
CONCURRENTLY are refused by PostgreSQL inside a transaction block, so the plan
marks them ``autocommit`` and ``apply_admin_operation`` runs them without
BEGIN/COMMIT (the connection must be idle and in autocommit); the plan warns
that they cannot be rolled back. Every apply returns a ``maintenance_receipt``
(action, object, options, executed statement, transaction mode). CLUSTER and
REINDEX SCHEMA/DATABASE require plan confirmation. ``operations.json`` goes
from 5 to 14 operations (generated by ``tools/draft_postgresql_operations.py``),
all ``complete`` by live round trip in
``tools/tests/test_ui_descriptor_operations_postgresql.py`` (effects observed:
relfilenode rewrites, statistics, clustered heap order, identity restart,
materialized-view contents). Evidence is **PostgreSQL 16.15, not 18.3**; the
18.3 qualification stays open. Not covered: CLUSTER from the index node
(needs the owning table in the native identity), VACUUM/ANALYZE column lists,
REINDEX TABLESPACE, and the rename / set schema / owner / grant actions.

PostgreSQL tier 2/3 operations (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``postgresql/operations.json`` goes from 0 to 5 operations (generated by
``tools/draft_postgresql_operations.py``): large-object ``read``, ``write``,
``truncate`` (typed OID), ``import-server-file`` and ``export-server-file``
(typed destination path). All 5 are ``complete``: each dialog draft passes
provider validate, plan and apply (with the confirmation gate) against a live
server and the effect is observed (``tools/tests/test_ui_descriptor_operations_postgresql.py``,
``CDEADMIN_ROUNDTRIP_POSTGRESQL``). Evidence is **PostgreSQL 16.15, not 18.3**:
the capability profile pins 18.3 and this container has 16, so the 18.3
qualification stays open. The ``large-object`` kind was added to
``capabilities.json`` (``engine_object``, tier-1 create/alter/drop/grant/revoke
listed, no editor until the Engine-object skeleton, Decision 15). The 30
recorded provider gaps and the ten ``draft`` forms are unchanged.

Not drafted, by finding: the provider exposes no validate/plan/apply for
VACUUM, ANALYZE, REINDEX, CLUSTER, table TRUNCATE, REFRESH MATERIALIZED VIEW,
or rename / set schema / owner / grant on tables, indexes, sequences, roles and
databases. These are ``legacy-preserved`` (``compile_native_admin`` refuses
them as owned by the preserved pgAdmin UI), so a descriptor would promise a
dialog nothing can plan. Each is a provider ask: a native compiler per action,
then a descriptor and a round trip. The provider's other non-lifecycle forms
(operator-family add/drop members, operator optimization options) are ``alter``
actions behind an ``action`` discriminator; descriptor ``operation_id`` is sent
verbatim, so they need a design decision (separate operation ids mapped to
``alter`` or a fixed hidden ``action``) before they can be drafted. PostgreSQL
shell routing remains phase 5. Descriptor counts: operations 0 -> 5, kinds
23 -> 24.

Server editor wired into the tree (2026-10-28; legacy retired, unverified)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

"Register server" (endpoint intent) and "Edit endpoint" open the descriptor
Server editor (``ServerRegistrationHost``) for engines whose ``server`` form is
``complete`` (MariaDB, Firebird, DuckDB, SQLite). ``ObjectEditor`` gained a
``directApply`` mode (no plan, Preview SQL hidden) because registration is not
DDL; the host posts ``toBackendDraft`` plus ``cde_profile_id``,
``cde_registration_intent`` and ``cde_verify_now`` to the servers API and feeds
the tree through the same ``tree:add`` / ``tree:update`` events as the legacy
dialog. ``create_database`` and ``register_existing`` intents, PostgreSQL,
MySQL and any engine without a complete form keep the legacy dialog (fallback
on any bundle error). Not yet exercised in a running browser; the Jest specs
cover payloads and the edit-only-changed rule. ``confirm``-type operations that
carry a typed ``confirmation`` field (Firebird limbo and shadow tasks) were
checked: the field is an ordinary required field and reaches the draft.

Owner decision 2026-10-28: the legacy dialog is retired for these four engines
without a browser test (fallback commented out, errors reported instead). Risk,
trace and restore steps: :ref:`ui_server_editor_retirement`.

Firebird and MariaDB operation round trips (2026-10-28)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tier 2/3 operations driven through their dialog drafts against live servers
(``tools/tests/test_ui_descriptor_operations_{firebird,mariadb}.py``): Firebird
33 of 35 ``complete`` (Firebird 5.0.3), MariaDB 29 of 35 (MariaDB 10.11). Left
``draft`` with the reason in each operation's ``notes``: Firebird
``remove_linger`` (no observable effect) and ``upgrade_database`` (no older-ODS
database); MariaDB logical backup/restore and the upgrade check (provider pins
the 12.2.2 tool release) and partition/table exchange (provider always emits
``WITH|WITHOUT VALIDATION``, rejected by 10.11). Note: the 5.0.3 server refuses
gfix-class Services API tasks over TCP with Srp256 (auth block over 255 bytes);
those 13 operations were exercised through the local Services route and
observed over TCP. Descriptor fixes: string lists are typed grids, hidden-field
defaults removed, typed-name/confirmation fields aligned with the provider.
Provider fixes (additive): firebird-driver ``keyholder`` spelling, grid
``{value: x}`` unwrapping for Firebird and MariaDB string lists, MariaDB
``DROP PACKAGE BODY`` ``sql_mode``.

MariaDB program objects and the Server family (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MariaDB trigger and routine forms are ``complete``: the MariaDB inventory now
reports trigger timing/events/position/body, routine body/parameters/returns
and event schedule/preserve/enabled/body (``mariadb_catalog.program_object_natives``,
additive), so a re-opened object shows its definition; ``active``/``position``
are hidden on the MariaDB trigger form because the compiler emits neither, and
OUT/INOUT parameter modes are recorded as a backend ask. The Server family is
``complete`` for MariaDB, Firebird (network live; embedded by contract mapping),
DuckDB and SQLite: ``tools/draft_server_descriptors.py`` now emits the
servers-API keys (``backend_field_id`` = ``cde_route_<id>`` / ``cde_secret_<id>``
/ ``db`` ...), the generic registration fields (database or file, connect now,
comment, colours, tags) and typed controls for the former JSON fields (attached
databases grid, DuckDB configuration key/value); the round trip is draft ->
servers-API payload -> persisted route through ``provider_route_options`` ->
live identity -> edit pre-fill through ``provider_route_form_values``. Provider
fix found by it: the MariaDB ``ssl_verify_cert`` registration default forced
TLS on routes with SSL off. Shell rule change: in alter mode an unchanged field
stays out of the ALTER set whether or not it is required (the target names the
object); both twins and their tests agree. PostgreSQL server/family forms stay
``draft`` (phase 5, open decision 1).

Firebird, MariaDB, SQLite and DuckDB round trips (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Live engines were stood up for acceptance (Firebird 5.0.3 from the GitHub
release tarball, MariaDB 10.11 and PostgreSQL 16 from apt). Firebird
table/view/index/trigger/sequence/type/routine/role/database and MariaDB
table/view/index/sequence/role/database are ``complete``: each form was driven
through its own fields -> provider plan -> apply -> re-inspect, and the
re-opened object pre-fills every tab the inventory can supply
(``tools/tests/test_ui_descriptor_roundtrip_{firebird,mariadb}.py``, skipped
without ``CDEADMIN_ROUNDTRIP_*``). SQLite and DuckDB database forms joined
their suites. Backend additions for pre-fill, all additive: Firebird domain
``type_editor``/``type_sql``, routine parameter ``type_sql`` + function
parameter modes, trigger ``trigger_timing``/``trigger_events``. MariaDB
trigger and routine stay ``draft`` because the mysql_family inventory reports
no body or parameters (recorded under ``gaps`` as a backend ask). PostgreSQL
forms gained a schema-id gate against the pgAdmin ``*.ui.js`` sources and stay
``draft`` until phase 5 (open decision 1). ``make ui-descriptors-check`` now
runs the descriptor pytest suites.

MySQL audit and native user-key work (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The MySQL capability seed has been reconciled against its complete administration
catalog and read-only profile kinds. Unsupported seeded server/replication DDL
entries were removed; missing kinds and operations were added. Closed masking
and execution-runtime limits remain explicit. The table family stays ``draft``:
every retained create binding reaches the actual compiler; ignored properties,
incorrect constraint discriminators and value-shape mismatches were corrected or
recorded under ``gaps``. Details are in ``ui_descriptors/mysql/README.md``.
The MySQL-specific legacy table field branch and field factory were deleted.

Five user-key operation descriptors now accompany their backend implementation,
with typed fields and Security menu placement. Stable form-reference allocation
remains with the front-end registry owner.
They are ``draft`` and remain **unsurfaced by the unified shell** pending the
front-end stream's shared operation-dialog/family-render acceptance; native/API
qualification is not a substitute for that gate. Protected key retrieval/export
is Decision 10. No shared schema, family skeleton, renderer or family-render test
was changed by the backend stream.

Current lint counts for this change: JSON controls **305 → 304**, direct MUI
imports **244 → 244**, engine-literal UI branches **111 → 111**, engine panels
**113 → 113**. The tracked family statuses have not advanced to ``complete``.

* 2026-10-25 (phase 3, review pass): ``tools/review_ui_descriptors.py`` applies the canonical shapes to the
  generated drafts (constraint grid split into Primary key / Unique / Foreign keys / Check bound to
  ``constraints[kind=...]``, trigger events as a multiselect, table/parent reference pickers, string-list grids,
  column-grid ``record_key`` pre-fill, SQLite virtual/FTS variants, DuckDB replace acknowledgements).
  ``tools/ui_descriptor_roundtrip.py`` is the Python twin of the shell's draft mapping; in-process round trips
  (create, re-inspect, alter via the Columns grid diff) pass for SQLite table/view/index/trigger and DuckDB
  table/view/index/sequence/type/routine, which are now ``complete`` (verified on SQLite 3.53.1 and DuckDB 2.0.0;
  the pinned 3.53.0 / 1.5.2 qualification stays with the platform teams). Provider fix: SQLite triggers wrap the
  body in BEGIN ... END and admit one event. Firebird, MariaDB and PostgreSQL drafts are reviewed structurally
  but stay ``draft``: no engine is reachable from this environment for their round trips.
* 2026-10-25 (phase 2, second increment): per-engine ``options.json`` (schema + validator check that every
  ``option_values_path`` has a source); host builds the option context from the bundle and one resource page;
  tree context menu gains Edit / Create / descriptor operations from the cached bundle (``familyEditorContextActions``),
  legacy entries for the same operation id retired; Statistics, Dependencies, Indexes and Triggers tabs read the
  inspected resource. 91 family-suite tests green; lint counts unchanged.
* 2026-10-25 (phase 2, first increment): descriptor service and bundle endpoint; shared ObjectEditor /
  OperationDialog / FieldControl / RecordGrid / KeyValueEditor in ``cdeadmin_ui/objects`` (primitives only,
  zero engine branches); tree activation of a provider resource opens the family editor when the bundle
  declares one; family render gate (61 engine x family cases) and descriptor logic tests green; ESLint
  boundary extended. Lint counts unchanged: 304 / 244 / 111 / 113.
* 2026-10-25 (later): drafted descriptors for the five non-MySQL engines from the live provider contracts
  (``tools/dump_provider_forms.py`` + ``tools/draft_ui_descriptors.py``), Server family from
  ``form_contracts.py`` (``tools/draft_server_descriptors.py``), PostgreSQL families from the legacy
  ``*.ui.js`` schemas (``tools/draft_postgresql_descriptors.py``), Firebird virtual tree layout in
  ``navigator.json``; tier 2/3 operations per engine: PostgreSQL 0, MySQL 5, MariaDB 35, Firebird 35, DuckDB 8, SQLite 17.
  Recorded provider gaps: PostgreSQL 30, MySQL 8, MariaDB 14, Firebird 6, DuckDB 9, SQLite 12. ``mysql/`` untouched; its stream can run the same tools.
* 2026-10-25: design adopted; descriptor schemas, ten family skeletons, engine
  stubs for the six beta engines, MySQL table worked example and the validator
  added. All other forms ``pending``.

MySQL View descriptor migration (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The View family moves from ``pending`` to ``draft``. Every declared create/alter
field reaches the real provider compiler; the duplicate native view field
factory and `_form()` branch were removed. Scalar output aliases and privilege
diffs remain explicit Decision 9 gaps. MySQL's absence of triggers on views is
recorded under ``omitted_tabs``. Shared render acceptance remains pending; no
family is promoted to ``complete``. Lint counts: JSON controls **304 → 303**, MUI
imports **244 → 244**, engine-literal UI branches **111 → 111**, panels
**113 → 113**. Shared skeletons, schemas, shell and family render tests were not
changed.

MySQL Index and Routine migrations (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Index is draft with14fields/4gaps. Native ordered expressions, prefixes,
FULLTEXT/SPATIAL/HASH, visibility and online clauses are qualified through both
connectors and authenticated plan/apply. Primary engine-attribute hooks are
excluded from beta controls: the audited Community source has no implementing
primary engine, and release InnoDB/MyISAM/MEMORY reject them.

Routine is draft with48fields/8gaps across Procedure, Function and Scheduled
variants. Each capability routes directly to its variant descriptor. Native
procedure OUT/INOUT modes and create characteristics have typed backend inputs;
functions retain their native input-only parameter contract. Create and alter
characteristic defaults are separate, so comment-only edits preserve native
security/data-access or event schedule/status/completion. Legacy routine-change
and event field factories and dispatch branches were removed. A typed event
rename operation accompanies the existing backend action. Decision9 gaps and
post-beta non-SQL runtime dependencies remain explicit; no implicit body
replacement is introduced. Lint counts before/after: JSON303/303, MUI244/244,
engine branches111/111, panels113/113. Shared render and round-trip acceptance
remain pending; no family is marked complete.

MySQL Trigger migration (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Trigger moves to draft (11fields/1gap). Native timing, single event, definer,
IF NOT EXISTS and relative ordering are typed; unsupported active/position
controls are absent. Ordering is on Engine; Options is omitted because native
row triggers have no deferrability/transition-table options. Native pure/C and
authenticated plan/apply qualify row effects, ordering and drop, while shared
rendering/round-trip acceptance remains pending. There was no MySQL-specific
legacy trigger field factory to delete; the frozen generic branch remains for
other engines. Lint counts before/after: JSON303/303, MUI244/244, engine
branches111/111, panels113/113.

MySQL User and Role variants (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

User is draft (36fields/3gaps); Role is draft (4fields/1gap). Native MySQL9.7
pure/C and authenticated plan/apply qualify plugins, password and TLS policies,
resource limits, default roles, real GPL socket second/third factors and exact
account rename/drop. Native registration hooks are not proof of an available
registration plugin. Generated passwords and protected key results remain
Decision10; family membership/privilege dispatch remains Decision9.

The privilege variant is now draft (15fields/1gap); all three Role variants have typed inputs.
Named-account role aliases expose native membership actions without inventing
persisted CREATE ROLE origin. All accounts remain visible under Users for policy
editing. Initial role grants have separately acknowledged native statements; a
later grant failure does not undo creation. The legacy MySQL role field factory
and create-role dispatch were removed. Shared rendering/round trips remain
pending. Lint before/after: JSON303/303, MUI244/244, branches111/111, panels113/113.

MySQL native privilege inputs (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The privilege variant moves to draft with15fields/1gap. Dedicated Security
operations declare typed grantees, column privileges, native dynamic names,
proxy accounts, global GRANT AS role modes and REVOKE options. Native MySQL9.7
pure/C and authenticated plan/apply qualify real permission effects and denials,
partial revokes, native warnings/errors, changed-state refusal and no replay
after observation loss. The runtime partial_revokes policy is bound to review.
The old MySQL-specific privilege scope field branch was deleted; the generic
factory remains for other engines. Family diff dispatch remains Decision9.
Shared rendering/round trips remain pending. Lint before/after: JSON303/303,
MUI244/244, branches111/111, panels113/113.

MySQL user-key result scope ruling (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Decision10 is resolved for user keys: the owner selected metadata-only for beta.
Type/byte-length inspection and the five existing native Security operations
remain in scope; raw-key retrieval/export is owner-excluded from the current
beta, not an implementation blocker or closed-source Enterprise deferral.
Public plans/receipts contain no key material and no download control is added.
Protected generated-password delivery remains a separate gap. Descriptor draft
and shared rendering/round-trip statuses are unchanged. Lint before/after:
JSON303/303, MUI244/244, branches111/111, panels113/113.

MySQL Database and Server descriptors (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Database moves from pending to complete for its declared fields (6fields/1gap). The existing endpoint and
visual-admin input contracts load the same descriptor fields; legacy MySQL
create/alter/drop field tuples were removed. Native SHOW CREATE DATABASE now
supplies read-only state and full definition; an unavailable observation stays
unavailable. Record projections map native encryption YES/NO to the provider's
Y/N inputs. Native MySQL9.7 pure/C and authenticated plan/apply qualify create,
prefill, alter, read-only enforcement, data preservation and drop. The unchanged shared family-render suite and the native descriptor/draft
round trip qualify these fields; human presentation and platform acceptance
remain separately owned. Security diff dispatch remains Decision9.

Server moves from pending to draft (41fields/4gaps), audited against the expanded
registration profile and its existing input validation. Failover targets, TLS
lists and connection attributes use typed grids/multiselect/keyvalue controls.
Optional closed-server authentication dependencies remain post beta. Nested
failover credentials/pools and absent application metadata bindings are explicit
gaps. No MySQL-specific legacy server form factory existed; the shared profile
builder remains a backend input contract for other connectors. Registration is
not server DDL: Decision11 records the shared registration-action dispatch that
must land before this Server form counts as surfaced. No shared host, schema or
family-render test was changed. Lint before/after: JSON303/303, MUI244/244,
engine branches111/111, panels113/113, context-menu branches14/14.

The startup route assertion now includes the two authenticated descriptor GET
routes introduced by the shared shell (1413 to1415). This updates the expected
API surface, not a resource allowance: source/bundle byte limits, the8-second
startup limit and240000KiB RSS limit are unchanged.

MySQL server maintenance and navigation descriptors (2026-10-25)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Operations now declare42 entries (29 added): page tracking, query rewrite rules,
server shutdown/restart, prepared XA recovery, instance maintenance and SDI
import, named MyISAM cache lifecycle and table cache assignment/preload.
The seven legacy native-module form factories and their dispatches are deleted;
the existing catalog/input adapter derives fields solely from descriptor data.
All29 native field sets and defaults are preserved; unsigned64-bit values and
binary XA identities stay text, and three former JSON lists become scalar-list
grids. The seven native modules' remaining ASTs are unchanged.

All42 entries remain draft. Decision12 records the shared operation dialog's
missing declared draft projection; the three scalar-list operations are
explicitly unsurfaced until it lands. Backend projection/admission and native
pure/C plus authenticated cache workflows are separate from dialog acceptance.
No shared schema, renderer or family-render tests were changed.

Navigator now declares all33 actual catalog kinds,16 folders, semantic icons,
system grouping and table/view child kinds. The declared layout is draft and
unsurfaced pending the shared tree consumer (Decision13). No extra MariaDB-only
kinds were inferred. Group9/native inventory and generated-password delivery
remain open. Lint before/after: JSON303/301, MUI244/244, engine branches111/111,
panels113/113, context-menu branches14/14.

MySQL partition, CHECK and Group Replication operations (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Operations now declare65 entries (23 added): eleven partition/table maintenance
actions, CHECK enforcement, ten Group Replication actions and privilege
inspection. All remain draft. Native partition drop retains its Tier1 lifecycle
classification and its existing confirmation-only input contract; it is not
duplicated as a maintenance operation. The Group Replication and CHECK form
factories/dispatches are deleted. The partition factory retains only that
unmigrated drop contract; every migrated partition field comes from descriptor
data. Existing catalog titles delegate to those same input contracts, without
new engine branches or handwritten fields.

Partition definitions use the existing bounded native SQL grammar; a separate
statement or unrelated ALTER action is rejected. Reorganize uses a scalar-list
grid. Hidden COUNT/DEFINITIONS fields require shared draft projection
(Decision12); family Partitions-grid dispatch stays Decision9. Those workflows
remain explicitly unsurfaced. Native projected-input qualifications cover
partition data effects, CHECK refusal/enforcement, both connectors and
authenticated APIs; the three-member group harness covers all ten group
actions. They do not establish actual dialog acceptance.

Capabilities retain identical parsed content, including all33 kinds, operation
IDs and tiers; only nested JSON layout was compacted. The backend adapter now
preserves declared prefill paths as the existing ``initial_value_path`` contract.
No shared schema, renderer or family-render test changed. Lint before/after:
JSON301/300, MUI244/244, engine branches111/111, panels113/113, context-menu
branches14/14. Twenty-two beta tier2/3 entries still lack descriptors; two
closed-source masking entries remain separately post beta. Group9 is open.

MySQL configuration and channel operation descriptors (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Operations now declare76 entries (11 added): global/persisted variable changes,
persisted-value reset, query/connection termination, resource-group assignment
and four asynchronous channel actions. The server-operation form factory and
dispatch are deleted. Channel create/alter and resource-group lifecycle forms
remain outside this operation cutover; their migrated action branches are
removed rather than duplicated.

Variable inputs use Text, Boolean, safe integer, exact integer, exact decimal
and floating-point controls. Native scalar bindings and existing numeric CASTs
are preserved. Input-dependent backend contracts receive private draft context;
they retain AUTO and encoded mapping compatibility without a raw JSON UI
control. An existing defect is fixed: scalar JSON input previously reached an
object/array-only validator and was rejected. The explicit backend-only scalar
admission mode now accepts the native scalar contract. DEFAULT/NULL skip ignored
values. Native compiler checks still reject unsupported types and ranges.

Channel controls declare every native UNTIL family and seven filter families.
Typed database/table and rewrite records now compile to the same native SQL as
the existing pair-array API. Empty selected filter lists clear only those
filters; unselected filters are preserved. Thread IDs and positions remain
exact decimal text. Projected inputs are qualified independently from actual
dialog acceptance. All11 entries stay draft/unsurfaced pending shared operation
projection (Decision12); no shared renderer, schema or family-render test changed.

Existing family/options JSON was reindented with identical parsed content to
stay within unchanged source budgets. Lint before/after: JSON300/297,
MUI244/244, engine branches111/111, panels113/113, context-menu branches14/14.
Eleven beta tier2/3 entries remain (database8 and row workflows3), alongside
the separately recorded native inventory, shared UI and protected-result gaps.

MySQL database operation descriptors (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Eight database entries bring the operation total to84: analyze, check, optimize,
repair, checksum, logical backup, restore and separate restored-data verification.
Their eight legacy portfolio forms and overrides are removed. The existing
common-profile path now resolves the descriptor adapter; native permissions and
mutation classes are retained. Legacy browser form gates explicitly refuse the
retired registry instead of accepting an empty fallback as UI evidence.

Histogram import uses typed attributes and bucket records, including singleton,
equi-height, empty histograms, integer endpoints, native numeric conversion,
encoded string bounds and temporal values. Shell filters use string lists and
partition/condition records. Optional collection switches preserve absent versus
explicit empty input. Duplicate/unknown filter or bucket fields are refused;
existing native arrays, maps and encoded API transports remain admitted.

All eight entries remain draft/unsurfaced pending Decision12 and presentation
acceptance. Their native/API evidence qualifies projected inputs, not an actual
OperationDialog round trip. Three row workflows still lack descriptors (Decision14). Dynamic
column types, row identity and concurrency must be reconciled with the shared
Data editor rather than represented as raw JSON. Independent native inventory,
protected RANDOM PASSWORD delivery and other recorded shared UI work remain
open. Group9 is not complete. Parsed family, capability and navigator content is
unchanged after compact formatting; no shared renderer/schema/family tests were
edited. Lint before/after: JSON297/297, MUI244/244, engine branches111/111,
panels113/113, context-menu branches14/14.

MySQL installed-interface catalog facts (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Explorer plugin discovery and server DDN capture now retain all eleven native
``information_schema.PLUGINS`` fields, including version/type/library versions,
author, description and load option. Existing status/type/library/license aliases
remain compatible. The query is explicit; MariaDB retains its own SHOW PLUGINS
contract. The existing Plugin inspect capability documents this projection.

Server DDN now includes all five native ``user_defined_functions`` fields.
A NULL library remains NULL for runtime service registrations; it is not an
inferred shared-library filename or authorization to remove a service function.
Usage counts are volatile observations, excluded from migration state. Server
migration plans still refuse function creation/removal from these observational
rows; existing native provider lifecycle operations are separate. Denied SELECT
produces an unavailable section with its native code instead of an apparently
successful empty inventory. The Loadable function inspect capability records
this native metadata scope.

These additions preserve native metadata and existing operation contracts. They
do not complete the independent installed-feature/workflow inventory or qualify
new shared UI rendering. Family/operation statuses, the84 operation entries and
Decisions9/11/12/13/14 remain unchanged. Lint before/after: JSON297/297,
MUI244/244, engine branches111/111, panels113/113, context-menu branches14/14.

MySQL relay coordinate admission (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The existing Start channel descriptor retains a text relay position and now
explains native ULONG_MAX review/revalidation. Wide coordinates are bound to
the target's metadata and server UUID before dispatch; neither the application's
word size nor a universal 32-bit limit determines support. Native 32-bit or
unavailable ceilings refuse wide requests. Small-position behavior is retained.
Both CHANGE and UNTIL receive native/API qualification; channel create/alter
source-option forms and shared OperationDialog projection remain separate gaps.

Common draft/render/SQL-tab prose is consolidated into the engine README;
operation-specific native constraints, key-material exclusions, execution-host
and verification trust details are retained. Static options are parsed-identical
after compact formatting. No operation count or completion status changes:
84 entries remain draft, three beta row entries and shared Decisions9/11/12/13/14
remain open. Lint before/after: JSON297/297, MUI244/244, engine branches111/111,
panels113/113, context-menu branches14/14. The independent inventory and
protected generated-password delivery remain open.

MySQL retry-count admission (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The existing channel create/alter backend now admits wide SOURCE_RETRY_COUNT
values under the target-bound unsigned-long guard. Native/API qualification
does not migrate those legacy source-option forms: their descriptor population
and actual shared dialog round trip remain unsurfaced work. No new operation,
field, descriptor status or lint count is claimed. Existing 84 draft entries,
three missing beta row-action entries and Decisions9/11/12/13/14 remain as
recorded above. Protected generated-password delivery remains open.

MySQL tool openers and Engine-object lifecycle (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Twenty-five existing endpoint/database tool openers now live in
``mysql/tools.json``: diagnostics, spatial inspection, content search, workload,
DDN capture, dashboards/collector configuration/editor, host/Router service
administration, native backup/archive/replay/clone jobs, sandboxes, topologies
and test data. Their legacy menu appenders are deleted. Stable command and
handler IDs, permission gates, offline owner access for retained jobs, database
scope, mutation classes and category/priority are retained. Labels name actions.
The viewer, collector configuration and DDN editor remain separate entries.
No native operation, renderer, family or operation status is added by this move.

Decision15 records the missing Engine-object lifecycle editor for channel
create/alter. Its typed form cannot pass the current family resolver/schema;
it remains unsurfaced without reclassifying lifecycle actions or inventing a
family. The four existing channel operation descriptors remain draft, as do
all 84 operation entries. Independent diagnostics overlays, native inventory,
protected generated-password delivery and shared Decisions9/11/12/13/14 remain
open. Lint before/after: JSON297/297, MUI244/244, engine branches111/111,
panels113/113, context-menu branches14/14.

MySQL replication receiver metadata (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Existing channel inspection now retains all27 native receiver-configuration
fields in both explorer and server/DDN exchange. Wide retry counts use decimal
text; NULL/empty cipher-suite settings remain distinct. No new operation, form,
menu or renderer is introduced. The native/API metadata receipts do not qualify
channel create/alter forms or resolve Decision15. All84 operation entries remain
at their recorded status; shared UI, independent inventory and protected-result
gaps remain open. The operations document is compacted with parsed-identical
content to retain the fixed source budget. Lint before/after: JSON297/297,
MUI244/244, engine branches111/111, panels113/113, context-menu branches14/14.

MySQL applier configuration and status (2026-10-26)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Existing channel inspection adds seven native applier-configuration fields and
four applier-status fields. Receiver and applier grants are independent; partial
visibility preserves the known channel identity and leaves unobserved fields
absent. Server/DDN capture merges facts into that same channel, with transient
status outside configuration comparison. No new form, operation or renderer is
added. Channel lifecycle remains unsurfaced under Decision15, and the84 operation
entries retain their status. Selected MySQL JSON documents are compacted with
parsed-identical contents to preserve the existing source budget. Lint
before/after: JSON297/297, MUI244/244, engine branches111/111, panels113/113,
context-menu branches14/14. Other replication inventory and protected results
remain open.

MySQL Group9 backend and shared integration boundary, 2026-10-26
---------------------------------------------------------------

User authentication and factor mode choices now include Generate password,
bound to native RANDOM PASSWORD. The native producer reserves protected delivery
before DCL and returns reference IDs only. Real native create/rotation/login,
lease closure and post-acknowledgement failure handling are qualified through
both connectors. Ordinary authenticated application requests refuse before DCL
without the protected service. Decision16 records the missing shared storage,
authorization, reference resolution and reveal/recovery bridge. The User variant
stays draft/unsurfaced for that workflow; no family or operation status advances.
Decision10 governs user keys only.

All20 receiver,15 coordinator and24 worker status fields are now observed through
independent grants. Live native diagnostic text is redacted from schema exchange;
transient status remains outside migration state. Retained catalog reads use a
private admitted peer and preserve source diagnostics/savepoints. Source active
roles and temporary objects remain unobserved (Decision17), not inferred.

The owner reaffirmed that shared UI stays with the front-end team. No shared
schema, family renderer, shell or family-render test was edited. Decisions9 and
11–17 remain the explicit shared handoff; the native independent inventory is
not closed by these additions. Group9 is not complete. Lint before/after remains
JSON297, MUI244, UI engine branches111, panels113, context-menu branches14.

MySQL asynchronous failover operations, 2026-10-26
--------------------------------------------------

Five Replication descriptors accompany native candidate management: four scoped
channel actions (add/remove source and managed group) and a server-wide reset
with a separate all-channel acknowledgement. Controls are typed host, port,
weight, managed-name and confirmation fields. MySQL9.7 ignores the old namespace
argument; no editable namespace control is invented. Its native Latin1 conversion
refusal is retained. The operation count is89; family/operation statuses remain
draft except the previously accepted Database fields.

Native pure/C, parser, scoped grants, DDN comparison/application, failure and
restart/disabled-instrumentation receipts qualify the backend. Authenticated API
qualification does not replace shared dialog round trips. Shared shell, schema,
family-render tests and source-overlay/protected-result integration remain with
the front-end team. Lint before/after remains JSON297, MUI244, UI engine
branches111, panels113 and context-menu branches14.

MySQL seven-item Group9 backend reconciliation, 2026-10-26
--------------------------------------------------------

The Table descriptor now binds temporary creation, foreign-key update/delete
rules and CHECK enforcement. The Server descriptor binds protected per-target
credential references and independent pool options. Two typed operation entries
add explicit session metadata refresh and temporary-table removal; there are91
operation entries. Capabilities match the native catalog. Families stay draft;
backend/API evidence does not replace generated-form round trips or presentation
acceptance.

Decision16's backend service is implemented: authenticated encrypted expiring
storage, scoped references, recovery by plan and explicit no-store reveal. The
workspace action ``protected_password_result`` is backend-only until the shared
host provides recover/reveal controls. The User descriptor records that precise
remaining gap. Decision17's explicit refresh accepts a retained session,
diagnostic acknowledgement and typed database/name records. Its source snapshot
feeds completion until the next source command. Session selection and the new
refresh/drop interaction remain **unsurfaced** in the shared host.

The identified seven backend gaps are implemented; shared UI stays with the
front-end team. No shared shell, schema, renderer, panel, menu JavaScript or
family-render test was edited. Lint before/after: JSON297/297, MUI244/244,
UI engine branches111/111, panels113/113, context-menu branches14/14.

BI questions tool: query builder UI, 2026-10-28
-----------------------------------------------

The first Metabase-style UI slice is a registered tool, not a new panel:
module ``cdeadmin.bi`` / surface ``bi.questions`` under
``cdeadmin_ui/modules/bi/``. It offers a collections tree with search,
rename, move and archive, a visual query builder (source,
columns, typed filters, summaries with grouping, sort, limit, parameters, live
compile preview), execution with paging and redaction notes, the chart set
through the shared chart wrapper, a SQL mode with SQL-to-question conversion,
save, save as and revision history. A generic ``open_tool`` context-menu
handler (``context_menu.py`` and ``ProviderContextMenu.js``) opens any
registered surface; SQLite, DuckDB, Firebird, MariaDB and PostgreSQL declare the
entry in ``tools.json``. MySQL awaits its owner (:doc:`analytics_ui_mysql_handoff`).
Structure, state model and gaps are in :doc:`analytics_query_builder_ui`. No shared
schema, form or family renderer was edited. Lint before/after: JSON297/297,
MUI244/244, UI engine branches111/111, panels113/113, context-menu
branches14/14.

BI dashboards: editor and viewer UI, 2026-10-28
-----------------------------------------------

The dashboard editor and viewer extend the same ``cdeadmin.bi`` module and
``bi.questions`` surface; there is no new surface, panel or engine branch.
The collection tree gains a dashboards section (create, rename, move,
archive, duplicate, search), the workspace has Edit and View modes, and
"Import monitoring dashboard" opens a DDN file through
``bi_dashboard_from_ddn`` as an unsaved draft. Layout, filter mapping,
cross-filter and drill-through logic are pure reducers with Jest specs
against fixtures generated from the real backend validators. Structure, state
model and gaps are in :doc:`analytics_dashboard_ui`. No shared schema, form or family
renderer was edited. Lint before/after: JSON297/297, MUI244/244, UI engine
branches111/111, panels113/113, context-menu branches14/14.

immudb descriptor folder, 2026-10-31
------------------------------------

``ui_descriptors/immudb`` is added and immudb joins the beta-engine gate
lists. The table form is ``complete`` after a live round trip on 1.11.0. The
database, index and role forms are drafts. Evidence and engine findings are
in :ref:`postgresql_wire_parity` ("immudb 1.11.0"). The immudb table
create, alter and drop control operations declare only their scalar fields:
their column, key and check lists are typed by the form's grids and checked
by ``providers/immudb/tables.py``, so the three ``json`` list declarations
on table alter are gone. No shared schema, form or family renderer was
edited. Lint before/after: JSON 304/301 (maximum lowered to 301), MUI
244/244, UI engine branches 111/111, panels 113/113, context-menu branches
14/14.

Later on 2026-10-31 the database, index and role forms also became
``complete`` after live round trips; the sentence above describes the first
commit only. Database unload and load remain drafts: while any database is
unloaded, immudb 1.11.0 cannot list databases (see
:ref:`postgresql_wire_parity`). (Owner decision later the same day: keep
unload. The endpoint now lists the metrics endpoint's databases, each
checked with ``/db/use``, while one is unloaded; unload, load and a new
server-level "Load database by name" are ``complete`` after a live round
trip.)

XTDB descriptor folder, 2026-10-31
----------------------------------

``ui_descriptors/xtdb`` is added and XTDB joins the beta-engine gate lists.
It is the first folder for a provider with no relational administration:
``tools/dump_provider_forms.py`` reads XTDB's forms through
``ClientCatalog``, which applies the client's ``visual_admin_catalog`` and
keeps only the operations the client runs. The table and role forms are
``complete`` after live round trips on 2.1.0. The database form is a draft,
because XTDB returns no attached database's configuration. (Owner decision
later the same day: offer that configuration at create only, labelled as not
readable afterwards; the database form is now ``complete``.) Evidence is in
:ref:`postgresql_wire_parity` ("XTDB 2.1.0"). The first-document grid's
nested value type has the id ``nested`` rather than ``json``. The JSON
control lint counts every literal ``'json'`` followed by a comma or
bracket in provider code, and this is a value type, not a control.
immudb and XTDB were added to the front-end family fixtures
(``web/regression/javascript/families/familyFixtures.js``). immudb had been
missed there when its folder landed, so its forms had not been rendered by
the family suite until now; the suite passes with both (179 tests). No
shared schema, form or family renderer was edited. Lint before/after:
JSON 301/301, MUI 244/244, UI engine branches 111/111, panels 113/113,
context-menu branches 14/14.

Form ergonomics, 2026-10-31
---------------------------

From the owner's review of a remediation guide (an untracked note; its
patch did not apply to HEAD and was not used). Each item was checked
against the code first; the guide's Firebird "crash" (valid on the
supported Python 3.14) and its server-registration rework (the server
form already has six tabs) were not taken.

-  Reference and multiselect fields showed their help text as an error,
   in red, and dropped the required marker (``FieldControl``). Help is
   now help; only an error turns a picker red.
-  Errors show on a field once it is edited, and on every field once
   Apply is tried. A new form no longer opens red. Apply stays clickable
   so that attempt can show what is missing.
-  One click on Apply (editor) or "Preview and run" (operation dialog)
   plans and runs. It stops to show the plan when the plan is blocked,
   asks for confirmation, or carries the provider's warnings (for
   example, the immudb unload warning). ``confirmation_required`` comes
   from the catalog operation and is set for destructive ones (drop,
   delete, erase, unload and the like), so those still show their plan
   and take a second click; one click covers the rest, mostly creates and
   alters.
-  The editor has a Reset button once the draft changes. A tab whose
   family declares sections (Constraints) shows one section at a time.
-  Grids leave out ``hidden`` columns (new form-schema key; PostgreSQL's
   five internal table columns use it) and conditional columns that apply
   to no row. They show at most six columns inline, with the rest in a
   per-row details drawer, keep the actions column in view, and mark
   cell errors on the cell.
-  Operation dialogs: a typed-name operation no longer also shows a
   ``confirmation`` field (78 MySQL operations asked twice). Operation
   ``notes`` (internal: test evidence, status) are no longer shown; a new
   ``description`` key carries user-facing text, written for 28
   operations whose notes held advice users need. The drafter keeps it.
   About 230 notes no longer reach the dialog, the immudb and XTDB ones
   included. A draft operation (``status: draft``; drafts are not
   filtered from menus) now says so in a banner, worded like the editor's
   draft-form banner, since notes had been its only sign.
-  A required ``hidden`` grid column is not validated: the user cannot see
   or fill it.
-  Enter does not submit a dialog or form from a picker, button or select
   (one shared rule, ``enterSubmits``), and the connection wizard's review
   step shows labels instead of field ids.

Tests: ``web/regression/javascript/families/FormErgonomics.spec.jsx``
(16; 12 of the first 14 fail on the previous components); the family
render test now opens a field's section before checking it. DDN was
refreshed first (``dev.sh ddn``, ``ddn-next-1`` 783a7f8d, committed
separately). Family suite 195 passed; the other specs using the changed
component folders 48 passed; the 88 DDN-consuming specs 1,024 passed,
run serially. In a parallel run of ``regression/javascript/cdeadmin``,
failures varied from run to run, and four suites (Firebird activity and
ERD, MySQL dashboard editor, PostgreSQL logical stream) failed with and
without these changes; run serially all four pass. No browser check was
made: the guide's screenshots are mock-ups, and these changes are tested
with jest only. ESLint still does not run here. (Corrected the same day:
it does run, as ``yarn run linter`` calls it, with ``-c .eslintrc.js``;
the failure came from calling it without that flag. Every file this
entry changed passes it.) Lint before/after: JSON 301/301, MUI 244/244, UI engine branches
111/111, panels 113/113, context-menu branches 14/14.

Verification process, 2026-10-31
---------------------------------

``make verify`` (``tools/cdeadmin_verify.py``) is the single entry point,
described in ``tools/development/README.md`` section 8. Tiers: quick, unit,
live (per engine, on the reference demos) and browser
(``native_verify.py``'s sandboxed launcher). It refreshes DDN first, keeps one
demo at a time, never stops a demo it did not start, runs engines that leave
permanent objects only on opt-in, and compares failures with a hand-edited
known-failures list (empty so far): new failures fail the run, open known
failures stay in the verdict, flaky Jest suites are reported as flaky. The
quick tier (195 family tests) and a live Dolt round trip passed through it.

Corrections from setting it up:

-  Every pytest count reported on 2026-10-31 before this entry was taken with
   the system Python 3.12, not the project's ``.venv`` Python 3.14 (README
   minimum). That includes the immudb, XTDB and YugabyteDB unit counts and the
   1,275-failure full-suite figure.
-  The full ``tools/tests`` run, as ``native_verify.py`` runs it (Python 3.14,
   ``config`` imported first, history deselected), has 951 failures and 42
   errors (17,811 passed). 32 collection errors are a missing ``selenium``
   (``web/regression/requirements.txt`` is not installed in ``.venv``). 804
   failures are "Invalid or unsupported native catalog DDN document"; they are
   the same with the DDN snapshot before ``d6eca60cc``, so that refresh did not
   cause them. None of these is in the known-failures list: adding entries is
   the owner's decision.
-  ESLint runs; see the corrections above.

Decision 21: principal and grant management (2026-11-25)
--------------------------------------------------------

Owner direction 2026-11-25 adopted the Decision 21 defaults in
``ui_unified_design.rst``. The lint gained two counters that the earlier pattern
could not see, because they match the ``engine`` / ``engineId`` props and
``isMysql*``-style helpers instead of ``engine_id`` / ``profile_id``:

- ``engine_prop_branches_in_ui_code``: **153** baseline (maximum recorded in
  ``tools/ui_lint_maximums.json``). Lower it as engines migrate.
- ``security_ui_engine_branches``: **40** baseline, the share inside
  ``cdeadmin_ui/security/`` (``PrincipalSecurityManager.jsx`` 34,
  ``ObjectPermissionsMatrix.jsx`` 6). The target is 0.

The existing counters are unchanged by this step: JSON controls 299, MUI imports
177, ``engine_literal_branches_in_ui_code`` 111, panels 113, menu branches 13.
The DDN refresh before this validation run verified snapshot ``a0a26c621cc1``
with no vendored changes.

Migration order: Firebird, MySQL, PostgreSQL, then the other engines. The
manager moves to ``security.json`` per engine; an engine without a
``security.json`` stays on the legacy path until its change lands.

Decision 21 progress and field-gap inventory (2026-11-25)
---------------------------------------------------------

Done: ``schema/security.schema.json``, the validator rule
(``check_security_descriptor``), the ``security`` key of the resolved bundle,
``security.json`` for Firebird, MySQL and PostgreSQL, and
``"principals": []`` with a reason for SQLite and DuckDB;
``tools/tests/test_ui_descriptor_security.py`` (27 tests) is in
``make ui-descriptors-check``. The Security Manager UI and
``security_authority.py`` are unchanged, so no engine branch has been removed
yet: ``engine_prop_branches_in_ui_code`` 153 and ``security_ui_engine_branches``
40 are still the baseline.

The manager and the engines' role forms speak different vocabularies. The
manager's draft uses ``grant_roles``, ``can_login``, ``is_admin`` and
``valid_until``; the forms use their own field ids (PostgreSQL ``rolcanlogin``,
``rolmembership``, ``rolvaliduntil``; Firebird ``administrator``; MySQL
``account_lock``). The manager must read and write the form's field ids, which
is the main work of the UI change. Gaps found by comparing the declared kinds,
operations and forms (not yet exercised against a live engine):

- **Firebird.** ``role`` declares ``grant`` and ``revoke`` and ``privilege``
  declares ``grant`` and ``revoke``, and the provider implements them
  (``providers/firebird/privileges.py``, ``object_privileges.py``). Neither has
  an ``operations.json`` entry, and the role form's ``grant`` variant has no
  fields, so role membership and object grants cannot be edited through the
  descriptor path. Needed first: operations (or form fields) for membership
  (member, admin option, default) and grants (grantee, object, privileges,
  grant option, ``GRANTED BY``). Roster attributes are provider-defined and
  still to be verified.
- **MySQL.** Complete: ``role`` grant, revoke and set-default, ``user`` rename
  and ``privilege`` grant and revoke have operations with fields. The design
  document's open item remains that membership is a JSON ``members`` field
  rather than a grid.
- **PostgreSQL.** Membership is a form grid (``rolmembership``,
  ``rolmembers``) and role attributes are form fields. ``privilege`` declares
  ``grant`` and ``revoke`` but has no operation entry and no provider
  operation of its own: object grants are written by each object's editor
  (``databases.py`` and the other object modules) and default privileges by
  ``default-privileges``. The grants matrix therefore needs a provider
  operation, or must drive the per-object editors; this is the Decision 21
  gap (ii) and must be settled before PostgreSQL's compilers can go.
  Separately, PostgreSQL on the provider tree is opt-in per server, so the
  inherited path must stay until its replacement is verified.
- **Preservation.** Before any compiler is removed its properties must hold on
  the provider path: password redaction in every plan and preview, server
  versus database placement, per-dialect identifier and literal escaping and
  rejection of injected input, graceful degradation for an account that cannot
  inspect, and the live Firebird embedded role and grant roundtrip. The
  existing tests for these are in ``tools/tests/test_security_authority.py``
  and are ported, not deleted, with each engine.

Next: Firebird end to end, starting with the missing operations above.

Decision 21: Firebird end to end (2026-11-25)
---------------------------------------------

Firebird is the first engine served by the descriptor-driven Security Manager
(``security.json`` status ``complete``). MySQL and PostgreSQL stay ``draft`` and
on the previous manager; the shell chooses by that status, never by engine name.

What changed:

- **Operations.** ``role`` grant and revoke (membership) and ``privilege`` grant
  and revoke are declared in Firebird's ``operations.json`` (SR-F-031136 to
  031139), drafted from the provider's own form contract. Verified live on an
  embedded Firebird 5 engine by
  ``tools/tests/test_ui_descriptor_security_firebird_live.py`` (15 tests:
  membership with admin option, role in role, default role, revoking only the
  admin option, column-level ``UPDATE`` with grant option, exact-name revoke
  confirmation, refusals, injection, role create with system privileges read
  back, database DDL grant, and the stored privilege codes and grantee types
  that ``grants.listing`` relies on).
- **Manager and grants view.** ``DescriptorSecurityManager`` lists the
  principals the descriptor declares for the scope and opens one in the
  role-family editor; ``DescriptorObjectGrants`` lists grants on one object
  through ``grants.listing`` and grants and revokes through the declared
  operations with the object fixed (``OperationDialog`` gained ``fixedValues``).
  Neither has an engine branch. A failure to list principals or grants is shown
  as an error, never as an empty list.
- **Legacy host.** ``security_authority.py`` lost all Firebird code (2,662 to
  2,061 lines): the constants, both collectors, the Services-API wrapper and every
  branch in the compilers. Its six methods now refuse any engine whose descriptor
  is ``complete``. The legacy UI components lost their Firebird branches.
- **Services API users.** The legacy host managed server users through the
  Services API when no database is registered. The provider had no such path, so
  it was added (``users.compile_service_operation``, plan, validate and apply).
  A field the Services API cannot carry (plugin, tags, comment, active) is
  refused, not dropped. **Not verified against a real server**: this environment
  has client libraries only and the embedded runtime has no security database, so
  ``tools/tests/test_firebird_service_users.py`` uses a fake service manager, as
  the legacy test did.

Defects found in committed code and fixed:

- ``providers/firebird/provider.py`` used ``users``, ``uuid`` and ``copy``
  without importing them, so every Firebird user create or alter that set a name
  part, tag or comment raised ``NameError``. A static undefined-name test now
  guards the Firebird provider modules.
- ``_prepare_visual_admin_call`` accepted an explicit ``null`` database target
  as server scope; restored to a refusal (the sentinel is the explicit form).
- The catalog loader used by the editors (``loadEndpointResources``) hides
  provider failures as an empty list; the new components list resources without
  hiding errors.

Lint, before and after this change: ``engine_prop_branches_in_ui_code``
153 to 135, ``security_ui_engine_branches`` 40 to 22 (the remainder is the
MySQL and PostgreSQL branches in the previous components). JSON controls 299,
MUI imports 177, ``engine_literal_branches_in_ui_code`` 111, panels 113 and menu
branches 13 are unchanged.

Not carried over, deliberately recorded:

- **Non-administrator visibility.** The legacy host reported a limited view
  (the session's own account, ``can_manage_users`` false) for a Firebird
  non-administrator. The provider lists what the session can read and the manager
  shows an error if the listing fails; there is no separate "limited" state, and
  it could not be tested live here (no security database).
- **Many grants in one review.** The grants view runs one reviewed operation at a
  time. The workspace's ordered bulk apply (``apply_visual_admin_bulk``) could
  batch them; that is Decision 21 gap (ii) and is not wired.
- **Roster columns** remain undeclared until the providers' resource attributes
  are verified, so the roster shows names only.
- ``test_firebird_embedded_contracts`` has two failures that predate this change
  (they fail on a clean checkout of the committed baseline too).

Decision 21: per-feature status and composite grant listings (2026-11-25)
-------------------------------------------------------------------------

``security.json`` ``status`` now covers principals and membership only. Object
grants carry their own ``grants.status`` (``draft`` or ``complete``), required
whenever grants are declared. The legacy host guard
(``_refuse_provider_managed``) and the object-grants dispatcher read the matching
status, so an engine can move its Security Manager to the descriptor-driven view
while its object grants stay on the previous matrix, and neither breaks.
Firebird: both ``complete``. MySQL and PostgreSQL: ``draft``.

``grants.listing`` now accepts ``object_fields`` (a path, the last field being the
object's own name) as an alternative to ``object_field``, and ``privilege_codes``
is optional for engines that store privilege names directly. MySQL declares such a
listing and stays ``draft``.

Not done: MySQL's listing reads table-scoped rows only (database, routine and
global grants are not keyed by ``table_name``); the grant operation's user/host
grid is not prefilled from a row; nothing was verified against a MySQL or MariaDB
server because none is available here. Lint counts are unchanged (engine_prop 135,
security_ui 22).

Decision 21: MySQL live round trip (2026-11-25)
-----------------------------------------------

``tools/tests/test_ui_descriptor_security_mysql_live.py`` drives the declared
MySQL operations through the provider on the demo MySQL 9.7.0 container
(``cdeadmin-demo-mysql``, root credentials read from the container, disposable
accounts dropped afterwards). Verified against the server: role grant with admin
option and revoke (``mysql.role_edges``), the provider's ``member_of`` listing,
table privilege grant with a column list and grant option, the listing's
``database``/``table_name``/``column_name`` fields, and revoke. Privilege review
needs MySQL Shell's grammar library (``CDEADMIN_MYSQL_PARSER_LIBRARY``); without
it that test is skipped.

Findings:

* Revoking ``SELECT`` and ``UPDATE`` leaves the grant option behind as ``USAGE``
  (grantable); it is removed only by revoking ``GRANT OPTION``. A grants view must
  show that row, and the listing does not yet declare how.
* The provider lists every account under both ``user`` and ``role``
  (``named_account_role_alias``, ``create_origin_not_attested``): MySQL does not
  record whether an account was created as a role. A Roles roster built from the
  descriptor would show every user. Open decision: either declare a roster rule
  (for example locked accounts, or accounts seen in ``role_edges``), accepting that
  a heuristic is not attested by the engine, or show one account roster with a role
  marker. Not decided here.

MySQL stays ``draft`` until that decision, a ``membership.listing`` and non-table
grant listings are declared. MariaDB, PostgreSQL and Firebird 5 (network)
containers are also running and are not yet used.

Decision 21: MySQL accounts roster (2026-11-25, owner decision)
---------------------------------------------------------------

MySQL keeps one account catalog and does not record whether an account was
created as a role, so the manager shows one **Accounts** roster. ``security.json``
gained two roster keys: ``markers`` (labels shown when a native field the engine
reports has a given value; MySQL declares Locked and Used as a role) and
``merged_into`` (a kind whose resources are listed in another kind's roster and
which adds only its create action; MySQL's ``role`` is merged into ``user``, so
"New role" remains). Membership operations still target the role-kind resource of
the selected account. No heuristic claims an account is a role. MySQL stays
``draft`` (membership listing and non-table grant listings remain).

Decision 21: MySQL membership, scoped grants and held grants (2026-11-25)
-------------------------------------------------------------------------

Declared in ``mysql/security.json`` and verified against the demo MySQL 9.7.0
container (``test_ui_descriptor_security_mysql_live.py``, 5 passed and 1 skipped
without the grammar library):

* ``membership.listing`` (members of the selected account's role: ``members``)
  and the new ``membership.member_of_listing`` (the roles it holds: ``member_of``),
  each with an optional ``title``. Their column fields exist in the provider rows.
* ``grants.listing.kinds`` with ``scope_field``: database, table and view (table
  and column rows), procedure and function (routine rows, told apart by
  ``routine_type``), matched against the tail of the object's tree path, so a table
  of the same name in another database is not shown. Verified for global, database,
  table, column and routine grants.
* ``grants.listing.held`` and ``grantee_template`` (``'{name}'@'{host}'``): the
  account view lists every grant it holds across all scopes, the only place global
  grants appear (MySQL has no object to hang them on).
* The lingering grantable ``USAGE`` row after privileges are revoked is listed by the
  provider and shown as a privilege with grant option Yes.
* ``grants.dialog``: the shared grants view no longer names any engine's dialog
  fields. Each engine declares which operation fields receive the object type, name
  and path qualifiers, any constants, and how a listed row prefills a revoke
  (Firebird: grantee kind, name, privileges; MySQL: a user and host grid split from
  the account string, privileges with a column list). The validator checks that
  every named field exists in the grant and revoke operations.

Not done: no click-through of the Accounts view in a running UI; the grant and
revoke operations were round-tripped for table and column scope only (not database,
routine, proxy or global); the role form's create and alter were not round-tripped
live; MariaDB, which shares the provider, was not run. MySQL stays ``draft`` as
instructed. Lint counts unchanged (engine_prop 135, security_ui 22).

Decision 21: MySQL and Firebird gaps closed against live servers (2026-11-25)
-----------------------------------------------------------------------------

Supersedes the "not verified" notes above for these items. Live servers used: the
demo MySQL 9.7.0 and Firebird 5.0.4 containers (``cdeadmin-demo-mysql``,
``cdeadmin-demo-firebird``); every account the tests create is dropped.

MySQL (``test_ui_descriptor_security_mysql_live.py``, 13 passed with the MySQL
Shell grammar library at ``CDEADMIN_MYSQL_PARSER_LIBRARY``, otherwise the privilege
tests skip):

* Grant and revoke round-trip at global, database, routine (procedure), table and
  column scope, and PROXY (the container's remote root holds no PROXY privilege, so
  the test grants it temporarily through the local root and reverts it).
* The role editor creates and alters a user (comment, lock) and creates a role,
  through the same draft path the editor uses, sending only changed fields on alter.
* The listings (scope-keyed grants, membership, USAGE) match what the provider
  returns for each scope.

Firebird (``test_firebird_service_users_live.py``, 4 passed):

* **Defect found and fixed:** the Services API user path and the existing
  server-user listing called ``client._connect`` (a database attachment) instead of
  ``client._connect_server``. Against a real server the connection failed with a
  TypeError; the listing swallowed it, so server-scope user rosters were silently
  empty, and the earlier fake-manager test patched the wrong method and hid it.
* Services-API create, alter (name parts, administrator) and drop are now verified
  on the server; passwords never appear in the plan.
* Non-administrator view: the server itself limits a plain user. At database scope
  the user list is the account alone (roles and grants stay visible); at server scope
  the Services API refuses ``isc_info_svc_get_env``. The provider used to fail the
  whole server listing; it now returns the server node without the refused facts and
  names them in ``administrator_only_unavailable``. No separate "limited" state exists.
* Roster markers (Administrator, Inactive) read the ``administrator`` and ``active``
  facts the provider reports, and Firebird now has the "Privileges held" view
  (object grants by object name, membership rows excluded, a user kept apart from a
  same-named role).

Still open: no click-through of either manager in a running UI; MariaDB (same
provider as MySQL, no descriptor yet) was not run; many reviews in one apply
(``apply_visual_admin_bulk``) is not wired, although one Firebird or MySQL review
already takes several privileges and several grantees. MySQL stays ``draft``.
Lint counts unchanged (engine_prop 135, security_ui 22).

Decision 21: MySQL browser click-through, principals complete (2026-11-25)
--------------------------------------------------------------------------

The descriptor-driven Security Manager was driven in headless Chrome (Playwright)
against a locally run app (isolated data directory, nothing of the owner's
configuration touched) connected to the demo MySQL 9.7.0 container. Verified in the
browser: Manage Users & Roles opens the new manager; one Accounts roster with
Locked and Used-as-a-role markers; New account and New role; Roles held and Members
tables; Privileges held (database-scope grants with grant option); Grant and Revoke
role membership dialogs show the provider plan as SQL and, on Run, change
``mysql.role_edges`` and refresh the Members table; New role previews
``CREATE ROLE`` and, on Apply, creates a locked role that appears in the roster.

Defect found and fixed by the click-through: the held-grants grantee template read
a native ``name`` field that MySQL accounts do not carry (they report ``user`` and
``host``), so no account showed any held grants. The template is now
``'{user}'@'{host}'`` and the unit tests use the provider's real account shape.

Result: MySQL ``security.json`` ``status`` is **complete** (principals and
membership); ``grants.status`` stays **draft**, so object grants keep the previous
matrix. The legacy host refuses MySQL principal endpoints; its MySQL-principal
tests were retired (MariaDB, TiDB and Dolt still use that host and its code, so
the legacy MySQL-family code is not deleted yet).

Not verified in the browser: the per-object grants view (tree navigation to a
table was unreliable under automation), account alteration, and privilege
grant/revoke dialogs. Open finding: a non-administrator MySQL account sees an empty
Accounts roster with no explanation (``mysql.user`` is unreadable, no accounts or
roles are listed, only its own privileges), where the old host reported a
"denied" state. The provider's listing does not report that the account catalog
was unreadable, so the manager cannot say so; this needs a provider observation and
a descriptor key. Performance note: the first listing after a cold start takes
longer, and a refresh after creating a role can lag by seconds.

The MySQL Shell grammar library (``CDEADMIN_MYSQL_PARSER_LIBRARY``) is required for
create/alter review and for privilege operations; without it the editor reports
``native_review_refused``.

Decision 21: access notices, the non-administrator gap closed (2026-11-25)
-------------------------------------------------------------------------

The MySQL provider's catalog failures now name the catalog table they read
(``catalog_object``, for example ``mysql.user``; never the query text), beside the
existing ``category`` (``permission_denied``). ``security.json`` gained
``access_notices``: each reads a list of failure rows from a native field of a
resource kind (MySQL: the server's ``catalog_coverage.failures``), a ``match`` of
field values, and a message. The Security Manager shows the message as a warning
when the provider reported a matching failure, so an empty or short roster is never
read as "no accounts". MySQL declares one notice for ``mysql.user`` and
``mysql.role_edges``; Firebird declares none (its server already withholds facts
by naming them, see above).

Verified live: the demo ``cdeadmin_demo`` account (no rights on ``mysql.*``) gets a
``permission_denied`` failure naming ``mysql.user`` and no user rows
(``test_a_non_administrator_is_told_the_account_catalog_was_unreadable``); the
banner logic is covered by Jest. Not clicked through in a browser. Lint counts
unchanged (engine_prop 135, security_ui 22).

Decision 21: MySQL per-object grants clicked through, grants complete (2026-11-25)
-----------------------------------------------------------------------------------

Driven in headless Chrome against the demo MySQL 9.7.0 container, from a table's
Properties page (the Grants section; the separate "Grants" tab on the Object
Browser is the read-only native catalog listing and is unchanged).

Verified in the browser: the view lists the table's table-scope and column-scope
grants with grant option and a Revoke button per row, matching the native
Permissions grid and the server; Revoke opens the prefilled dialog (grantee,
privilege, database and object fixed) whose plan is the exact statement, and Run
removes the grant on the server; Grant privileges adds grantees and privileges in
grids with the object fixed, previews ``GRANT SELECT ON ... TO ...``, and after
Run the view refreshes to show the new row (the view reloads the full listing, about
13 to 15 seconds on this server).

Defect found and fixed: the Properties page gives the view only the tree node,
which carries an id but no path, so the database qualifier never matched and the
view reported "No grants" while the native grid showed three. The view now reads
the object's ``display_path`` from its own entry in the listing (by id, then by
kind and name) and, failing that, matches the available tail of the path.

Result: MySQL ``grants.status`` is **complete**; principals, membership and object
grants are all served by the descriptor-driven views and the legacy host refuses
MySQL (MariaDB, TiDB and Dolt still use it, so its MySQL-family code stays).

Not clicked through: the revoke of a column-scope row, database, routine and
function grants views, and the privilege dialogs at global/proxy scope. A revoke
at table scope needs the connected account to hold GRANT OPTION; without it MySQL
refuses (error 1142) and the dialog reports the outcome as unknown, correctly, with
nothing applied. The page also shows an existing second "Verify Endpoint" prompt
after connecting (its re-verify returns 401 about open sessions); it is unrelated
to the grants view and was left alone.

Decision 21: PostgreSQL privilege operation (2026-11-25)
--------------------------------------------------------

PostgreSQL object privileges are now a provider-native operation. Until now the
``privilege`` kind (the Grant Wizard's work) belonged to the inherited tree and
``compile_native_admin`` refused it.

* ``providers/postgresql/privileges.py`` compiles ``GRANT`` and ``REVOKE`` for every
  object family (table, sequence, database, domain, foreign data wrapper, foreign
  server, function, procedure, routine, language, large object, schema, tablespace,
  type) and for ``ALL TABLES|SEQUENCES|FUNCTIONS|PROCEDURES|ROUTINES IN SCHEMA``, with
  column lists, ``WITH GRANT OPTION``, ``REVOKE GRANT OPTION FOR`` and
  ``CASCADE``/``RESTRICT``. Every identifier is quoted, every privilege word comes
  from a fixed per-family list, function argument types accept only a plain type
  list, and ``MAINTAIN`` requires 17+. The operation reads the object's ACL back in
  the same transaction (``native_observation``). Parameter privileges and default
  privileges keep their own kinds.
* Wired into the provider's three dispatch tables (``native_admin``,
  ``preserved_surface`` x2) with no target resource and confirmation required.
* ``operations.json`` declares ``grant`` and ``revoke`` on ``privilege``
  (SR-F-031140, SR-F-031141), **complete**.

Verified live on PostgreSQL 18.3 (``test_postgresql_privileges.py``, 25 tests): table
grant, grant-option-only revoke and full revoke; column privileges in ``pg_attribute.attacl``;
overloaded functions (only the named overload changes); sequence, schema, database, domain and
type; ``ALL TABLES IN SCHEMA``; a revoke refused by the server (dependent grants under RESTRICT)
changes nothing; a hostile object name stays one quoted identifier. The compiler's refusals
are covered without a server.

Findings fixed in the provider's listing (found by probing real data, not assumed):

* A NULL ACL means the family default (the owner holds everything, PUBLIC can execute a
  function), not "no grants"; the listing reported ``[]``. It now reports the default ACL
  and sets ``privileges_default``. The Python defaults are tested against the server's
  own ``acldefault()`` for all ten families; ``MAINTAIN`` follows the server version.
* Column grants live in ``attacl`` and were not on any resource a grants view reads;
  column resources now carry them.
* A function's owner name is not in the capture, so its default shows ``(owner)``.

``security.json`` gained ``grants.listing.embedded`` (rows carried on the object itself,
column children, and the default flag), ``dialog.object_type_by_kind`` (a view is a
TABLE) and ``dialog.qualifiers_by_kind`` (a schema is not qualified by a schema); a
grantee grid may now have no host. The view shows a notice when the rows are the default.

**PostgreSQL stays ``draft``.** Marking it complete would make the legacy host refuse
PostgreSQL registrations, but the provider tree is a per-server opt-in and the inherited
tree still serves them (owner direction 2026-11-08); the inherited code is not removed
before its replacement is verified. Not done: a browser click-through on the provider
tree, ``membership.listing`` (the role listing needs the running app's inherited-tree
catalog, which the test harness does not have, so the member fields are unverified), a
function's argument types in the revoke prefill (an overloaded name is refused by the
server, never guessed), and grantable kinds beyond the existing eight (materialized view,
foreign and partitioned table, domain, language, foreign data wrapper and server,
tablespace). Two failures in ``test_ui_descriptor_operations_postgresql.py``
(``test_role_lifecycle_round_trips``) and ``test_postgresql_batch1_admin.py`` also fail
without these changes.

Contract admitted (2026-11-25, run at the owner's direction): the two tasks were added to
``tools/cdeadmin_postgresql_batch6_proofs.py`` and the pipeline re-run. It executed all 199
provider-native tasks on a disposable ``postgres:18.3`` primary and standby, ran
``test_ui_descriptor_operations_postgresql.py`` against it (57 passed), regenerated
``postgresql_dialect_18_3.json`` (199 tasks, one native proof each for ``privilege.grant`` and
``privilege.revoke``) and ``provider_manifest.json`` (199 tasks, new receipt digest), and the
contract descriptor reports ``passed``. It wrote its receipts (``summary.json``,
``native-metrics-receipt.json``) into the other workspace's qualification directory
(``/home/dcalford/Sandbox/codex-work-area/cdeadmin-six-engine-implementation/postgresql-qualification``);
the originals are kept in ``temp-workarea/pg-contract-backup``. A comparison of all PostgreSQL
test files with and without this work shows identical failure sets (7 failed, 8 collection
errors, all pre-existing).

The pipeline's role gate exposed a conflict that predated this work: commit ``d910d1348``
made the provider tree's role create and alter compile a ``PASSWORD`` clause (redacted only
in the preview), while the spec, the form notes and
``test_role_lifecycle_round_trips`` say a plan never carries a password. Owner decision
2026-11-25: refuse it. ``_password_clauses`` now raises, without echoing the value, and the
three unit tests that asserted the opposite assert the refusal; passwords stay with the
inherited Properties dialog. The legacy Security Manager host does not use that compiler.

PostgreSQL provider-tree click-through (2026-11-26)
---------------------------------------------------

The per-object grants view was clicked through in a headless browser against the
demo PostgreSQL 18.3 server, browsed through the provider tree (per-server opt-in,
isolated application data under ``temp-workarea``). ``grants.status`` was set to
``complete`` only for the run and reverted: PostgreSQL stays ``draft``.

Verified in the browser and against the server catalog:

* Table ``service.assets`` (NULL ACL): the view shows the default-privileges banner
  and the owner's eight default privileges (including ``MAINTAIN`` on 18).
* Grant ``SELECT`` to a throwaway role: the SQL preview read
  ``GRANT SELECT ON TABLE "service"."assets" TO "ct_reader"``; the server ACL then held
  ``ct_reader=r/cdeadmin_demo`` and the view listed the row (the owner's entries became
  explicit, without grant option, as PostgreSQL stores them).
* Revoke from the row (after the fix below): prefilled dialog, typed-name
  confirmation, preview ``REVOKE SELECT ON TABLE "service"."assets" FROM "ct_reader"
  RESTRICT``; the server ACL returned to the owner-only entry and the view to eight rows.

Defects found and fixed:

* Revoke with the typed confirmation failed validation (``Unknown form fields:
  confirmation``): the provider form now declares ``confirmation`` and the compiler
  refuses a typed value that is not the object name.
* The grantee field showed a Firebird example (``RDB$ADMIN``) on every engine: the
  shared sample for a ``role`` field is now neutral.
* The privilege choice offered every privilege (``CONNECT``, ``USAGE`` ... on a table):
  the dialog now narrows it to the dialect's per-kind list
  (``grants.object_privileges``), keeping ``ALL``.
* The browser was running a bundle older than the source; the frontend must be rebuilt
  after each change before a click-through.

Gaps found, not closed:

* Per-database connect (closed 2026-11-26): ``Connect database...`` on a database other
  than the registered one returned 409 because the menu posted to the verification route,
  which refuses a preserved registration. A provider-tree server now posts to
  ``cde_database_connect``, a route that runs the inherited per-database connect for the
  target (owner and preserved-registration checks, server must already be connected), then
  reloads and opens the node. Clicked through: ``cdeadmin_demo`` connected from the menu
  (a session on that database appeared on the server) and expanded to its children. An
  unconnected database now says to use ``Connect database...`` first. Selecting an
  unconnected database still shows no message of its own beyond that 409 text.
* Setting ``grants.status`` to ``complete`` makes the legacy host refuse PostgreSQL
  object-grant writes (``_refuse_provider_managed``), which inherited-tree users still
  reach; it cannot flip before the inherited tree is retired for grants.
* Column and function grants (clicked through 2026-11-26, demo PostgreSQL 18.3, provider
  tree, ``grants.status`` flipped to complete for the run only and reverted): a column
  grant previews and applies as ``GRANT SELECT ("name", "city") ON TABLE ...``, lands in
  ``attacl`` (not table-wide), and the view lists one row per column; revoking a column
  row previews ``REVOKE SELECT ("city") ...`` and leaves the other column granted. A
  function shows its default ACL (owner and PUBLIC EXECUTE) with the default banner.
  Defects found and fixed: the dialog offered a Columns field on a function (the
  descriptor's ``column_privileges`` now limits it to table and view), and a function was
  named without its argument types, so an overloaded name could not be granted or revoked.
  The listing now carries ``argument_types`` for functions, procedures, aggregates and
  window functions, and ``grants.dialog.object_arguments`` fills the dialog's argument
  field from it. Verified on two overloads: only the selected overload changed. Sending
  identity arguments (names included) was tried first and refused by the compiler's
  readback (``to_regprocedure`` raises on a name-and-type list), hence the types-only field.
* Security Manager principals and membership (clicked through 2026-11-26, demo PostgreSQL
  18.3, provider tree, ``status`` and ``grants.status`` flipped to complete for the run only
  and reverted). With the descriptor ``draft`` PostgreSQL gets the previous manager, which
  listed no principals. With it ``complete`` the descriptor-driven manager lists all roles.
  Create (attributes on the Privileges tab, a ``Member of`` row, a comment) previews a
  three-statement plan, applies, and the catalog shows the role with login, createdb, the
  comment and the membership. Alter changed CREATEROLE and the connection limit
  (``ALTER ROLE ... WITH CREATEROLE CONNECTION LIMIT 5``); ``Revoke membership of`` ran
  ``REVOKE "pg_monitor" FROM "ct_role"``; ``Drop owned objects`` ran ``DROP OWNED BY ... RESTRICT``
  in the picked database and cleared a table grant; the role was dropped from its tree menu
  with a typed confirmation. Defects found and fixed: selecting a role failed with 409
  (``cdeadmin-server-scope`` reached the PostgreSQL workspace unconverted by
  ``inspect_resource``; ``EndpointService.workspace`` now maps it once); the manager's
  operation dialogs had no picker data, so the Database field of Drop and Reassign owned
  was a bare text box (the manager now passes the option context); the picker's database
  value (the public resource id) was refused by the compiler, which only knew a
  ``pg_database/OID`` spelling it never receives (both spellings and the catalog's are
  accepted); the role form's help text carried implementation notes ("pgAdmin renders ...",
  "Provider tree: ...") and the Password field accepted input a plan always refuses (it is
  now read-only with help saying where to set it).
* Privileges held at server scope (fixed and clicked through 2026-11-26, same set-up): the
  manager showed nothing for a role that held a table grant. PostgreSQL keeps ACLs inside
  each database, so the descriptor now declares ``grants.listing.held_across`` (the database
  kind, the target id its listing spells, and the databases that cannot be connected to).
  The held view reads each connected database's listing one at a time at its own endpoint
  URL (the server refuses a request whose body and URL name different databases), lists
  what the role holds there with a Database column, and names every database it could not
  read ("connect them to include their objects") instead of leaving it out. Only successful
  listings are cached, at most 25 databases are read, and a database whose listing carries no
  id is named, not requested. A second defect behind it: the server-scope database and
  tablespace rows came from inherited node queries that do not select their ACLs, so grants
  such as ``CONNECT`` on a database showed nowhere in the provider tree. The provider now
  reads ``datacl`` and ``spcacl`` for those rows (NULL stays the default ACL, and a failed
  read claims no grants). Verified live: a role with ``CONNECT`` on a database, ``SELECT`` on
  a table and ``EXECUTE`` on a function in one database and ``SELECT`` on a table in another;
  with one database connected the other was named, and connecting it added its row.
  Tablespace ACLs are read the same way but were not clicked through.
* Help text cleanup (2026-11-26): 138 user-facing strings in the PostgreSQL forms (database,
  index, routine, sequence, server, table, trigger, type, view) named implementation
  internals: "Read-only property shown by pgAdmin in properties mode only" (71 times),
  "Provider tree: ..." notes, the ``*.ui.js`` file a field came from, endpoint names such as
  ``get_columns``, and claims about pgAdmin behaviour the provider tree does not have
  ("pgAdmin confirms first", "pgAdmin warns"). Each is rewritten as plain guidance that keeps
  the PostgreSQL meaning, and the unverifiable claims are dropped. Two Dolt and TiDB role
  help lines citing an owner-direction date are fixed the same way. ``datbuiltinlocale``
  keeps "provider" because that is PostgreSQL's own locale-provider term. A new test,
  ``test_ui_descriptor_help_text.py`` (part of ``make ui-descriptors-check``), fails when any
  engine's help, label, title or placeholder names such internals; notes, gaps and reasons
  are developer-facing and not checked. ``tools/draft_postgresql_descriptors.py`` is stale
  (its output differs from the committed forms by hundreds of lines), so its docstring now
  says the committed forms are the source of truth and it must not be run over them.
* Gaps recorded, not closed: a native refusal reaches the user only as the generic
  "refused before dispatch" text with no field named (the refusal contract is bounded and
  secret-free by design, and the UI does not map its codes), so the reason (for instance a
  missing database choice) is not shown. The options are written up as Decision 22 in
  ``ui_unified_design.rst`` and are not yet ruled; ``Reassign owned objects`` was opened but
  not run.
  The 13 failures in the live-gated ``test_ui_descriptor_operations_postgresql.py`` run
  are identical with and without these changes. The revoke prefill for a default-ACL
  ``(owner)`` row is unchanged.


Native refusal reasons (2026-11-26)
-----------------------------------

Decision 22 was ruled on 2026-11-26 (explanatory text is allowed in a refusal, one
catalog per engine, ``refusals.py`` may change, a logged reason may be read by the
engine's superuser equivalent or by a user or role granted the right) and it is
implemented for PostgreSQL. A refused draft now shows the catalog sentence for
its reason and a reference, the indicated field is marked, and *Show reason* reveals the
provider's own message to whoever may read it.

Built: ``providers/postgresql/refusal_codes.py`` (three registered codes and the static
messages that map to them, which covers the typed-confirmation check of about 38 drop
sites without editing them), ``ui_descriptors/postgresql/refusals.json`` with its schema
and validator check, ``visual_admin/refusals.py`` (catalog ``message`` and ``reference``),
``visual_admin/refusal_log.py`` (a bounded in-process store, 500 entries and 24 hours,
bound to the endpoint; the full reason is never written to the log, whose line carries the
reference, codes, operation and endpoint), the ``refusal.view_reasons`` permission, a
``refusal_reason`` workspace action, ``PostgreSQLProvider.is_native_administrator`` (a
connected ``rolsuper`` on the reader's own session; any doubt answers no), and the client
(``makePost`` message, ``OperationDialog`` field marking and *Show reason*, wired into the
four dialog callers). Tests: ``test_refusal_reasons.py`` (14, part of
``make ui-descriptors-check``) and ``RefusalReasons.spec.jsx`` (9).

Clicked through (demo PostgreSQL 18.3, provider tree): *Drop owned objects* with a wrong
typed name showed the catalog sentence with a reference, and *Show reason* as an
administrator showed ``drop confirmation does not match object name``; the reason text is
in neither the response nor the application log. Not clicked through: a refusal read by a
non-administrator (unit tests only) and the superuser probe against a live server.

Qualification: the MySQL group 9 qualification hashes ``visual_admin/refusals.py``,
``visual_admin/provider.py`` and ``browser/server_groups/servers/__init__.py`` into its
evidence when it runs. Its authenticated-API pass could not complete in this environment:
it fails while registering its fixture server (``verify_endpoint`` returns a body with no
``success`` key, ``cdeadmin_mysql_online_ddl_qualification.py`` line 33), identically on the
unmodified code, so the cause predates this change and was not investigated. The result is
therefore **re-hashed, not re-qualified**: the files now hash to ``refusals.py``
``39533da2ef6fab65``, ``provider.py`` ``fd7f48914fcaaf91`` (unchanged) and
``servers/__init__.py`` ``35c8b043e708c198``, and earlier evidence for those files is
superseded and needs review. The refusal behaviour that qualification asserts (a 422, no
store, no draft value in the body) is covered by
``test_refusals_are_typed_and_do_not_return_drafts_or_sensitive_messages``, which passes. The
two failure logs are kept in ``temp-workarea/qualification/``.

Open: codes for the other PostgreSQL refusal sites (about 540 raise sites, mostly generic
for now), catalogs and administrator probes for the other engines, declarative pre-checks
(option b), translation of the catalog text and of "Show reason" and "Reference", and
field marking in the editor tabs (the message already appears there). The log line is at
INFO and does not show at the default log level; the reference is shown to the user either
way.

Every PostgreSQL refusal covered (2026-11-26, same day): the first slice carried three codes;
all 649 refusal raise sites in ``providers/postgresql`` that carry their own message (510 fixed,
139 built) are now dealt with without editing them. ``tools/refusal_inventory.py`` reads the source: 411 fixed messages are
registered in ``refusal_literals.json`` and shown as they stand, and 96 built messages match
rules in ``refusal_codes.RULES`` and show the catalog sentence of one of 24 codes (the catalog
grew from 3 to 24 sentences in ``refusals.json``; ``rule_not_met`` carries a fixed message's own
text). Where the message names a field by an identifier the refusal marks that field. A test
(``test_refusal_reasons.py``, in ``make ui-descriptors-check``) fails for any refusal that is
neither registered nor matched, so a new one cannot be added uncovered; it also checks that a
message built from values never shows its own words (a secret in a tool message, a value in an
enum label) and that a message which merely contains a registered text is not shown as it
stands. Checked against real compilers with malformed drafts (a missing schema is marked on its
field; the password and confirmation cases keep their hand-written sentences). Not covered:
apply-time rejections (``PostgreSQLStatementRejected``, already shown with the server's words),
the validate phase (already shown), other engines, translation, and the wording of the fixed
messages, which are the compilers' own and read as developer notes in places (for example
"Select a native object family"). The PostgreSQL pytest failure set is unchanged from baseline
(71) and ``make ui-descriptors-check`` passes (242 passed, 66 skipped). The MySQL group 9
hash of ``refusals.py`` recorded above is superseded: it changed again and now hashes to
``5ef823d1e5ab0d7f`` (``provider.py`` ``fd7f48914fcaaf91`` and ``servers/__init__.py``
``35c8b043e708c198`` are unchanged). The qualification still cannot run here, so that record
stays "re-hashed, not re-qualified".

Wording of the fixed refusal messages (2026-11-26, same day): of the 411 fixed messages, 99
read like developer notes (raw catalog column names such as ``attstorage``, ``colconstype``
and ``jstonerror``, "Select a native object family", "a cast has no alter") and are reworded
as plain sentences; 177 are internal provider states or families the user cannot act on in the
dialog and now carry a reason code and so the catalog sentence ("inspection stays with the
provider tree" is ``unsupported_here``, "fixed once created" is ``not_changeable``, a lost
connection or an unknown outcome is ``operation_state_unclear``, a stale listing is the new
``stale_listing``, the provider's own failures the new ``provider_unavailable``); 135 were
reviewed and kept as written, and are shown as sentences (a capital and a full stop). The
wording lives in ``providers/postgresql/refusal_wording.json``; the exceptions' own text is
unchanged, so tests, logs and the reasons store still hold the original. A test requires every
fixed message to be in exactly one of the three groups, so a new one must be reviewed, and
checks the rewritten text (a capital, at most 300 characters, no pgAdmin or provider-tree
wording). The rewrites keep each message's meaning and drop claims the code does not make;
they are my wording and want a read by someone who knows PostgreSQL, in particular the
reload message after ``ALTER SYSTEM``, the constraint-type list and the enable-state letters.
Not clicked through in a browser. The catalog has 26 sentences.


MySQL refusal reasons (2026-11-26, same day)
--------------------------------------------

Decision 22 for MySQL: every fixed and built refusal of the MySQL family (without MariaDB) and of
the shared relational compilers is dealt with, as for PostgreSQL. 1,120 fixed messages were
reviewed in groups: shared scope 238 (165 given a reason, 2 reworded, 71 kept) and MySQL 882 (512
given a reason, 166 reworded, 204 kept). The "Select ..." prompts were first coded as a generic
"required value" and then reworded back to specific sentences ("Select a native MySQL type"
reads "Choose a MySQL type."), because the generic sentence lost what the user must choose; the
mechanical rewording drops the words "native" and "typed" and is not hand-checked message by
message. 128 built templates match rules. The unreviewed group exists (capped in
``tools/refusal_unreviewed_maximums.json``, which can only fall) and is now empty for every scope.
The shared funnel keeps the native message with secrets scrubbed (a canary test covers a password
echoed in an ``IDENTIFIED BY`` clause and a draft secret), the MySQL ``SUPER`` probe was checked
live (above), and a gate test requires every refusal in scope to be registered or matched and every
fixed message to be in exactly one wording group.

Checks: ``make ui-descriptors-check`` passes (255 passed, 66 skipped); 34 refusal tests pass; the
funnel change was run against 366 test files that exercise the shared funnel, the relational
client or the MySQL provider, with the same 16 failures and 15 errors as the unmodified code.
Qualification: ``visual_admin/provider.py`` and ``providers/mysql_family/provider.py``, both
hashed by the MySQL group 9 qualification, changed (``92e2f68af70aa75b`` and
``960fbdcbf42def67``; ``refusals.py`` ``5ef823d1e5ab0d7f`` and ``servers/__init__.py``
``35c8b043e708c198`` are unchanged). The qualification still cannot run here. One bounded look at
its harness found the cause: its fixture call to ``verify_endpoint`` is answered 403
"Unauthorised access, permission denied", because the test session user does not hold the
permission the route requires under the current authentication setup. That is the same before and
after these changes and was not fixed; the record stays "re-hashed, not re-qualified".

Qualification re-run, 2026-11-27 (supersedes the three "re-hashed, not re-qualified" notes above).
The earlier diagnoses were wrong: the failure was not a 403 and did not predate the change by
accident. Two causes, both environmental and both now fixed:

* ``verify_endpoint`` answered with an error body because the encrypted user-configuration login
  (``USER_CONFIG_LOGIN_REQUIRED``, added with the three-field login) logs out a test session user.
  The shared ``setup_application`` helper in ``cdeadmin_mysql_dump_verification_qualification.py``
  now turns that login off for the harness, which authenticates through the session.
* The native MySQL grammar library (``mysql_9.7.so`` inside MySQL Shell) had gone from
  ``tools/reference_engine_demos/runtime/mysql``, so grammar validation reported
  ``provider_unavailable``. It was restored from the local ``mysql:9.7.0`` image with
  ``bootstrap.extract_mysql_shell()`` (no download).

The qualification then completed twice against MySQL 9.7.0: authenticated-API pass only
(``--application-only``) and the full run, both ``{"complete": true}``. Evidence:
``temp-workarea/qualification/group9-app-1127-0009`` and ``group9-full-1127-0009`` (summary.json
records the hashed sources). The hashed files are now ``refusals.py`` ``5ef823d1e5ab0d7f``,
``visual_admin/provider.py`` ``92e2f68af70aa75b``,
``providers/mysql_family/provider.py`` ``960fbdcbf42def67`` and ``servers/__init__.py``
``b43918739b2f17d8`` (the full list is in each summary.json). This is qualified against the unmodified server behaviour that the
qualification asserts; it does not cover MariaDB, Dolt, TiDB or Vitess refusal reasons.

Not covered: the other error classes MySQL raises on surfaces that do not use the plan funnel;
MariaDB, Dolt, TiDB and Vitess (no ``describe_refusal`` yet); the rewording of the 204 kept messages
beyond a capital and a full stop; any browser click-through of MySQL refusal sentences (none done).


MariaDB refusal reasons (2026-11-27)
------------------------------------

Decision 22 for MariaDB, on the pattern of MySQL and PostgreSQL. Scope: the refusals that the shared
plan funnel catches (``RelationalClientError`` and its siblings, and the ``ValueError`` the compilers
wrap) in the ``mariadb_*`` modules of ``providers/mysql_family/`` and ``providers/``, plus the shared
relational compilers already registered once. ``tools/refusal_inventory.py`` has a ``mariadb`` scope;
it found 621 fixed messages and 82 built templates. ``MariaDBPilotProvider`` now defines
``describe_refusal`` (``mariadb_refusal_codes.py``) and ``is_native_administrator`` (the same
``SUPER`` reader as MySQL, now registered for both profiles), and ``ui_descriptors/mariadb/refusals.json``
gives the sentence for each of the 25 codes, naming MariaDB.

The 621 fixed messages are all reviewed (``mariadb_refusal_wording.json``): 361 given a reason, 116
reworded (the "Select ..." prompts read "Choose ..." with "native" and "typed" dropped), 144 kept as
written, none unreviewed (the cap in ``tools/refusal_unreviewed_maximums.json`` is 0 for ``mariadb``).
49 were already decided for MySQL and take the same decision. The rest were classified by a
pattern pass and then read and corrected group by group: moved-since-review messages became
``stale_listing`` (including the ones starting "Reviewed ..." that a first pass had treated as
confirmations), the budget and capture-limit messages were kept as written rather than shown under
"A value is too long", and the unconfirmed-release messages became ``operation_state_unclear``.
This is a judgement of the wording, not a line-by-line proof; the mechanical rewording is not
hand-checked message by message. The 82 built templates are matched by 22 MariaDB rules and the
MySQL-family and shared rules (a test fails for any that is not matched).

Checked: 39 refusal tests pass; ``make ui-descriptors-check`` passes (260 passed, 66 skipped); 608
tests of the MariaDB provider, visual-administration and relational client files pass. The ``SUPER``
probe was run live against the demo MariaDB 12.2.2 with the same four accounts as MySQL: ``root`` and an
account granted ``SUPER`` answer yes, a limited account and one named ``root_lookalike`` answer no (the
probe query text was run through the server's own client, not through the patched connector).
``providers/mysql_family/provider.py`` changed again (hash now ``2e772d7f219cc060``, was
``960fbdcbf42def67``), so the MySQL group 9 qualification of 2026-11-27 no longer covers that file's
current bytes; it is not re-run.

Not covered: the error classes MariaDB raises that do not pass through the plan funnel
(``BinlogArchiveError``, ``MariaDBPhysicalError``, ``MariaDBHostError``, ``MariaDBUpgradeError``,
``MariaDBGaleraError`` and similar; over 220 raise sites), Dolt, TiDB and Vitess (no ``describe_refusal``
yet), the ``providers/mysql_*.py`` modules outside the family folder (not in the MySQL scope either), a
``SUPER`` that arrives through a role, and any browser click-through of MariaDB refusal sentences.

Analytics module (2026-12-02)
-----------------------------

Owner direction: one Analytics module replaces the BI Questions & Dashboards designer, the BI Library and BI Jobs, with one set
of controls, a full parity matrix and a SQL builder that covers CTEs and window functions; the Cube designer and the other
modules stay as they are for now. Specification written and approved 2026-12-02: ``docs/ANALYTICS_MODULE.md`` (parity matrix in its
section 5, SQL requirements SQ-01 to SQ-24 in section 8, phases P0 to P8 in section 15). Nothing implemented by it yet. Panel
tracker and lint counts are unchanged by this entry.

Action icons
============

Owner direction, 2026-12-26: every action has an icon of its own, the debugger's included; method: hybrid (operations are
composed, distinct interface actions are drawn by hand).

Done:

- Debugger toolbar: continue, stop, step into, step over, toggle and clear breakpoints, the five panels and reset layout each
  have a drawn icon (Help keeps the shared help icon, since it is the same action everywhere). ``DebuggerIcons.spec.js``.
- Operations: an operation is drawn as a base icon with its verb as a badge, key
  ``operation.<verb class>.<resource kind>[.<subject>]`` (``cdeadmin/operation_icons.py``,
  ``ui_descriptors/operation_icons.json``: 153 operation words in 34 verb classes, 207 subject words in 36 subject classes, plus 13 glyphs drawn for single operations;
  badges and glyphs drawn in ``icons/operationIcons.jsx``). The base is the icon of the object kind, or, when a word of the
  operation id names a subject (cache, key, log, limit and so on), that subject's glyph. For ``editor_<subject>_<action>`` the
  action, when it is a verb, is the badge. ``context_menu.py`` applies it to every menu entry that carries an ``operation_id``
  and a ``resource_kind``. The 13 PostgreSQL ``host_*`` tools (initdb, pg_amcheck, pg_checksums, pg_controldata, pg_createsubscriber, pg_resetwal, pg_rewind, pg_archivecleanup, pg_walsummary, pg_test_timing, pg_test_fsync, pg_upgrade, pgbench) each have a hand-drawn glyph, chosen by an ``overrides`` entry. Where operations would still share an icon, the first word that tells one from the others and is one of the recurring qualifier words (43 glyphs for about 137 words, ``qualifiers`` in the same JSON file, generated by ``tools/generate_operation_qualifiers.py``) adds a small glyph at the upper right, key segment ``q_<qualifier>``. The 600 distinct operation ids get 580 distinct icons (270 with the verb badge alone, 460 after the subject glyphs), where most
  shared ``action.settings``, ``action.edit`` or ``action.view``. ``test_operation_icons.py``, ``OperationIcons.spec.jsx``.

Not done: MySQL's listing reads table-scoped rows only (database, routine and
global grants are not keyed by ``table_name``); the grant operation's user/host
grid is not prefilled from a row; nothing was verified against a MySQL or MariaDB
server because none is available here. Lint counts are unchanged (engine_prop 135,
security_ui 22).

Decision 21: MySQL live round trip (2026-11-25)
-----------------------------------------------

``tools/tests/test_ui_descriptor_security_mysql_live.py`` drives the declared
MySQL operations through the provider on the demo MySQL 9.7.0 container
(``cdeadmin-demo-mysql``, root credentials read from the container, disposable
accounts dropped afterwards). Verified against the server: role grant with admin
option and revoke (``mysql.role_edges``), the provider's ``member_of`` listing,
table privilege grant with a column list and grant option, the listing's
``database``/``table_name``/``column_name`` fields, and revoke. Privilege review
needs MySQL Shell's grammar library (``CDEADMIN_MYSQL_PARSER_LIBRARY``); without
it that test is skipped.

Findings:

* Revoking ``SELECT`` and ``UPDATE`` leaves the grant option behind as ``USAGE``
  (grantable); it is removed only by revoking ``GRANT OPTION``. A grants view must
  show that row, and the listing does not yet declare how.
* The provider lists every account under both ``user`` and ``role``
  (``named_account_role_alias``, ``create_origin_not_attested``): MySQL does not
  record whether an account was created as a role. A Roles roster built from the
  descriptor would show every user. Open decision: either declare a roster rule
  (for example locked accounts, or accounts seen in ``role_edges``), accepting that
  a heuristic is not attested by the engine, or show one account roster with a role
  marker. Not decided here.

MySQL stays ``draft`` until that decision, a ``membership.listing`` and non-table
grant listings are declared. MariaDB, PostgreSQL and Firebird 5 (network)
containers are also running and are not yet used.

Decision 21: MySQL accounts roster (2026-11-25, owner decision)
---------------------------------------------------------------

MySQL keeps one account catalog and does not record whether an account was
created as a role, so the manager shows one **Accounts** roster. ``security.json``
gained two roster keys: ``markers`` (labels shown when a native field the engine
reports has a given value; MySQL declares Locked and Used as a role) and
``merged_into`` (a kind whose resources are listed in another kind's roster and
which adds only its create action; MySQL's ``role`` is merged into ``user``, so
"New role" remains). Membership operations still target the role-kind resource of
the selected account. No heuristic claims an account is a role. MySQL stays
``draft`` (membership listing and non-table grant listings remain).

Decision 21: MySQL membership, scoped grants and held grants (2026-11-25)
-------------------------------------------------------------------------

Declared in ``mysql/security.json`` and verified against the demo MySQL 9.7.0
container (``test_ui_descriptor_security_mysql_live.py``, 5 passed and 1 skipped
without the grammar library):

* ``membership.listing`` (members of the selected account's role: ``members``)
  and the new ``membership.member_of_listing`` (the roles it holds: ``member_of``),
  each with an optional ``title``. Their column fields exist in the provider rows.
* ``grants.listing.kinds`` with ``scope_field``: database, table and view (table
  and column rows), procedure and function (routine rows, told apart by
  ``routine_type``), matched against the tail of the object's tree path, so a table
  of the same name in another database is not shown. Verified for global, database,
  table, column and routine grants.
* ``grants.listing.held`` and ``grantee_template`` (``'{name}'@'{host}'``): the
  account view lists every grant it holds across all scopes, the only place global
  grants appear (MySQL has no object to hang them on).
* The lingering grantable ``USAGE`` row after privileges are revoked is listed by the
  provider and shown as a privilege with grant option Yes.
* ``grants.dialog``: the shared grants view no longer names any engine's dialog
  fields. Each engine declares which operation fields receive the object type, name
  and path qualifiers, any constants, and how a listed row prefills a revoke
  (Firebird: grantee kind, name, privileges; MySQL: a user and host grid split from
  the account string, privileges with a column list). The validator checks that
  every named field exists in the grant and revoke operations.

Not done: no click-through of the Accounts view in a running UI; the grant and
revoke operations were round-tripped for table and column scope only (not database,
routine, proxy or global); the role form's create and alter were not round-tripped
live; MariaDB, which shares the provider, was not run. MySQL stays ``draft`` as
instructed. Lint counts unchanged (engine_prop 135, security_ui 22).

Decision 21: MySQL and Firebird gaps closed against live servers (2026-11-25)
-----------------------------------------------------------------------------

Supersedes the "not verified" notes above for these items. Live servers used: the
demo MySQL 9.7.0 and Firebird 5.0.4 containers (``cdeadmin-demo-mysql``,
``cdeadmin-demo-firebird``); every account the tests create is dropped.

MySQL (``test_ui_descriptor_security_mysql_live.py``, 13 passed with the MySQL
Shell grammar library at ``CDEADMIN_MYSQL_PARSER_LIBRARY``, otherwise the privilege
tests skip):

* Grant and revoke round-trip at global, database, routine (procedure), table and
  column scope, and PROXY (the container's remote root holds no PROXY privilege, so
  the test grants it temporarily through the local root and reverts it).
* The role editor creates and alters a user (comment, lock) and creates a role,
  through the same draft path the editor uses, sending only changed fields on alter.
* The listings (scope-keyed grants, membership, USAGE) match what the provider
  returns for each scope.

Firebird (``test_firebird_service_users_live.py``, 4 passed):

* **Defect found and fixed:** the Services API user path and the existing
  server-user listing called ``client._connect`` (a database attachment) instead of
  ``client._connect_server``. Against a real server the connection failed with a
  TypeError; the listing swallowed it, so server-scope user rosters were silently
  empty, and the earlier fake-manager test patched the wrong method and hid it.
* Services-API create, alter (name parts, administrator) and drop are now verified
  on the server; passwords never appear in the plan.
* Non-administrator view: the server itself limits a plain user. At database scope
  the user list is the account alone (roles and grants stay visible); at server scope
  the Services API refuses ``isc_info_svc_get_env``. The provider used to fail the
  whole server listing; it now returns the server node without the refused facts and
  names them in ``administrator_only_unavailable``. No separate "limited" state exists.
* Roster markers (Administrator, Inactive) read the ``administrator`` and ``active``
  facts the provider reports, and Firebird now has the "Privileges held" view
  (object grants by object name, membership rows excluded, a user kept apart from a
  same-named role).

Still open: no click-through of either manager in a running UI; MariaDB (same
provider as MySQL, no descriptor yet) was not run; many reviews in one apply
(``apply_visual_admin_bulk``) is not wired, although one Firebird or MySQL review
already takes several privileges and several grantees. MySQL stays ``draft``.
Lint counts unchanged (engine_prop 135, security_ui 22).

Decision 21: MySQL browser click-through, principals complete (2026-11-25)
--------------------------------------------------------------------------

The descriptor-driven Security Manager was driven in headless Chrome (Playwright)
against a locally run app (isolated data directory, nothing of the owner's
configuration touched) connected to the demo MySQL 9.7.0 container. Verified in the
browser: Manage Users & Roles opens the new manager; one Accounts roster with
Locked and Used-as-a-role markers; New account and New role; Roles held and Members
tables; Privileges held (database-scope grants with grant option); Grant and Revoke
role membership dialogs show the provider plan as SQL and, on Run, change
``mysql.role_edges`` and refresh the Members table; New role previews
``CREATE ROLE`` and, on Apply, creates a locked role that appears in the roster.

Defect found and fixed by the click-through: the held-grants grantee template read
a native ``name`` field that MySQL accounts do not carry (they report ``user`` and
``host``), so no account showed any held grants. The template is now
``'{user}'@'{host}'`` and the unit tests use the provider's real account shape.

Result: MySQL ``security.json`` ``status`` is **complete** (principals and
membership); ``grants.status`` stays **draft**, so object grants keep the previous
matrix. The legacy host refuses MySQL principal endpoints; its MySQL-principal
tests were retired (MariaDB, TiDB and Dolt still use that host and its code, so
the legacy MySQL-family code is not deleted yet).

Not verified in the browser: the per-object grants view (tree navigation to a
table was unreliable under automation), account alteration, and privilege
grant/revoke dialogs. Open finding: a non-administrator MySQL account sees an empty
Accounts roster with no explanation (``mysql.user`` is unreadable, no accounts or
roles are listed, only its own privileges), where the old host reported a
"denied" state. The provider's listing does not report that the account catalog
was unreadable, so the manager cannot say so; this needs a provider observation and
a descriptor key. Performance note: the first listing after a cold start takes
longer, and a refresh after creating a role can lag by seconds.

The MySQL Shell grammar library (``CDEADMIN_MYSQL_PARSER_LIBRARY``) is required for
create/alter review and for privilege operations; without it the editor reports
``native_review_refused``.

Decision 21: access notices, the non-administrator gap closed (2026-11-25)
-------------------------------------------------------------------------

The MySQL provider's catalog failures now name the catalog table they read
(``catalog_object``, for example ``mysql.user``; never the query text), beside the
existing ``category`` (``permission_denied``). ``security.json`` gained
``access_notices``: each reads a list of failure rows from a native field of a
resource kind (MySQL: the server's ``catalog_coverage.failures``), a ``match`` of
field values, and a message. The Security Manager shows the message as a warning
when the provider reported a matching failure, so an empty or short roster is never
read as "no accounts". MySQL declares one notice for ``mysql.user`` and
``mysql.role_edges``; Firebird declares none (its server already withholds facts
by naming them, see above).

Verified live: the demo ``cdeadmin_demo`` account (no rights on ``mysql.*``) gets a
``permission_denied`` failure naming ``mysql.user`` and no user rows
(``test_a_non_administrator_is_told_the_account_catalog_was_unreadable``); the
banner logic is covered by Jest. Not clicked through in a browser. Lint counts
unchanged (engine_prop 135, security_ui 22).

Decision 21: MySQL per-object grants clicked through, grants complete (2026-11-25)
-----------------------------------------------------------------------------------

Driven in headless Chrome against the demo MySQL 9.7.0 container, from a table's
Properties page (the Grants section; the separate "Grants" tab on the Object
Browser is the read-only native catalog listing and is unchanged).

Verified in the browser: the view lists the table's table-scope and column-scope
grants with grant option and a Revoke button per row, matching the native
Permissions grid and the server; Revoke opens the prefilled dialog (grantee,
privilege, database and object fixed) whose plan is the exact statement, and Run
removes the grant on the server; Grant privileges adds grantees and privileges in
grids with the object fixed, previews ``GRANT SELECT ON ... TO ...``, and after
Run the view refreshes to show the new row (the view reloads the full listing, about
13 to 15 seconds on this server).

Defect found and fixed: the Properties page gives the view only the tree node,
which carries an id but no path, so the database qualifier never matched and the
view reported "No grants" while the native grid showed three. The view now reads
the object's ``display_path`` from its own entry in the listing (by id, then by
kind and name) and, failing that, matches the available tail of the path.

Result: MySQL ``grants.status`` is **complete**; principals, membership and object
grants are all served by the descriptor-driven views and the legacy host refuses
MySQL (MariaDB, TiDB and Dolt still use it, so its MySQL-family code stays).

Not clicked through: the revoke of a column-scope row, database, routine and
function grants views, and the privilege dialogs at global/proxy scope. A revoke
at table scope needs the connected account to hold GRANT OPTION; without it MySQL
refuses (error 1142) and the dialog reports the outcome as unknown, correctly, with
nothing applied. The page also shows an existing second "Verify Endpoint" prompt
after connecting (its re-verify returns 401 about open sessions); it is unrelated
to the grants view and was left alone.

Decision 21: PostgreSQL privilege operation (2026-11-25)
--------------------------------------------------------

PostgreSQL object privileges are now a provider-native operation. Until now the
``privilege`` kind (the Grant Wizard's work) belonged to the inherited tree and
``compile_native_admin`` refused it.

* ``providers/postgresql/privileges.py`` compiles ``GRANT`` and ``REVOKE`` for every
  object family (table, sequence, database, domain, foreign data wrapper, foreign
  server, function, procedure, routine, language, large object, schema, tablespace,
  type) and for ``ALL TABLES|SEQUENCES|FUNCTIONS|PROCEDURES|ROUTINES IN SCHEMA``, with
  column lists, ``WITH GRANT OPTION``, ``REVOKE GRANT OPTION FOR`` and
  ``CASCADE``/``RESTRICT``. Every identifier is quoted, every privilege word comes
  from a fixed per-family list, function argument types accept only a plain type
  list, and ``MAINTAIN`` requires 17+. The operation reads the object's ACL back in
  the same transaction (``native_observation``). Parameter privileges and default
  privileges keep their own kinds.
* Wired into the provider's three dispatch tables (``native_admin``,
  ``preserved_surface`` x2) with no target resource and confirmation required.
* ``operations.json`` declares ``grant`` and ``revoke`` on ``privilege``
  (SR-F-031140, SR-F-031141), **complete**.

Verified live on PostgreSQL 18.3 (``test_postgresql_privileges.py``, 25 tests): table
grant, grant-option-only revoke and full revoke; column privileges in ``pg_attribute.attacl``;
overloaded functions (only the named overload changes); sequence, schema, database, domain and
type; ``ALL TABLES IN SCHEMA``; a revoke refused by the server (dependent grants under RESTRICT)
changes nothing; a hostile object name stays one quoted identifier. The compiler's refusals
are covered without a server.

Findings fixed in the provider's listing (found by probing real data, not assumed):

* A NULL ACL means the family default (the owner holds everything, PUBLIC can execute a
  function), not "no grants"; the listing reported ``[]``. It now reports the default ACL
  and sets ``privileges_default``. The Python defaults are tested against the server's
  own ``acldefault()`` for all ten families; ``MAINTAIN`` follows the server version.
* Column grants live in ``attacl`` and were not on any resource a grants view reads;
  column resources now carry them.
* A function's owner name is not in the capture, so its default shows ``(owner)``.

``security.json`` gained ``grants.listing.embedded`` (rows carried on the object itself,
column children, and the default flag), ``dialog.object_type_by_kind`` (a view is a
TABLE) and ``dialog.qualifiers_by_kind`` (a schema is not qualified by a schema); a
grantee grid may now have no host. The view shows a notice when the rows are the default.

**PostgreSQL stays ``draft``.** Marking it complete would make the legacy host refuse
PostgreSQL registrations, but the provider tree is a per-server opt-in and the inherited
tree still serves them (owner direction 2026-11-08); the inherited code is not removed
before its replacement is verified. Not done: a browser click-through on the provider
tree, ``membership.listing`` (the role listing needs the running app's inherited-tree
catalog, which the test harness does not have, so the member fields are unverified), a
function's argument types in the revoke prefill (an overloaded name is refused by the
server, never guessed), and grantable kinds beyond the existing eight (materialized view,
foreign and partitioned table, domain, language, foreign data wrapper and server,
tablespace). Two failures in ``test_ui_descriptor_operations_postgresql.py``
(``test_role_lifecycle_round_trips``) and ``test_postgresql_batch1_admin.py`` also fail
without these changes.

Contract admitted (2026-11-25, run at the owner's direction): the two tasks were added to
``tools/cdeadmin_postgresql_batch6_proofs.py`` and the pipeline re-run. It executed all 199
provider-native tasks on a disposable ``postgres:18.3`` primary and standby, ran
``test_ui_descriptor_operations_postgresql.py`` against it (57 passed), regenerated
``postgresql_dialect_18_3.json`` (199 tasks, one native proof each for ``privilege.grant`` and
``privilege.revoke``) and ``provider_manifest.json`` (199 tasks, new receipt digest), and the
contract descriptor reports ``passed``. It wrote its receipts (``summary.json``,
``native-metrics-receipt.json``) into the other workspace's qualification directory
(``/home/dcalford/Sandbox/codex-work-area/cdeadmin-six-engine-implementation/postgresql-qualification``);
the originals are kept in ``temp-workarea/pg-contract-backup``. A comparison of all PostgreSQL
test files with and without this work shows identical failure sets (7 failed, 8 collection
errors, all pre-existing).

The pipeline's role gate exposed a conflict that predated this work: commit ``d910d1348``
made the provider tree's role create and alter compile a ``PASSWORD`` clause (redacted only
in the preview), while the spec, the form notes and
``test_role_lifecycle_round_trips`` say a plan never carries a password. Owner decision
2026-11-25: refuse it. ``_password_clauses`` now raises, without echoing the value, and the
three unit tests that asserted the opposite assert the refusal; passwords stay with the
inherited Properties dialog. The legacy Security Manager host does not use that compiler.

PostgreSQL provider-tree click-through (2026-11-26)
---------------------------------------------------

The per-object grants view was clicked through in a headless browser against the
demo PostgreSQL 18.3 server, browsed through the provider tree (per-server opt-in,
isolated application data under ``temp-workarea``). ``grants.status`` was set to
``complete`` only for the run and reverted: PostgreSQL stays ``draft``.

Verified in the browser and against the server catalog:

* Table ``service.assets`` (NULL ACL): the view shows the default-privileges banner
  and the owner's eight default privileges (including ``MAINTAIN`` on 18).
* Grant ``SELECT`` to a throwaway role: the SQL preview read
  ``GRANT SELECT ON TABLE "service"."assets" TO "ct_reader"``; the server ACL then held
  ``ct_reader=r/cdeadmin_demo`` and the view listed the row (the owner's entries became
  explicit, without grant option, as PostgreSQL stores them).
* Revoke from the row (after the fix below): prefilled dialog, typed-name
  confirmation, preview ``REVOKE SELECT ON TABLE "service"."assets" FROM "ct_reader"
  RESTRICT``; the server ACL returned to the owner-only entry and the view to eight rows.

Defects found and fixed:

* Revoke with the typed confirmation failed validation (``Unknown form fields:
  confirmation``): the provider form now declares ``confirmation`` and the compiler
  refuses a typed value that is not the object name.
* The grantee field showed a Firebird example (``RDB$ADMIN``) on every engine: the
  shared sample for a ``role`` field is now neutral.
* The privilege choice offered every privilege (``CONNECT``, ``USAGE`` ... on a table):
  the dialog now narrows it to the dialect's per-kind list
  (``grants.object_privileges``), keeping ``ALL``.
* The browser was running a bundle older than the source; the frontend must be rebuilt
  after each change before a click-through.

Gaps found, not closed:

* Per-database connect (closed 2026-11-26): ``Connect database...`` on a database other
  than the registered one returned 409 because the menu posted to the verification route,
  which refuses a preserved registration. A provider-tree server now posts to
  ``cde_database_connect``, a route that runs the inherited per-database connect for the
  target (owner and preserved-registration checks, server must already be connected), then
  reloads and opens the node. Clicked through: ``cdeadmin_demo`` connected from the menu
  (a session on that database appeared on the server) and expanded to its children. An
  unconnected database now says to use ``Connect database...`` first. Selecting an
  unconnected database still shows no message of its own beyond that 409 text.
* Setting ``grants.status`` to ``complete`` makes the legacy host refuse PostgreSQL
  object-grant writes (``_refuse_provider_managed``), which inherited-tree users still
  reach; it cannot flip before the inherited tree is retired for grants.
* Column and function grants (clicked through 2026-11-26, demo PostgreSQL 18.3, provider
  tree, ``grants.status`` flipped to complete for the run only and reverted): a column
  grant previews and applies as ``GRANT SELECT ("name", "city") ON TABLE ...``, lands in
  ``attacl`` (not table-wide), and the view lists one row per column; revoking a column
  row previews ``REVOKE SELECT ("city") ...`` and leaves the other column granted. A
  function shows its default ACL (owner and PUBLIC EXECUTE) with the default banner.
  Defects found and fixed: the dialog offered a Columns field on a function (the
  descriptor's ``column_privileges`` now limits it to table and view), and a function was
  named without its argument types, so an overloaded name could not be granted or revoked.
  The listing now carries ``argument_types`` for functions, procedures, aggregates and
  window functions, and ``grants.dialog.object_arguments`` fills the dialog's argument
  field from it. Verified on two overloads: only the selected overload changed. Sending
  identity arguments (names included) was tried first and refused by the compiler's
  readback (``to_regprocedure`` raises on a name-and-type list), hence the types-only field.
* Security Manager principals and membership (clicked through 2026-11-26, demo PostgreSQL
  18.3, provider tree, ``status`` and ``grants.status`` flipped to complete for the run only
  and reverted). With the descriptor ``draft`` PostgreSQL gets the previous manager, which
  listed no principals. With it ``complete`` the descriptor-driven manager lists all roles.
  Create (attributes on the Privileges tab, a ``Member of`` row, a comment) previews a
  three-statement plan, applies, and the catalog shows the role with login, createdb, the
  comment and the membership. Alter changed CREATEROLE and the connection limit
  (``ALTER ROLE ... WITH CREATEROLE CONNECTION LIMIT 5``); ``Revoke membership of`` ran
  ``REVOKE "pg_monitor" FROM "ct_role"``; ``Drop owned objects`` ran ``DROP OWNED BY ... RESTRICT``
  in the picked database and cleared a table grant; the role was dropped from its tree menu
  with a typed confirmation. Defects found and fixed: selecting a role failed with 409
  (``cdeadmin-server-scope`` reached the PostgreSQL workspace unconverted by
  ``inspect_resource``; ``EndpointService.workspace`` now maps it once); the manager's
  operation dialogs had no picker data, so the Database field of Drop and Reassign owned
  was a bare text box (the manager now passes the option context); the picker's database
  value (the public resource id) was refused by the compiler, which only knew a
  ``pg_database/OID`` spelling it never receives (both spellings and the catalog's are
  accepted); the role form's help text carried implementation notes ("pgAdmin renders ...",
  "Provider tree: ...") and the Password field accepted input a plan always refuses (it is
  now read-only with help saying where to set it).
* Privileges held at server scope (fixed and clicked through 2026-11-26, same set-up): the
  manager showed nothing for a role that held a table grant. PostgreSQL keeps ACLs inside
  each database, so the descriptor now declares ``grants.listing.held_across`` (the database
  kind, the target id its listing spells, and the databases that cannot be connected to).
  The held view reads each connected database's listing one at a time at its own endpoint
  URL (the server refuses a request whose body and URL name different databases), lists
  what the role holds there with a Database column, and names every database it could not
  read ("connect them to include their objects") instead of leaving it out. Only successful
  listings are cached, at most 25 databases are read, and a database whose listing carries no
  id is named, not requested. A second defect behind it: the server-scope database and
  tablespace rows came from inherited node queries that do not select their ACLs, so grants
  such as ``CONNECT`` on a database showed nowhere in the provider tree. The provider now
  reads ``datacl`` and ``spcacl`` for those rows (NULL stays the default ACL, and a failed
  read claims no grants). Verified live: a role with ``CONNECT`` on a database, ``SELECT`` on
  a table and ``EXECUTE`` on a function in one database and ``SELECT`` on a table in another;
  with one database connected the other was named, and connecting it added its row.
  Tablespace ACLs are read the same way but were not clicked through.
* Help text cleanup (2026-11-26): 138 user-facing strings in the PostgreSQL forms (database,
  index, routine, sequence, server, table, trigger, type, view) named implementation
  internals: "Read-only property shown by pgAdmin in properties mode only" (71 times),
  "Provider tree: ..." notes, the ``*.ui.js`` file a field came from, endpoint names such as
  ``get_columns``, and claims about pgAdmin behaviour the provider tree does not have
  ("pgAdmin confirms first", "pgAdmin warns"). Each is rewritten as plain guidance that keeps
  the PostgreSQL meaning, and the unverifiable claims are dropped. Two Dolt and TiDB role
  help lines citing an owner-direction date are fixed the same way. ``datbuiltinlocale``
  keeps "provider" because that is PostgreSQL's own locale-provider term. A new test,
  ``test_ui_descriptor_help_text.py`` (part of ``make ui-descriptors-check``), fails when any
  engine's help, label, title or placeholder names such internals; notes, gaps and reasons
  are developer-facing and not checked. ``tools/draft_postgresql_descriptors.py`` is stale
  (its output differs from the committed forms by hundreds of lines), so its docstring now
  says the committed forms are the source of truth and it must not be run over them.
* Gaps recorded, not closed: a native refusal reaches the user only as the generic
  "refused before dispatch" text with no field named (the refusal contract is bounded and
  secret-free by design, and the UI does not map its codes), so the reason (for instance a
  missing database choice) is not shown. The options are written up as Decision 22 in
  ``ui_unified_design.rst`` and are not yet ruled; ``Reassign owned objects`` was opened but
  not run.
  The 13 failures in the live-gated ``test_ui_descriptor_operations_postgresql.py`` run
  are identical with and without these changes. The revoke prefill for a default-ACL
  ``(owner)`` row is unchanged.


Native refusal reasons (2026-11-26)
-----------------------------------

Decision 22 was ruled on 2026-11-26 (explanatory text is allowed in a refusal, one
catalog per engine, ``refusals.py`` may change, a logged reason may be read by the
engine's superuser equivalent or by a user or role granted the right) and it is
implemented for PostgreSQL. A refused draft now shows the catalog sentence for
its reason and a reference, the indicated field is marked, and *Show reason* reveals the
provider's own message to whoever may read it.

Built: ``providers/postgresql/refusal_codes.py`` (three registered codes and the static
messages that map to them, which covers the typed-confirmation check of about 38 drop
sites without editing them), ``ui_descriptors/postgresql/refusals.json`` with its schema
and validator check, ``visual_admin/refusals.py`` (catalog ``message`` and ``reference``),
``visual_admin/refusal_log.py`` (a bounded in-process store, 500 entries and 24 hours,
bound to the endpoint; the full reason is never written to the log, whose line carries the
reference, codes, operation and endpoint), the ``refusal.view_reasons`` permission, a
``refusal_reason`` workspace action, ``PostgreSQLProvider.is_native_administrator`` (a
connected ``rolsuper`` on the reader's own session; any doubt answers no), and the client
(``makePost`` message, ``OperationDialog`` field marking and *Show reason*, wired into the
four dialog callers). Tests: ``test_refusal_reasons.py`` (14, part of
``make ui-descriptors-check``) and ``RefusalReasons.spec.jsx`` (9).

Clicked through (demo PostgreSQL 18.3, provider tree): *Drop owned objects* with a wrong
typed name showed the catalog sentence with a reference, and *Show reason* as an
administrator showed ``drop confirmation does not match object name``; the reason text is
in neither the response nor the application log. Not clicked through: a refusal read by a
non-administrator (unit tests only) and the superuser probe against a live server.

Qualification: the MySQL group 9 qualification hashes ``visual_admin/refusals.py``,
``visual_admin/provider.py`` and ``browser/server_groups/servers/__init__.py`` into its
evidence when it runs. Its authenticated-API pass could not complete in this environment:
it fails while registering its fixture server (``verify_endpoint`` returns a body with no
``success`` key, ``cdeadmin_mysql_online_ddl_qualification.py`` line 33), identically on the
unmodified code, so the cause predates this change and was not investigated. The result is
therefore **re-hashed, not re-qualified**: the files now hash to ``refusals.py``
``39533da2ef6fab65``, ``provider.py`` ``fd7f48914fcaaf91`` (unchanged) and
``servers/__init__.py`` ``35c8b043e708c198``, and earlier evidence for those files is
superseded and needs review. The refusal behaviour that qualification asserts (a 422, no
store, no draft value in the body) is covered by
``test_refusals_are_typed_and_do_not_return_drafts_or_sensitive_messages``, which passes. The
two failure logs are kept in ``temp-workarea/qualification/``.

Open: codes for the other PostgreSQL refusal sites (about 540 raise sites, mostly generic
for now), catalogs and administrator probes for the other engines, declarative pre-checks
(option b), translation of the catalog text and of "Show reason" and "Reference", and
field marking in the editor tabs (the message already appears there). The log line is at
INFO and does not show at the default log level; the reference is shown to the user either
way.

Every PostgreSQL refusal covered (2026-11-26, same day): the first slice carried three codes;
all 649 refusal raise sites in ``providers/postgresql`` that carry their own message (510 fixed,
139 built) are now dealt with without editing them. ``tools/refusal_inventory.py`` reads the source: 411 fixed messages are
registered in ``refusal_literals.json`` and shown as they stand, and 96 built messages match
rules in ``refusal_codes.RULES`` and show the catalog sentence of one of 24 codes (the catalog
grew from 3 to 24 sentences in ``refusals.json``; ``rule_not_met`` carries a fixed message's own
text). Where the message names a field by an identifier the refusal marks that field. A test
(``test_refusal_reasons.py``, in ``make ui-descriptors-check``) fails for any refusal that is
neither registered nor matched, so a new one cannot be added uncovered; it also checks that a
message built from values never shows its own words (a secret in a tool message, a value in an
enum label) and that a message which merely contains a registered text is not shown as it
stands. Checked against real compilers with malformed drafts (a missing schema is marked on its
field; the password and confirmation cases keep their hand-written sentences). Not covered:
apply-time rejections (``PostgreSQLStatementRejected``, already shown with the server's words),
the validate phase (already shown), other engines, translation, and the wording of the fixed
messages, which are the compilers' own and read as developer notes in places (for example
"Select a native object family"). The PostgreSQL pytest failure set is unchanged from baseline
(71) and ``make ui-descriptors-check`` passes (242 passed, 66 skipped). The MySQL group 9
hash of ``refusals.py`` recorded above is superseded: it changed again and now hashes to
``5ef823d1e5ab0d7f`` (``provider.py`` ``fd7f48914fcaaf91`` and ``servers/__init__.py``
``35c8b043e708c198`` are unchanged). The qualification still cannot run here, so that record
stays "re-hashed, not re-qualified".

Wording of the fixed refusal messages (2026-11-26, same day): of the 411 fixed messages, 99
read like developer notes (raw catalog column names such as ``attstorage``, ``colconstype``
and ``jstonerror``, "Select a native object family", "a cast has no alter") and are reworded
as plain sentences; 177 are internal provider states or families the user cannot act on in the
dialog and now carry a reason code and so the catalog sentence ("inspection stays with the
provider tree" is ``unsupported_here``, "fixed once created" is ``not_changeable``, a lost
connection or an unknown outcome is ``operation_state_unclear``, a stale listing is the new
``stale_listing``, the provider's own failures the new ``provider_unavailable``); 135 were
reviewed and kept as written, and are shown as sentences (a capital and a full stop). The
wording lives in ``providers/postgresql/refusal_wording.json``; the exceptions' own text is
unchanged, so tests, logs and the reasons store still hold the original. A test requires every
fixed message to be in exactly one of the three groups, so a new one must be reviewed, and
checks the rewritten text (a capital, at most 300 characters, no pgAdmin or provider-tree
wording). The rewrites keep each message's meaning and drop claims the code does not make;
they are my wording and want a read by someone who knows PostgreSQL, in particular the
reload message after ``ALTER SYSTEM``, the constraint-type list and the enable-state letters.
Not clicked through in a browser. The catalog has 26 sentences.


MySQL refusal reasons (2026-11-26, same day)
--------------------------------------------

Decision 22 for MySQL: every fixed and built refusal of the MySQL family (without MariaDB) and of
the shared relational compilers is dealt with, as for PostgreSQL. 1,120 fixed messages were
reviewed in groups: shared scope 238 (165 given a reason, 2 reworded, 71 kept) and MySQL 882 (512
given a reason, 166 reworded, 204 kept). The "Select ..." prompts were first coded as a generic
"required value" and then reworded back to specific sentences ("Select a native MySQL type"
reads "Choose a MySQL type."), because the generic sentence lost what the user must choose; the
mechanical rewording drops the words "native" and "typed" and is not hand-checked message by
message. 128 built templates match rules. The unreviewed group exists (capped in
``tools/refusal_unreviewed_maximums.json``, which can only fall) and is now empty for every scope.
The shared funnel keeps the native message with secrets scrubbed (a canary test covers a password
echoed in an ``IDENTIFIED BY`` clause and a draft secret), the MySQL ``SUPER`` probe was checked
live (above), and a gate test requires every refusal in scope to be registered or matched and every
fixed message to be in exactly one wording group.

Checks: ``make ui-descriptors-check`` passes (255 passed, 66 skipped); 34 refusal tests pass; the
funnel change was run against 366 test files that exercise the shared funnel, the relational
client or the MySQL provider, with the same 16 failures and 15 errors as the unmodified code.
Qualification: ``visual_admin/provider.py`` and ``providers/mysql_family/provider.py``, both
hashed by the MySQL group 9 qualification, changed (``92e2f68af70aa75b`` and
``960fbdcbf42def67``; ``refusals.py`` ``5ef823d1e5ab0d7f`` and ``servers/__init__.py``
``35c8b043e708c198`` are unchanged). The qualification still cannot run here. One bounded look at
its harness found the cause: its fixture call to ``verify_endpoint`` is answered 403
"Unauthorised access, permission denied", because the test session user does not hold the
permission the route requires under the current authentication setup. That is the same before and
after these changes and was not fixed; the record stays "re-hashed, not re-qualified".

Qualification re-run, 2026-11-27 (supersedes the three "re-hashed, not re-qualified" notes above).
The earlier diagnoses were wrong: the failure was not a 403 and did not predate the change by
accident. Two causes, both environmental and both now fixed:

* ``verify_endpoint`` answered with an error body because the encrypted user-configuration login
  (``USER_CONFIG_LOGIN_REQUIRED``, added with the three-field login) logs out a test session user.
  The shared ``setup_application`` helper in ``cdeadmin_mysql_dump_verification_qualification.py``
  now turns that login off for the harness, which authenticates through the session.
* The native MySQL grammar library (``mysql_9.7.so`` inside MySQL Shell) had gone from
  ``tools/reference_engine_demos/runtime/mysql``, so grammar validation reported
  ``provider_unavailable``. It was restored from the local ``mysql:9.7.0`` image with
  ``bootstrap.extract_mysql_shell()`` (no download).

The qualification then completed twice against MySQL 9.7.0: authenticated-API pass only
(``--application-only``) and the full run, both ``{"complete": true}``. Evidence:
``temp-workarea/qualification/group9-app-1127-0009`` and ``group9-full-1127-0009`` (summary.json
records the hashed sources). The hashed files are now ``refusals.py`` ``5ef823d1e5ab0d7f``,
``visual_admin/provider.py`` ``92e2f68af70aa75b``,
``providers/mysql_family/provider.py`` ``960fbdcbf42def67`` and ``servers/__init__.py``
``b43918739b2f17d8`` (the full list is in each summary.json). This is qualified against the unmodified server behaviour that the
qualification asserts; it does not cover MariaDB, Dolt, TiDB or Vitess refusal reasons.

Not covered: the other error classes MySQL raises on surfaces that do not use the plan funnel;
MariaDB, Dolt, TiDB and Vitess (no ``describe_refusal`` yet); the rewording of the 204 kept messages
beyond a capital and a full stop; any browser click-through of MySQL refusal sentences (none done).


MariaDB refusal reasons (2026-11-27)
------------------------------------

Decision 22 for MariaDB, on the pattern of MySQL and PostgreSQL. Scope: the refusals that the shared
plan funnel catches (``RelationalClientError`` and its siblings, and the ``ValueError`` the compilers
wrap) in the ``mariadb_*`` modules of ``providers/mysql_family/`` and ``providers/``, plus the shared
relational compilers already registered once. ``tools/refusal_inventory.py`` has a ``mariadb`` scope;
it found 621 fixed messages and 82 built templates. ``MariaDBPilotProvider`` now defines
``describe_refusal`` (``mariadb_refusal_codes.py``) and ``is_native_administrator`` (the same
``SUPER`` reader as MySQL, now registered for both profiles), and ``ui_descriptors/mariadb/refusals.json``
gives the sentence for each of the 25 codes, naming MariaDB.

The 621 fixed messages are all reviewed (``mariadb_refusal_wording.json``): 361 given a reason, 116
reworded (the "Select ..." prompts read "Choose ..." with "native" and "typed" dropped), 144 kept as
written, none unreviewed (the cap in ``tools/refusal_unreviewed_maximums.json`` is 0 for ``mariadb``).
49 were already decided for MySQL and take the same decision. The rest were classified by a
pattern pass and then read and corrected group by group: moved-since-review messages became
``stale_listing`` (including the ones starting "Reviewed ..." that a first pass had treated as
confirmations), the budget and capture-limit messages were kept as written rather than shown under
"A value is too long", and the unconfirmed-release messages became ``operation_state_unclear``.
This is a judgement of the wording, not a line-by-line proof; the mechanical rewording is not
hand-checked message by message. The 82 built templates are matched by 22 MariaDB rules and the
MySQL-family and shared rules (a test fails for any that is not matched).

Checked: 39 refusal tests pass; ``make ui-descriptors-check`` passes (260 passed, 66 skipped); 608
tests of the MariaDB provider, visual-administration and relational client files pass. The ``SUPER``
probe was run live against the demo MariaDB 12.2.2 with the same four accounts as MySQL: ``root`` and an
account granted ``SUPER`` answer yes, a limited account and one named ``root_lookalike`` answer no (the
probe query text was run through the server's own client, not through the patched connector).
``providers/mysql_family/provider.py`` changed again (hash now ``2e772d7f219cc060``, was
``960fbdcbf42def67``), so the MySQL group 9 qualification of 2026-11-27 no longer covers that file's
current bytes; it is not re-run.

Not covered: the error classes MariaDB raises that do not pass through the plan funnel
(``BinlogArchiveError``, ``MariaDBPhysicalError``, ``MariaDBHostError``, ``MariaDBUpgradeError``,
``MariaDBGaleraError`` and similar; over 220 raise sites), Dolt, TiDB and Vitess (no ``describe_refusal``
yet), the ``providers/mysql_*.py`` modules outside the family folder (not in the MySQL scope either), a
``SUPER`` that arrives through a role, and any browser click-through of MariaDB refusal sentences.

Analytics module (2026-12-02)
-----------------------------

Owner direction: one Analytics module replaces the BI Questions & Dashboards designer, the BI Library and BI Jobs, with one set
of controls, a full parity matrix and a SQL builder that covers CTEs and window functions; the Cube designer and the other
modules stay as they are for now. Specification written and approved 2026-12-02: ``docs/ANALYTICS_MODULE.md`` (parity matrix in its
section 5, SQL requirements SQ-01 to SQ-24 in section 8, phases P0 to P8 in section 15). Nothing implemented by it yet. Panel
tracker and lint counts are unchanged by this entry.

Action icons
============

Owner direction, 2026-12-26: every action has an icon of its own, the debugger's included; method: hybrid (operations are
composed, distinct interface actions are drawn by hand).

Done:

- Debugger toolbar: continue, stop, step into, step over, toggle and clear breakpoints, the five panels and reset layout each
  have a drawn icon (Help keeps the shared help icon, since it is the same action everywhere). ``DebuggerIcons.spec.js``.
- Operations: an operation is drawn as the icon of its object with its verb as a badge, key
  ``operation.<verb class>.<resource kind>`` (``cdeadmin/operation_icons.py``, ``ui_descriptors/operation_icons.json``: 153
  operation words in 34 verb classes; badges drawn in ``icons/operationIcons.jsx``). ``context_menu.py`` applies it to every
  menu entry that carries an ``operation_id`` and a ``resource_kind``. The 811 operation entries (600 distinct ids) now get
  270 distinct icons, where most shared ``action.settings``, ``action.edit`` or ``action.view``.
  ``test_operation_icons.py``, ``OperationIcons.spec.jsx``.

Not done:

- Operations that still look alike: 86 icons are shared by more than one operation id (207 ids); the list is in
  ``progress_reports/icons-that-look-alike-2026-12-26.md``. What is left is shared on purpose (owner, 2026-12-26): SQLite
  setting names that differ by a word used once (``set_connection_limit_*``, ``set_connection_pragma_*``) and verb words that
  mean the same (``compact``, ``flush``, ``truncate``, ``vacuum``).
- Interface actions outside the operation menus: about 130 share icon keys (``action.view`` by 14 places, ``action.settings``
  by 11, ``action.edit`` by 10). Sharing is right when the action is the same everywhere (Help, Save) and wrong when two
  different actions look alike; the different ones are to be drawn by hand.
- The new icons are not yet checked in a browser at every size and in dark mode. A rendered mock showed the three-layer
  icons (subject, verb badge, qualifier) legible from about 32 px but cramped at 16 px; the menus use the larger size, but the
  16 px case needs a look once the browser is available.
