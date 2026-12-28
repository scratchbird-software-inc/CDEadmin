# Data Developer module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 6 December 2026 (section 3 refreshed against the code; sections 1, 2, 4 to 14 are owner decisions and proposals and were not changed), for Alpha 0.4 (in preparation, not yet released). This is a new specification, written 3 December 2026.*

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"data import and export, database Git support, schema diff, screen mesh designer, data migration, CDC developer, replication."*
Refined in the planning session of 2026-12-03 around the developer's loop: **capture a database's structure in Git, compare it, plan and deploy a reviewed change, move data, and stream changes.**

## Module assembled, 7 December 2026

Data Developer is now **one module** (`web/pgadmin/static/js/cdeadmin_ui/modules/data_developer/`) built to the Home design and the module pattern (`docs/UI_PATTERNS.md`), not a Home page beside separate tools. Nothing here connects a feature that was not connected: the module shows what exists, what is planned and why.

* **Home (first tab, always there):** needs action, finished, connections open, unknown figures for what has no source (pipelines, capture flows, drift), how to start, environments (planned), open connections and what is still planned; customisable (hide, reorder, reset).
* **Streams board (left drawer, `DeveloperStreams.jsx`, route `GET /cdeadmin/data_developer/streams`):** the person's own data-moving work grouped Needs action, Running and Idle, read from their own activity journal only (it records when a run ends, so Running says nothing is recorded as running yet; an unknown outcome needs action and is never shown as done, DD-D17). Below it the list of surfaces, the unbuilt ones marked PLANNED.
* **Surfaces:** Test data and Masked copy (built) are tabs; the others open a **status page** (`statusPages.js`: Source control, Compare, Deploy, Migrations, Move data, Pipelines, Change capture, Replication, Environments), each with its DD ids, an honest state, what exists and what it waits on; the five existing frameworks (Schema Compare, Pipelines, Change capture, Replication, Migration) are offered by name from their page, labelled as having screens and no engine adapter.
* **Right drawer (`DeveloperRightDrawer.jsx`, `limits.js`):** the limits table of section 10 as data: every feature for the selected connection's engine (or another chosen), supported, limited, not viable or to establish, each with its reason; snapshot cells follow DD-D19 and replication for SQLite and DuckDB is "not viable" with the reason (DD-D9).
* **Icon bar and menus (`dataDeveloperTib.js`):** Home (Compare, Move data, Test data, Customise groups; planned controls disabled with their reason), the open surface's tab, View. Menus are Data and View: a menu appears only when it has an item that works, so Source, Compare and Deploy arrive with their surfaces.
* **Tests:** Jest `DataDeveloperFrame.spec.jsx` (13) and `MaskedCopy.spec.jsx`; Python `tools/tests/test_data_developer_streams.py` (3).

### What still needs to be finished (the unified list)

Built and reachable: test data (the engine's own dialog), masked copy (seven rules, deterministic, verification report; six engines), the Streams board over the journal, the limits table as data.

| Area | Requirement ids | State | What it needs | Waits on |
| --- | --- | --- | --- | --- |
| Source control | DD-GIT-01, 06, 07, 08, DD-D27 | **Partly (27 December 2026): structure files, local Git, push and pull, and the conflict screen built** | Branch-to-environment (DD-GIT-08), the project's repository | Nothing external for push and pull; the project's repository waits on the Project Manager |
| Compare | DD-CMP-01 to 05 | Partly (live to live connected, 2026-12-10; live to files at object level, rename proposals with a mapping review, and files to files with a plan between two states, 2026-12-27) | Live-to-files and files-to-files; Mapping Review; statements for changed objects; dependency order; export a plan as a migration | Structure as files |
| Deploy | DD-DEP-01 to 07, DD-D4, D12 to D16, D19 | **Partly (27 December 2026): run, three safeguards, receipts and unknown outcomes built; window check, reverse plan, promotion not** | The deploy sequence with drift check, structure snapshot (and file copy), window check, receipts, unknown outcomes, reverse plan, production confirmation | Compare; Environments; Project Manager calendar |
| Migrations | DD-GIT-03 to 05, DD-D23 | **Partly (27 December 2026): the generator, numbered scripts, running them, the applied record in the target and Robin's mirror, and drift between them built; orderingng by real dependencies not** | Generator, numbered scripts, the applied-migration record mirrored in Robin, drift | Structure as files |
| Move data | DD-IO-01 to 05 | Partly (import, export and transfer built 27 December 2026, each in part) | One wizard over the per-engine back ends (XLSX and ODS reading now exists), transfer with a conversion table, chunked resumable transfers (built in part, 27 December 2026) | None |
| Pipelines | DD-ETL, DD-D25 | Partly (27 December 2026) | A runner, adapters, run records, lineage and a schedule on delegated credentials are built; alerts are not | None |
| Change capture | DD-CDC, DD-D24 | Partly (discovery connected 2026-12-10; snapshot-comparison capture 2026-12-27; scheduled passes 2026-12-28) | A capture runner connecting the existing back ends; Firebird (triggers or log) and DuckDB (polling); sinks; schema-change prompt | None |
| Replication | DD-REP, DD-D20 | Partly (history, conflicts and failover plan 2026-12-27; scheduled observations 2026-12-28) | Lag history and events; conflicts the engine reports; failover as a plan | None |
| Environments | DD-ENV, DD-D21 | Not built | Tags and the promotion path, set on the Environments page of Data & Engine Manager (also not built) | Data & Engine Manager |
| Streams board | DD-D17 | Partly | Running state needs a runner that records a start; pipelines, flows, deploys and replication links join the board when they exist | The runners above |
| Limits table | DD-LIM, DD-D23 | Partly | The `?` cells need live checks per engine (structure files, drift check, migration record, ETL, replication conflicts) | The features themselves |
| Browser acceptance | section 12 | Not done | A run against the mockups, light and dark, 1024 pixels, fifteen locales; the Screen Mesh designer waits for the DDN team (DD-D10) | A DDN-gated frontend build |

## Refresh, 6 December 2026

Checked against the code on 6 December 2026. Evidence is in the section 3 rows. Section 3 only; requirement rows (DD-*), decisions and acceptance text are not changed and no DD-* row has a state column to update (the module is still a draft; nothing in sections 6 to 12 is implemented as the module).

Changed (section 3 rows):

* Front-end modules row: "no engine adapters found: verify" -> **confirmed**: modules are registered, listed in the Data Developer module and openable, but no production code registers an adapter; with none, the services return `capability_missing` or the "No ... adapter response is registered." placeholder (evidence in the row).
* Comparison options row: Built (front end) -> adds reachable and tested, not connected to an engine.
* Back-end catalogue comparison and schema plan/apply: "verify" -> resolved; the named `<engine>_catalog_compare` files do not exist (comparison is the `compare=True` service path), plan/apply files exist for six engines, reachable only through engine dialogs, not the Schema Comparison module.
* Transfer: stale claim corrected: `workspace/transfer.py` is the tool-instance move protocol, not database transfer.
* Test data: "no front-end surface" -> a per-engine dialog exists and is reachable from each engine's tools menu; still not in Data Developer (built 7 December 2026 at the owner's direction: the Test data tab of the Data Developer module lists the connected databases and opens the engine's own dialog, named by its `tools.json` through `POST /cdeadmin/data_developer/test_data_tool`, so no new dialog and no engine named in the screen; this is the connection picker `docs/en_US/ui_unified_design.rst` rules 1 and 6 discourage, kept to one launcher); the masked copy is built (DD-TD-03).
* Replication, CDC, Git, ETL, report scheduler rows: evidence added; Git, CDC and ETL conclusions unchanged (no database-in-Git, CDC module unconnected, no ETL runner).

Checked, could not decide: `sql_dump` named in the transfer row was not found under that name (unverified 2026-12-06: searched `web/pgadmin/cdeadmin/workspace`); live behaviour of any back end was not run (reading only, as the section title says); Firebird and DuckDB CDC code was searched for and not found, which matches section 9.3 (proposed methods).

### Second pass, 6 December 2026

Reading only; no tests run in this pass. No row state or requirement text changed other than the `sql_dump` text in the section 3 transfer row.

* DD-GIT (section 6) and the section 3 Git row, exact provision. (1) **Design records:** `design_store/service.py` `link_git`, `export_to_git` (writes the design's DDN text to a linked path in a worktree, optional `git add` and commit with the design id, version and DDN hash in the message), `import_from_git` and `check_git_drift` (DDN file versus stored version); routes in `design_store/routes.py`; reachable from the ERD designer's Git Sync dialog (`ERDDesignerSurface.jsx` `runGitAction`); test `test_asset_blob_cap_git_sync_dependencies_deployments_and_fts` (create, export with commit, clean drift, edit in Git, drift, import). This is **DDN design text in Git, not database structure as SQL files**. (2) **BI jobs:** `bi_jobs/git_store.py` and `bi_jobs/service.py` with per-scope Git settings, status-change commit, remote clone, pull and push, credential from the encrypted store reaching Git only through the command environment, hooks of a cloned repository never run; tests `test_bi_git_store.py`, `test_bi_git_remote.py`, `test_bi_job_service.py`. This covers DD-GIT-06 and DD-GIT-07 **for job files only**, in the Analytics module, not in Data Developer. Local commit and push and pull exist for those two stores; branch, switch, tag and conflict display (DD-GIT-06, DD-D27) were not looked for in a Data Developer surface and no such surface exists. DD-GIT-01 to 05, 08 and 09: nothing found (no structure export, migration generator, applied-migration record or drift against files). Statuses therefore unchanged: the module is still a draft and no DD row is built as the module's feature.
* DD-LIM (section 10): the cells "S (back end)" and "S" mean back-end code, as the paragraph under the table says. Re-read against the code: replication back ends found for PostgreSQL (`workspace/postgresql_replication_*.py`), MySQL (`mysql_online_replicas.py`, `providers/mysql_replication.py`, `providers/mysql_group_replication.py`) and Firebird (`providers/firebird/replication_workflow.py`); a MariaDB-named replication back end was **not** found (`mysql_replication.py` has no MariaDB reference; only MySQL files and the shared binlog services, so the MariaDB "S (back end)" replication cell is unverified). CDC: PostgreSQL logical stream, MySQL and MariaDB binlog (`continuous_binlog_service.py` handles both families, `mariadb_binlog_service.py`) and SQLite sessions and changesets exist. **No Firebird or DuckDB capture code exists** (`providers/duckdb/data_capture.py` is data acquisition for DDN views, not change capture), so the Firebird and DuckDB CDC cells and the section 9.3 rows for them describe a proposal, not code. "Structure as files", "Drift check", "Snapshot" and "Masked copy" stay `?` (nothing found). No live check run.
* Sections 4 to 14: no other factual status statement found; they are owner decisions and proposals. Section 9.1 "Adapters are written for ..." and 14 "the front-end modules have no engine adapters yet" are plans; the second still matches section 3 (confirmed first pass).

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| DD-D1 | **Core loop in Alpha 0.4, all four:** database Git support, compare and deploy, import and export, test data and masked copies. |
| DD-D2 | **Streaming in Alpha 0.4:** replication management, ETL pipelines and CDC. **Engine-to-engine migration is not in 0.4.** |
| DD-D3 | **Database Git support means both:** the structure as files (desired state), and ordered migration scripts; Robin generates the ordered migration from the difference between the files and a database. |
| DD-D4 | **Environments** are a concept: a connection is tagged development, staging, production or another (DD-D21), and a promotion path says which comes next. Compare and deploy follow the path and production warns more loudly. Approvals wait for change management after 0.4. |
| DD-D5 | **CDC reads from all six engines,** with the limits stated per engine and the reason for each (DD-D9). |
| DD-D6 | **Git depth:** local commit, branch, diff and history inside Robin, plus push and pull to a remote using credentials held in the encrypted store, never in the repository. No hosting-service features (pull requests) in 0.4. |
| DD-D7 | **ETL endpoints:** the six databases and files (CSV, JSON, XLSX and similar), running inside Robin on its schedule. No external systems in 0.4. |
| DD-D8 | **Deployment safeguards, all four:** a drift check before applying, production confirmation, a pre-deploy snapshot where the engine supports it, and a window check against the Project Manager calendar. |
| DD-D9 | **Limits are stated.** Many more engines will follow. Robin does its best to meet what each engine can support; where something is not viable, the limit and the reason are shown to the user (in the interface and in the documentation), never hidden or silently reduced. |
| DD-D10 | **The screen mesh designer stays in this module but waits for the DDN team,** with Design & Planning. |

## 2. Principles

1. **Limits are first-class (DD-D9).** Every feature, for every engine, is one of: **supported**, **supported with limits** (the limits and why are listed), or **not viable** (why). A control that an engine cannot support is shown disabled with its reason, as the descriptors already do (`refusals.json`, disabled-with-reason menu entries). A new engine is added to the table with its states before it is called supported.
2. **Native, never lowest common denominator.** Each engine's own objects, syntax and behaviour; differences are shown, not flattened (`AGENTS.md`).
3. **Nothing mutates a database without a reviewed plan and a receipt.** An unknown outcome is recorded as unknown. A view filter is never deletion intent (`docs/en_US/ddn_database_roundtrip.rst`).
4. **Exact fidelity.** Types, identities, names and dependencies are preserved in files and plans.
5. **Destructive and irreversible steps are shown separately** with a warning that the metadata can be recreated but the data it referred to cannot, unless the database keeps versions (`AGENTS.md`).
6. **Credentials** (databases, Git remotes) live in the encrypted store, never in a repository, file, plan or log.
7. **Honest progress.** Long operations show what they are doing, can be cancelled where the engine allows, and never claim success they did not confirm.
8. **Descriptor-driven, design-system-only, plain language** (existing UI rules).

## 3. What exists today (from reading the code, not running it)

| Piece | State |
| --- | --- |
| **Front-end modules** for Schema Comparison, Migration, CDC, ETL and Replication (and Lineage, Data Contract, API), each with surfaces, contracts and screen specifications (`web/pgadmin/static/js/cdeadmin_ui/modules/`) | Built as **provider-neutral frameworks**; **reachable from the interface**: registered in `platform/bootstrap.js` (`initializeCDEadminPlatform`), listed as members of the Data Developer module (`shell/moduleCatalog.js` `MODULE_MEMBERS['data-developer']`), opened by `module.open.<slug>` (`BrowserComponent.jsx` `PLATFORM_MODULE_DEFINITIONS`), jest specs under `web/regression/javascript/cdeadmin/` (`*Service`, `*Engine`, `*Module`, `*Workspace`). Their services make no network calls of their own and take engine adapters registered by provider id. **Checked 2026-12-06: no production code registers an adapter** (every service is built with its default empty `*AdapterRegistry`; `register(` on these registries is called only from jest specs and `*TestUtils.js`). With none registered the services refuse: `capability_missing: ... no <module> adapter for <provider>` (Schema Comparison `SchemaCompareAdapterRegistry.get`, CDC, Replication, ETL); Migration, ETL and CDC readers return the placeholder response "No ... adapter response is registered." The screens therefore open but carry no engine data |
| Comparison options in the Schema Compare workspace (ignore whitespace and comments, include grants, case-sensitive identifiers, include system objects) | Built (front end), reachable from the interface and covered by `SchemaCompareWorkspace.spec.jsx` and `SchemaCompareService.spec.js`; **not connected to an engine** (no adapter, above) |
| **Back-end catalogue comparison** and **schema plan and apply** per engine | Built for the six engines. Corrected 2026-12-06: there are no `<engine>_catalog_compare` files; comparison is the `compare=True` path of the catalogue service methods in `workspace/service.py` (`postgresql_catalog`, `mysql_catalog`, `mariadb_catalog`, `sqlite_catalog`, `duckdb_catalog`, `compare_firebird_catalog`), and `workspace/<engine>_schema_plan.py` and `<engine>_schema_apply.py` exist for all six (`sqlite_diff_service.py` also). **Reachable from the interface only through each engine's own catalog and schema dialogs** (`static/js/Dialogs/{Postgresql,MySQL,MariaDB,SQLite,DuckDB}Catalog.jsx`, `FirebirdExport.jsx`, `FirebirdSchemaPlan.jsx`, actions listed in `ProviderWorkspaceContent.jsx`), with tests under `tools/tests/` (`test_*_schema_plan.py`); **not wired to the Schema Comparison module**, which has no adapter |
| **Transfer** between database targets and per-engine **import and export** (`native_data_import`, `mysql_data_import`, `mariadb_data_import`, `firebird_data_import/export`, `*_sql_export`) | Per-engine import and export: built (back end), reachable through engine dialogs (`FirebirdExport.jsx`, `ProviderWorkspaceContent.jsx` data actions). **Corrected 2026-12-06:** `workspace/transfer.py` is the workspace tool-instance move protocol (windows and checkpoints), not a database transfer, and `database_target_transfer` clones or moves a Firebird registration (`endpoints/firebird_registration.py`); no cross-engine DDN data transfer service was found (`mysql_online_copy.py` and `duckdb_copy.py` are engine-specific copies). `sql_dump` resolved 2026-12-06 (second pass): it is the DuckDB and SQLite single-stream SQL dump, `providers/duckdb/sql_dump.py` and `providers/sqlite/sql_dump.py` (`export_sql_dump`, `reload_sql_dump`), called from `workspace/duckdb_operations_hub.py` and `workspace/sqlite_operations_hub.py`, reachable from each engine's tools menu (`database.duckdb.sql_dump`, `database.sqlite.sql_dump`), covered by `test_duckdb_batch4_ops_continuity_storage.py` (export and reload) and, for the SQLite descriptor only, `test_ui_descriptor_operations_sqlite.py`; the MySQL, MariaDB and Firebird SQL exports are `workspace/{mysql,mariadb,firebird}_sql_export.py` with `test_{mysql,mariadb,firebird}_sql_export.py`. None is in the Data Developer module and none is a transfer between targets |
| **Test data** generation for PostgreSQL, MySQL, MariaDB, SQLite and DuckDB; named recipes for MySQL and Firebird | Built (back end; tests `test_{duckdb,mariadb,mysql}_test_data.py`, `test_firebird_test_data_session.py`). **Corrected 2026-12-06:** a front-end surface exists per engine, reachable from each engine's tools menu (`ui_descriptors/<engine>/tools.json` `database.<engine>.test_data`; `Dialogs/{PostgresqlTestData,MySQLTestData,DuckDBTestData,FirebirdTestData}.jsx`, MariaDB and SQLite through `MySQLTestData`/`DuckDBTestData` with `engine=`); it is **not** in the Data Developer module, and there is no masked copy (DD-TD-03) |
| **Replication** back ends: PostgreSQL streaming, temporary slots and jobs; MySQL online replicas; Firebird replication | Built (back end; `workspace/postgresql_replication_*.py`, `mysql_online_replicas.py`; tests `test_postgresql_replication_*.py`, `test_mysql_replication.py`, `test_firebird_encryption_and_replication.py`). Reachable from the interface through the engine tools (`ui_descriptors/postgresql/tools.json` replication topology entry, `mysql/tools.json` "Manage replication topologies...", `firebird/tools.json` `endpoint.firebird.replication`), **not through the Replication module** (no adapter) |
| **CDC capture:** PostgreSQL logical change extraction; MySQL and MariaDB continuous binary-log reception; SQLite session and changeset modules | Built (back end: `postgresql_logical_stream.py`, `postgresql_slot_changes.py`, `continuous_binlog_service.py`, `sqlite_capture_*.py`, `sqlite_changeset_*.py`; tests `test_postgresql_logical_stream.py`, `test_continuous_binlog*.py`, `test_sqlite_capture_*.py`, `test_sqlite_changeset_*.py`); MySQL and MariaDB binlog tools are reachable through engine tools menus; **not connected to the CDC module** (no adapter). No Firebird or DuckDB capture code found |
| **Git:** design records carry a Git link (`design_store/schema.py` `git_link` table, `design_store/service.py`) and BI jobs have a Git store with commit, clone, pull and push (`bi_jobs/git_store.py`, `bi_jobs/service.py` `commit_to_git`; tests `test_bi_git_store.py`, `test_bi_git_remote.py`); a project has one repository for its components | Partial. Re-checked 2026-12-06: there is still **no "database in Git" feature** (no structure-as-files export, migration generator or applied-migration record found) |
| ETL pipelines: designer, mapping, preview, schedule, run monitor | Front-end framework only (reachable, jest-tested: `ETLService.spec.js`, `ETLWorkspace.spec.jsx`). Checked 2026-12-06: no engine adapters and no ETL runner under `web/pgadmin/cdeadmin/` (no `etl` package) |
| The report scheduler with delegated credentials (`report_scheduler/`) | Built (`report_scheduler/{service,worker,crypto,models}.py`, test `test_cdeadmin_report_scheduler.py`); the pattern to reuse for scheduled ETL. Not yet used by ETL |

**Update 2026-12-10.** The rows above are the 6 December check. Since then `web/pgadmin/cdeadmin/data_developer/` and the module's `frameworks/` adapters connect three of the frameworks to the connected databases:

* Schema Comparison: live-to-live capture of the six engines, create and drop statements to review; nothing is applied, changed objects are comments and the order is not worked out from dependencies. Live tests on PostgreSQL, MySQL, MariaDB and Firebird; SQLite and DuckDB with files.
* Replication Topology: read-only discovery for PostgreSQL, MySQL, MariaDB and Firebird. The live servers used were standalone, so links and lag are tested from recorded rows only.
* CDC Designer: discovery of the change log, the privileges and the position for PostgreSQL, MySQL and MariaDB; other engines say why not. Nothing is provisioned or streamed.

A database is offered to these three screens once its SQL editor has been opened in the Data Navigator; expanding a server in the tree is not enough (the same list Analytics jobs use). They were opened in the application on 10 December with the demonstration SQLite and MySQL databases. The CDC definition still needs the exact native mechanism typed (for MySQL, `binary log`) before it can be validated. The Applications menu also carries a second, pre-existing Schema Comparison entry that fails when chosen; the entry under Data Developer works.

Pipelines (ETL) still has no runner and no adapter. Migration Planning has no adapter: engine-to-engine migration is outside 0.4 (DD-D2).

The tour in the wiki says these workspaces "open empty". That matches this reading: the screens exist, the data does not yet flow.

## 4. Structure of the module

* **Left drawer: the Developer Navigator.** Projects and their databases, then comparisons, deployments, pipelines, capture flows and replication topologies.
* **Surfaces** (sub-tabs of one module, each with its own tabbed icon bar):
  1. **Source control:** the structure as files, history, branches, remotes (DD-GIT).
  2. **Compare and deploy:** diff, change plan, deployment (DD-CMP, DD-DEP).
  3. **Move data:** import, export, transfer (DD-IO).
  4. **Test data:** generation recipes and masked copies (DD-TD).
  5. **Pipelines (ETL)** (DD-ETL).
  6. **Change capture (CDC)** (DD-CDC).
  7. **Replication** (DD-REP).
* **Right drawer:** properties, limits for the selected engine, and history.
* **Status line and attention feed:** failed deployments, lag, stopped pipelines.

## 5. Environments (DD-ENV, DD-D4)

* A connection carries an **environment tag** (a short list the user can extend: development, test, staging, production).
* A **promotion path** orders the environments. Compare and deploy offer the next environment as the default target and warn when the target is "earlier" or production.
* **Production confirmation:** a production target needs the target's name typed, and destructive steps are listed separately (DD-D8).
* Approvals and change windows beyond the calendar check wait for change management (`PM-D9`).

## 6. Database Git support (DD-GIT, DD-D3, DD-D6)

| ID | Capability | Note |
| --- | --- | --- |
| DD-GIT-01 | **Export the live structure to files:** one file per object (table, view, routine, sequence, trigger, index and the engine's own kinds), in folders by schema and kind, in the engine's own SQL | A documented layout per engine, so a person can read and review it |
| DD-GIT-02 | **Compare files to a database** and show the differences | Uses DD-CMP |
| DD-GIT-03 | **Generate an ordered migration** from the difference between the files and a target: a numbered script with up steps, the dependencies in order, destructive steps flagged | Reviewed, never applied without a plan |
| DD-GIT-04 | **Ordered migrations as the other model:** write and run numbered scripts; record which have run | Where the record lives (target or Robin store) is open (section 13) |
| DD-GIT-05 | **Drift detection:** a database that differs from the files or from the recorded migrations is shown as drifted, with the differences | |
| DD-GIT-06 | **Commit, branch, switch, diff, history, tag,** inside Robin, in the project's repository | |
| DD-GIT-07 | **Push and pull** to a remote with credentials in the encrypted store; conflicts shown plainly | Credentials never in the repository or a plan |
| DD-GIT-08 | **Branches and environments** can be associated, so a branch is the desired state of an environment | Optional |
| DD-GIT-09 | **Seed and reference data** can be kept as files and applied | Partly built (27 December 2026); decision 13.3 put it after 0.4 and the owner brought it forward |

## 7. Compare and deploy (DD-CMP, DD-DEP)

| ID | Capability | Note |
| --- | --- | --- |
| DD-CMP-01 | **Compare modes:** live to live, live to files, files to files | The existing Compare Setup, Diff Tree, Object Diff and Mapping Review surfaces |
| DD-CMP-02 | **Comparison options:** whitespace, comments, grants, identifier case, system objects, and object-kind filters | Existing options kept |
| DD-CMP-03 | **Mapping review:** renames and moves are proposed and confirmed by the person, never guessed silently | |
| DD-CMP-04 | **Change plan:** the statements the target engine would run, in dependency order, with destructive steps separate | Per-engine schema plan back ends |
| DD-CMP-05 | **Export a plan** as a migration file (DD-GIT-03) or as SQL | |
| DD-DEP-01 | **Deploy** a plan to a target with the safeguards of DD-D8 | |
| DD-DEP-02 | **Drift check first:** the target is re-read, and if it differs from when the plan was made the deploy stops and shows the difference | |
| DD-DEP-03 | **Pre-deploy snapshot** where the engine supports it, recorded in the receipt; where not, the limit and reason are shown | Per-engine, to establish (section 9) |
| DD-DEP-04 | **Window check:** warn or block outside a maintenance window in the Project Manager calendar | |
| DD-DEP-05 | **Receipts:** every deploy records the plan, the target, the outcome per step, and *outcome unknown* where a step cannot be confirmed; no automatic retry of an unknown step | Existing operation record |
| DD-DEP-06 | **Reverse plan** offered where the engine and steps allow it; never presented as an undo | |
| DD-DEP-07 | **Promotion:** deploy the same reviewed plan along the path, re-planned per target | |

## 8. Import, export and transfer (DD-IO) and test data (DD-TD)

| ID | Capability | Note |
| --- | --- | --- |
| DD-IO-01 | **Import** CSV, TSV, JSON, XLSX, ODS and SQL into a table with a column-mapping step, type conversion preview, and a report of rows not imported | One interface over the per-engine back ends |
| DD-IO-02 | **Export** tables, query results and structure to CSV, JSON, XLSX, ODS and SQL | The shared result-export service |
| DD-IO-03 | **Transfer** structure and data between two database targets, including across engines where types map, with an explicit conversion table and the lossy items listed | Existing DDN-based transfer; engine-to-engine **migration** (assessment, cutover runbook) is not in 0.4 |
| DD-IO-04 | **Large transfers** are chunked, resumable where the engine allows, and report progress; a failed chunk is not retried automatically if its outcome is unknown | |
| DD-IO-05 | A file or an object transferred shows exactly what will be changed before it is applied | |
| DD-TD-01 | **Generate test data** by column type and constraint: keys, foreign keys, uniqueness, checks, ranges and value lists | Back end exists for five engines; Firebird through data actions |
| DD-TD-02 | **Recipes:** saved, named, repeatable with a seed | Existing for MySQL and Firebird |
| DD-TD-03 | **Masked copy** of a database or tables into a target: per-column rules (keep, null, fixed value, hash, fake value from a list, shuffle within the column, partial), with **deterministic masking** so joins still match | **Masking engine built, 6 December 2026** (`data_developer/masking.py`, `tools/tests/test_masking.py`, 25 tests): the seven rules, keyed deterministic masking with shared domains so a key and its foreign keys still join (NULL stays NULL), the key kept out of the plan and the report. **Copy executor and screen built, 6 December 2026.** `data_developer/copier.py` copies tables between two DB-API connections in batches through a plan: one target transaction (all or nothing; a per-table mode exists in the library, not in the host), row counts compared before the commit, a commit that raises reported `unknown`, refusals before the first row is read (a target that has rows unless appending, a column set that differs, a copy onto itself, a rule naming a column the table lacks, a row limit), errors by class and database code only. `data_developer/host.py` and `routes.py` (`POST /cdeadmin/data_developer/masked_copy/{tables,suggest,check,run}`, signed-in users, the registration's own provider connection, `data_read` on the source and `data_write` plus `execute` on the target owner's server) serve **PostgreSQL provider endpoints, SQLite, DuckDB, MySQL, MariaDB and Firebird** (7 December 2026 added the last three: a MySQL or MariaDB target table must be InnoDB because a table that cannot roll back would make the copy not all-or-nothing, so it is refused; Firebird names are matched exactly as the catalog lists them, normally upper case); a PostgreSQL registration still served by the inherited tree is refused with that reason. The run is synchronous, limited to 100 000 rows by default (at most 5 000 000), and a key phrase (12 characters or more, stretched with PBKDF2, never stored or returned) repeats the same masked values. The screen is the **Masked copy** tab of the Data Developer module (`modules/data_developer/`): choose a connected source and target, load tables, propose rules, accept them, check, copy, read the report. Tests: `test_masked_copy.py` (32 cases against real SQLite, DuckDB, PostgreSQL and MariaDB), `test_masked_copy_host.py` (31: real SQLite and DuckDB provider attachments, live PostgreSQL, MySQL and Firebird providers, MariaDB through a stand-in client because this environment lacks the rebuilt MariaDB connector, the routes and the resolver), `MaskedCopy.spec.jsx` (6). **Not built:** a background job for a large copy; cancel from the screen (the copier supports it); copying a whole database in one choice (tables are chosen); a browser check. Shuffle works within one batch of the copy |
| DD-TD-04 | **Suggested rules** from column names and content (for example e-mail, names, numbers), as proposals the person confirms | **Built as a library, 6 December 2026** (`data_developer/suggestions.py`, same tests): proposals from names and from sample values (e-mail, card number by the Luhn check, phone, identification number) with the reason and basis, key columns suggested `keep`, only accepted ones become a plan. It does not use the Discovery Intelligence module. **Screen built, 6 December 2026** (Masked copy tab): proposals are listed with the basis and reason and applied only when accepted; the host samples up to 200 rows per column in memory and returns only the proposal, and fits a hash rule to the column (an integer column gets an integer hash of at most the digits it holds, a short text column a shorter hash) |
| DD-TD-05 | **A verification report** after a copy: row counts, what was masked, what was kept, and any column left unmasked | **Report built, 6 December 2026** (`MaskingPlan.report`): per column the rule and the counts masked, kept, nulled and fixed, the unmasked columns, source and target row counts compared when the copier supplies them, the key fingerprint, and a statement that the copy is not anonymisation. Uniqueness is not checked. Nothing produces source and target counts yet: it waits on the copy executor; **shown on the screen after a copy** (outcome, rows read and written per table, each column's rule and counts, the columns copied as they are, the key fingerprint and the statement), with the source and target row counts compared by the host before the commit |

## 9. Streaming: replication, ETL and CDC (DD-REP, DD-ETL, DD-CDC)

### 9.1 Replication management (DD-REP, DD-D2)

The existing surfaces are kept: **Topology Explorer, Participant Inspector, Replication Link Inspector, Lag History, Failover Planner, Events.**

* Adapters are written for PostgreSQL, MySQL and MariaDB, and Firebird, from the existing back ends.
* **SQLite and DuckDB:** *not viable*. They are embedded files with no replication service; the module says so and why.
* **Lag and state** feed the attention feed and Health Reporter (a replication-lag service type, `HR-DB`).
* **The Failover Planner plans only.** Executing a failover is a reviewed native operation per engine; Robin never fails over automatically.

### 9.2 ETL pipelines (DD-ETL, DD-D7)

The existing surfaces are kept: **Pipeline Designer, Mapping Editor, Schema Propagation, Preview, Deployment, Run Monitor, Schedule.**

* **Endpoints:** the six databases and files. No external systems in 0.4.
* **Running:** inside Robin, on its schedule, including while locked or minimised, using delegated credentials as the report scheduler does; a pipeline never uses an interactive session's connection.
* **Preview** is bounded and read-only. **Runs** record rows read and written, errors, and an *outcome unknown* where a target step cannot be confirmed; reruns are safe by design (idempotency keys, or an explicit mode that says they are not).
* **Lineage:** each run records its sources and targets for the Data Lineage module.
* **Alerts:** a failed or stalled pipeline raises an attention item.
* **Boundary:** data movement stays outside Analytics (`docs/ANALYTICS_JOB_MODEL.md`); Analytics' own cache is separate.

### 9.3 Change capture (DD-CDC, DD-D5)

The existing surfaces are kept: **CDC Designer, Source & Capture, Event Mapping, Schema Evolution, Run Monitor, Event Inspector, Replay.**

CDC is offered for all six engines, with each engine's method and its limits stated (DD-D9). Proposed starting position, to be confirmed in phase 1:

| Engine | Capture method | Supported / limits (and why) |
| --- | --- | --- |
| PostgreSQL | Logical decoding with a replication slot (back end exists) | **Supported.** Needs `wal_level = logical` and a slot; an unconsumed slot holds back WAL (the module warns) |
| MySQL and MariaDB | Binary-log reception (back end exists) | **Supported.** Needs row-based binary logging and a replication user |
| SQLite | Session-extension changesets (back-end modules exist) | **Supported with limits.** Captures only changes made through a connection that has the session attached; changes by other programs are not seen |
| Firebird | Capture through triggers into a change table, or the replication log if present | **Supported with limits.** Trigger capture adds write cost and misses DDL; the replication-log route needs replication configured |
| DuckDB | Snapshot comparison on a polling interval | **Supported with limits.** Not real-time and no row history between polls; it reports changes found, not each change made |

* **Delivery:** stated per flow: at least once with a key for removing duplicates, ordering within a table, and where ordering is not available the flow says so.
* **Start position:** from now, from a saved position, or after a snapshot; resuming after a stop; a lost position is reported, not guessed.
* **Schema evolution:** a breaking change stops the flow and asks; it is never applied automatically.
* **Sinks:** files and the six databases in 0.4; an ETL pipeline can read a capture flow.
* **Replay:** a bounded range can be replayed to a chosen sink after review.

## 10. The limits table (DD-LIM, DD-D9)

Every cell is **supported (S)**, **limited (L)** with its reason, **not viable (N)** with its reason, or **to establish (?)**. Starting position from what is built; phase 1 fills in the rest by live check.

| Feature | PostgreSQL | MySQL | MariaDB | Firebird | SQLite | DuckDB |
| --- | --- | --- | --- | --- | --- | --- |
| Structure as files | ? | ? | ? | ? | ? | ? |
| Compare and plan | S (back end) | S (back end) | S (back end) | S (back end) | S (back end) | S (back end) |
| Drift check | ? | ? | ? | ? | ? | ? |
| Pre-deploy snapshot | ? | ? | ? | ? | ? | ? |
| Import and export | S (back end) | S (back end) | S (back end) | S (back end) | S (back end) | S (back end) |
| Test data | S (back end) | S (back end) | S (back end) | S (via data actions) | S (back end) | S (back end) |
| Masked copy | ? | ? | ? | ? | ? | ? |
| Replication management | S (back end) | S (back end) | S (back end) | S (back end) | N: embedded file, no replication service | N: embedded file, no replication service |
| ETL endpoint | ? | ? | ? | ? | ? | ? |
| CDC | S | S | S | L (triggers or log) | L (session changesets) | L (polling) |

"S (back end)" means the back-end code exists; the front-end connection and a live check are still to do. The table is kept in the product (descriptors) and in the documentation, and a new engine is added with its states.

## 11. Edges with other modules

| Module | Edge |
| --- | --- |
| Data & Engine Manager | Reviewed native operations and receipts do the applying; connections and tags come from there; object editors link to compare |
| Design & Planning | The ERD and DDN physical vocabulary describe the same structure; paused with the DDN team |
| Project Manager | Deploys link to tickets and releases; the window calendar feeds the window check; a deploy is a release entry; runbooks |
| Health Reporter | Replication lag and capture lag as services; drift as an event |
| Analytics | Pipelines produce tables Analytics reads; lineage; no second cache |
| Reporting | Comparison and deployment reports, access to the receipts |
| User dashboard | Failed deploys, stopped pipelines and flows, lag as attention items |
| Master | Later: shared pipelines and capture flows across Robins |

## 12. Acceptance (proposed, Alpha 0.4)

1. **Git:** a live database of each supported engine exports to files in a repository; a change to a file shows as a difference from the live database; a migration generated from it is reviewed and applied; the record shows it applied; drift is detected when someone changes the database directly.
2. **Compare and deploy:** live to live, live to files and files to files each produce a plan; a deploy runs the four safeguards, records a receipt per step and records an unknown outcome as unknown.
3. **Environments:** a plan promotes along a path; a production target needs its name typed.
4. **Import and export:** a file imports with mapping and a not-imported report, and exports back to an equivalent file; a transfer between two targets shows what it will change first.
5. **Test data and masked copy:** a recipe generates repeatable data that respects constraints; a masked copy keeps joins and the report lists what was masked.
6. **Replication:** the topology, lag and failover plan show for each engine that has replication; the others say plainly why not.
7. **ETL:** a pipeline reads from a database or a file, writes to a database or a file, previews, runs on a schedule while Robin is locked, and records lineage and outcome.
8. **CDC:** each engine's flow runs with the method of section 9.3 and states its limits and delivery guarantee; a stopped flow resumes from a saved position.
9. **Limits:** for every cell of section 10, the product and the documentation say supported, limited or not viable, with the reason.
10. Plain language everywhere; interface installed on entry and removed on exit; fifteen locales without a restart.

## 13. Decisions answered, 2026-12-03

1. **Applied-migration record:** a small table in the target database, **mirrored in Robin's store**, so drift between the two can be shown. It adds a table to the target, which the plan states.
2. **File layout:** `path/kind/name.sql`, one file per object in the engine's own SQL, where the path is the schema path (one segment for most engines, any depth for ScratchBird's recursive schemas); engine-specific kinds in their own folders. For ScratchBird a file carries the object's identity in its header (`docs/SCRATCHBIRD_SUPPORT.md` SB-REQ-05).
3. **Seed and reference data in Git:** after 0.4.
4. **Row-level data comparison:** after 0.4.
5. **Masking rules in 0.4:** keep, null, fixed value, hash, fake value from a list, shuffle within the column, partial. **Name-based suggestions** in 0.4; content-based detection later.
6. **ETL transformations in 0.4:** filter, project, map, join, lookup, aggregate, sort, union.
7. **CDC delivery:** at least once with a key for removing duplicates; ordering per table where the engine allows it, and the flow says where it does not (section 9.3 wording).
8. **Failover:** Robin only plans; executing is a reviewed native operation per engine.
9. **Scale:** default limits are set and shown in the product (a stated maximum of rows per run, pipelines and flows) and tested; the figures are fixed in phase 1 from measurement, not guessed here.
10. **Windows and macOS:** qualified by the platform teams for the Git, file and long-running features before any claim.
11. **Git remotes:** token and SSH key, held in the encrypted store, never in the repository.

## 13b. Decisions from the screen review, 3 December 2026

Owner answers on the working screens (`docs/UI_DATA_DEVELOPER_SCREENS.md`):

* **DD-D11 Fixtures** are drawn on PostgreSQL; the right drawer names the engine whose limits apply to the selected project.
* **DD-D12 A deploy starts with its safeguards as steps:** the window check, the snapshot and the drift check are steps 1 to 3 of the run, so a changed target fails at step 3 with its message (DD-DEP).
* **DD-D13 Destructive steps are listed in their own card and run last;** the production confirmation acknowledges each one and the person types the target's display name (DD-D4, DD-D8).
* **DD-D14 Outside the change window is a warning with a reason** the person records; the reason is kept in the receipt (DD-DEP-04; not a block).
* **DD-D15 Drift is kept, not dropped.** An object that exists only in the database is shown as drift with the action *Keep*; dropping it is a separate destructive choice (a view filter is never deletion intent).
* **DD-D16 Go back:** when no step of a stopped deploy ran, the screen says there is nothing to reverse and keeps the snapshot; a reverse plan is offered only after steps have been applied.
* **DD-D17 An unknown outcome of a run** (pipeline, deploy step, capture flow) stays *unknown* and is never retried automatically.
* **DD-D18 One Move data wizard** covers import, export and transfer (DD-IO), switched by chips.

## 13c. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

* **DD-D19 Pre-deploy snapshot** (DD-DEP-03; GAP-DD-03). In 0.4 a snapshot is a **structure snapshot of the objects the plan touches**, for every engine, **plus a file copy** for SQLite, DuckDB and embedded Firebird. A **data snapshot is not offered**; the limit and the reason are shown (DD-D9).
* **DD-D20 Replication conflicts** (DD-REP; GAP-DD-06). Robin shows the conflicts **the engine itself reports** (for example PostgreSQL standby conflicts) as a **read-only list with the engine's own message**. Robin resolves none in 0.4, and each engine's row states what it can report.
* **DD-D21 Environment names and path** (GAP-DD-01). The path is set on the **Environments page of Data & Engine Manager** (`docs/DATA_ENGINE_MANAGER.md` DM-D18) and shown read-only here. The second environment is **Staging**, not "test": **DD-D4 is read as Development, Staging, Production**.

## 13d. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **DD-D22 Retention** (GAP-DD-04). Keep snapshots 30 days and deploy receipts 1 year, each configurable, as the send-log retention of Reporting.
* **DD-D23 Limits table rows** (GAP-DD-05). Add one row each to the limits table for the applied-migration record and for replication conflict handling, filled per engine in phase 1.
* **DD-D24 Change capture sinks** (GAP-DD-07). A sink is chosen from the supported endpoints (the six databases and files, DD-D7); its credentials are held by reference in the encrypted store; the schema-change prompt offers Add, Ignore and Stop, with Stop the default.
* **DD-D25 ETL run states** (GAP-DD-08). States are queued, running, done, failed and unknown (unknown is never retried, DD-D17); the maximum rows per run and the alert levels are fixed in phase 1 from measurement.
* **DD-D26 Masking and foreign keys** (GAP-DD-09). Hash and shuffle are deterministic with one seed per job, so the same source value maps to the same output in every table and foreign keys stay consistent; the screen's "Joins kept" states it.
* **DD-D27 Git conflicts** (GAP-DD-10). After a pull with conflicts, show a list of conflicted files with both versions side by side and the actions Keep mine, Take theirs and Edit; nothing is committed until every conflict is resolved.

## 14. Implementation plan (proposed)

The scope is large: seven areas, and the front-end modules have no engine adapters yet. Each phase is reviewed by the owner before the next.

1. **Verify and decide:** live check of every **verify** and **?** item; fill the limits table; settle section 13; wire one engine's adapter end to end as a proof for the framework.
2. **Source control, compare and deploy:** structure as files, ordered migrations, drift, the compare surfaces connected to the back ends, environments and the four safeguards.
3. **Move data and test data:** one import and export interface; the transfer; the test data surface; the masked copy.
4. **Replication management:** adapters for PostgreSQL, MySQL, MariaDB and Firebird; the "not viable" statements for SQLite and DuckDB.
5. **ETL:** the runner, scheduling with delegated credentials, preview, run records, lineage and alerts.
6. **CDC:** PostgreSQL and MySQL/MariaDB first, then SQLite, Firebird and DuckDB with their stated limits.
7. **Acceptance** (section 12). After Alpha 0.4: engine-to-engine migration, the screen mesh designer with the DDN team, external ETL endpoints, hosting features for Git.

## Visual specification (27 December 2026)

Every work area of Data Developer, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/data-developer.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `data-developer.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.

## Source control built (first part), 27 December 2026 (DD-GIT-01, 06)

The **Source control** surface now does the local half of database Git support. It uses the Schema Comparison capture, so it covers the same six engines.

* **Structure as files (DD-GIT-01):** a connected database is written into the repository's `structure` folder as one SQL file per object, in the database's own SQL: `structure/<schema>/<kind>/<name>.sql` (an object with no schema, as in SQLite and Firebird, goes under `_`; an index or constraint is `<table>.<name>.sql`). Names are made safe as file names (a character that cannot be one, a leading or trailing dot, becomes `%XX`; names that differ only by case do not share a file). A manifest, `structure/.robin/structure.json`, records the engine, the snapshot revision, each file with its hash, and the objects that **could not be written and why** (a column or constraint written with its table is not a separate file; an object whose definition the catalog capture does not hold is listed, never invented). Output has no timestamp, so an export of an unchanged database is byte-identical and Git shows only real change. A table whose definition Robin had to write from its column facts carries a comment saying so.
* **Local Git (DD-GIT-06):** create a repository, write, commit (added, changed and removed files), see uncommitted changes and their differences, branches (create, switch; switching is refused while structure changes are uncommitted), tags, history, a file as it was at a commit, and a commit compared with now. Only a fixed list of local Git operations runs, with hooks off, no prompt, no shell and every name checked (nothing starting with a dash, no `..`).
* **Where it lives:** Robin's own repositories, one folder per signed-in person (`structure_repositories/user-<id>` beside the design store), because the files describe that person's databases. Writing replaces only the `structure` folder of a repository. Not yet the project's repository (waits on the Project Manager).
* **Permission:** `dd.source.write` (proposed) for export, commit, branch, switch and tag; reading needs only the sign-in.
* **Not built:** push and pull with a credential from the encrypted store (DD-GIT-07), the conflict screen (DD-D27), branch-to-environment association (DD-GIT-08), seed data as files (DD-GIT-09), comparing files to a database (DD-CMP-01, next), migrations (DD-GIT-03 to 05). **Not verified:** the export has been tested on constructed snapshots only; it has not been run against a live database of each engine, so which object kinds each engine's catalog leaves without a definition is not yet known (the manifest will show it). The limits table still says structure files are unknown per engine for that reason. Not seen in the running application.

### Files against a database built, 27 December 2026 (DD-CMP-01 live to files, DD-GIT-05 drift from the files; in part)

The Source control surface has **Compare the files with this database**: it reads the connected database as it is now, writes it in the same layout in memory, and sets it against the repository's structure files as they are on disk (or at a commit). It lists objects that **changed** (a file and a live definition that differ; a difference only in white space, comments or the final semicolon is marked *formatting only* and is not drift), files the database **no longer has**, objects the database has with **no file**, and the objects Robin could not write (they are counted, not guessed). One object's difference is shown as a unified diff. It **writes nothing** to the repository or the database.

* **What this is not:** it compares definitions as text per object. It does not parse the SQL, so it cannot tell a rename from a drop and an add (DD-CMP-03), cannot say what a changed definition means, and produces no statements: a change plan from files (DD-CMP-04, 05) and files against files are not built. Drift against the *recorded migrations* (the other half of DD-GIT-05) waits on migrations. A definition a person rewrote in another but equivalent form shows as changed. Constructed snapshots only; not run against a live database of each engine; not seen in the running application.

### Push, pull and conflicts built, 27 December 2026 (DD-GIT-07, DD-D27)

* **Remote:** a repository remembers one remote (an `https://` address or the full path of a repository folder; kept inside `.git`, never committed). An address with a user or password in it, `ssh`, `git`, `file`, `http` and anything that could be read as an option are refused. The credential is the one the person saved for that host with the Analytics Git settings (encrypted under the vault key, offered to Git only for that host, never in an address, a file or the repository, and masked in any message). Push is never forced: a remote that moved on is refused and the person pulls first. Permission `dd.git.remote` (proposed) covers the remote, pull, push and settling conflicts.
* **Pull:** the repository must have no uncommitted structure changes. Robin fast-forwards when it can; when both sides have new commits it merges **without committing**, so a conflict stops with both versions in hand. A merge with no conflicts is committed; with conflicts the **conflict screen** (DD-D27) lists each file with *Mine* and *Theirs* side by side and the actions **Keep mine**, **Take theirs** and **Edit** (an edit that still has conflict markers is refused). Nothing is committed until every conflict is settled; **Finish the merge** commits, **Cancel the merge** puts the repository back as it was. While a merge waits, pull, push and switching branches are refused.
* **The manifest** (`structure/.robin/structure.json`) is derived from the files, so a conflict in it is not offered to a person; it is rebuilt (files and hashes) before a merge is committed. A merge leaves its `revision` empty because no single database snapshot describes the merged files.
* **Not built:** a conflict in a file outside the structure folder is shown but must be settled with Git itself; clone (a repository is made empty and given a remote, then pulled); branch-to-environment association (DD-GIT-08, waits on environments); a remote over https was **not exercised** (only a repository folder was, in the tests), so the credential path through a real https host is untested in this slice (the same helper is used and tested for Analytics jobs); Windows saved-credential use is not available (as for Analytics). Not seen in the running application.

### Migrations generated from the files, 27 December 2026 (DD-GIT-03, in part; DD-CMP-04, 05 for files)

**Preview the migration** and **Write and commit the migration** on the Source control surface make the next numbered script, `migrations/NNNN_<name>.sql`, from the difference between the structure files and a connected database. The script is for a person to read and run; **Robin does not run it** (running is Deploy, DD-DEP, not built).

* **Steps and order:** creates first (an object in the files that the database lacks; the file's own SQL is the statement), in dependency order by kind (schema, extension, sequence, type, domain, table, function, procedure, view, materialized view, index, trigger, constraint); then **review** steps; then drops, last and in reverse order, each marked `[DESTRUCTIVE]` where Robin can write the drop. The header says how many of each and how many objects could not be compared.
* **A changed definition is a comment, never a guess:** Robin does not write ALTER statements for a changed definition (the Schema Comparison rule), so the step is a comment with the difference between the database and the files for a person to turn into the right statement. A formatting-only difference is not a step. Because of this, a script with review steps does not bring the database to the files by itself.
* **Numbering:** the next number after the highest in the folder; an existing script is never overwritten or changed. It needs a name and the write permission (`dd.source.write`); a database that already matches the files makes no script. Commit covers only the `migrations` folder.
* **Not built:** the dependency order is by kind, not by the actual references between objects (two views that depend on each other, or a foreign key between tables, are not analysed); running scripts, the applied-migration record in the target and in Robin (DD-GIT-04, DD-D23), and drift against the recorded migrations (DD-GIT-05, second half); a migration from files against files; rename detection (DD-CMP-03). Constructed snapshots only; not run against a live database of each engine; not seen in the running application.

### Deploy built (first part), 27 December 2026 (DD-DEP-01 to 03, 05; DD-D4, D8, D12, D13, D17, D19, in part)

**Deploy** on the Source control surface (below the migration preview) runs the plan Robin shows against the connected database. It is the first thing in Data Developer that changes a database, so it refuses first and runs last.

* **What runs:** creates from the structure files and, only when asked, the drops. A plan with a **review** step (a changed definition Robin cannot write) is refused; a person settles it. Statements run exactly as the preview shows them.
* **Safeguards, steps 1 to 3 (DD-D12):** (1) **window check**: the Project Manager calendar is not built, so it is recorded as *not checked*, with the person's reason, if given; (2) **structure snapshot** of the objects the plan touches (what the database had), kept in the receipt; **a data snapshot is not offered** and **no copy of the database file is made** for SQLite, DuckDB or embedded Firebird (DD-D19 asks for it; not built); (3) **drift check**: the database is read again and must have the revision the plan was previewed against, otherwise nothing runs and the message names step 3.
* **Confirmation (DD-D4, D13):** the **name of the target is typed**, and each destructive step is ticked one by one. Environments (DD-D21) are not built, so no target can be known not to be production: **every deploy is treated as production** and needs `dd.deploy.production` (proposed key).
* **Transactions:** PostgreSQL, SQLite and DuckDB run all steps in one transaction; a failure rolls every step back (the receipt says *rolled back*). MySQL, MariaDB and Firebird commit each step (MySQL and MariaDB DDL cannot be rolled back; Firebird cannot use an object in the transaction that creates it), so a failure stops with the earlier steps applied and the receipt says so.
* **Unknown outcomes (DD-D17):** a connection lost during a statement, a commit or a rollback that does not answer is **unknown**, never failed or done, and **is never retried**; the Streams board lists it under *Needs action* (the deploy is journalled as `job.deploy` with outcome unknown). Recognising a lost connection is by the driver's error class and message, which is an approximation: an error that is neither recognised as lost nor a clear refusal is shown as failed with the database's words.
* **Receipts (DD-DEP-05):** the plan's steps, target, safeguards, each step's state and the snapshot, kept as a file in the repository's `.git` folder (local, never committed or pushed), listed and read back from the surface. They are not in the native operation bus: the ERD alter adapter there never executes (it hands off to a native execution that does not exist), so Deploy has its own runner; joining the operation bus is open.
* **Not built:** the window check against the calendar (DD-DEP-04, DD-D14), the file copy and data snapshot (DD-DEP-03), the reverse plan (DD-DEP-06, DD-D16), promotion along the path (DD-DEP-07, needs environments), approvals by another person, drift kept as *Keep* in the plan (DD-D15; drops are simply not run unless asked), steps with several statements (a driver that refuses them shows the step as failed), and a deploy against a live MySQL, MariaDB, Firebird or PostgreSQL target. **Verified only against real SQLite** (execution, rollback, the safeguards through the route with a constructed snapshot) and with a fake connection for lost-connection cases. Not seen in the running application.

### Move data: import wizard built, 27 December 2026 (DD-IO-01, DD-IO-05, in part; DD-D18)

The **Move data** status page now holds an import wizard (`MoveDataPanel.jsx`, `data_developer/move_import.py`, `move_routes.py`, routes `/cdeadmin/data_developer/move/import/preview` and `/run`).

* **Read:** CSV, TSV, JSON (a list of objects), XLSX and ODS (through the shared spreadsheet reader, which stores formulas as their stored value and never evaluates them). First row names the columns; at most 16 MiB and 100,000 rows. **SQL scripts are not imported by the wizard** (DD-IO-01 lists SQL; not built).
* **Map:** columns are proposed by name (exact, then ignoring case, spaces and punctuation) and edited by the person; a column of the table can be left out. A NOT NULL column with no source is said in the preview and takes the database default if it has one.
* **Convert and preview (DD-IO-05):** each value is converted by the column's type family: whole number, decimal, boolean, date, time, timestamp, text (length checked). Binary, JSON-typed-as-binary and other structured columns are refused. A value that does not convert is **rejected with its row number, column and reason (the reason never repeats the value)**. The preview shows the count to be written, the count rejected, the first ten rows as they will be written and up to fifty rejections. An empty cell is null except in a text column (option: null).
* **Run:** needs `dd.move.write` (a proposed key), the database's name typed and, if any row is rejected, the explicit choice to **skip** them (the default is stop: one bad row writes none). Rows are added in chunks of 500 with bound values in **one transaction**; any database refusal rolls everything back. MySQL or MariaDB tables outside InnoDB are refused because they cannot roll back. A commit or rollback that gets no answer is **unknown**, shown as unknown and never retried. The run is journalled as `job.import` (outcome only; no table, file or values).
* **Verified:** reading, mapping, conversion, preview and a real write into SQLite (`tools/tests/test_move_import.py`, 6 tests) and the panel (Jest, 4 tests). **Not verified:** a write into PostgreSQL, MySQL, MariaDB, DuckDB or Firebird (the conversion output is passed as driver parameters; per-engine drivers may want other types, for example DuckDB decimals), a large file, or the panel in the running application.
* **Not built:** export, transfer between targets and conversion tables (DD-IO-02, 03), chunked resumable transfers and progress for large loads (DD-IO-04: the import is one all-or-nothing transaction, limited to 100,000 rows), creating the table from the file, update or replace of existing rows, the wizard chips of DD-D18, and a downloadable report of rejected rows.

### Move data: export built, 27 December 2026 (DD-IO-02, in part; DD-D18 chips)

The Move data page now has chips **Import**, **Export** and a disabled **Transfer (not built)** (DD-D18). **Export** (`move_export.py`, route `/cdeadmin/data_developer/move/export`, with `/move/tables` to list tables) writes chosen **tables** to CSV, TSV, JSON, XLSX, ODS or SQL and hands the file to the browser.

* **Formats:** CSV, TSV, JSON and XLSX hold one table (a second is refused with the reason); ODS holds one sheet per table; SQL holds INSERT statements for several tables and, if asked, each table's definition first (taken from the catalog capture used by Source control; a table without a captured definition is exported without one, silently, which is a gap to close). XLSX uses the shared formula-safe writer.
* **Reading:** one consistent view on a read-only connection; row limit per table (default and maximum 100,000), and the file and the screen **say when a table stopped at the limit**. Values keep their digits (decimals are text in JSON), dates and times are ISO text, binary is `\x` hex in tabular formats and a hex literal in SQL for PostgreSQL, MySQL, MariaDB and SQLite; SQL refuses NaN, infinity and binary on DuckDB and Firebird rather than write them inexactly.
* **Spreadsheet safety:** CSV, TSV and ODS are **not** altered for cells starting with = + - or @; the screen says opening them in a spreadsheet is the person's risk. XLSX stores such cells as text.
* **Permission and journal:** `dd.move.export` (a proposed key) is needed to export; listing tables needs only the sign-in. Each export is journalled as `job.export` (outcome only).
* **Verified:** values, literals, every format (including reading XLSX and ODS back through the import reader and an export-then-import round trip of 1,000 rows with commas, quotes and newlines) and the route, against real SQLite and a constructed catalog; the panel (Jest). **Not verified:** reading from PostgreSQL, MySQL, MariaDB, DuckDB or Firebird, a file near the limits, the download in a real browser, the panel in the running application.
* **Not built:** export of query results from here (the SQL editor does it), structure-only export (Source control), PDF and other formats, files above 100,000 rows per table, compression, and transfer (DD-IO-03, 04).

### Move data: transfer between databases built, 27 December 2026 (DD-IO-03, DD-IO-04 and DD-IO-05, in part)

The **Transfer** chip (`move_transfer.py`, routes `/cdeadmin/data_developer/move/transfer/plan` and `/run`) copies chosen tables and their rows from one connected database to another, including across the six engines.

* **Plan first (DD-IO-05):** reads both catalogs and shows, per table, whether it will be **created** or **added to** (only if the person allows it), every column with its source and target type, the row count, **every conversion that loses something with its reason**, and what is **not carried**. The type of any created column can be edited and the plan made again; a type is accepted only as words with an optional length, such as `varchar(40)`. A source type with no mapping (geometry, arrays, and so on) has **no guessed type**: the person must choose one, and the run is refused until they do.
* **Conversion table (`map_type`):** by type family and target engine: sizes of whole numbers; decimals keep precision and scale where the target allows and are listed as lossy on SQLite; booleans become 0 and 1 on MySQL, MariaDB and SQLite; dates and times become ISO text on SQLite; time zones are dropped on MySQL and MariaDB; text lengths beyond Firebird's or MySQL's limits become unbounded text; binary, UUID and JSON map to the engine's nearest type. The table is code (not yet an editable file); the per-column edit is the override.
* **Not carried, said every time:** primary and foreign keys, unique and check constraints, indexes, defaults, identity and generated columns, triggers, views and routines. A created table has its columns and NOT NULL only. Use Source control and Deploy for structure.
* **Run:** needs `dd.move.transfer` (a proposed key) and the target's name typed. PostgreSQL, SQLite and DuckDB create the tables and write the rows in **one transaction**. MySQL, MariaDB and Firebird must commit a definition before writing, so a failed run **drops the tables it created** and reports any it could not drop. Appends are rolled back. Rows are read and written in chunks of 1,000 and each table's new row count is checked against the rows read. **Unknown outcome:** an unconfirmed commit or rollback is unknown, nothing is dropped and nothing is retried. Journalled as `job.transfer` (outcome only). Limit 1,000,000 rows per transfer. The same database on both sides is refused.
* **Verified:** the conversion table's rules, planning, chunked creation and copying of 2,500 rows between two real SQLite databases, rollback of definitions and rows on failure, appending, the drop-on-failure path for a target that cannot roll back definitions (simulated with SQLite), an unconfirmed commit, value binding and both routes; the panel (Jest, 2 tests). **Not verified:** any run involving PostgreSQL, MySQL, MariaDB, DuckDB or Firebird as source or target (driver parameter types such as dates for Firebird and DuckDB, and the produced DDL, have not met those servers), a large transfer, the panel in the running application.
* **Not built:** (the all-or-nothing run here is not resumable; **Large transfer in chunks**, below, is) carrying keys, constraints, indexes and defaults, an editable conversion table saved per person or project, transfer of views, routines or data from queries, table renaming and column renaming, selecting columns or rows, schemas other than the connection's own, and engine-to-engine migration (assessment and cutover), which is outside 0.4.

### The applied-migration record and running scripts, 27 December 2026 (DD-GIT-04, DD-GIT-05 second half, decision 13.1; in part)

The Source control surface now runs the numbered scripts and keeps the record (`migration_record.py`, routes `/cdeadmin/data_developer/source/migrations/status` and `/apply`).

* **The record:** a table `robin_migrations` in the **target database** (number, name, SHA-256 checksum of the script, when, by whom, outcome; plain `integer` and `varchar` columns so every engine can hold it) and **Robin's mirror** of it in the repository's `.git` folder (local, never committed), one per target. The first run **adds the table to the target**; the screen says so before it does.
* **Status:** compares the `migrations` folder, the target's record and the mirror. A script is **pending**, **applied**, **changed since it was applied** (the checksum differs; it is never run again), **recorded but missing**, **out of order** (pending, but a later script has already run; it can still be run, and the screen says why it is flagged) or **unknown**. **Drift** lists where the target and the mirror disagree: recorded by one and not the other, or with different checksums. *Make Robin's record match the database* (needs `dd.source.write`) copies the target's record into the mirror and clears an unknown run after a person has looked.
* **Running:** one script at a time (the lowest pending one, or a chosen one), with the **same safeguards as a deploy**: `dd.deploy.production`, the database's name typed and each destructive step ticked. Only scripts Robin wrote (`-- Step N:` markers) are read; a script with a **review** step, or with none Robin can read, is refused. Steps and the record row run as one transaction on PostgreSQL, SQLite and DuckDB; on MySQL, MariaDB and Firebird each step commits, the record row is the last step, and a script whose steps ran without its record row is shown as **steps ran, not recorded**. A failure rolls back everything on the first group and leaves earlier steps applied on the second, and says which. **Unknown outcomes** are recorded as unknown in the mirror, nothing is offered until a person settles them, and nothing is retried. A run is journalled as `job.deploy` (outcome only).
* **Verified:** parsing a script Robin wrote, every status state and drift, and real SQLite runs through the routes (creating the record table, recording, refusing a second run and a changed script, destructive acknowledgements, the permission, rollback of the record table with a failed step, drift after a row was deleted behind Robin's back, and the sync), plus the panel (Jest). **Not verified:** a run on PostgreSQL, MySQL, MariaDB, DuckDB or Firebird (the record table's types and the literal-quoted insert have not met those servers), scripts with several statements in one step, or the screen in the running application.
* **Not built:** a record for several targets at once, rollback scripts, running every pending script in one go, reading scripts a person wrote by hand, the record's limits-table row per engine (DD-D23: the cells stay *to establish* until a live check), and ordering by real dependencies between objects.

### Rename and move detection with a mapping review, 27 December 2026 (DD-CMP-03 for the files plan; in part)

In the plan from the structure files against a database (migration preview, written migration, deploy), a database object the files no longer have and a file the database lacks are compared (`source_control.rename_proposals`). **Nothing is ever treated as a rename without the person's confirmation.**

* **Proposals:** same kind, with the object's own name set aside (qualified or bare, quoted or not) and white space and comments ignored, the definitions are **identical** or at least **80% alike**. Each object is in at most one proposal, the best pair first. The screen shows them under *Mapping review* ("Possible renames") with the basis in words, and each one is a checkbox; a pair left unticked stays a drop and a create.
* **Confirmed pair:** the drop and the create are replaced by one **rename** step (not destructive: the data stays) that runs first. If the definition is not identical, a **review** step follows with the difference, because Robin does not write ALTER statements for a changed definition; such a plan cannot be deployed until a person settles it. Objects that refer to a renamed object follow it only where the engine does that.
* **Statements written:** PostgreSQL: rename and move to another schema (`SET SCHEMA`) of tables, views, sequences and indexes (a rename plus a move is two steps); SQLite: tables; DuckDB: tables and views; MySQL and MariaDB: tables and views (`RENAME TABLE`). **Not written:** Firebird (no table rename), SQLite views, routines, types, triggers, constraints, and a move between schemas on any engine but PostgreSQL. For those the proposal is shown but cannot be confirmed, and says so. The server refuses a confirmation that is not a drop and a create of one kind in this plan.
* **Carried through:** the migration script (`-- Step N: RENAME ...`), reading a script back for running (the record), and **Deploy**, which runs a rename without the drops being asked for and keeps the structure of the old object in its receipt.
* **Verified:** proposals, thresholds, one-to-one pairing, each statement per engine and kind with quoting, refusals, a real SQLite rename keeping its rows, the script and its read-back (`tools/tests/test_rename_detection.py`, 6 tests), and the panel (Jest, 2 tests). **Not verified:** the statements against PostgreSQL, MySQL, MariaDB or DuckDB servers, or the screen in the running application.
* **Not built:** pairing two objects the person chooses by hand when Robin proposed neither (the server accepts any such pair; the screen offers only proposals), proposals in live-to-live compare, and a rename of an object whose name contains a dot (names are split at dots when no parts are stored).

### Files against files, 27 December 2026 (DD-CMP-01 files to files, DD-CMP-04 and 05 between states; in part)

Source control can compare **two states of the structure files** without any database (`source_control.compare_states` and `plan_states`; routes `compare_files` and `plan_files`). A state is the **working copy** (the files on disk, committed or not), a **branch**, a **tag** or a **commit**; a name that is none of these is refused, and a name is checked before it is given to Git.

* **Compare:** from the first state to the second: objects **added**, **removed**, **changed** (with *formatting only* marked) and the count unchanged; one object's difference on request (`-` the first state, `+` the second); and the **rename proposals** of the previous section (proposed only). Two states for different engines are refused; a state with no structure files is refused by name.
* **Plan and export:** the steps that would turn the first state into the second, by the same rules as a plan against a database (the first state stands in for the database): renames the person confirmed, creates, review steps and drops (destructive, last), shown as a script or, with the write permission (`dd.source.write`), **written as the next numbered migration** and committed, which Deploy-side tools can then read back and run on a database whose structure is the first state. A plan between two identical states writes nothing.
* **Fix made on the way:** reading a commit's structure files listed the files of the **index** as well as the commit, so comparing an older commit failed when newer files had been committed since. It now lists the commit's own tree.
* **Verified:** two commits, a branch and a tag, the working copy, refusals, one object's difference, the rename in a plan, the written script and its read-back (`tools/tests/test_compare_files.py`, 3 tests; source control tests still pass) and the panel (Jest). **Not verified:** a repository written from a real database of each engine, or the screen in the running application.
* **Not built:** comparing a state against **another repository**, three-way compare (base, ours, theirs) outside a conflict, comparing only some kinds or a folder, and a comparison of the *meaning* of two definitions (it compares text, as the database compare does).

### Pipelines, 27 December 2026 (DD-ETL, DD-D7, DD-D25, in part)

A **pipeline** reads one table of a connected database, passes the rows through steps and writes a table of a connected database (`etl.py`, `etl_store.py`, `etl_routes.py`; page `PipelinesPanel.jsx`). The definition is a plain structure with no SQL text, code or credential (a side names a registered server and a database target) and is kept per person in `pipelines.fdb` beside the design store (`CDEADMIN_ETL_STORE_PATH` overrides the path).

* **Steps:** filter (all or any of the conditions), keep columns, calculate a column (copy, fixed value, upper, lower, trim, join text, first value that is not empty, add, subtract, multiply, divide, convert the type), sort (stable), group and total (count, sum, smallest, largest, average), join or look up another table (inner or left, on equal columns) and add the rows of another table with the same columns. Comparisons with nothing are not true, as in SQL; text compares as text and numbers as numbers.
* **Rows that cannot be transformed** are rejected with the row number, the step and a reason that never repeats the value. The pipeline chooses whether the run stops at the first one (default) or skips and reports them. The output is then fitted to the target's column types by the import conversions; a column the target does not have, a binary target column, or a required target column the pipeline does not fill refuses the run.
* **Preview** reads at most 1,000 rows of each table, runs the steps, shows twenty output rows, every rejection and whether running again gives the same table, and writes nothing. **Run** needs `dd.etl.run`, the target database's name typed and, if the pipeline replaces the target's rows, an explicit confirmation. Everything that can be known is refused **before** a run is recorded. A table of more than 100,000 rows is refused, never cut.
* **Writing** is one transaction on the target (replace empties the table first); a MySQL or MariaDB target table that cannot roll back is refused. A pipeline that replaces is **idempotent**; one that appends says in the result that running it again adds the rows again.
* **Run states (DD-D25):** running, done, failed, unknown. A commit or rollback that is not confirmed is **unknown**, as is a run whose process went away (settled when the page is next opened after an hour). Unknown is never retried: the same pipeline will not run again, and cannot be deleted, until a person has looked at the target and settled the run (recorded with who and when). Only one run of a pipeline goes at a time. Each run records its sources and target (**lineage**), rows read, written and rejected, and the failure by class and code; the activity journal records the outcome only (`job.pipeline`).
* **Fix made on the way:** the import wrote `decimal.Decimal` values with a bound parameter that `sqlite3` cannot bind, so importing a number into a SQLite decimal column would have failed; the SQLite path now binds the number's text and the column's affinity stores it.
* **Verified:** the transformations, the definition checks, the store (runs, a second run blocked, unknown blocking the next, settling) and real SQLite-to-SQLite runs through the routes: preview, a replace run twice with the same table, an append, a failed run that changes nothing, and a commit that does not answer ending as unknown (`tools/tests/test_etl.py`, 10 tests) and the page (Jest). **Not verified:** a run into or out of PostgreSQL, MySQL, MariaDB, DuckDB or Firebird; the screen in the running application; a run of more than a few thousand rows.
* **Not built:** alerts for a failed or stalled pipeline (a schedule shows its state and pauses, but nothing is sent or surfaced in the Health Reporter yet), queued runs, files as sources and targets (DD-D7 lists them), more than one condition or output edited in a single step (steps chain instead), the canvas of the framework screens, schema propagation, and resuming a run part way. The 100,000-row limit and the one-hour stale time are starting figures, not measured ones.


### Scheduled runs: pipelines, capture passes and replication observations, 27–28 December 2026 (DD-ETL, DD-D7, DD-CDC, DD-REP, in part)

A saved pipeline, a change-capture flow or a server's replication observation can run **on a schedule, unattended**, while Robin is locked or minimised. It uses the report scheduler's machinery (`report_scheduler/`) and the pattern BI alerts use: nothing of cron, leases, claims, recovery or credential envelopes is re-implemented (`etl_schedule.py`, `etl_schedule_routes.py`).

* **Authority, one per server:** the owner authorises each registered server the pipeline reads or writes, for 1 to 365 days (owner of the server only; the credentials are captured into an envelope with its own resolver id, `cdeadmin.etl-credential.v1`, that no other feature decrypts). Only the target's authority may write; the sources are read-only. A run never uses a logged-in session's connection: every side is opened from its delegation.
* **Authorising:** needs `dd.etl.schedule` (approved by the owner, 28 December 2026), the target database's name typed, and the effect acknowledged: a *replace* pipeline empties the table every run, an *append* pipeline adds its rows again every run. Running one occurrence now needs `dd.etl.run`.
* **Cron:** five fields and a time zone; at most one run every five minutes. Instants missed while Robin was not running are not caught up (the report scheduler marks late ones failed).
* **The schedule pauses, and says why:** the pipeline was saved again (a schedule is for one saved version; authorise the new one), an authority expired or was revoked, a run ended with an **unknown outcome** (the manual rule holds: nothing runs again until a person has looked at the target and settled it), three failures in a row, or the owner paused it. Resuming moves the start to now.
* **Run:** the same code as a manual run (`run_definition`), recorded in the same run list with the trigger in its detail and the same lineage. The worker runs in the `cde-report-worker` cycle.
* **Capture flows (28 December 2026):** the schedule runs one capture pass, the same code as *Capture now* (`cdc_routes.capture_pass`). A flow can be scheduled when it has a baseline, has not stopped on a change of columns and has no unknown delivery. With a sink, the sink's server is the main one and writes; the source's is read-only; the sink's name is typed and every run's delivery is acknowledged. Without a sink nothing writes and nothing is typed. Saving the flow again pauses the schedule; a flow that stops on a change of the table's columns pauses it (`flow_stopped`) until a person chooses Add or Ignore; an unconfirmed delivery pauses it (`outcome_unknown`) until the sink is checked and settled. Needs `dd.cdc.schedule` (**proposed, not approved**); running one pass now needs `dd.cdc.run`.
* **Replication observations (28 December 2026):** the schedule reads one *server* (not a database inside it) as *Read it now* does and keeps the observation and events in the history, so lag and link events accumulate while nobody watches. The authority is read-only, nothing is typed or acknowledged, and what is written is Robin's own history. Needs `dd.repl.schedule` (**proposed, not approved**), which also covers running one observation now.
* **One table, three kinds:** the schedule table gained `kind`, `subject_id` and `subject_version` (migration `cde_dd_schedule_kinds_v1`, plain `ALTER` statements, no copy of the table). The three kinds share the scheduler, the worker, the cron and expiry rules and the pause rules; the code is `etl_schedule.py` (service), `schedule_kinds.py` (capture and replication) and `etl_schedule_routes.py`. One block (`UnattendedSchedule.jsx`) serves the three pages.
* **Storage:** four tables in the configuration database (`cde_dd_etl_schedule`, `_delegation`, `_credential`, `_occurrence`; migration `cde_dd_etl_schedule_v1`).
* **Not built, said plainly:** a pipeline or capture side that is reached through a chosen database target (the delegation keeps the server's own route, so it is refused), an observation of a database inside a server (its history is kept under the server's own key), a schedule of the replication failover plan (it stays a plan), alerts to a person or the Health Reporter for a failed or stalled schedule, queued overlapping runs.
* **Verified:** the migrations (chain, constraints, cascade, reversal, model/migration columns agree), a scheduled capture pass against real SQLite source and sink (events delivered, a changed column stopping the flow, an unconfirmed delivery pausing the schedule, a re-saved flow pausing it), a scheduled observation and its failures (`tools/tests/test_capture_replication_schedule.py`), the report scheduler's enqueue, claim, transition and expiry on the real models in SQLite, the service rules with a fake scheduler, the delegated resolver, the forced resolver, the existing scheduler, BI alert and pipeline tests, and Jest for the block. **Not verified:** capturing and decrypting real credentials against a live server, an unattended run against PostgreSQL, MySQL, MariaDB, DuckDB or Firebird, nothing seen in the running app, and the front end not rebuilt.

### Change capture, 27 December 2026 (DD-CDC, DD-D5, DD-D24, in part)

A **capture flow** watches one table of a connected database through a key (`cdc_capture.py`, `cdc_store.py`, `cdc_routes.py`; page `ChangeCapturePanel.jsx`; local store `capture.fdb`, `CDEADMIN_CAPTURE_STORE_PATH` overrides the path).

* **Method, stated plainly:** each pass reads the table (at most 100,000 rows) and compares it with the snapshot of the last pass; the differences are the events (insert, update with the values before and after, delete). It works on all six engines and needs nothing on the server, but it reports **what changed between two passes, not every change made**: a row added and removed between passes is not seen, a row changed twice is seen once, a change reversed is not seen. Within a pass events are deletes, then updates, then inserts, by key; that is not the order the changes were made in. This is the method the limits table states for DuckDB; it is used for every engine here. The **log-based methods (PostgreSQL logical decoding, the MySQL and MariaDB binary log), SQLite session changesets and Firebird triggers or log are not built**.
* **Key and columns:** the key is one to eight columns that must identify every row; a pass with two rows of one key, or a row without a key value, is refused and keeps nothing. A column of binary or structured data is not captured and must be left out (refused otherwise). Values are kept as text-safe JSON (a decimal, date or time as its text).
* **Position:** a *baseline* reads the table and keeps it as the starting point; what is there is not an event. A pass saves its events and the new snapshot in one transaction, numbered per flow (older than the last 100,000 events are removed, and the page says where the kept events start). Changing the source, key or columns drops the snapshot and asks for a new baseline; a lost snapshot is never guessed.
* **Schema evolution (DD-D24):** if a tracked column is added (when all columns are tracked), removed or changes type, the pass keeps nothing and the flow **stops** (the default). **Add** takes the table's columns as they are as a new baseline, with no events for the change; **Ignore** keeps the columns already tracked and is refused when one was removed or retyped.
* **Sink and delivery:** a flow can name a table of a connected database. Events are applied in one transaction, each as delete-by-key then insert, so applying one again leaves the table as it was: **at-least-once, harmless to repeat**. Delivery needs the sink's name typed. A failed delivery (rolled back) leaves the events pending for the next delivery; an unconfirmed commit or rollback is **unknown**: the flow stops, nothing delivers, passes or deletes until a person has looked at the sink and chooses *deliver the pending events again* or *it holds every event*. The sink table must have the captured columns.
* **Inspect, export, replay:** events of a range can be read, exported as lines of JSON, or replayed to the sink over a bounded range (at most 5,000 events, not before the first kept event) after typing the sink's name; replay does not move the delivered position. The activity journal records the outcome only (`job.capture`). The permission `dd.cdc.run` (a proposal) guards baseline, passes, delivery, replay and settling.
* **Verified:** the comparison, the key and schema checks, the store (events with the snapshot, positions never move back, unknown blocking, settling) and real SQLite-to-SQLite flows through the routes: a baseline, a pass with delete, update and insert, the mirror in step, replay, export, an unconfirmed delivery ending unknown and settled, a column change stopping the flow with Add and Ignore, and a key that does not identify the rows (`tools/tests/test_cdc_capture.py`, 9 tests), and the page (Jest). **Not verified:** a flow on PostgreSQL, MySQL, MariaDB, DuckDB or Firebird; the page in the running application; a table near 100,000 rows.
* **Not built:** the log-based methods, session changesets, triggers, files as a live sink (export writes a file), a flow feeding a pipeline, per-table flows over many tables at once, and alerts for a stalled flow. The 100,000-row and 100,000-event limits are starting figures, not measured ones.

### Replication history, conflicts and the failover plan, 27 December 2026 (DD-REP, DD-D20, in part)

The existing discovery (`replication.py`, one reading of one connected server) gained three things: history, the conflicts the engine reports, and a failover plan (`repl_history.py`, `repl_store.py`, `repl_routes.py`; page `ReplicationPanel.jsx`; store `replication.fdb`, `CDEADMIN_REPLICATION_STORE_PATH` overrides the path).

* **History:** *Read it now* keeps an observation (role, position, each link's state and health, lag, idle slots, conflicts) per server and person; the last 2,000 observations and 5,000 events per server are kept. **Robin reads when asked, or on a schedule you authorise (below): nothing watches in the background unless you authorise it**, so a gap in the history is a gap in reading. Only the server read is seen; the other servers it names are not connected to.
* **Events** come from comparing a reading with the one before it (the first reading has none): role changed (needs attention), link down or up, link added or no longer reported, new link errors, lag above or back under a limit you set per server (default 60 seconds, a starting figure; seconds only, byte lag is kept in the history), an idle replication slot and new conflicts.
* **Conflicts (DD-D20), read only:** PostgreSQL standby query cancellations (`pg_stat_database_conflicts`) and subscription apply and sync errors (`pg_stat_subscription_stats`); MySQL applier errors (`performance_schema`). MariaDB shows its link errors only and Firebird reports none. Robin resolves nothing.
* **Failover plan, a plan only:** for a PostgreSQL, MySQL or MariaDB replica: checks (link running, lag within the limit), risks (the loss window from lag, a link that is down, conflicts, split brain), and ordered steps with the statement and where it runs (the old primary, this replica, the other replicas). Robin never runs it and nothing on the page can. Firebird (replica mode and `replication.conf` are not visible to a client) and a server that is not a replica are refused with the reason. It cannot know the rest of the topology, and says so.
* **Verified:** the events, the plan for each engine and the refusals, the conflict readings against constructed server answers, the store and the routes (`tools/tests/test_repl_history.py`, 5 tests) and the page (Jest). The PostgreSQL discovery, including both conflict queries, was run against the standalone live PostgreSQL (it is a primary: no conflicts to report). **Not verified:** any reading of a real replica, of MySQL or MariaDB (no live server was available to this run), or of Firebird; a failover; the page in the running application.
* **Not built:** reading several servers into one topology, attention items and Health Reporter services from the events (DD-D17 and section 11), lag charts, MariaDB conflicts and byte-lag limits, and executing a failover (a reviewed native operation per engine).

### Seed and reference data as files, 27 December 2026 (DD-GIT-09, in part)

Decision 13.3 (3 December) put seed data in Git *after 0.4*; the owner asked for it on 27 December 2026, so it is built now. It is a block of Source control (`seed.py`, `seed_routes.py`, `SeedDataBlock.jsx`).

* **Format:** one file per table, `seed/<schema or _>/<table>.jsonl`: one JSON object a line, rows sorted by key (numbers as numbers), so a change to a row is one line in the diff and a person can edit the file and review it in a pull request. JSON lines, not CSV, because a CSV cannot tell an empty text from NULL. `seed/.robin/seed.json` names each table's key and columns with their types. Values are text-safe (a decimal, date or time as its text). A column of binary or structured data is refused. At most 10,000 rows a table: seed data is small.
* **Writing the files** (`dd.source.write`): choose tables and each table's key (one to eight columns that must identify every row; two rows of one key, or a row without a key value, refuse). Every table is read before any file is written, so a refusal writes nothing; the commit is optional and covers the seed folder only.
* **Planning** reads only, from the working copy or any branch, tag or commit: the file's rows against the table's rows **by key**. Rows only in the file are added; rows that differ are updated (only the columns that differ; 1.5 and 1.50 are the same number); rows only in the table are left alone (*upsert*) or deleted (*sync*). A file that does not match its manifest, repeats a key, or holds a value the column cannot take is refused with the line or the reason. A required column the file does not hold is reported.
* **Applying** (`dd.move.write`, as an import): the plan is made again, the database's name typed, a sync's deletions confirmed, and every table is written in **one transaction** (deletes, updates, then inserts, tables in the order listed; a foreign key that refuses rolls everything back). A MySQL or MariaDB table that cannot roll back is refused. An unconfirmed commit is **unknown** and is not retried. Applying files the database already holds writes nothing, so it is safe to repeat. The outcome is journalled (as an import).
* **Fix made on the way:** none to earlier code, apart from allowing the commit helper to commit the seed folder; the SQLite path binds a decimal as its text, as for import and pipelines.
* **Verified:** the format, the key and manifest checks, the plan by key and the application on real SQLite through the routes: written sorted and committed, edited by hand, planned, applied twice (the second changes nothing), sync with its confirmation, a bad file, a committed state read instead of the working copy, and a commit that does not answer (`tools/tests/test_seed.py`, 7 tests) and the block (Jest). **Not verified:** PostgreSQL, MySQL, MariaDB, DuckDB or Firebird; the block in the running application.
* **Not built:** applying seed data as part of a deploy or a branch-to-environment association (DD-GIT-08), foreign-key ordering across tables (list them in order), row-level data comparison beyond seed tables (decision 13.4, after 0.4), masking of seed rows, and keys read from the table's own primary key (the person names the key).

### Column renames, 27 December 2026 (DD-CMP-03, second half)

Inside a table both the files and the database have, a column the database has and the files lack, beside a column the files have and the database lacks, may be one column under two names. It is **proposed** in the same mapping review as an object rename (kind `column`, `from` and `to` of the form `<table file>#<column>`), never assumed, and a confirmed pair becomes one `RENAME COLUMN` step instead of a changed definition to review. It is in the plan against a database, the migration script and its record, Deploy, and the compare of two states.

* **Reading columns:** `source_control.table_columns` reads the column list of a `CREATE TABLE` (quoted names, backticks, defaults holding commas, constraints and keys skipped). It does not run a SQL parser; a text it cannot read as a table gives no proposal.
* **Proposals:** the two columns have the same type; the same definition apart from the name is 100% (marked identical unless several columns fit equally, which is said), the same type with other settings differing is proposed at lower confidence. A column of a different type is never proposed: that is a change, not a rename. One-to-one, the nearest position first.
* **Statements:** `ALTER TABLE t RENAME COLUMN a TO b` for PostgreSQL, SQLite, DuckDB, MySQL and MariaDB (the version each needs is shown beside the proposal); Firebird `ALTER COLUMN a TO b`. Identifiers are quoted per engine.
* **After the rename:** if the renames are the whole difference the table has nothing left to review; if anything else still differs (another column, a setting) a review step remains and shows the difference with the renames applied.
* **Refusals:** a confirmed pair that is not one the plan proposes (another column, a different table, an engine without the statement) is refused with a request to preview again.
* **Verified:** reading columns, proposal and confirmation, remaining review, a type change not proposed, lower-confidence pairs, refusals, the statement for each engine, the script read back, and a real SQLite rename keeping its row through Deploy's runner (`tools/tests/test_column_renames.py`, 5 tests). **Not verified:** a column rename on live PostgreSQL, MySQL, MariaDB, DuckDB or Firebird; the review in the running application (the panel's existing mapping review shows the pairs as `column table.old → new`).
* **Not built:** a column that was renamed and retyped in one change (a drop, an add and a review), pairing two columns the person chooses by hand, dependent views and indexes that name the column (the engine decides what follows), and moving a column between tables.

### Structure drift against the recorded migrations, 27 December 2026 (DD-GIT-05, second reading)

*Is the database still the structure its migrations left?* **Check the structure against the recorded migrations** (Source control, Run migrations and the record) reads the database as it is now and sets it against the structure files **as they were when the latest applied script was committed**, because a script is generated to bring a database to the files it is committed beside. Reads only (`/migrations/drift`).

* **Basis:** the latest script the target records as applied and whose text is unchanged, and the commit that first added that script file. Scripts recorded as applied but changed, missing or unsettled (unknown) are listed and are not used as a basis. Robin does not replay scripts on a scratch database: it has none for most engines, and the committed files are the structure each script was written for.
* **Result:** objects changed in the database (formatting-only differences are marked and are not drift), objects only in the database (not from any migration), and objects the migrations left that are now missing; one object's difference on request. Robin's own `robin_migrations` table is left out.
* **The files moving on:** a second line counts what the structure files have gained, lost or changed **since** that script's commit with no script to carry it (added, removed, changed).
* **Refusals, with the reason:** no migration record table in the target, no script recorded as applied (or only changed ones), or applied scripts not yet committed.
* **Verified:** on real SQLite through the routes: nothing applied, an uncommitted script, a clean match (Robin's record is not drift), a column added and a table created behind Robin's back with the object's difference, files that move on with no script, and an edited script no longer counting as a basis (`tools/tests/test_structure_drift.py`); the block (Jest). **Not verified:** other engines, where the comparison depends on each engine's capture being stable between two readings (the same property structure drift against the files already relies on); the block in the running application.
* **Not built:** a basis other than the latest script (for example, a chosen script), drift for several targets at once, offering a plan that brings the database back to the basis, and a commit-less basis when the repository was started after the scripts ran.

### Large transfers in chunks, resumable, with progress, 27 December 2026 (DD-IO-04, in part)

A block of the Transfer chip (`move_resume.py`, `transfer_store.py`, `resume_routes.py`, `ResumableTransfer.jsx`; routes `/move/resumable/start`, `step`, `jobs`, `settle`, `abandon`). The ordinary transfer above stays one all-or-nothing transaction up to 1,000,000 rows; this one has no row limit and is the way to move a large table. It needs `dd.move.transfer` (no new key).

* **Key paging:** the person names, for each table, the column or columns that identify a row (up to four). Before anything is created Robin checks the key is filled (no NULL) and **unique**, because paging on a key that repeats would skip rows without saying. Rows are read in key order, `WHERE key > last ORDER BY key` with the engine's own limit (`LIMIT`, or `FIRST` on Firebird), never by offset. A key of a kind that cannot be paged on (binary, structured) is refused.
* **Chunks:** 5,000 rows by default, 1 to 50,000. Each chunk is written and **committed on its own** (new tables are created and committed first, so a stopped transfer leaves them in place); the rows written and the last key are the **checkpoint**, kept in a local Firebird store `transfers.fdb` (`CDEADMIN_TRANSFER_STORE_PATH`), with the connections as references and never a secret. Another person's transfer is not found.
* **Progress and stopping, no background work:** each call to `step` works for a bounded time (15 seconds by default, 25 at most; at least one chunk) and returns the rows done, the percentage and each table's state. The page keeps asking while it is in progress; **Stop after this chunk** stops asking. Closing the page or losing the process stops the work the same way. A call that finds another call working on the transfer is refused.
* **Resuming:** the next call reads the checkpoint and carries on after the last committed key. A final count checks the target against the rows written. Rows added or changed in the source behind the paging are not promised.
* **A chunk is recorded as pending before it is committed.** A failed write with a **confirmed rollback** is not unknown: nothing of it was written and the transfer can be carried on. A commit that gets no answer, a rollback that gets none, or a call that went away with a chunk pending makes the chunk **unknown**: it is never retried and nothing after it is written. Robin reads the target's new-row count and shows the two possibilities (*not written* leaves N rows, *written* leaves N plus the chunk); the person settles it, and **Robin refuses a settlement the count contradicts** (and settles neither if the count matches neither). The count is evidence only while nothing else writes to the table. Journalled as `job.transfer` when it ends done or unknown (outcome only).
* **Abandon** marks the transfer abandoned. It removes nothing: the tables and the rows already written stay, and the page says so.
* **Same limits as the ordinary transfer:** the plan, the conversion table, the lossy list and what is not carried (keys, constraints, indexes, defaults) are the same; a target that cannot roll back (a MySQL or MariaDB table that is not transactional) is refused for an append.
* **Verified:** on real SQLite through the routes: key checks (NULL, repeated key, unpageable kind, missing column), the paging condition (single and composite, `FIRST` for Firebird), a transfer carried out in chunks one call at a time with exact counts and a finished transfer not run again, a stopped transfer carried on from the store after the store was closed, a chunk that failed and rolled back and was then carried on, an unconfirmed commit that did apply and one that did not (each settled only as the count allows, a wrong decision refused, nothing written after an unknown chunk until it was settled), a call that went away with a chunk pending, refused starts creating nothing, permissions, another person's transfer, a busy transfer and abandon (`tools/tests/test_resumable_transfer.py`, 9 tests); the block (Jest, 4 tests). **Not verified:** any run involving PostgreSQL, MySQL, MariaDB, DuckDB or Firebird as source or target (keyset comparison of dates and decimals through those drivers, `FIRST` on Firebird, parameter types), a transfer of millions of rows, the block in the running application.
* **Not built:** a key suggested from the table's primary key (the person names it), parallel chunks, a throttle or a schedule, resuming from a changed source (a key that moved), settling by anything other than the count (for example a checksum of the chunk), and removing the tables an abandoned transfer made.
