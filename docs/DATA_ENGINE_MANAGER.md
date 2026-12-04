# Data & Engine Manager module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Nothing in this document is implemented by it. It is written from the code that exists, so it
describes the module as it stands, names what is missing, and proposes what finishes it before the Alpha 0.4 release gate.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"the data navigator, used for manual direct structure viewing and editing, and metrics."*
In the shell it is the application `data-navigator` ("Data Navigator", default tab name "Data Navigator #"), with the SQL Editor as its second surface.

**Evidence base.** Three read-only inventories made on 3 December 2026: the front end (`web/pgadmin/static/js`), the back end (`web/pgadmin/cdeadmin`), and the
descriptor packages (`web/pgadmin/cdeadmin/ui_descriptors`, counted by script). Statements about what the code does are from reading it, not from running it. A row
marked **verify** needs a live check before anyone relies on it.

## 1. Documents this one owns, keeps and depends on

| Document | Relationship |
| --- | --- |
| `docs/en_US/data_navigator_surfaces.rst` (approved 2026-11-17) | **Kept as the normative specification of the two surfaces**, Data Viewer and SQL Editor (DN-01 onward, its ledger and open decisions). This document does not repeat it; it adds the module around it. |
| `docs/en_US/ui_unified_design.rst` (2026-10-25) | **Kept.** Object families, canonical tabs, descriptor-only forms, no raw JSON, design-system-only components. Every row here obeys it. |
| `docs/en_US/compact_forms.rst`, `project_shell_behaviour.rst` | **Kept.** Presentation density and shell behaviour (module switching, menus, TiB). |
| `docs/en_US/six_engine_completion.rst`, `six_engine_remaining_work.rst` | **Kept as the per-engine acceptance requirements** (catalog completeness, native features, completion, syntax checking, complete workflows). Their status figures are history (last baselined 18 October). |
| `docs/en_US/monitoring_history.rst`, `firebird_dashboards.rst`, `firebird_dashboard_collectors.rst` | **Kept** for dashboards, collectors and history. |
| `docs/en_US/ui_unification_status.rst` | **Kept as the tracker** of forms and operations moved to descriptors. |
| `docs/USER_DASHBOARD.md` (draft, 2026-12-03) | **A neighbour.** This module feeds it connection state and attention items (section 8). |
| `docs/MODULE_MAP.md` | Where the module is named and its edges proposed. |

## 2. Scope

**In the module:**
* The connection model: connectors, servers or instances, database targets, verification and credentials.
* Direct viewing and editing of structure (objects and their properties) and of data (rows) in a connected database.
* The SQL Editor and its tools (completion, syntax checking, plans, history, snippets, notebooks, visual builder).
* Per-database metrics: the server and database dashboards, and their history.
* Native maintenance, backup and restore, import and export, and test data, as workflows reached from a node.
* Security principals and grants (the Security Manager) as far as each engine supports them.

**Outside it** (connection points only, section 9): analysis content (Analytics), diagrams and design (Design & Planning), schema comparison, CDC, replication and migration (Data Developer), custom hardware and service monitoring (Health Reporter), project scheduling (Project Manager).

## 3. Principles (all already owner direction)

1. **Native, never lowest common denominator.** Each engine shows its own objects, commands and rules; nothing is offered that the engine cannot do, and nothing it can do is hidden (`AGENTS.md`, 2026-10-29).
2. **Descriptor driven.** Forms, operations, tools, tree layout and menus are declared in `ui_descriptors/<engine>/`, not coded as engine branches in shared UI.
3. **Nothing mutates a database without review.** Every change is planned first (the SQL tab shows the plan), then applied; the result is a receipt. Unknown outcomes are recorded as unknown, not as failure or success.
4. **Surfaced means reachable.** A backend operation without a descriptor entry and a menu path does not count as done.
5. **No raw JSON as a control, no `@mui` imports in forms, no new panels.**
6. **Display-only viewers.** Dashboards observe; editing layout or binding is in the separate dashboard designer. Collectors run on their own connections, independent of viewers.
7. **Credentials** live in the encrypted store, never in designs, logs or plan previews.
8. **Honest measures.** A measure that cannot be taken says so. It is never shown as zero.
9. **One module, consistent environment.** Choosing the module installs its menus, tabbed icon bar, drawers and status line; leaving it removes them (DN-02).

## 4. Structure of the module

* **Left drawer: the Data Explorer.** Connectors, then servers or instances, then databases, then schemas and object groups. Branches load when opened.
* **Work area: two surfaces** (Data Viewer, SQL Editor) plus object editors, operation dialogs and per-engine administration tabs opened from the tree.
* **Right drawer:** the object inspector (Properties, Permissions and Grants, Structure, DDL/SQL, Dependencies) and History.
* **Status line:** current activity and state.
* **Tabbed icon bar:** the module's sections (the standard set defines 28 sections; the Data Navigator uses the catalogue, security, inspector, telemetry and connection sections among them).
* **Views by node:** Dashboard, Properties, Statistics, SQL, Dependencies, Dependents, chosen by what the selected node is.

## 5. Engine coverage today (descriptor packages, counted 3 December 2026)

| Engine | Forms | Object kinds | Operations (complete / draft) | Tools declared | Security Manager |
| --- | ---: | ---: | --- | ---: | --- |
| PostgreSQL | 41 | 51 | 78 (73 / **0** / 5 blocked) | 43 | yes |
| MySQL | 28 | 36 | 123 (123 / 0) | 39 | yes |
| MariaDB | 31 | 36 | 90 (90 / 0) | 27 | **no descriptor** |
| Firebird (server and embedded) | 24 | 28 | 41 (41 / 0) | 49 | yes |
| SQLite | 13 | 16 | 213 (203 / **0** / 10 blocked) | 27 | descriptor yes; the Security Manager excludes embedded engines |
| DuckDB | 15 | 16 | 34 (34 / 0) | 27 | descriptor yes; excluded as above |

All forms are marked complete. "Draft" operations have a declaration but are not yet marked complete. A third status, **blocked** (owner, 4 December 2026), marks an operation that cannot be proven in the standard test environment; it carries the reason and the environment it needs, and `docs/TEST_ENVIRONMENT_NEEDS.md` (generated by `tools/test_environment_needs.py`) lists them so the environment can be built. Draft operations: they are the largest known gap in PostgreSQL (13 of 78, down from 40; all 13 are host command-line tools) and SQLite (1 of 213 draft and 10 blocked, from 113 draft).
Seven of the other 18 connector groups (CockroachDB, Dolt, immudb, TiDB, Vitess, XTDB, YugabyteDB) have several forms and operations; the other 11 have only a server form. They are outside Alpha 0.4.

Back-end providers exist for all six (catalog capture, execution with paging and plan checks, cancel, native operations, monitoring), with the most modules for Firebird (about 150) and PostgreSQL. SQL completion and syntax checking profiles exist for 27 language profiles.

## 6. Feature matrix

State: **Built** (code present and wired, from reading), **Partial**, **Gap** (not found), **Verify** (present but not confirmed working end to end). IDs are new and stable.

### 6.0 Native ports of PostgreSQL host utilities (DM-EDIT-05, 4 December 2026)

Following the owner direction to bundle no vendor command-line tools, eight PostgreSQL 18 utilities now run from **native Python ports** of the PostgreSQL 18.3 programs (`providers/postgresql/native_tools/`; PostgreSQL Licence, notices kept in each file): `pg_controldata`, `pg_test_timing`, `pg_test_fsync`, `pg_archivecleanup`, `pg_walsummary`, `pg_checksums`, `pg_amcheck` and `pgbench` (the built-in scenarios). They keep the originals' command lines, output and exit codes, so the host-tool pipeline (validation, review, receipts, cancellation) is unchanged. `CDEADMIN_POSTGRESQL_HOST_TOOLS` chooses `native` (default), `vendor` or `auto`.

* **Held to the C program:** `tools/tests/test_postgresql_native_tools.py` runs both on the same input: `pg_controldata` identical in three locales and on a corrupt control file; `pg_walsummary` identical on real summaries in every mode and on truncated, bad-magic, bad-CRC and missing files; `pg_archivecleanup` identical output and files removed across ten argument cases; `pg_checksums` enable leaves every relation page byte-identical, each tool verifies the other's cluster, corruption and refusals match, and disable leaves an equivalent control file; `pgbench` initialises identical tables, constraints, options and rows in 13 option cases, prints identical results for all nine scenario and protocol pairs and in every error and refusal case tried, performs exactly its scenario's work (balances, history rows and the statements the server logged for each protocol), and reports connection failures and error positions in libpq's words; `pg_amcheck` gives identical output and exit status in 49 option cases on healthy objects and on a heap table, a btree index and a TOAST table damaged on purpose, finds the same damage with several parallel jobs, and reports connection failures in the same words (it uses our own small protocol client, so it needs no driver; it reaches loopback servers with trust authentication only, because the pipeline has no password channel). `tools/tests/test_postgresql_host_tools.py` now runs every host-tool test with both the native launcher and the vendor binary.
* **Limits:** `pg_test_timing` measures the clock from Python, so its figures are not comparable with the C program's (it says so on stderr); `pg_checksums` takes about a millisecond per 8 kB page; the launchers are POSIX only (Windows and macOS belong to the platform teams).
* **Not ported:** `initdb`, `pg_upgrade`, `pg_rewind` and `pg_createsubscriber` need a built server and stay on the operator's PostgreSQL install through the optional host-binary path. They are **blocked** on the environment `postgresql-server-install-tools` (`docs/TEST_ENVIRONMENT_NEEDS.md`); they are proven live today only against the PostgreSQL 17 and 18 installs on the development host. `pg_resetwal` has a native **dry run** (`tools/tests/test_postgresql_native_tools.py`: 57 option and damage cases identical to the C program, and the cluster byte-identical afterwards); it never writes, so a request that would really reset the log is bound to the vendor binary (`HostTools.bind`) or refused, and the operation is **blocked** on the same environment as the others. `pgbench` is native for its three built-in scenarios (`tpcb-like`, `simple-update`, `select-only`) over the simple, extended and prepared protocols, which is everything the operation's dialog offers; custom script files, `-D`, rate limiting, logging, progress reports, partitioning, tablespaces, retries and mixed-script weights are refused by name (`pgbench: error: option -f is not supported by the native pgbench (custom script files); use the vendor pgbench`), and clients run as Python threads, so it is for checking a workload, not for measuring peak throughput.

### 6.1 Connections (DM-CONN)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-CONN-01 | Register, edit and remove a server or instance through the engine's own form | Built | `ServerRegistrationHost.jsx`; the legacy dialog is retired for every engine |
| DM-CONN-02 | Several database targets per endpoint; attach, activate, update, disconnect, delete | Built | `workspace/service.py` `database_target_*` |
| DM-CONN-03 | Verify an endpoint; saved or prompted credentials; silent first try for file databases | Built | `endpoints/service.py`, `Dialogs/index.jsx`. A prompt for a stored credential should never appear (finding 71, 83) |
| DM-CONN-04 | Encrypted credential store; "connect as another user" is session-only | Built | `endpoints/credential_storage.py` |
| DM-CONN-05 | Ordered routes and bounded failover before a session exists | Built | `endpoints/routing.py` |
| DM-CONN-06 | Connection state icons and a connected count independent of an open tree | **Service built** | `connection_state/` (3 December 2026): the live state of every defined connection and the summary for the Connections tile. The icons exist; the route and the tile are not built |
| DM-CONN-07 | A dropped connection raises an attention item | **Built in the service; not yet reported to** | The service produces the item (DM-D16); nothing consumes it yet because the attention feed (F1) is not built, and the session layer does not report drops yet |
| DM-CONN-08 | Recently used connections and favourites | **Built; checked in the demo (3 December 2026)** | A per-user favourite flag on the registration (`endpoints/favourites.py`), set from the connection's context menu (Add to / Remove from favourites); favourites list first in the tree with a "★ Favourite" chip. Recents are the connections whose sessions opened, read from the activity journal (`connection_state/recents.py`) and shown with the favourites in My work on the user dashboard; a click opens the Data Navigator. Not built: favourite objects other than connections, a favourites group of its own in the tree, and recents of queries, jobs and designs |

### 6.2 The Data Explorer tree (DM-TREE)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-TREE-01 | Connectors, servers, databases, schemas, object groups, lazy loading, retry of an empty branch | Built | `providerDatabaseTree.js`, `tree/ObjectExplorer` |
| DM-TREE-02 | Connector visibility per user | Built | `show_connector_*` preferences |
| DM-TREE-03 | Tag filter, Search Objects, refresh a branch, paged "load more" | Built | `ObjectExplorerFilter.jsx` |
| DM-TREE-04 | Search across a database's objects by name and kind | Partial | Search Objects exists; its reach on every engine is **verify** |
| DM-TREE-05 | Drawer named for the module | Built | "Data Navigator" |

### 6.3 Menus and actions on a node (DM-MENU)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-MENU-01 | Context menu built from the node's declared actions, in 15 fixed categories, with only whitelisted handlers | Built | `ProviderContextMenu.js` |
| DM-MENU-02 | Edit, inspect, drop, create (with child kinds) and tier 2 and 3 operations, disabled with a reason when the version cannot do them | Built | `familyEditorContextActions` |
| DM-MENU-03 | Browse data, open SQL editor, generate SQL, where used, dependencies and dependents | Built | "Generate SQL" handlers were not traced: **verify** |
| DM-MENU-04 | Design shortcuts: design from this database, add to diagram, new cube or screen mesh from a table, query datasource for Analytics | Built | `DESIGN_SHORTCUT_TARGETS` |
| DM-MENU-05 | PostgreSQL utilities (backup, restore, import/export, psql, grant wizard, search, maintenance, debugger, schema diff) | Built for PostgreSQL | Run through inherited code and the legacy identity bridge |
| DM-MENU-06 | Equivalent utilities for the other five engines | Partial | Per-engine admin workspaces and tools declared in `tools.json`; reachability of the inherited tools for non-PostgreSQL engines is **verify** |

### 6.4 Object editors (DM-EDIT)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-EDIT-01 | Tabbed family editor from the descriptor, with validation, a SQL tab showing the exact plan, one-click apply, confirmation when the plan warns | Built | `ObjectEditor.jsx`. Inside a module tab the sections are on the icon bar |
| DM-EDIT-02 | Tier 2 and 3 operation dialogs: plan, confirm, receipt, execution host, output | Built | `OperationDialog.jsx` |
| DM-EDIT-03 | Read-only mode and native diff view | Built | |
| DM-EDIT-04 | Bulk plan and apply | Built (back end) | `visual_admin_bulk_*`; front-end reach **verify** |
| DM-EDIT-05 | Every operation complete (not draft) for the six engines | **Gap (in progress)** | no drafts left: PostgreSQL has 5 blocked and SQLite 10 blocked operations (section 5; PostgreSQL: eight host utilities now run from native Python ports, see section 6.0; SQLite: 90 original-session editor operations closed 4 December 2026, through real native job managers; the blocked ones are in `docs/TEST_ENVIRONMENT_NEEDS.md`); PostgreSQL batches 1 to 3 (every PostgreSQL SQL operation: server, column, extended statistics, parameter and default privileges, indexes, catalog, foreign schema, prepared transactions) closed 3 December 2026 with live PostgreSQL 18.3 round trips. The 15 blocked operations wait only for the test environments registered in `docs/TEST_ENVIRONMENT_NEEDS.md`. **Owner: finish all before 0.4** |

### 6.5 Data Viewer (DM-VIEW; normative in `data_navigator_surfaces.rst`)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-VIEW-01 | Paging, fetch limits, host or server sort and filter, multi-column sort, filter builder, Quick Find, column profile | Built | `DataEditSurface.jsx` |
| DM-VIEW-02 | Edit rows: insert, duplicate, delete, set NULL, revert, undo and redo, paste a batch, staged changes with inspectable SQL | Built | |
| DM-VIEW-03 | Row identity rules (primary key, database key, editable view, insert-only, read-only) | Built | Rows are edited only when identified for certain |
| DM-VIEW-04 | Transactions: auto-commit toggle, commit, rollback | Built | |
| DM-VIEW-05 | Display modes: grid, single form, mini-forms, hybrid split, hybrid on edit; column order, freeze, hide, formats, templates | Built | |
| DM-VIEW-06 | Export (CSV, XLSX, ODS, PDF, JSON, SQL), copy as CSV, TSV, JSON, INSERT, UPDATE; import | Built | |
| DM-VIEW-07 | Engine tools (BLOB editor, spatial, key-value and others) | Built | `Data*Tools.jsx` |

### 6.6 SQL Editor (DM-SQL; normative in `data_navigator_surfaces.rst`)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-SQL-01 | Run a statement or script; cancel; explain and explain analyze with an engine plan view; format | Built | `SqlEditorSurface.jsx` |
| DM-SQL-02 | Parameters, prepared statements, isolation levels, auto-commit, commit, rollback, prepared-transaction recovery | Built | |
| DM-SQL-03 | Several result sets, fields, messages, filter and export | Built | |
| DM-SQL-04 | History, quick queries, tagged snippets, open and save files | Built | `workspace/query_history.py`, `sql_surface_host.py` |
| DM-SQL-05 | Visual SQL builder (one query model shared with Analytics) | Built | CTE and window-function coverage is Analytics work (`ANALYTICS_MODULE.md` section 8) |
| DM-SQL-06 | SQL notebooks | Partial | UI exists; a store beyond a project asset and validator was not found: **verify** |
| DM-SQL-07 | Predictive completion and syntax checking for each engine's dialect | Built (profiles) | `nativeCompletion.js`, `language_profiles.json`. Full coverage per `six_engine_completion.rst` PRODUCT-EDIT-01/02 is **verify** |
| DM-SQL-08 | Choosing Run switches a single-panel layout to the results; a split layout stays split | Built | By design, owner 2026-12-03 |

### 6.7 Inspector, status and icon bar (DM-INSP)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-INSP-01 | Right-drawer inspector with section filter; History view | Built | `ObjectPropertiesInspector.jsx` |
| DM-INSP-02 | Status line with activity and state | Built | |
| DM-INSP-03 | Tabbed icon bar for the module, installed and removed with focus | Built | `buildNavigatorSelectionConfig` |

### 6.8 Metrics and dashboards (DM-MON)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-MON-01 | Server and database dashboard per engine, with time windows, deep statistics, auto-refresh and customisable sections | Built | `ObjectDashboardSurface.jsx` |
| DM-MON-02 | Engine metric catalogues pinned per version | Built | `*_metrics_*.json` |
| DM-MON-03 | Collectors on their own connections, independent of viewers | Built (back end) | `workspace/monitoring_host.py` |
| DM-MON-04 | Persistent history | **Partial** | Written to an external destination only if `CDEADMIN_MONITORING_HISTORY` is set; otherwise the trend history is lost at restart. ScratchBird history work is on hold |
| DM-MON-05 | A viewer for every engine's dashboard | **Gap / verify** | Only two viewer types are registered (`firebird_monitoring`, `relational_monitoring`); an engine naming another shows "No dashboard is configured" |
| DM-MON-06 | Alerting on a metric or a dropped connection | **Gap** | Analytics has job-keyed alerts; no per-connection alert source. Needed for the tray alerts |
| DM-MON-07 | A summary of every monitored connection for the user dashboard | **Gap** | Needs a read model over the existing collectors |

### 6.9 Maintenance, data movement and test data (DM-OPS)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-OPS-01 | Backup and restore, **all native, over the engine's own protocol or library, with no host tools** (owner, 2026-12-03: PostgreSQL is native too): PostgreSQL (the existing host-tool path is retired for backup and restore when the native path is qualified; reach **verify**), MySQL and MariaDB native; SQLite online backup; Firebird local backup and restore | Built (back end) except PostgreSQL native | DuckDB: only permission declarations and copy and dump modules seen: **verify** |
| DM-OPS-02 | Import and export per engine, including DDN-based transfer between database targets | Built (back end) | `workspace/transfer.py`, `*_data_import.py` |
| DM-OPS-03 | Test-data generation | Partial | Back end for five engines; the surface is Data Developer's (decision 4) |
| DM-OPS-04 | Maintenance operations (analyze, vacuum, check and others) | Built | Through operation dialogs; the draft operations are DM-EDIT-05 |
| DM-OPS-05 | Native operation record: events, evidence, idempotency keys, provider audit | Built | `cdeadmin/operations/` |
| DM-OPS-06 | Record each backup and each restore drill (when, by whom, result, which database) so the Project Manager can show "backup and restore proof" (`PM-SYS-02`) | **Gap** | The operation record holds applied operations; a per-database backup and drill history is not a defined read model |

### 6.10 Security Manager (DM-SEC)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-SEC-01 | Principals, role membership and object grants with plan, review and apply; passwords redacted in previews | Built | `workspace/security_authority.py` |
| DM-SEC-02 | MariaDB security descriptor | **Partial: read side built and verified live** | `ui_descriptors/mariadb/security.json` (draft): accounts and roles listed apart, membership, grants at five scopes; verified against MariaDB 12.2.2. **No grant dialog:** the grant and revoke operations for MariaDB are not yet declared in `operations.json`, so the Security Manager reads but does not change. Not yet clicked through in a browser |
| DM-SEC-03 | Embedded engines (SQLite, DuckDB) | By design | The Security Manager excludes them; their files have no principals |
| DM-SEC-04 | Provider permissions per action, checked before dispatch | Built | `endpoints/service.py` |

## 7. Edges with other modules

* **User dashboard.** This module supplies the *Connections* tile (defined, connected, failed, by engine), the *Database health* tiles (read model over collectors) and attention items (dropped connection first). Needs DM-CONN-06, DM-CONN-07, DM-MON-06, DM-MON-07.
* **Analytics.** A table becomes a query datasource through the context menu (DM-MENU-04). Connections are the ones open here. The visual SQL builder and query model are shared.
* **Design & Planning.** "Design from this database" and "add to diagram" start the ERD and designer tabs; those tabs have the Design Navigator drawer and their own menus, never this module's (owner, 2026-12-03). The ERD is getting surface fixes only until it is returned to.
* **Data Developer.** Schema comparison, CDC, replication and migration have their own surfaces; this module only opens them.
* **Health Reporter.** Machine and process monitoring is not part of this module. Database metrics are.
* **Project Manager.** Saved queries, notebooks and diagrams are project assets and appear in the project tree.

## 8. What the module must provide for the user dashboard (`docs/USER_DASHBOARD.md`)

1. A **connection summary service**: defined, connected, failed or needing verification, by engine, without opening the tree.
2. A **connection-state event stream** so a dropped connection can raise an attention item and clear when restored.
3. A **health read model** over the existing collectors: one status and one headline measure per monitored connection, with "as of" time and unknown shown as unknown.
4. **Persistence of that history** across restarts, which waits on the ScratchBird history work.
5. For the Project Manager (`docs/PROJECT_MANAGER.md` section 8.5): per-database **backup and restore-drill history** (DM-OPS-06), the engine version and registered databases for **version currency**, and the principals and grants for the **access review** (DM-SEC-01).

## 9. Acceptance (proposed)

The module is acceptable for Alpha 0.4 when, for each of the six engines, all of the following hold. Each is judged per connection and workflow, not per element.

1. **Catalog:** the tree reaches every object the native catalog holds for the kinds in the engine's descriptor (independent inventory comparison, as `six_engine_completion.rst` requires).
2. **Structure editing:** every operation in the engine's `operations.json` is marked complete, is reachable from a menu, shows its plan, and has a recorded receipt in a live run.
3. **Data:** the Data Viewer browses and edits an identified table, commits and rolls back, and refuses to edit what it cannot identify.
4. **SQL:** the SQL Editor runs, cancels and explains, with completion and syntax checking for the engine's dialect.
5. **Metrics:** the dashboard shows only what the engine measures, with history surviving a restart (or the page says it does not).
6. **Connections:** a connection that drops is shown as dropped within a stated time, and a stored credential is never prompted for again.
7. **Review:** no mutation reaches the database without a plan the user could read.
8. **Interface:** every label is plain language; the menus, icon bar and drawers are installed on entry and removed on exit; the fifteen locales switch without a restart.

## 10. Gaps to close before the release gate (from sections 5 and 6)

| Gap | Rows |
| --- | --- |
| Complete the draft operations (PostgreSQL 40, SQLite 113) or remove them | DM-EDIT-05 |
| A dashboard viewer for every engine, or an honest "no dashboard" per engine | DM-MON-05 |
| Persistent metric history | DM-MON-04 |
| Connection state service, events and alerts | DM-CONN-06, 07; DM-MON-06, 07 |
| Recents and favourites in the tree | DM-CONN-08 |
| MariaDB security descriptor | DM-SEC-02 |
| Confirm reach of backup, restore, import and export for each engine; DuckDB backup and restore | DM-MENU-06, DM-OPS-01 |
| Per-database backup and restore-drill history | DM-OPS-06 |
| A front-end surface for test data | DM-OPS-03 |
| Notebook storage | DM-SQL-06 |
| Live check of every row marked **verify** | all |
| The remaining inherited-code dependencies for PostgreSQL utilities | DM-MENU-05 |

## 11. Decisions answered, 2026-12-03

1. **Draft operations: finish them all before 0.4** (PostgreSQL 40, SQLite 113; now no drafts: PostgreSQL 5 blocked, SQLite 10 blocked). Where an operation proves not viable for an engine, the limit and the reason are stated; nothing is dropped silently.
2. **Dashboards:** every supported engine gets a viewer, or a plain statement that it has none and why.
3. **Recents and favourites:** favourites in the Data Explorer tree; recents on the user dashboard.
4. **Test data** lives in Data Developer (`docs/DATA_DEVELOPER.md` DD-TD).
5. **Notebooks** stay in this module's SQL Editor; Project Manager links runbooks to them.
6. **Inherited PostgreSQL utilities:** kept through the identity bridge for 0.4; replaced afterwards.
7. **Metric history:** one shared local store with rollups, used by the database dashboards and Health Reporter (`docs/HEALTH_REPORTER.md` HR-D8). It is the **standalone** store: Robin works without ScratchBird (`docs/SCRATCHBIRD_SUPPORT.md` SB-D8), and the stores move to ScratchBird's bundled embedded engine later.
8. **Order of work:** set in the combined 0.4 work order. The size of item 1 is the main schedule risk.

## 11b. Decisions from the screen review, 3 December 2026

Owner answers on the working screens (`docs/UI_DATA_ENGINE_MANAGER_SCREENS.md`):

9. **Registering a connection has no SQL tab** because it changes no database; the rule "every mutating dialog has a plan or SQL tab" applies to changes to a database.
10. **For operations that are native API calls** (SQLite online backup, Firebird service backup), the SQL tab shows the numbered native calls.
11. **PostgreSQL backup and restore are native** (see DM-OPS-01), not host tools.
12. **Version currency is a read-only list with advice only** (DM-VER-01); there is no upgrade planning. Who maintains the table of vendor support dates is **open**.
13. **Session administration is in scope for 0.4** (DM-ADM below).
14. **The dashboard viewer has no editing control;** editing is reached from the context menu under its permission.
15. **Environment tags** are a short fixed set (Production, Staging, Development, Personal, Analysis) that the user can extend.

### New requirements from these answers

| ID | Requirement | Note |
| --- | --- | --- |
| DM-CONN-06 | **A connection is one engine instance as the engine itself defines it.** Firebird: **one per database**. MySQL and MariaDB: **one per host and port**, reaching every database on that instance (two instances on one machine with different ports or directories are two connections). SQLite and DuckDB: one per file. PostgreSQL: **assumed one per host and port** like MySQL (**confirm**). Counts on Home and the user dashboard use this unit | Owner, 2026-12-03 |
| DM-ADM-01 | **Sessions and locks:** list sessions with state, current statement, duration, client and the **blocking chain**; a measure the engine does not report is shown as *not reported* | Per engine; start with PostgreSQL and extend |
| DM-ADM-02 | **End a session** and **cancel a query** as reviewed operations: a stated consequence, an explicit acknowledgement, the plan on the SQL tab, and an unknown outcome shown as unknown | Permission-gated |
| DM-ADM-03 | **Server status** (version, uptime, connections, key settings) on the same administration tab | Per engine |
| DM-ADM-04 | The set of operations each engine offers is **declared in its descriptor**; an operation an engine cannot do is not offered | Never lowest common denominator |
| DM-VER-01 | **Version currency:** a read-only estate list of each connection's engine version, the vendor's support state and an advice line; **no upgrade planning**; a version with no support entry shows *unknown* | Source of support dates **open** |

## 11c. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

| ID | Decision |
| --- | --- |
| DM-D16 | **The dropped-connection alert** (DM-MON-06, GAP-DEM-06) shows the connection name, engine, environment tag, the time it dropped, the last error text and an "as of" time. It raises a **warning** item on the attention feed, **critical** when the connection is tagged Production, and **clears itself** when the connection returns. It is the first producer for the connection-state service (F2) and the attention feed (F1). |
| DM-D17 | **Registration fields** (DM-CONN-01, 05; GAP-DEM-05): name, engine, address (host and port, or a file), credential reference (stored or prompted), environment tag from the fixed set (decision 15), favourite flag, and ordered fallback addresses. An engine descriptor adds only its own extras. |
| DM-D18 | **Environments page** (DM-ENV-01, from GAP-DD-01): the promotion path is set on one **Environments** page in this module. Default order: Development, Staging, Production; Personal and Analysis sit outside the path. Data Developer shows the path read-only. |

## 11d. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **DM-D19 Support dates** (GAP-DEM-02). Keep a small table of vendor support end dates inside the product, maintained by the Robin project and refreshed with each release; a version with no entry shows "unknown" (DM-VER-01), and the Home "support ending" item reads the same table.
* **DM-D20 Test restore and backup history** (GAP-DEM-03). Record each backup and each restore test as a row (database, when, who, result passed, failed or unknown); define "Test restore" as a restore into a scratch database followed by a comparison of object counts and per-table row counts with the source, passed only when all match; a backup made elsewhere is recorded by a person as "made outside Robin, not verified".
* **DM-D21 Backup and restore per engine** (GAP-DEM-04). Reword DM-OPS-01 to say PostgreSQL backup and restore are native (decision 11); for DuckDB use a checkpointed database-file copy, for embedded Firebird the native service backup and restore through the client library, and where one is not viable show the limit and the reason (DD-D9 principle).
* **DM-D22 MariaDB security descriptor** (GAP-DEM-08). Write the MariaDB `security.json` descriptor in the Data & Engine Manager phase of the work order, using the MySQL grid with MariaDB privilege columns (roles, grants, authentication plugin).

## 11e. The connection state service (built 3 December 2026)

`web/pgadmin/cdeadmin/connection_state/` (foundation F2); tests `tools/tests/test_connection_state.py`.

* **States** of one connection: `not_connected`, `connected`, `dropped` (with whether Robin is reconnecting), `failed` (a connect attempt failed) and `needs_verification`. The state is live and not stored; a restart starts each connection from its verification state.
* **Events others report** (`verified`, `verification_lost`, `verification_failed`, `opened`, `closed`, `dropped`, `reconnecting`, `recovered`, `gave_up`, `failed`); an event that changes nothing returns nothing, and verifying a live connection ends nothing.
* **The summary** for the Connections tile: defined, connected, dropped, failed, not connected and needs-verification counts, engines in use, how many need attention, and the same counts by engine, with an "as of" time; a user sees their own connections and any that have no owner.
* **Change events** with a sequence number, delivered to subscribers and kept (the last 1000) so a late listener can ask for what it missed.
* **The attention item** (DM-D16): one item per dropped or failed connection with a stable id, carrying the name, engine, environment tag, the time it dropped (kept while it stays down), the last error (one line, 500 characters), an "as of" time and its severity: **warning, or critical when the connection is tagged Production**. It is raised, updated (for example when Robin gives up reconnecting, or the tag changes) and **cleared** when the connection returns, is verified, or is removed.
* **The journal:** `journal_listener` writes opened, closed, dropped, recovered and failed changes into the user's activity journal; changes with no owner are not journaled.
* **The first producer** is verification: every change to an endpoint's verification state reports through `EndpointService._record_verification` (never raising).

**Not wired yet:** the session layer (opened, closed, dropped, recovered, reconnecting, gave up), which owns the sessions; a route that returns the summary and the items; the attention feed and tray that raise the items (F1); and the Connections tile.

## 12. Implementation plan (proposed)

Each phase is reviewed by the owner before the next starts, as for Analytics.

1. **Verify.** Live check every **verify** row; record results here. No code changes.
2. **Connection state.** The summary service, the state event stream and the attention items (DM-CONN-06, 07), with the user dashboard's first tiles.
3. **Operations.** Close the draft operations per engine, starting with the engine the owner names first; add the MariaDB security descriptor.
4. **Metrics.** Viewers or honest "none" per engine; history persistence; the health read model and alerts (DM-MON-04 to 07).
5. **Reach.** Backup, restore, import, export and test data reachable from each engine's menu.
6. **Acceptance.** Run section 9 for each of the six engines and record the evidence.
