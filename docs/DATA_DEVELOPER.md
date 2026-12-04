# Data Developer module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"data import and export, database Git support, schema diff, screen mesh designer, data migration, CDC developer, replication."*
Refined in the planning session of 2026-12-03 around the developer's loop: **capture a database's structure in Git, compare it, plan and deploy a reviewed change, move data, and stream changes.**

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
| **Front-end modules** for Schema Comparison, Migration, CDC, ETL and Replication, each with surfaces, contracts and screen specifications (`web/pgadmin/static/js/cdeadmin_ui/modules/`) | Built as **provider-neutral frameworks**. Their services make no network calls of their own and take engine adapters registered by provider id; **no engine adapters were found registered**: **verify** |
| Comparison options in the Schema Compare workspace (ignore whitespace and comments, include grants, case-sensitive identifiers, include system objects) | Built (front end) |
| **Back-end catalogue comparison** and **schema plan and apply** per engine (`workspace/<engine>_catalog_compare`, `<engine>_schema_plan`, `<engine>_schema_apply`) | Built for the six engines; end-to-end wiring to the front end **verify** |
| **Transfer** between database targets through DDN (`workspace/transfer.py`) and per-engine **import and export** (`native_data_import`, `mysql_data_import`, `mariadb_data_import`, `firebird_data_import/export`, `*_sql_export`, `sql_dump`) | Built (back end) |
| **Test data** generation for PostgreSQL, MySQL, MariaDB, SQLite and DuckDB; named recipes for MySQL and Firebird | Built (back end); no front-end surface (`DM-OPS-03`) |
| **Replication** back ends: PostgreSQL streaming, temporary slots and jobs; MySQL online replicas; Firebird replication | Built (back end) |
| **CDC capture:** PostgreSQL logical change extraction; MySQL and MariaDB continuous binary-log reception; SQLite session and changeset modules | Built (back end), not connected to the CDC module |
| **Git:** design records carry a Git link (`design_store`, `git_link`) and BI jobs have a Git store (`bi_jobs/git_store.py`); a project has one repository for its components | Partial. There is **no "database in Git" feature** |
| ETL pipelines: designer, mapping, preview, schedule, run monitor | Front-end framework only; no engine adapters or runner found: **verify** |
| The report scheduler with delegated credentials (`report_scheduler/`) | Built; the pattern to reuse for scheduled ETL |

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
| DD-GIT-09 | **Seed and reference data** can be kept as files and applied | Open (section 13) |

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
| DD-TD-03 | **Masked copy** of a database or tables into a target: per-column rules (keep, null, fixed value, hash, fake value from a list, shuffle within the column, partial), with **deterministic masking** so joins still match | New |
| DD-TD-04 | **Suggested rules** from column names and content (for example e-mail, names, numbers), as proposals the person confirms | May use the Discovery Intelligence module |
| DD-TD-05 | **A verification report** after a copy: row counts, what was masked, what was kept, and any column left unmasked | A masked copy is never described as anonymised; the report says what was done |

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
