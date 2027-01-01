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

## Refresh, 6 December 2026

Partial refresh against the code (not every **verify** row was re-run, so the "last reviewed" line above is unchanged). Evidence is read from source; I ran `tools/tests/test_connection_state.py` and `tools/tests/test_connection_favourites_recents.py` (25 passed).

Changed:
* **DM-CONN-06:** Service built (route and tile not built) -> **Built, reachable**. `web/pgadmin/cdeadmin/user_dashboard/summary.py` `_connections` builds the `connections` tile from `connection_state.summary` and `attention_items`; route `GET /cdeadmin/user_dashboard/summary` (`user_dashboard/routes.py`); `cdeadmin_ui/user_dashboard/UserDashboard.jsx` renders it (`ConnectionsBand`), mounted by `BrowserComponent.jsx` as `ShellUserDashboard`. Live click-through not done.
* **DM-CONN-07:** Built in the service, not reported to -> **Built (code and unit tests)**. `user_dashboard/attention.py` `attention_listener` posts and clears the item; `data_studio/studio.py` `_report_session` reports opened, dropped (connection lost) and recovered; `connection_state/runtime.py` `report_session`; the attention band is in `UserDashboard.jsx`; tray rules in `user_dashboard/alerts.py`. The "shown as dropped within a stated time" acceptance is **unverified 2026-12-06** (no live run).
* **DM-MON-06:** Gap -> **Partial**. The dropped-connection alert is built (DM-CONN-07 evidence); a metric alert source is still not found.
* **DM-SQL-06:** evidence added only (state stays Partial): `workspace/sql_notebooks.py` (`cdeadmin.sql-notebook.v1` project asset) and `cdeadmin_ui/projects/SQLNotebook.jsx` exist; no store beyond the project asset was found.
* **Section 5, MariaDB Security Manager cell:** "no descriptor" -> "descriptor draft, read side only" (superseded 11 December 2026: status `complete`, see DM-SEC-02).
* **Section 10, section 11e:** the connection-state rows and the "Not wired yet" paragraph are annotated as superseded by the rows above.

Checked, still true: section 5 counts for the six engines (forms not recounted; operations and complete/draft/blocked counts recounted from `operations.json`: PostgreSQL 78 = 73 complete + 5 blocked, MySQL 123, MariaDB 90, Firebird 41, SQLite 214 = 204 + 10 blocked, DuckDB 34); DM-SEC-02 (no grant or revoke operation in `ui_descriptors/mariadb/operations.json`); DM-MON-04 (history still only when `CDEADMIN_MONITORING_HISTORY` is set, `workspace/monitoring_history.py`).

Looked at, could not decide: **DM-MON-05** (`dashboard_viewer` appears only in the Firebird, MySQL and MariaDB `tools.json`; the viewer registration and "No dashboard is configured" text were not found in `static/js` or `cdeadmin`; unverified 2026-12-06). **DM-ADM-01 to 03** (PostgreSQL `tools.json` declares "Sessions, locks & query statistics..." with fenced session signals; the screen and its tests were not read; unverified 2026-12-06). **DM-MON-07** (no health read model found in `cdeadmin`; `health_reporter/` holds only Nagios parsing; left Gap). **DM-OPS-06, DM-VER-01, DM-ENV-01** (no backup history, version currency or environments code found by name search; left as written, unverified). **DM-MENU-03/05/06, DM-EDIT-04, DM-TREE-04, DM-SQL-07, DM-OPS-01 to 03** (verify markers kept, not re-run). Section 6.0 native-port claims not re-run.

### Second pass, 6 December 2026

Evidence is read from source unless stated; nothing was run live (**not run**). Tests run: `tools/tests/test_ui_descriptor_service.py` and `tools/tests/test_native_language_tools.py` (93 passed); `tools/tests/test_postgresql_native_tools.py` (**39 skipped**, so the native-port parity claims in section 6.0 were not re-run here).

Changed:
* **DM-MENU-03:** Built -> **Partial**. Generate SQL traced: `cdeadmin/context_menu.py` `_generate_sql_context_actions` (11 engines), `workspace/sql_surface_host.py` `generate_sql_kind`, asserted by `tools/tests/test_sql_surface_host.py` (at least 10 actions for a Firebird table). Dependencies and Dependents: tab in `cdeadmin_ui/objects/ProviderObjectEditorHost.jsx` `NativeDependencies`, filled only if the provider reports them. A database-object "where used" action was not found (the "Where Used" in `tibStandardConfig.js` is design lineage).
* **DM-MENU-05:** stays Built; evidence added: `postgresql/tools.json` declares openers (`open_inherited_tool`) for backup, restore, import_export, psql, grant_wizard, search_objects, maintenance, debugger and schema_diff; handler in `ProviderContextMenu.js`; tests `ProviderContextMenu.spec.js`, `tools/tests/test_ui_descriptor_tools.py`.
* **DM-MENU-06:** the "inherited tools for other engines" wording was wrong: no other engine's `tools.json` uses `open_inherited_tool`; each declares native openers instead. Counted per engine (see row). State stays Partial.
* **DM-EDIT-04:** stays Built (back end); front end now traced: `Dialogs/ProviderWorkspaceContent.jsx` posts `visual_admin_bulk_plan` and `_apply`; Jest `ProviderWorkspaceContentData.spec.jsx`, Python `test_cdeadmin_provider_workspace.py`. The menu path to it was not traced.
* **DM-TREE-04:** stays Partial; evidence: Search Objects openers are declared only for PostgreSQL, MySQL and Firebird; none found for MariaDB, SQLite or DuckDB.
* **DM-SQL-07:** stays Built (profiles); 27 profiles in `language_profiles.json`; unit tests exist (`test_postgresql_completion.py`, `test_mysql_completion.py`, `test_mariadb_completion.py`, `test_duckdb_language.py`, `test_sqlite_language.py`, Jest `postgresqlCompletion.spec.js`, `nativeCompletionScope.spec.js`). Full PRODUCT-EDIT-01/02 coverage not run.
* **DM-MON-05:** Gap / verify -> **Partial**. `dashboard/static/js/ProviderDashboard.jsx` registers two viewers; the descriptor `dashboard_viewer` is declared only by Firebird, MySQL and MariaDB (`tools.json`); test `test_bundle_carries_dashboard_tools_for_each_scope` covers MySQL and Firebird, Jest `ProviderDashboard.spec.jsx`. PostgreSQL, SQLite and DuckDB have dashboard openers in the menu (`open_postgresql_monitor`, `open_sqlite_fleet`, `open_duckdb_fleet`) but declare no `dashboard_viewer`, so the default panel shows "No dashboard is configured for this connection."
* **DM-MON-07:** stays Gap, now evidenced: `user_dashboard/tiles.py` lists `database_health` as "to follow" and `summary.py` says no collector feeds it.
* **DM-OPS-01:** DuckDB note corrected: `export_database` and `import_database` operations are complete (`duckdb/operations.json`), with `providers/duckdb/sql_dump.py` and `database_copy.py`. PostgreSQL still has no native backup and restore (pg_dump is not among the ported tools; the logical-tools workspace runs supervised host jobs). State unchanged.
* **DM-OPS-03:** Partial -> **Built (code, openers on all six engines)**; `tools.json` of all six engines declares a test-data opener; front ends `Dialogs/NativeTestDataRecipeView.jsx`, `Dialogs/FirebirdTestData.jsx`; back end modules for PostgreSQL, MySQL, MariaDB, SQLite and DuckDB. Decision 4 (the surface belongs to Data Developer) is unchanged. Live run not done.
* **DM-ADM-01 to 03:** evidence added in the rows (section 11b). PostgreSQL: screen `cdeadmin_ui/modules/postgresql_admin/PostgresqlActivityLocksWorkspace.jsx` with blocking PIDs and fenced cancel/terminate review then confirm, tool `postgresql-activity-locks`, Jest `PostgresqlAdminAndSurfaces.spec.jsx`, live test `tools/tests/test_postgresql_gui_parity.py` (not run). MySQL and MariaDB declare `terminate_query` and `terminate_connection` operations. A server-status block (uptime, connections) was not found in the PostgreSQL screen.
* **DM-VER-01, DM-ENV-01, DM-OPS-06:** evidence added in the rows; states unchanged.
* **Section 5:** MySQL object kinds 36 -> 33 (union of `resource_kinds` over the forms; the other five match). Stale draft-operation sentence replaced (no drafts left). Forms (41, 28, 31, 24, 13, 15) and tools (43, 39, 27, 49, 27, 27) recounted and match; the 7 + 11 other connector groups recounted and match. Section 6.0: the ports live in `providers/postgresql/native_tools/bin/` (eight utilities plus `pg_resetwal`; default `native` set in `web/config.py`).

Still undecided: live behaviour of every row (not run); whether the native-port parity statements of section 6.0 hold today (tests skipped here); DM-ADM-02 plan on the SQL tab; DM-ADM-03 for any engine; DM-MENU-06 reach on a running application; "last reviewed" line left at 3 December because Built rows of sections 6.5, 6.7 and DM-VIEW were only checked for file existence, not behaviour.

## Progress, 11 December 2026

Rows closed or advanced since the refresh above: DM-TREE-04, DM-MON-05, DM-MON-07, DM-OPS-06, DM-VER-01 and the grant-dialog half of DM-SEC-02. The evidence is in each row; none has been run against a live application. The counts in sections 5 and 6 that name viewers or search openers describe the state before this date.

## Finished work: do not rebuild (checked 11 December 2026)

Read this before starting a row. Each item is built; the evidence is in the row.

| Area | Built | Where | Test |
| --- | --- | --- | --- |
| Sessions with a blocking chain | MariaDB, MySQL, PostgreSQL (server catalog export), Firebird attachments (no lock holder: the engine does not report one). PostgreSQL also has the Sessions and locks screen with fenced cancel/terminate. SQLite and DuckDB have no server sessions: nothing is offered | `mysql_family/provider.py`, `postgresql/server_catalog.py`, `firebird/attachments.py`, `PostgresqlActivityLocksWorkspace.jsx` | `test_mariadb_session_blocking.py`, `test_mysql_session_blocking.py`, `test_postgresql_session_blocking.py`, `test_firebird_attachments_live.py` |
| Cancel statement, end attachment (Firebird) | Reviewed operations | `firebird/attachments.py`, `operations.json` | `test_firebird_attachments_live.py` |
| Test restore | SQLite and DuckDB | `providers/restore_compare.py`, `duckdb/restore_test.py`, `sqlite/backup.py` | see DM-OPS-06 |
| Backup and restore record | Five engines | `estate/records.py` | `test_estate.py` |
| Metric alerts | Every engine whose collector reports a value to alert on: MySQL 11, MariaDB 7, PostgreSQL 6, Firebird 6, SQLite 3, DuckDB 3 | `workspace/metric_alerts.py`, `alert_catalogs.py`, `mysql_alerts.py`, `mysql_alert_delivery.py` | `test_metric_alerts.py`, `test_mysql_alerts.py` |
| Dropped-connection alert, connection state, favourites | All engines | `connection_state/`, `user_dashboard/attention.py` | see DM-CONN-06 to 08 |
| Monitoring history archive | Local Firebird file by default; ScratchBird optional | `workspace/monitoring_history.py`, `monitoring_history_local.py` | `test_monitoring_history_local.py`, `test_monitoring_history.py` |
| Where used in designs | All engines | `tools.json`, `designShortcut.js` | `test_postgresql_tools_openers.py` |
| SQL notebooks | Validation, project asset, UI | `workspace/sql_notebooks.py`, `SQLNotebook.jsx` | `test_sql_notebooks.py` |
| Environment tag | The tag, and the Environments page (`EnvironmentsSurface`, DM-D18; the promotion path is set there) | `endpoints/environment_tags.py` | `test_environment_tags.py` |

Still open and decided by the owner or by the engine, not by missing code: a Test restore for MariaDB, MySQL and PostgreSQL (Firebird is built).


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

## 5. Engine coverage today (descriptor packages; every count recomputed from the files on 28 December 2026)

| Engine | Forms | Object kinds | Operations (complete / draft) | Tools declared | Security Manager |
| --- | ---: | ---: | --- | ---: | --- |
| PostgreSQL | 42 | 52 | 81 (76 / **0** / 5 blocked) | 47 | yes |
| MySQL | 29 | 34 | 123 (121 / **2**) | 41 | yes |
| MariaDB | 32 | 37 | 94 (94 / 0) | 29 | descriptor complete (11 December 2026): grant and revoke clicked through live (DM-SEC-02) |
| Firebird (server and embedded) | 26 | 30 | 44 (44 / 0) | 49 | yes |
| SQLite | 13 | 16 | 214 (204 / **0** / 10 blocked) | 29 | descriptor yes; the Security Manager excludes embedded engines |
| DuckDB | 15 | 16 | 35 (35 / 0) | 29 | descriptor yes; excluded as above |

Definitions: forms are the `forms/*.form.json` files (all marked complete on 28 December 2026); object kinds are the union of `resource_kinds` over those forms; operations are the entries of `operations.json` counted by `status`; tools are the entries of `tools.json` `tools`. "Draft" operations have a declaration but are not yet marked complete. A third status, **blocked** (owner, 4 December 2026), marks an operation that cannot be proven in the standard test environment; it carries the reason and the environment it needs, and `docs/TEST_ENVIRONMENT_NEEDS.md` (generated by `tools/test_environment_needs.py`) lists them so the environment can be built. On 28 December 2026 two operations are draft, both MySQL (`set_masking_policy`, `drop_masking_policy`; masking is in progress by owner ruling of 13 December 2026, and the pinned community source has no masking implementation). Every other engine has none: PostgreSQL had 40 drafts, then 13, now 0 (5 blocked); SQLite had 113, now 0 (10 blocked).
Seven of the other 18 connector groups (CockroachDB, Dolt, immudb, TiDB, Vitess, XTDB, YugabyteDB) have several forms and operations; the other 11 have only a server form. They are outside Alpha 0.4.

Back-end providers exist for all six (catalog capture, execution with paging and plan checks, cancel, native operations, monitoring), with the most modules for Firebird (about 150) and PostgreSQL. SQL completion and syntax checking profiles exist for 27 language profiles.

## 6. Feature matrix

State: **Built** (code present and wired, from reading), **Partial**, **Gap** (not found), **Verify** (present but not confirmed working end to end). IDs are new and stable.

### 6.0 Native ports of PostgreSQL host utilities (DM-EDIT-05, 4 December 2026)

Following the owner direction to bundle no vendor command-line tools, eight PostgreSQL 18 utilities now run from **native Python ports** of the PostgreSQL 18.3 programs (`providers/postgresql/native_tools/bin/`; PostgreSQL Licence, notices kept in each file): `pg_controldata`, `pg_test_timing`, `pg_test_fsync`, `pg_archivecleanup`, `pg_walsummary`, `pg_checksums`, `pg_amcheck` and `pgbench` (the built-in scenarios). They keep the originals' command lines, output and exit codes, so the host-tool pipeline (validation, review, receipts, cancellation) is unchanged. `CDEADMIN_POSTGRESQL_HOST_TOOLS` chooses `native` (default), `vendor` or `auto`.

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
| DM-CONN-06 | Connection state icons and a connected count independent of an open tree | **Built, reachable (6 December 2026)** | `connection_state/` (3 December 2026): the live state of every defined connection and the summary. The Connections tile is built: `user_dashboard/summary.py` `_connections`, route `/cdeadmin/user_dashboard/summary`, `UserDashboard.jsx` `ConnectionsBand`. Not checked in a browser |
| DM-CONN-07 | A dropped connection raises an attention item | **Built (code and unit tests, 6 December 2026)** | The service produces the item (DM-D16); `user_dashboard/attention.py` `attention_listener` posts and clears it on the attention feed; `data_studio/studio.py` `_report_session` reports opened, dropped and recovered. Drop-detection time not verified live |
| DM-CONN-08 | Recently used connections and favourites | **Built; checked in the demo (3 December 2026)** | A per-user favourite flag on the registration (`endpoints/favourites.py`), set from the connection's context menu (Add to / Remove from favourites); favourites list first in the tree with a "★ Favourite" chip. Recents are the connections whose sessions opened, read from the activity journal (`connection_state/recents.py`) and shown with the favourites in My work on the user dashboard; a click opens the Data Navigator. Not built: favourite objects other than connections, a favourites group of its own in the tree, and recents of queries, jobs and designs |

### 6.2 The Data Explorer tree (DM-TREE)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-TREE-01 | Connectors, servers, databases, schemas, object groups, lazy loading, retry of an empty branch | Built | `providerDatabaseTree.js`, `tree/ObjectExplorer` |
| DM-TREE-02 | Connector visibility per user | Built | `show_connector_*` preferences |
| DM-TREE-03 | Tag filter, Search Objects, refresh a branch, paged "load more" | Built | `ObjectExplorerFilter.jsx` |
| DM-TREE-04 | Search across a database's objects by name and kind | **Built (11 December 2026; not run live)** | One engine-neutral search (`workspace/metadata_search.py`, `Dialogs/MetadataSearch.jsx`) over names, kinds, comments, definitions and columns; declared for Firebird, MySQL, MariaDB, SQLite and DuckDB (`metadata-search` tab), PostgreSQL keeps its inherited Search Objects. Run on real SQLite and DuckDB files; MySQL and MariaDB servers not run |
| DM-TREE-05 | Drawer named for the module | Built | "Data Navigator" |

### 6.3 Menus and actions on a node (DM-MENU)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-MENU-01 | Context menu built from the node's declared actions, in 15 fixed categories, with only whitelisted handlers | Built | `ProviderContextMenu.js` |
| DM-MENU-02 | Edit, inspect, drop, create (with child kinds) and tier 2 and 3 operations, disabled with a reason when the version cannot do them | Built | `familyEditorContextActions` |
| DM-MENU-03 | Browse data, open SQL editor, generate SQL, where used, dependencies and dependents | **Built (11 December 2026; not run live)** | Browse (`.browse` action) and Generate SQL (`context_menu.py` `_generate_sql_context_actions`, test `test_sql_surface_host.py`); Dependencies and Dependents tab (`families/table.family.json`, shown by `ProviderObjectEditorHost.jsx`, what the provider reports); **"Where used in designs"** (`design_shortcut: where_used`, `integrations/ddn/designShortcut.js`) is declared in the `tools.json` of every engine; PostgreSQL's declaration was the one missing and is added (`test_postgresql_tools_openers.py`, `test_ui_descriptor_service.py` pass). |
| DM-MENU-04 | Design shortcuts: design from this database, add to diagram, new cube or screen mesh from a table, query datasource for Analytics | Built | `DESIGN_SHORTCUT_TARGETS` |
| DM-MENU-05 | PostgreSQL utilities (backup, restore, import/export, psql, grant wizard, search, maintenance, debugger, schema diff) | Built for PostgreSQL (declared; live not run) | Run through inherited code and the legacy identity bridge. `postgresql/tools.json` declares all nine (`open_inherited_tool`: backup, restore, import_export, psql, grant_wizard, search_objects, maintenance, debugger, schema_diff); Jest `ProviderContextMenu.spec.js`, `test_ui_descriptor_tools.py` |
| DM-MENU-06 | Equivalent utilities for the other five engines | Partial | Per-engine admin workspaces and tools declared in `tools.json`; no other engine uses the inherited tools (none declares `open_inherited_tool`). Native openers counted 6 December 2026 in `tools.json`/`operations.json`: MySQL (physical and instance backups, restores, data archive import, search), MariaDB (physical backups and recovery, data archive import; no search opener), Firebird (backup, gbak and nbackup restore, import, search), SQLite (script dump and import, table export; no search opener), DuckDB (export/import database, copy; no search opener). Live not run |

### 6.4 Object editors (DM-EDIT)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-EDIT-01 | Tabbed family editor from the descriptor, with validation, a SQL tab showing the exact plan, one-click apply, confirmation when the plan warns | Built | `ObjectEditor.jsx`. Inside a module tab the sections are on the icon bar |
| DM-EDIT-02 | Tier 2 and 3 operation dialogs: plan, confirm, receipt, execution host, output | Built | `OperationDialog.jsx` |
| DM-EDIT-03 | Read-only mode and native diff view | Built | |
| DM-EDIT-04 | Bulk plan and apply | Built (back end and front-end component) | `visual_admin_bulk_*`; `Dialogs/ProviderWorkspaceContent.jsx` posts plan and apply; Jest `ProviderWorkspaceContentData.spec.jsx`; the menu path to it was not traced |
| DM-EDIT-05 | Every operation complete (not draft) for the six engines | **Gap (in progress)** | no drafts left: PostgreSQL has 5 blocked and SQLite 10 blocked operations (section 5; PostgreSQL: eight host utilities now run from native Python ports, see section 6.0; SQLite: 90 original-session editor operations closed 4 December 2026, through real native job managers; the blocked ones are in `docs/TEST_ENVIRONMENT_NEEDS.md`); PostgreSQL batches 1 to 3 (every PostgreSQL SQL operation: server, column, extended statistics, parameter and default privileges, indexes, catalog, foreign schema, prepared transactions) closed 3 December 2026 with live PostgreSQL 18.3 round trips. The 15 blocked operations wait only for the test environments registered in `docs/TEST_ENVIRONMENT_NEEDS.md`. **Owner: finish all before 0.4** |

### 6.5 Data Viewer (DM-VIEW; normative in `data_navigator_surfaces.rst`)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-VIEW-01 | Paging, fetch limits, host or server sort and filter, multi-column sort, filter builder, Quick Find, column profile | Built (code and Jest; not run live) | `DataEditSurface.jsx`: Quick Find, Extended Multi-Column Sort, Jump to Row, buffer and page limits, `column_profile` host call shown in the right drawer. The named controls exist; the further find and analyse controls of the visual specification do not (see the list after this table) |
| DM-VIEW-02 | Edit rows: insert, duplicate, delete, set NULL, revert, undo and redo, paste a batch, staged changes with inspectable SQL | Built (code; not run live) | `DataEditSurface.jsx` (undo and redo stacks, duplicate current row, Import Rows to a staged batch, staged SQL drawer); `tibStandardConfig.js` Records group |
| DM-VIEW-03 | Row identity rules (primary key, database key, editable view, insert-only, read-only) | Built (host tests) | Rows are edited only when identified for certain; `tools/tests/test_data_surface_host.py`, `test_data_surface_host_row_sql.py` |
| DM-VIEW-04 | Transactions: auto-commit toggle, commit, rollback | Built (code; not run live) | Transaction group of the standard bar (Auto-commit Toggle, Commit, Rollback, Start Transaction, Prepare 2PC) |
| DM-VIEW-05 | Display modes: grid, single form, mini-forms, hybrid split, hybrid on edit; column order, freeze, hide, formats, templates | Built (code and Jest) | Data Presentation and Columns groups of the standard bar; `RecordDataView.jsx`, `ColumnDisplaySettingsDialog.jsx`; `ColumnDisplayPreferencesAndTemplates.spec.jsx` |
| DM-VIEW-06 | Export (CSV, XLSX, ODS, PDF, JSON, SQL), copy as CSV, TSV, JSON, INSERT, UPDATE; import | Built (code; not run live) | `SurfaceExportDialog.jsx` offers every listed format; the Copy Special menu in `DataEditSurface.jsx` offers TSV, CSV, JSON, SQL INSERT and SQL UPDATE; import is Import Rows (CSV, TSV or JSON into a staged batch). There is no separate import wizard with column mapping |
| DM-VIEW-07 | Engine tools (BLOB editor, spatial, key-value and others) | **Partly built** | `Data*Tools.jsx` exist for Firebird (dedicated BLOB editor, row SQL), MySQL (spatial dialog, row SQL), PostgreSQL, SQLite and DuckDB (row SQL generators and cell inspectors reached from the cell menu). Not built: a key-value tool (no source found), a BLOB editor or spatial view for engines other than Firebird and MySQL respectively, and the Value inspector as a bar control (the value drawer opens only from the cell context menu, "Open in Right Drawer") |

Specification controls not built in the Data Viewer (checked 28 December 2026 by searching the surface sources for each label; the visual specification is `temp-workarea/icon-review/data/full_bars.mjs`, Data viewer): Replace in data (Find has Quick Find only), Count rows, Histogram, JSON tree, Image preview, a Value inspector bar control, and the Import wizard with column mapping. Not looked for, so unknown: Distinct values, Column statistics as a bar control (a column profile exists), Hide and Width controls, Send to Analytics.

### 6.6 SQL Editor (DM-SQL; normative in `data_navigator_surfaces.rst`)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-SQL-01 | Run a statement or script; cancel; explain and explain analyze with an engine plan view; format | Built (code, Jest and host tests; not run live) | `SqlEditorSurface.jsx` (Execute Statement, Execute Script, Cancel, Explain, Explain Analyze, Format SQL via `handleFormatSql`), `SqlPlanGraph.jsx`, `SqlEditorSurface.spec.jsx`, `tools/tests/test_sql_surface_host.py` |
| DM-SQL-02 | Parameters, prepared statements, isolation levels, auto-commit, commit, rollback, prepared-transaction recovery | Built (code and host tests; not run live) | `check_parameters` host call and binding dialog, Prepare Statement, Start Transaction with isolation and access options, Auto-Commit, Commit, Rollback; Recover Prepared Transaction is offered for the PostgreSQL syntax family only (the code checks `syntax_family === 'postgresql'`); MySQL and MariaDB have XA branches instead |
| DM-SQL-03 | Several result sets, fields, messages, filter and export | Built (code; not run live) | Result selection by `select_result` and `active_result_index`; Fields and Messages views (`SQL_SURFACE_VIEWS`); result filters and the shared export dialog. Not built: Compare results and Pin results |
| DM-SQL-04 | History, quick queries, tagged snippets, open and save files | Built | `workspace/query_history.py`, `sql_surface_host.py` |
| DM-SQL-05 | Visual SQL builder (one query model shared with Analytics) | Built | CTE and window-function coverage is Analytics work (`ANALYTICS_MODULE.md` section 8) |
| DM-SQL-06 | SQL notebooks | Built | Six engines (12 December 2026): `workspace/sql_notebooks.py`, format `scratchrobin.sql-notebook@2`, project asset `cdeadmin.sql-notebook.v1`, `cdeadmin_ui/projects/SQLNotebook.jsx`; stored as project assets in the configuration database. Live runs: `tools/cdeadmin_sql_notebook_engines_qualification.py` for SQLite, DuckDB (1.5.2 and 2.0.1), MariaDB 12.2.2, PostgreSQL 18.3, Firebird 5.0.4 network and embedded; MySQL by `cdeadmin_mysql_notebook_qualification.py`. See DM-D24 |
| DM-SQL-07 | Predictive completion and syntax checking for each engine's dialect | Built (profiles) | `nativeCompletion.js`, `language_profiles.json`. 27 profiles (6 December 2026); unit tests per engine (`test_*_completion.py`, `test_*_language.py`, Jest `postgresqlCompletion.spec.js`). Full coverage per `six_engine_completion.rst` PRODUCT-EDIT-01/02 not run |
| DM-SQL-08 | Choosing Run switches a single-panel layout to the results; a split layout stays split | Built | By design, owner 2026-12-03 |

Specification controls not built in the SQL Editor (checked 28 December 2026 by searching the surface sources for each label): Compare results, Pin results, Index advice, Join builder. Present although outside these requirement rows: Replace and Go to Line (editor commands in the Edit menu) and a result chart panel (`SqlResultChartPanel.jsx`). Not looked for, so unknown: Slow queries, Share query, Format for report. The Built states above describe the requirement text only; none was run against a live engine in this review.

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
| DM-MON-04 | Persistent history | **Built (11 December 2026)** | The archive (`workspace/monitoring_history.py`) now defaults to a local Firebird file, `monitoring_history.fdb` beside the design store (`workspace/monitoring_history_local.py`, own file because the volume is high; `CDEADMIN_MONITORING_HISTORY_PATH` moves it). `config.py` enables it by default; a policy still opts in with `history_enabled`. ScratchBird remains an optional destination, untested by owner direction. Tested against a real file (`test_monitoring_history_local.py`: write, roll up, read, page, prune, reopen after restart, 6 passed; `test_monitoring_history.py` 9 passed). User-facing text no longer says ScratchBird. |
| DM-MON-05 | A viewer for every engine's dashboard | **Built (declarations and routing tests, 11 December 2026; not run live)** | SQLite and DuckDB now declare `relational_monitoring`, as Firebird, MySQL and MariaDB do. A PostgreSQL registration does not use `ProviderDashboard`: it keeps the inherited dashboard and its menu openers, so the earlier "No dashboard is configured" note did not apply to it |
| DM-MON-06 | Alerting on a metric or a dropped connection | **Built (11 December 2026; Python tests live, front end by Jest)** | Dropped-connection alert (DM-CONN-07). **Metric alerts for every engine whose collector reports something to alert on:** one neutral rule engine (`workspace/metric_alerts.py`) with a per-engine catalog of the values that collector already puts in its sample (`workspace/alert_catalogs.py`; MySQL in `mysql_alerts.py`): MariaDB 7 metrics, PostgreSQL 6, Firebird 6, SQLite 3, DuckDB 3, MySQL 11. A value that is missing, denied or from a counter reset is *unavailable*, never zero. The rule editor (`Dialogs/AlertRules.jsx`) appears in each engine's *Configure monitoring collection* tab when the host returns a catalog; no engine check in the UI. Tests: `test_metric_alerts.py` (15, including real samples from live PostgreSQL 18.3, MariaDB 12.2.2, Firebird and SQLite/DuckDB files), `test_mysql_alerts.py` (28), Jest `MySQLAlerts.spec.jsx`. Policy field renamed `mysql_alert_rules` to `alert_rules`. SQLite and DuckDB offer only storage metrics. Not run: delivery of a real notification on the new engines. |
| DM-MON-07 | A summary of every monitored connection for the user dashboard | **Built (unit tests, 11 December 2026; not run live)** | `user_dashboard/health.py` reads what the collectors already hold (`MonitoringHost.observed`), one row per collection switched on: status, with "reporting" only when the collector's own probe completed, and the number of findings as the headline measure. Locked mode shows counts and no names The band's new strings are English only (acceptance item 8 needs all fifteen locales). |

### 6.9 Maintenance, data movement and test data (DM-OPS)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-OPS-01 | Backup and restore, **all native, over the engine's own protocol or library, with no host tools** (owner, 2026-12-03: PostgreSQL is native too): PostgreSQL (the existing host-tool path is retired for backup and restore when the native path is qualified; reach **verify**), MySQL and MariaDB native; SQLite online backup; Firebird local backup and restore | Built (back end) except PostgreSQL native | DuckDB: `export_database` and `import_database` operations complete (`duckdb/operations.json`; `providers/duckdb/sql_dump.py`, `database_copy.py`); live not run. PostgreSQL: pg_dump is not ported; backup runs as supervised host jobs (`postgresql-logical-tools`) |
| DM-OPS-02 | Import and export per engine, including SBN-based transfer between database targets | Built (back end) | `workspace/transfer.py`, `*_data_import.py` |
| DM-OPS-03 | Test-data generation | **Built (code, 6 December 2026)** | Back end for PostgreSQL, MySQL, MariaDB, SQLite, DuckDB (`workspace/*_test_data.py`); openers declared for all six engines, front ends `NativeTestDataRecipeView.jsx`, `FirebirdTestData.jsx`; the surface is Data Developer's (decision 4). Live not run |
| DM-OPS-04 | Maintenance operations (analyze, vacuum, check and others) | Built | Through operation dialogs; the draft operations are DM-EDIT-05 |
| DM-OPS-05 | Native operation record: events, evidence, idempotency keys, provider audit | Built | `cdeadmin/operations/` |
| DM-OPS-06 | Record each backup and each restore drill (when, by whom, result, which database) so the Project Manager can show "backup and restore proof" (`PM-SYS-02`) | **Partial (11 December 2026; unit tests; one real SQLite backup recorded through the apply method)** | `estate/records.py`, table `backup_record` in `work.fdb`. Applying an operation declared with `records` in `operations.json` (backup and restore of MySQL, MariaDB, Firebird, SQLite, DuckDB) keeps a row: passed, failed only when the server refused, otherwise unknown (a long job is unknown). A person can add a backup or restore test made elsewhere, shown as not verified. Shown in the Versions and Backups tool (Applications menu, Data Navigator). It differs from mock-up 19: one list, with no Versions / Backups / Restore tests groups, no Export and no right drawer; its new strings are English only. **"Test restore" (DM-D20), built 11 December 2026 for SQLite and DuckDB only:** restores the backup file (SQLite) or export directory (DuckDB) into a throwaway database and compares objects and per-table row counts with the database as it is now; passed only when all match, so a database changed since the backup shows as failed with the differences. The throwaway DuckDB database can read only the export (a tampered export that writes elsewhere is refused; tested). `providers/restore_compare.py`, `sqlite/backup.py`, `duckdb/restore_test.py`; tested on real files, not run through the application. **Firebird, network and embedded, built and run live 11 December 2026:** a Test restore operation (`providers/firebird/restore_test.py`, `operations.json` `test_restore`, SR-F-031153, typed-name confirmation) takes a backup file and a scratch database filename, restores with CREATE only (an existing scratch file is refused before anything runs and is never dropped), compares user objects (tables, views, procedures, functions, packages, triggers, generators, exceptions, domains) and per-table row counts with the database as it is now, and always drops the scratch database; a scratch file that cannot be dropped is reported with its path and the test then cannot pass. The review shows the scratch name, the restore and the drop. A restore that matched is recorded passed; one that differs (a row added since the backup, tested) is recorded failed. Embedded runs the engine's own reviewed local restore and removes the scratch file it made only if it is still that same file. Tests: `test_firebird_test_restore_live.py` (network, live server), `test_firebird_test_restore_embedded.py`; the embedded receipt and contracts were regenerated. **Not built:** MariaDB and MySQL, because their logical backup runs external tools that are not on this host (no `mariadb-dump`, no `mysqlsh`; the MariaDB path also requires the exact 12.2.2 release) and the MariaDB dump carries its own `DROP/CREATE DATABASE` and `USE` lines, so replaying it into a scratch schema could drop the live database: owner decision needed. PostgreSQL: no native backup or restore exists to test; building one needs the owner's yes. The Firebird comparison does not cover indexes, generator values, grants or stored data beyond row counts. **Not done:** backups made by PostgreSQL host-tool jobs, MySQL instance backup jobs, the MariaDB physical workspace and the SQLite SQL dump exchange are not recorded |

### 6.10 Security Manager (DM-SEC)

| ID | Capability | State | Where / note |
| --- | --- | --- | --- |
| DM-SEC-01 | Principals, role membership and object grants with plan, review and apply; passwords redacted in previews | Built | `workspace/security_authority.py` |
| DM-SEC-02 | MariaDB security descriptor | **Built; `complete` (11 December 2026)** | `ui_descriptors/mariadb/security.json`: accounts and roles listed apart, membership, grants at five scopes, and `privilege` and `role` grant and revoke declared in `operations.json` (SR-F registered) for users and roles at global, database, table, function and procedure scope, with the admin option and grant option. Verified live against MariaDB 12.2.2: `test_mariadb_privilege_operations_live.py` (8 cases, including hostile input) and `test_ui_descriptor_security_mariadb_live.py` (7 cases). **Clicked through in a browser on 11 December 2026:** the table Security tab lists grants; the grant dialog previewed `GRANT SELECT ON cdeadmin_demo.assets TO 'sr_user_...'@'%'` and ran it; the grant appeared; the row's Revoke previewed and ran the matching `REVOKE`; the table then showed no grants. Both `status` fields are `complete`, so the older security endpoint is off for MariaDB. **Not done:** column and package scopes; a Membership tab on the MariaDB account form (MySQL has one; the legacy manager had role membership); the provider round trip in `test_ui_descriptor_operations_mariadb.py` needs the rebuilt ScratchBird Studio MariaDB connector and was not run. |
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
| Complete the draft operations (PostgreSQL 40, SQLite 113; none draft on 6 December 2026, 15 blocked on the environments in `docs/TEST_ENVIRONMENT_NEEDS.md`) | DM-EDIT-05 |
| A dashboard viewer for every engine, or an honest "no dashboard" per engine (6 December 2026: viewers for Firebird, MySQL, MariaDB; PostgreSQL, SQLite, DuckDB declare none) | DM-MON-05 |
| Persistent metric history (built 11 December 2026, local Firebird file) | DM-MON-04 |
| Connection state service, events and alerts (6 December 2026: DM-CONN-06, 07 built; DM-MON-07 built 11 December 2026; DM-MON-06 metric alerts exist for MySQL only) | DM-CONN-06, 07; DM-MON-06, 07 |
| Recents and favourites in the tree | DM-CONN-08 |
| MariaDB security descriptor | DM-SEC-02 |
| Confirm reach of backup, restore, import and export for each engine; DuckDB backup and restore | DM-MENU-06, DM-OPS-01 |
| Per-database backup and restore-drill history | DM-OPS-06 |
| A front-end surface for test data (6 December 2026: openers and front ends exist for all six engines; ownership is Data Developer) | DM-OPS-03 |
| Live check of every row marked **verify** | all |
| The remaining inherited-code dependencies for PostgreSQL utilities | DM-MENU-05 |

## 11. Decisions answered, 2026-12-03

1. **Draft operations: finish them all before 0.4** (PostgreSQL 40, SQLite 113; now no drafts: PostgreSQL 5 blocked, SQLite 10 blocked). Where an operation proves not viable for an engine, the limit and the reason are stated; nothing is dropped silently.
2. **Dashboards:** every supported engine gets a viewer, or a plain statement that it has none and why.
3. **Recents and favourites:** favourites in the Data Explorer tree; recents on the user dashboard.
4. **Test data** lives in Data Developer (`docs/DATA_DEVELOPER.md` DD-TD).
5. **Notebooks** stay in this module's SQL Editor; Project Manager links runbooks to them.
6. **Inherited PostgreSQL utilities:** kept through the identity bridge for 0.4; replaced afterwards.
7. **Metric history:** one shared local store with rollups, used by the database dashboards and Health Reporter (`docs/HEALTH_REPORTER.md` HR-D8). It is the **standalone** store: Studio works without the ScratchBird Engine (`docs/SCRATCHBIRD_SUPPORT.md` SB-D8), and the stores move to the ScratchBird Engine's bundled embedded engine later.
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
| DM-ADM-01 | **Sessions and locks:** list sessions with state, current statement, duration, client and the **blocking chain**; a measure the engine does not report is shown as *not reported* | Per engine; start with PostgreSQL and extend. 6 December 2026: PostgreSQL screen built (`PostgresqlActivityLocksWorkspace.jsx`, blocking PIDs; Jest test; live test not run); other engines not found as a sessions screen **11 December 2026 (read from `capabilities.json` and the forms; not run):** MySQL, MariaDB (and Dolt, TiDB, CockroachDB, YugabyteDB) declare a `session` kind in the tree with an inspect form; MariaDB also declares `lock` and `lock-wait`. So a session is listed as a tree object, not on a Sessions screen. **Built 11 December 2026 (owner choice: tree objects, no dedicated screen):** a MariaDB or MySQL session's form now shows "Waiting for session" and "Blocking session" read from the engine's InnoDB lock waits (MariaDB also shows State and Seconds in this state). Tested live on MariaDB 12.2.2 with a real lock wait (`test_mariadb_session_blocking.py`, 6 runs); MySQL 9.7 is tested the same way (`test_mysql_session_blocking.py`, 3 runs). **PostgreSQL, 11 December 2026:** the existing Sessions and locks screen already shows blocking PIDs; the server catalog export (`server_catalog.py`, `sessions`) now also carries `blocked_by` and `blocking` for each session, tested live on PostgreSQL 18.3 (`test_postgresql_session_blocking.py`, 3 runs). The older screen test `test_postgresql_gui_parity.py` could not run here (its fixture errored). **Not built:** the state filters, the blocking-chain summary box and the side panel of mock-up 13 (a dedicated screen was declined); Dolt, TiDB, Vitess and the other engines were not touched; **Firebird (network attachments), built 11 December 2026:** a new `attachment` object under Monitoring lists each attachment from `MON$ATTACHMENTS` with its user, client, state and running statement from `MON$STATEMENTS`; Firebird does not report which attachment holds a lock, so "Waiting for session" says so instead of guessing. Not built for the embedded Firebird provider; SQLite and DuckDB have no server sessions, so nothing is offered. |
| DM-ADM-02 | **End a session** and **cancel a query** as reviewed operations: a stated consequence, an explicit acknowledgement, the plan on the SQL tab, and an unknown outcome shown as unknown | Permission-gated. 6 December 2026: PostgreSQL fenced cancel/terminate review then confirm (same screen); MySQL and MariaDB `terminate_query` and `terminate_connection` operations; plan on the SQL tab not checked. `dm.session.*` permissions are still Proposed (`PERMISSION_REGISTER.md`) **11 December 2026:** MySQL and MariaDB `terminate_query` / `terminate_connection` are declared on the `session` kind and have round-trip tests (`test_ui_descriptor_operations_mariadb.py`, `test_mysql_server_operations.py`; not re-run today). **Firebird, built 11 December 2026:** "Cancel statement" (`DELETE FROM MON$STATEMENTS`) and "End attachment" (`DELETE FROM MON$ATTACHMENTS`), each a typed-name review with the plan shown; the attachment ScratchBird Studio itself uses and system attachments are refused. Tested live on Firebird 5.0.4 (`test_firebird_attachments_live.py`): a running statement was listed, cancelled with the attachment left connected and usable, then the attachment was ended and its next use failed. |
| DM-ADM-03 | **Server status** (version, uptime, connections, key settings) on the same administration tab | **Built and live-verified for the five server-process engines (11 December 2026).** Owner decision 11 December 2026: a read-only status block is allowed. One read-only `server-status` resource per server, inspect only, declared in `capabilities.json`, `navigator.json` and `forms/server-status.form.json` (SR-F-031149 MariaDB, 031150 MySQL, 031151 PostgreSQL, 031152 Firebird), read on the user's own connection (not from collector samples) and shown in the Administration / Activity / Monitoring group beside sessions. A value the engine does not report, or will not show this role, is empty or says so, never zero; `observed_at` marks the single reading (it does not refresh). **MariaDB, MySQL:** version, uptime, threads, connection limit and peak, connection and abort counts, statements, slow statements, character set, binary logging (`test_server_status_mysql_family_live.py`). **PostgreSQL:** version, start time, uptime, connections, limit, reserved connections, in-recovery, checksums, WAL level, encoding; active sessions only for a superuser or `pg_read_all_stats` member, otherwise empty (`test_server_status_postgresql_live.py`, run as superuser and as an ordinary role; listed through the server-scope kinds of the provider tree opt-in). **Firebird (network and embedded):** engine version, attachments, running statements, ODS, page size, pages, sweep interval, transaction counters; uptime says it is not reported by Firebird (`test_server_status_firebird_live.py`; embedded receipt and contracts regenerated and the embedded gate now asserts the status block is offered and attachments are not). **SQLite, DuckDB:** not applicable (no server process); file-level status is the database dashboard. Not run in a browser. Post-alpha engines (Dolt, TiDB and the others) are not gaps. |
| DM-ADM-04 | The set of operations each engine offers is **declared in its descriptor**; an operation an engine cannot do is not offered | Never lowest common denominator |
| DM-VER-01 | **Version currency:** a read-only estate list of each connection's engine version, the vendor's support state and an advice line; **no upgrade planning**; a version with no support entry shows *unknown* | Source decided by DM-D19. **Run live 11 December 2026 against the demo servers (`test_version_currency_live.py`): MariaDB 12.2.2, MySQL 9.7.0, PostgreSQL 18.3 (supported to 2030-11-14), Firebird 5.0.4, SQLite 3.53.0 and DuckDB 1.5.2 (ending, 2027-03-01) report the version the list stores; an open inherited PostgreSQL connection now shows the version it reports, a closed one stays not verified; admission now follows the project's support (DM-D22), so MySQL 8.4, MariaDB 10.11 to 12.3, Firebird 3 and 4 and DuckDB 2.0 are admitted and shown with their support state, while MySQL 8.0, MariaDB 10.6 and DuckDB 1.4 are refused.** **Partial:** Versions and Backups tool (a Data Navigator application) lists the signed-in user's connections with verified version and support state from `estate/support.py` (inherited PostgreSQL registrations are listed with the version not verified) (dates as published, read 11 December 2026). Firebird and the MySQL LTS series show supported with no date (the project states none); SQLite shows unknown; MariaDB 12.0 to 12.2 show their exception date. Not done: the Home "support ending" item |

## 11c. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

| ID | Decision |
| --- | --- |
| DM-D16 | **The dropped-connection alert** (DM-MON-06, GAP-DEM-06) shows the connection name, engine, environment tag, the time it dropped, the last error text and an "as of" time. It raises a **warning** item on the attention feed, **critical** when the connection is tagged Production, and **clears itself** when the connection returns. It is the first producer for the connection-state service (F2) and the attention feed (F1). |
| DM-D17 | **Registration fields** (DM-CONN-01, 05; GAP-DEM-05): name, engine, address (host and port, or a file), credential reference (stored or prompted), environment tag from the fixed set (decision 15), favourite flag, and ordered fallback addresses. An engine descriptor adds only its own extras. |
| DM-D18 | **Environments page** (DM-ENV-01, from GAP-DD-01): the promotion path is set on one **Environments** page in this module. Default order: Development, Staging, Production; Personal and Analysis sit outside the path. Data Developer shows the path read-only. 6 December 2026: the tag itself is built (`endpoints/environment_tags.py`). **11 December 2026: the page is built.** An Environments tool (`EnvironmentsSurface.jsx`, `GET/PUT/DELETE /cdeadmin/environments`, `estate/environments.py`) holds each user's ordered path in `work.fdb` (table `environment_path`); the default is Development, Staging, Production and applies until the user saves one. Personal and Analysis cannot be put on the path; any other tag, including a typed one, may be on it or off it, at most 8 steps. The page shows each environment's connections, the ones outside the path, and the connections with no tag; it changes only the order, never a connection's tag, and the Production confirmation still follows the Production tag (DM-D16), not its position. Data Developer's home shows the path read-only, or says it could not be read (never a default in its place). Tests: `test_environment_path.py`, `EnvironmentsSurface.spec.jsx`, `DataDeveloperFrame.spec.jsx`. **Not done:** the page has no mockup (none exists) and has not been looked at by the owner; Data Developer's per-environment state (the Environments status page) stays planned; nothing uses the path's order yet beyond display. |

## 11d. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **DM-D19 Support dates** (GAP-DEM-02). Keep a small table of vendor support end dates inside the product, maintained by the Studio project and refreshed with each release; a version with no entry shows "unknown" (DM-VER-01), and the Home "support ending" item reads the same table. **Amended by DM-D22 (11 December 2026):** the same table now also decides which versions are admitted, and a series the project lists as maintained without a date shows *supported* with no date.
* **DM-D22 Version admission follows the project's support** (owner direction, 11 December 2026; extends the 8 November 2026 PostgreSQL decision). A server version is admitted when the engine's own project still supports it and refused when the project has stopped: Firebird 3.0, 4.0 and 5.0 (2.5 and older discontinued; 6.0 is in development, not admitted); MySQL 8.4 LTS and 9.7 LTS (8.0 is under Sustaining Support only, 9.0 to 9.6 are superseded); MariaDB 10.11, 11.4, 11.8, 12.3 and 13.x (10.6 ended 6 July 2026), with 12.0 to 12.2 admitted by **owner exception to 28 May 2027**, one year after 12.3 reached GA; DuckDB 1.5 (to March 2027) and 2.0 (1.4 ended 17 November 2026); PostgreSQL keeps its own table. **SQLite keeps the declared 3.35.0 floor** (owner direction 29 October 2026) because its project states no support window. The table is `providers/version_policy.py`, read from the projects' own pages on 11 December 2026 and refreshed with each release, never fetched at run time; a series newer than the table is refused until the table is updated, and a series leaves admission the day after its end date. Admission only widens who may connect: the dialect, metrics and template contracts stay pinned to the tested version (Firebird 5.0.4, MySQL 9.7.0, MariaDB 12.2.2, DuckDB 1.5.2), a version without its own qualification reports `untested_in_range`, and a feature a version lacks is gated per feature (the Firebird catalog reader reads a column that version lacks as NULL and records a missing section as not in that version). Live evidence: `test_older_versions_live.py` ran MySQL 8.4.13, MariaDB 10.11.20, 11.4.14, 11.8.9 and 12.3.4 and Firebird 3.0.14 and 4.0.7 through the provider's identity and listing path. **DuckDB 2.0 is qualified:** see DM-D23. **Open:** MariaDB 13.0 (ends Q4 2026) and 13.1 (no end date read) rest on one summarised read of the Foundation's page; Firebird 3 and 4 and the MySQL and MariaDB older series were run for identity and listing only, not for every operation.
* **DM-D20 Test restore and backup history** (GAP-DEM-03). Record each backup and each restore test as a row (database, when, who, result passed, failed or unknown); define "Test restore" as a restore into a scratch database followed by a comparison of object counts and per-table row counts with the source, passed only when all match; a backup made elsewhere is recorded by a person as "made outside Studio, not verified".
* **DM-D21 Backup and restore per engine** (GAP-DEM-04). Reword DM-OPS-01 to say PostgreSQL backup and restore are native (decision 11); for DuckDB use a checkpointed database-file copy, for embedded Firebird the native service backup and restore through the client library, and where one is not viable show the limit and the reason (DD-D9 principle).
* **DM-D23 DuckDB reference version** (owner direction, 12 December 2026). DuckDB 2.0.1 is the reference version, with the dialect and metrics contracts (`duckdb_dialect_2_0_1.json`, `duckdb_metrics_2_0_1.json`) built from it and live evidence under `temp-workarea/duckdb-qualification-2.0.1/`. DuckDB 1.5.2 stays a tested version: its contracts remain, its tests stay mandatory, and its support runs to 1 March 2027. Every DuckDB test passes on both versions. Version-specific behaviour is gated on the running library through `providers/duckdb/versions.py`, which lists the tracked versions; a version outside that list still fails closed. **The shipped wheel stays `duckdb==1.5.2`** until the owner says to move it, so files Studio creates under 2.x pass `STORAGE_VERSION 'v1.5.0'` (header 68) and stay openable by 1.5.2. Real 2.0 differences are recorded in the tests: a failed secret statement aborts the caller's transaction; `CREATE OR REPLACE` of a used sequence or type is refused; the `s3_*` credential settings are gone; `PRAGMA` names resolve at execution; stored view SQL drops the catalog qualifier; `EXPORT DATABASE` refuses self-referencing foreign keys; `UPDATE EXTENSIONS` has no Python statement type. The 2.0.1 source archive has no donor release packet, so the evidence records "local source archive only".
* **DM-D24 SQL notebooks for the six engines** (owner direction, 12 December 2026). A notebook is a project asset: ordered note and SQL cells, each SQL cell bound to one engine, with optionally retained results. Format `scratchrobin.sql-notebook@2` allows PostgreSQL, MySQL, MariaDB, Firebird (network and embedded share one engine id), SQLite and DuckDB; `@1` (MySQL only) is still read and becomes `@2` on its next save. One engine per notebook. Saving, opening, importing and sharing never run provider work; a cell runs only when asked, in the editor's own session. Results stay temporary until a reviewed page of at most 100 rows and 128 columns is retained per column as value, redacted or omitted; exports drop the connection binding. Credential patterns now also cover PostgreSQL and Firebird `PASSWORD '...'`, MariaDB `IDENTIFIED VIA`/`PASSWORD(...)` and DuckDB `CREATE SECRET`. The editor offers the notebook only for these six engines (`notebookEngine`). **A bug found and fixed:** a retained snapshot read rows by column name, but SQLite and DuckDB key rows by position, so it kept nulls; it now reads by column key. Live evidence (`tools/cdeadmin_sql_notebook_engines_qualification.py`, through the running application): SQLite 3.53.0, DuckDB 1.5.2 and 2.0.1, MariaDB 12.2.2, PostgreSQL 18.3 (through the preserved inherited Connect, database target `postgresql-database:<oid>`), and Firebird 5.0.4 network and embedded; exact values checked were unsigned 64-bit, HUGEINT, NUMERIC(30,0) and INT128. The MySQL run from earlier work stands. Not run: PostgreSQL, MariaDB and Firebird older series, and the browser desktop gate for the new engines. The runbook link to a notebook cell belongs to Project Manager's own specification.
* **DM-D22 MariaDB security descriptor** (GAP-DEM-08). Write the MariaDB `security.json` descriptor in the Data & Engine Manager phase of the work order, using the MySQL grid with MariaDB privilege columns (roles, grants, authentication plugin).

## 11e. The connection state service (built 3 December 2026)

`web/pgadmin/cdeadmin/connection_state/` (foundation F2); tests `tools/tests/test_connection_state.py`.

* **States** of one connection: `not_connected`, `connected`, `dropped` (with whether Studio is reconnecting), `failed` (a connect attempt failed) and `needs_verification`. The state is live and not stored; a restart starts each connection from its verification state.
* **Events others report** (`verified`, `verification_lost`, `verification_failed`, `opened`, `closed`, `dropped`, `reconnecting`, `recovered`, `gave_up`, `failed`); an event that changes nothing returns nothing, and verifying a live connection ends nothing.
* **The summary** for the Connections tile: defined, connected, dropped, failed, not connected and needs-verification counts, engines in use, how many need attention, and the same counts by engine, with an "as of" time; a user sees their own connections and any that have no owner.
* **Change events** with a sequence number, delivered to subscribers and kept (the last 1000) so a late listener can ask for what it missed.
* **The attention item** (DM-D16): one item per dropped or failed connection with a stable id, carrying the name, engine, environment tag, the time it dropped (kept while it stays down), the last error (one line, 500 characters), an "as of" time and its severity: **warning, or critical when the connection is tagged Production**. It is raised, updated (for example when Studio gives up reconnecting, or the tag changes) and **cleared** when the connection returns, is verified, or is removed.
* **The journal:** `journal_listener` writes opened, closed, dropped, recovered and failed changes into the user's activity journal; changes with no owner are not journaled.
* **The first producer** is verification: every change to an endpoint's verification state reports through `EndpointService._record_verification` (never raising).

**Not wired yet (as of 3 December 2026; superseded 6 December 2026: the session layer reports through `data_studio/studio.py` `_report_session`, the attention feed is `user_dashboard/attention.py`, the route is `/cdeadmin/user_dashboard/summary` and the tile is built; the "Tray" is `user_dashboard/alerts.py` with the Electron `attentionTray.js`):** the session layer (opened, closed, dropped, recovered, reconnecting, gave up), which owns the sessions; a route that returns the summary and the items; the attention feed and tray that raise the items (F1); and the Connections tile.

## 12. Implementation plan (proposed)

Each phase is reviewed by the owner before the next starts, as for Analytics.

1. **Verify.** Live check every **verify** row; record results here. No code changes.
2. **Connection state.** The summary service, the state event stream and the attention items (DM-CONN-06, 07), with the user dashboard's first tiles.
3. **Operations.** Close the draft operations per engine, starting with the engine the owner names first; add the MariaDB security descriptor.
4. **Metrics.** Viewers or honest "none" per engine; history persistence; the health read model and alerts (DM-MON-04 to 07).
5. **Reach.** Backup, restore, import, export and test data reachable from each engine's menu.
6. **Acceptance.** Run section 9 for each of the six engines and record the evidence.

## Visual specification (27 December 2026)

Every work area of Data & Engine Manager, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/data-engine-manager.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `data-engine-manager.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.
