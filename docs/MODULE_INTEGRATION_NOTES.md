# Module integration: where everything is, and what is missing or partial

*6 December 2026. Written while merging the applications into the seven modules (`docs/MODULE_MAP.md`). Use it as the list to come back to.*

## 1. What was done

The launcher shows the seven modules. Everything that was an application or a platform module is now a **member of one module** and is reached from it:

* **The Applications menu** has one entry per module, in launcher order. Opening it lists the module itself and then its members, so nothing is reachable only from the old flat list.
* **A module with no screens of its own** (Project Manager, Health Reporter, Reporting, Data Developer, Design & Planning) opens a **Home page** that lists its members, each with an Open button. The two modules that have a real surface (Data Navigator, Analytics) list their members in the menu.
* **A safety net:** anything registered that no module claims (an application or a `module.open.*` action) is listed in the menu after the modules, so a new tool is never orphaned. A test fails if a platform module or a hidden application is not claimed.
* The placement table is one file, `web/pgadmin/static/js/cdeadmin_ui/shell/moduleCatalog.js`.

### Placement (the choices marked **assumed** are not made by any module specification: the owner should confirm or move them)

| Module | Members | Placement basis |
| --- | --- | --- |
| Data & Engine Manager (`data-navigator`) | SQL Editor, Command Line | its spec: two surfaces (Data Viewer, SQL Editor); Command Line is a database shell |
| | Discovery Intelligence | **assumed** (finding and understanding data; `DATA_DEVELOPER.md` only says test-data rules *may use* it) |
| | Data Quality, ML & Vector | **assumed** (database-side tooling; no module spec names them) |
| | AI Assistant, AI Interface | **assumed** (AI is optional and cross-cutting; no module spec places it; the AI governance work is host-side) |
| Analytics | BI Questions & Dashboards, BI Library, BI Jobs (the earlier surfaces) | `ANALYTICS_MODULE.md`: kept reachable until retired (AD-15) |
| Project Manager | Project Explorer | **assumed** (project assets; the spec's own surfaces are not built) |
| Health Reporter | Distributed Tracing | **assumed** (observability; no spec names it) |
| Reporting | Templates, Reports, Schedules, Home | designer, report editor, sign-off, send review, schedules (6 December 2026); not checked in a browser |
| Data Developer | Schema Comparison, ETL Designer, CDC Designer, Replication Topology, Migration Planning | `DATA_DEVELOPER.md` names compare, pipelines, CDC, replication and data migration |
| | Screen Mesh Designer | `MODULE_MAP.md` and `DESIGN_PLANNING.md`: stays in Data Developer |
| | Data Contract Manager, Data Lineage, API Designer | **assumed** (the spec says pipelines record lineage for the Data Lineage module; contracts and the API designer are not placed) |
| Design & Planning | ERD & Data Modelling, Cube Designer | `DESIGN_PLANNING.md`: models; the cube designer is hosted here (`CUBES.md`) |

### Not done in this merge

* **No browser check.** The front-end bundle was not rebuilt (it needs the SBN refresh, on hold). Everything is covered by Jest only.
* The Home pages have **no left drawer and no tabbed icon bar** (each module spec names its navigator and sub-tabs; they come with the first real surface).
* The User Dashboard is the opening page but has no launcher entry of its own; a module's menu entry opens a *new instance* of the module (the launcher is stateless by design).
* **Data & Engine Manager** keeps the application id `data-navigator` and the title "Data Navigator" (the mock-ups title the tab that way); its module name appears only in documents. Owner to confirm.
* Platform modules open through their existing `module.open.*` actions, whose permission and AI gating still apply; a module whose action is hidden for the person is simply not listed.
* The five new launcher icons are the glyphs of the mock-ups (a database, a grid, a compass, a hexagon, a table, a code mark and a gear), not designed artwork. Locale text for the new module names and the Home strings was written without a native review.

## 2. Open items from the AI host-authority work

* **A real model has never been called.** The model call, the tool loop, the nested-field rules and the Discovery search and describe tools have run only against a fake transport. Needed: an API key stored by the owner in the host vault (`PUT /cdeadmin/ai/secrets/<name>`), AI switched on in the demo configuration (`CDEADMIN_AI_ENABLED`, host allow-list) and a model profile whose `credentialRef` is `cde-secret://ai/<name>`.
* **Credential fields (fixed 6 December 2026).** A key typed into a credential field of a model profile or an MCP connector is sent once to the host vault (`PUT /cdeadmin/ai/secrets/<name>`) and the profile keeps only `cde-secret://ai/<name>`; a reference of another scheme is refused; and the host's asset validator now refuses a credential reference that is not shaped like a reference, so a typed key can no longer be saved in a project asset (before this, the field's value was saved as it was typed). Not done: the form does not yet show whether a key is stored (the host lists the names at `GET /cdeadmin/ai/secrets`).
* **PostgreSQL cannot be reached by the AI** until the inherited PostgreSQL tree has connected the server ("PostgreSQL must be connected before opening shared studios"); the live check of Discovery covered MySQL, MariaDB, Firebird and SQLite only.
* **Discovery index:** engines other than PostgreSQL-family, MySQL-family, SQLite and Firebird are "cannot index"; each refresh stores a full copy in the sealed log; the PostgreSQL statement has not run live.
* **Live demo state:** disposable `lc-*` project assets, five AI connectors and connection grants were created in the demo estate (project `analytics`) for the live check and not removed.
* **MCP and external-service connectors:** deferred by the owner (`docs/AI_HOST_MCP_CLIENT_DESIGN.md`).
* **Desktop unlock (decided and fixed 6 December 2026).** The first note said the desktop lock accepts an empty password for a user with a hash and that the fix was to require that password. That was wrong for desktop mode: the desktop account's password is a random string made at setup that nobody sees (`user_info_desktop`), so requiring it would lock every desktop user out for good. The unlock now verifies the **master password when one is set** (`validate_master_password`), and stays a screen-privacy lock with no password when none is set; server mode is unchanged (it requires the account password). Tests: `tools/tests/test_shell_authority.py`.
* **Repository gates (fixed 6 December 2026).** The 4 `no-common-engine-branch` violations in `sdk/query_guard.py` are gone: the common code keeps a registry (`register_engine_cancel`) and each engine's cancel call lives in `providers/query_cancel.py`, which the code that runs a guarded query imports. The architecture gate reports 0; `validate_ui_descriptors.py` passes with the lint counts enforced.
* **Lint (fixed 6 December 2026).** ESLint is clean on the AI, Discovery and shell code; the `sqlTab` warning is removed. **Not clean:** `modules/bi_jobs/` has stale `eslint-disable ... react-hooks/exhaustive-deps` comments (the `react-hooks` plugin is not configured, so each is an error) and a few unused `catch (error)` variables: 11 problems (9 errors, 2 warnings) in the module on 6 December 2026, after `BIJobsSurface.jsx` was tidied (it had 10).
* **Test load.** Several shell specs (`SqlEditorSurface`, `DataEditSurface`, `ProjectShell`) time out or fail when about 20 Jest suites run in parallel and pass alone or with `--maxWorkers=3`. Run them that way.
* **How the merge was verified.** Jest only: the module launcher spec, the 20 shell-related suites (161 tests), and the 156 Python shell, dashboard and catalogue tests. The AI Python suite last passed at 490 tests. Nothing was clicked through in a browser.
* Still waiting on SBN: the SBN refresh, the seven uncommitted SBN files, the bundle rebuild and the browser check of every page change since the AI work began (column rules and Discovery index screens, host connectors, the launcher, the Home pages).

## 3. Missing or partial, by module (from the specifications)

*Compiled by a read-only research pass over the module specifications, **before the refresh of section 6, which corrects it where the code had moved on**. States are quoted from the documents; items the documents call built are not listed. I checked only the unlock finding above against the code. One item of the pass is noted as stale: `REPORTING.md` section 3 still lists the document writers as a gap although `report_engine/` now has `document.py`, `html.py` and `markdown.py`.*

Cross-cutting facts from docs/MODULE_MAP.md "The launcher" section:
* **Not done:** module drawers and tabbed icon bars (Home pages have none); the User Dashboard as the opening page's own launcher entry; a browser check (bundle not rebuilt; the SBN refresh it needs is on hold).
* Platform teams (Windows, macOS) must qualify tray, check engine, Git, folder delivery before any claim (ALPHA04_WORK_ORDER section 5).
* SBN team: layout/routing/measurement procedures, golden measurements, SBNN client support, element-identity and ERD-level expansions (DESIGN_PLANNING section 6; ANALYTICS_MODULE P5).
* Master application: "No API exists" (ALPHA04_WORK_ORDER section 5).

---------------------------------------------------------------------

## 1. Data & Engine Manager (docs/DATA_ENGINE_MANAGER.md; also data_navigator_surfaces.rst)

| ID | Item | State as the doc states it | Waits on |
| --- | --- | --- | --- |
| DM-CONN-06 | Connection state icons and connected count independent of an open tree | "Service built" ... "The icons exist; the route and the tile are not built" | a route returning the summary and items; the Connections tile; session layer reporting (section 11e "Not wired yet") |
| DM-CONN-07 | A dropped connection raises an attention item | "Built in the service; not yet reported to" | attention feed/tray (F1) consuming it; session layer (collectors, monitoring connections and idle-socket drops "not yet reporting" per USER_DASHBOARD) |
| DM-TREE-04 | Search across a database's objects by name and kind | Partial | reach on every engine is "verify" |
| DM-MENU-06 | Equivalent utilities for the other five engines | Partial | reachability of inherited tools for non-PostgreSQL engines "verify" |
| DM-MENU-03 / DM-EDIT-04 / DM-SQL-07 | Generate SQL handlers; bulk plan front-end reach; per-engine completion and syntax checks | Built, but marked "verify" | live check |
| DM-EDIT-05 | Every operation complete (not draft) for the six engines | "Gap (in progress)": PostgreSQL 5 blocked, SQLite 10 blocked operations | registered test environments (docs/TEST_ENVIRONMENT_NEEDS.md); owner's order of draft operations (ALPHA04 section 11 item 7) |
| DM-SQL-06 | SQL notebooks | Partial | "UI exists; a store beyond a project asset and validator was not found: verify"; section 10: "Notebook storage" |
| DM-MON-04 | Persistent metric history | "Partial" (only if CDEADMIN_MONITORING_HISTORY is set; otherwise lost at restart) | ScratchBird history work (on hold); F3 shared history store (Health Reporter) |
| DM-MON-05 | A viewer for every engine's dashboard | "Gap / verify" (only `firebird_monitoring`, `relational_monitoring` viewers registered) | viewers, or an honest "none" per engine |
| DM-MON-06 | Alerting on a metric or a dropped connection | "Gap" | per-connection alert source; needed for tray alerts |
| DM-MON-07 | Summary of every monitored connection for the user dashboard | "Gap" | read model over existing collectors |
| DM-OPS-01 | Backup and restore, all native (PostgreSQL native path retired host-tool path "when qualified"; DuckDB checkpointed file copy; embedded Firebird service backup) | reach "verify" | confirming reach per engine; DuckDB backup/restore |
| DM-OPS-03 | Test-data generation surface | "Partial" (back end for five engines) | front-end surface (Data Developer's, decision 4) |
| DM-OPS-06 | Record each backup and each restore drill | "Gap" | a per-database backup and drill history read model (DM-D20 defines it); feeds PM-SYS-02 |
| DM-SEC-02 | MariaDB security descriptor | "Partial: read side built and verified live" | grant and revoke operations not declared in `operations.json`; no grant dialog; "Not yet clicked through" |
| DM-VER-01 | Version currency estate list | specified in decisions (DM-D19), no built state given | table of vendor support end dates kept in-product (DM-D19) |
| DM-ADM-01..04 | Sessions and locks, end session/cancel query, server status, per-descriptor operations | listed as "New requirements"; no built state given | per-engine work, start with PostgreSQL |
| DM-ENV-01 | Environments page (promotion path) | decision DM-D18 only; no built state given | feeds Data Developer |
| (11e) | Session layer reporting: opened/closed/dropped etc. now reported by Data Studio; collectors and idle drops not | partly wired | route, attention feed/tray, Connections tile |
| section 10 | "Live check of every row marked verify"; "remaining inherited-code dependencies for PostgreSQL utilities (DM-MENU-05)" | gaps to close before the gate | owner checkpoint |

Open owner decisions named: owner's order for draft operations (which engine first); who maintains the vendor support-date table was open (answered DM-D19, in-product table); section 12 phase plan "proposed", each phase reviewed by the owner. The spec is "draft for owner review" (not approved).

---------------------------------------------------------------------

## 2. Analytics (docs/ANALYTICS_MODULE.md approved 2026-12-02; ANALYTICS_JOB_MODEL.md)

Phase status as the doc states it: P0 to P7 built/complete (P7 "Conversion built; retirement waits for you"); **"P8 to P9 not started"**.

| ID / phase | Item | State as the doc states it | Waits on |
| --- | --- | --- | --- |
| P7 / AD-15 | Retire the earlier surfaces (bi-designer, bi-library, legacy bi ids) | "The earlier surfaces are not retired" | owner accepting `docs/ANALYTICS_CONVERSION_REPORT.md` |
| P8 | Monitor surface (AN-MON-01), Analytics Settings (AN-ADM-01; FM52-FM54), allowance screens (AN-LIB-20), remaining rows | "not started"; AN-MON-01, AN-ADM-01, AN-LIB-17 (Recents), AN-LIB-20 listed as "none" | phase 8 |
| P9 | Cube explorer (AN-MDL-04 / CB-USE-01), cube datasource (CB-USE-04), time-intelligence displays (AN-Q-21 / CB-USE-03) | "not started" | separate decision; after the module |
| P2 gaps | each engine's options run on one version only (SQLite 3.53.0, DuckDB 1.5.2, MySQL 9.7.0, MariaDB 12.2.2, PostgreSQL 18.3, Firebird 5.0.4), no version gates for older; cube compiler window presets not written; PostgreSQL builder path through the provider tree tested with a stub provider; raw-SQL question path still has own checks (`sqltext.py`) | "Recorded gaps" | owner review |
| P3 gaps | builder not clicked through in the running demo; the form does not edit derived tables, VALUES, LATERAL, scalar subqueries, EXISTS, IN (subquery), GROUP BY expression, numeric conversion with precision, CTE SEARCH (generator has them); locally run query not cached; join fan-out shows in lineage but not as a datasource warning; raw SQL text path | "Recorded gaps" (1) to (5)+ | later work |
| P4 gaps | not clicked through in the demo; a non-owner cannot map a job's connection to their own (shared jobs are for reading definitions and local data); local datasources are per-user copies except owner (shared editable local tables arrive with Common Store) | "Recorded gaps" | Common Store (beta) |
| P5 gaps | not clicked through; QA defect U6 (shell drawers no way back once collapsed) not reproduced; owner screenshot review of displays and dashboards outstanding; TV presets scale only (not separate layouts) | "Recorded gaps" | owner review (owner: no other testing until P5 complete) |
| P5 / SBN | Chart types needing SBN change request: horizontal bars (orientation property), second value axis, step and smoothed lines, bullet, sparkline, true pivot table, Gantt, small multiples, forecast bands, annotations | "Remaining for the SBN team (change request)" | SBN team |
| P6 | Locale catalogues for new delivery strings (AN-DLV-08 to 10, AN-DASH-10, AN-DLV-12) | "Not built yet" | 15 locales extraction |
| P6 | Dashboard-server device fleet | "Not built yet" | - |
| AN-AI-01 | BYOK AI drafting with a real completer | "partial (no model ...)"; "AI drafting is not yet committed" | model completer |
| P6 | No screen for webhook and SMTP/S3 delivery profiles (configured by administrator in app configuration); `actor_kind` person vs agent is caller-declared, server cannot verify; runs only while application and owner's connection are open | "Known limit" | - |
| AN-DS-07 | Kafka datasource forms (ingestion beta) | "none"; job model phase 7 "Not started" | alpha forms; beta ingestion |
| AN-DS-09, AN-SHR-10 | Row, column, domain security | "none", Defer | SBsql (principle 6) |
| AN-DS-05, AN-SHR-11, AN-DS replication | Shared cache by identity; sharing across users (Common Store types); replication into the cache | Defer | Beta (Common Store) |
| AN-DASH-12 | Action buttons / write-back | built in old designer, Defer (AD-8) | native-operation review; local tables only |
| AN-DLV-11, AN-DLV-14 | Public link switch; convert a model's scheduled report to a subscription | none, Defer | AD-5 (no public links in alpha); after delivery mounted |
| AN-Q-12 / acceptance 16.5 | Owner QA of navigator, dashboards, dialogs and every tabbed bar in the running demo; demo seeds extended to every row | acceptance | owner |
| P1 exceptions | table context entry "New BI question from this table..." (13 engines) and SQL Editor "Save as BI question" still open the earlier designer; Firebird dashboard editor still opens it | "Recorded exceptions" | P3 / P5 closure and P7 retirement |
| Parity matrix | partial rows: AN-LIB-07 (properties read-only), 09, 11, 16 (tag remove/rename/delete UI), 24 (import handler), AN-JOB-04 (service-account store beta), AN-DASH-02/03/04/06/09, AN-IMP-08, AN-DLV-07, AN-NAV-03 (MySQL missing), 06, 07 (placeholder icons) | "partial" in the matrix at its last review | rows closed by later phases; acceptance 16.1 requires test references per built row |
| Job model | Common Store; Kafka ingestion; replication; SBsql replaces Firebird as local store | "Beta, not alpha" | beta |

Owner decisions: AD-1 to AD-15 and job model questions are all answered; "Open: none". Outstanding owner acts: accept the conversion report (AD-15); review phases (each phase pending owner review, many "nothing is committed" statements as of 2 Dec); screenshot review (P5).

---------------------------------------------------------------------

## 3. Project Manager (docs/PROJECT_MANAGER.md, draft, "Nothing in this document is implemented by it")

Built (section 15): only the asset registry store and API (`work_store/`, `work.fdb`) and the activity journal (8.2a). No module shell, screens, incidents, work items, planning.

| ID | Item | State as the doc states it | Waits on |
| --- | --- | --- | --- |
| module shell, Work Navigator drawer | Phase 1 | "Not built; recorded as unsurfaced" | phase 1 |
| PM-AST-03 | Spreadsheet-style asset grid (paste, fill down, frozen columns, saved views) | "Not built" - "the API has no screen" | module shell. Acceptance item 1 "not yet met" |
| PM-AST-04/05 | Excel import and export | "Built 28 December 2026" | openpyxl (MIT) added by owner decision |
| PM-AST-10 | Attachments; field kind "file" | "Not built" | shared attachment capability (docs/ATTACHMENTS.md), not built |
| PM-AST-07 | Database assets filled from connections | "Not built" | reading connection state service into the Database type |
| PM-AST-12 | Permissions per asset type | "Not built" (all signed-in users use every type) | shared use through master (PM-D6) |
| PM-D17 | Local list of people (person field holds typed text) | "not built" | - |
| (asset) | Link to a connection stored as text, not checked | gap | - |
| PM-AST-08 | Scheduled reminders; dashboard "expiring assets" line; On call and due soon tile not reading `due_assets` | "Not built" | a scheduler |
| PM-D12 | Activity journal producers: SQL editor, native operation receipts, connection state service (F2), Analytics and ETL runs, attachment events, report sends do not write; scheduled purge and retention setting need interface | "Not built yet" | each is a small call; incident timeline and access-review pack are first readers |
| PM-WI-01..06, PM-SCH-01/02 | Work items, links, list/calendar, milestones, roadmap, team views, maintenance-window calendar, on-call rotations | no code (phase 6 "Planning") | phases 1, 6 |
| PM-LINK (section 6) | Tracker integration read-and-link: Jira first, then GitHub, GitLab, Azure DevOps | no code (phase 3) | provider model |
| PM-INC / PM-REP | Incident record, timeline, automated draft report, editing and sending through Reporting | no code (phase 4) | journal producers; Reporting engine (F5) |
| PM-SUP-01..05 | Runbook on alert, on-call handover log, recurring causes, follow-up actions, response-time figures | no code (phase 5) | Health Reporter alerts; PM-SCH-02 |
| PM-SYS-01..04 | Version currency, backup and restore proof, access review, capacity and growth | no code (phase 5); capacity and access review "after their dependencies" | DM-VER-01, DM-OPS-06, DM-SEC-01, history store F3 |
| section 9 (PM-D9) | Change management | "out of Alpha 0.4" | after 0.4 |
| after 0.4 | Team sharing through the master, ticket queues and SLAs (ServiceNow, JSM, Zendesk), remaining trackers | later | master API |
| tiles | "On call and due soon" and "Open incidents" dashboard tiles | no source | this module |

Open: "Nothing is open ... except items marked verify (the stores named in 8.2, and the extent of Git support for projects), which phase 1 settles, and the tracker list beyond the first four." Spec is not approved ("draft for owner review").

---------------------------------------------------------------------

## 4. Health Reporter (docs/HEALTH_REPORTER.md, draft; "Nothing in this document is implemented by it")

Code today (MODULE_MAP): `health_reporter/` holds only `nagios_parse.py` and `nagios_resolve.py`: "no collectors, no screens". Everything below is unbuilt; the doc's matrix has no per-row state column, only phase plan.

| ID group | Item | State | Waits on |
| --- | --- | --- | --- |
| Phase 1 | Engine core: object model, store and rollups, check scheduler, plugin runner (HR-D9), state engine (soft/hard, flapping, reachability), Nagios parser (partly present) and exporter | not built | - (F3 shared history store and F8 check/state engine are built here) |
| HR-NAG-CFG-01..15 (15 rows) | Object and configuration forms, templates, preflight, Engine settings form for main-config options (CFG-14; table of 140 directives: Mapped 38, Kept 44, Skipped 47, Obsolete 11) | not built | phase 2 |
| HR-NAG-CHK-01..11 | Checking incl. NRPE client (CHK-10) | not built | phase 1; Windows/macOS engines by platform teams |
| HR-NAG-NOT (5), HR-NAG-EVT (2) | Notifications, escalations, event handlers | not built | phase 4; HR-D9/HR-D18 approval of commands; outward-effect switches F13 |
| HR-NAG-CTL (5), HR-NAG-VIEW (7) | Downtime, acknowledgements, comments, forced checks, Status views | not built | phase 3; attention feed (F1) and tray |
| HR-NAG-REP (7) | Availability, trend, histogram, alert reports as Analytics displays (HR-D12) | not built | phase 6; monitoring history as Analytics datasource |
| HR-NAG-IMP-01..05 | Import/export Nagios config (IMP-01..03); state retention (IMP-04, optional); distributed monitoring (IMP-05, later via master HR-D7) | not built (parser only) | master for IMP-05 |
| HR-ORG-01..07 | Containment hierarchy with roll-up, drill, fill from asset registry, drive landscape diagrams and Machines tile | not built | asset registry (PM F7) |
| HR-ATT-01..07 | Photos/documents/links on monitored items, sensitive flag | not built | shared attachment capability |
| HR-DB (section 6) | Database-aware service types for six engines | not built | phase 5 |
| section 8 | Prometheus matrix | "after Alpha 0.4" | - |
| section 9 (HR-D10) | Windows and macOS engines | Linux only first | platform teams |
| Acceptance 12 | 7-day resident run; conformance against reference Nagios Core run; export round trip | none done | - |

Open owner decisions named (sections 5.11 "Not decided here" and screen 33 open items): the Nagios external command file (decisions 2 and 17; working position: not in 0.4); passive listener wire format and handling; unit of "expected every" and stale-time behaviour (freshness); whether and how an old Nagios retention file is read (HR-NAG-IMP-04); `_PLACE` custom field for containment on export (HR-D22 "proposed"). Spec not approved.

---------------------------------------------------------------------

## 5. Reporting (docs/REPORTING.md, draft)

Built (section 3): result export (CSV/XLSX/ODS/PDF/JSON/SQL), SMTP and S3 delivery, scheduler with delegated credentials, Analytics delivery. `report_engine/` now holds `document.py`, `html.py`, `markdown.py` (code exists; the doc's section 3 table still lists the writers as Gap, so the doc is stale on that point).

| ID | Item | State as the doc states it | Waits on |
| --- | --- | --- | --- |
| RP-TPL-01..13 | Template model and designer: blocks, header/footer, styles, parameters, data sources, tables, charts, prompted fields, conditionals, sensitive flag, versions, preview, project assets / Git | "Document template model and designer: Gap" | phase 2 |
| RP-FMT | Writers for DOCX, ODT, Markdown, HTML | built 6 December 2026 (own zipped-XML writers) | opened in Word and LibreOffice |
| RP-RPT | Generated-versus-edited editor, review, sign-off record | built 6 December 2026 (`reports.py`, `ReportEditor.jsx`) | - |
| RP-TRG | Event triggers (incident resolved) | "Gap. Depends on the incident record" | Project Manager incidents |
| RP-D5 | Folder delivery and recipient allow-list | built 6 December 2026 in `report_templates/send.py` (off until the administrator enables it) | - |
| RP-LIB | Standard templates (incident, access review and evidence pack, asset register, estate summary, availability and health) | built 6 December 2026 with visible gaps where the source is missing | incident record, Health Reporter, backup proof |
| shell | Module shell and report store | phase 1 | - |
| after 0.4 | data-condition triggers, object storage and printing, shared templates through the master, tagged PDF, cryptographic signature | later | - |

Open decisions: all nine "answered 2026-12-03" (11 and 11b-d); nothing listed open. Spec not approved.

---------------------------------------------------------------------

## 6. Data Developer (docs/DATA_DEVELOPER.md, draft)

| ID | Item | State as the doc states it (section 3) | Waits on |
| --- | --- | --- | --- |
| F10 | Engine adapters wiring the Schema Comparison, Migration, CDC, ETL and Replication front-end frameworks to back ends | "no engine adapters were found registered: verify"; "screens exist, the data does not yet flow" ("open empty") | adapters (long pole) |
| DD-CMP / DD-DEP | Schema compare and deploy: back-end compare/plan/apply built for six engines | "end-to-end wiring to the front end verify" | adapters; safeguards DD-D8; window check needs Project Manager calendar |
| DD-GIT-01..09 | Database in Git: export live structure to files, compare, migrations, drift, commit/branch/push/pull, branch-environment link, seed data | "Partial. There is no 'database in Git' feature" | Project Manager repository (project has one repo); remotes credentials in encrypted store; seed data after 0.4 |
| DD-ENV | Environments (promotion path) | Data Developer shows path read-only | DM-D18 Environments page |
| DD-IO | Import/export/transfer, large transfers, preview | back end built; one interface over back ends not built | - |
| DD-TD-01/02 | Test data surface | back end five engines, "no front-end surface (DM-OPS-03)"; Firebird through data actions | surface |
| DD-TD-03..05 | Masked copy, suggested rules, verification report | "New" | may use Discovery Intelligence module |
| DD-REP (9.1) | Replication management | back ends built; framework front end | adapters; failover only planned (decision 8) |
| DD-ETL (9.2) | ETL pipelines | "Front-end framework only; no engine adapters or runner found: verify" | runner (reuse `report_scheduler` pattern); transformations in 0.4: filter, project, map, join, lookup, aggregate, sort, union |
| DD-CDC (9.3) | CDC developer | "Built (back end), not connected to the CDC module" | adapters |
| DD-LIM | Limits table (scale limits shown and tested) | figures "fixed in phase 1 from measurement" | measurement |
| Screen mesh designer | belongs here (designs in `design_store/`) | not listed as built | - |
| Windows/macOS | Git, file and long-running features | no claim | platform teams |

Open: row-level data comparison and seed/reference data in Git are "after 0.4"; location of the applied-migration record answered (target, mirrored in Studio store). Spec not approved.

---------------------------------------------------------------------

## 7. Design & Planning (docs/DESIGN_PLANNING.md; docs/CUBES.md)

DP-ERD-01..09 are Built (DP-ERD-08 with known problems). Everything else has no built state given in the table; section 10 is the plan.

| ID | Item | State | Waits on |
| --- | --- | --- | --- |
| DP-ERD-08 | Layered layout, tiling, zoom, SVG | "Built. Known problems: the four levels stack vertically in one tall picture and text is too small to read (finding 44); layout and routing are to be compared with the SBN reference procedures" | SBN team golden measurements; DP-D27 level switch adopted |
| DP-LAND-01..07 | Landscape diagrams: generated and bound hand-drawn, live status from Health Reporter, drift overlay (Ignore, Keep as planned), clicks, dashboard tile, deployment-level elements | not built | Health Reporter status; SBN profiles `network.basic@1`, `network.rack@1`, `c4.deployment@1`; rack view separate (DP-D10) |
| DP-WB | Whiteboard (freehand pen, sticky notes DP-WB-P1) | not built / "Needs the SBN team to confirm" | SBN |
| DP-MM-01..06 | Mind maps linked to work items and tickets | not built | SBN `mindmap.basic@1` (layout, SBNN to be confirmed); Project Manager |
| DP-NOT | Diagram notations; Chen and UML class | "planned, not offered" (DP-D11) | catalogue mappings; SBN |
| DP-DOC-01..07 | Data dictionary, descriptions held in model, element notes (SBNN), Markdown documents, publish via Reporting, history, search | not built | Reporting; SBNN client support |
| DP-SRC-01..05 | Model and SQL files kept in step | not built | DD-GIT-01 layout (Data Developer) |
| DP-D17/D18 | Compare surface tab (Carry/Direction/Effect), destructive-change check ("Check now") | decisions only | - |
| DP-D25 | Cube screen model for hierarchies, KPI bands, perspectives, translations, allocation rule | "Add a screen model to CUBES.md ... draw in next mockup round" | owner mockup round |
| DP-D26/D13 | Cube accept permission; accept disabled until database changes reviewed | decision | - |
| layout storage | `position` and `pinned` SBN properties in place of private annotation | "To confirm with the SBN team" | SBN |
| module shell | Design Navigator, icon-bar tabs Home / surface / View | no shell | phase 1 |

### Cubes (CUBES.md)

| ID | Item | State as the doc states it | Waits on |
| --- | --- | --- | --- |
| CB-MOD-06 | Hierarchies (ordered levels; ragged in 0.4 per decision 7) | New | - |
| CB-MOD-07 | Time intelligence (Gregorian, fiscal start month configurable) | New | - |
| CB-MOD-08 | Calculated measures | Verify | live check |
| CB-MOD-09 | KPIs (fixed set of threshold bands) | New | - |
| CB-MOD-10 | Parent-child hierarchies | New | - |
| CB-MOD-11 | Many-to-many via bridge (allocation: equal split, weighted, flag double count) | New | - |
| CB-MOD-12 | Perspectives | New | - |
| CB-MOD-13/14/15 | Translations; semi-additive (in 0.4, CB-D6); security roles with row filters | Verify ("model layer already knows ... whether the designer exposes them: verify") | designer exposure |
| CB-IMP-01..06 | SML export (first), Ossie export (lossy with loss report), importers: Mondrian, dbt, Cube.js, Microsoft Multidimensional/Tabular; read from a live Analysis Services server (CB-IMP-06) | "None" (deferred in first release; importers in 0.4 per decision 2) | CB-IMP-06 only if it shares the endpoint's XMLA code; published format specifications (clean room) |
| CB-USE-01..07 | Cube explorer, totals/rollups, time-intelligence displays, cube as datasource, save explorer view, Reporting embed, reproducibility manifest | "None (Analytics phase 9, not started)" | Analytics P9 |
| CB-END | Query endpoint for other tools (both protocols, decision 3) | "None" | - |
| scale | 1M members per dimension, 1M cells per explorer query defaults | stated and tested | - |

Open: Cube spec stated "Which importers are in 0.4 is open (section 11)"; then answered (decision 2). Spec not approved.

---------------------------------------------------------------------

## 8. Shared: User Dashboard (docs/USER_DASHBOARD.md section 10d)

Built: page, modes, tile contract, Customise, attention feed, tray code, session reporting for Data Studio, 12 tiles (some with no source).

"**Not built:**" (quoted): My work sources other than connections (SQL history, project store, job library do not report; the journal has no writer for queries or jobs); sources for **Running now**, **Database health** (collectors and shared history store), **Machines and processes** (Health Reporter), **On call and due soon** and **Open incidents** (Project Manager), **Change in flight**; the second attention producer (monitoring); the **master** scope and registration; per-tile permissions (none declared); 15-language catalog entries (English only); **Windows and macOS** tray/notification behaviour (platform teams). Tray and notification code checked against a fake Electron only, "not been run in a real Electron window".
Other items: owner to confirm Customise as a view of the page rather than a designer tab (decision 8); refresh factors x1/x3/x3/x12 are placeholders until the owner confirms (UD decision 3); security finding for the owner: in desktop mode `_verify_unlock_credentials` accepts an empty password for a user who has a hash (not changed); not seen in browser: successful unlock, tray, minimised mode, idle timer.

## 9. ALPHA04 work order (docs/ALPHA04_WORK_ORDER.md)

* Foundations F1..F13 are the shared pieces; status per the module docs above: F1 attention feed built, F2 built (not fully wired), F3 shared history store not built (Health Reporter), F4 journal built (producers missing), F5 report engine not built as specified, F7 asset registry store built (no screen), F8 check/state engine not built, F10 adapters not found, F6 environments not built, F11 permissions, F12 locale pipeline and F13 outward switches ongoing per module.
* Owner must supply (section 11): team/model inventory and calendar; ownership of three long poles (Health Reporter engine, draft operations, Data Developer adapters/streams); platform teams' schedule; contact/timing for master team API and SBN confirmations; who decides cuts and at which checkpoint; order of draft operations. No dates (owner: goal is the final product).
* Release gate (section 7 / checkpoints in section 8): end of Waves 0, 1, middle of 2, end of 3 are owner checkpoints; Wave 5 acceptance and gate not reached.
* External dependencies: SBN project, master application (no API), platform teams, ScratchBird history (on hold; F3 interim), published format specifications.


## 4. Backend with no way to reach it from the interface (from the code)

Method: route definitions grepped under web/pgadmin/cdeadmin/<pkg>; front-end greps under web/pgadmin/static/js excluding generated/. Many packages have no HTTP route of their own: they are services reached through other routes or through POST workspace actions ({action, request}). "No HTTP route" is not "unreachable"; it means no direct route prefix to grep.

| Package | Route prefix (from code) | Front-end callers found |
| --- | --- | --- |
| work_store | `/cdeadmin/work/...` (blueprint `cdeadmin_work_assets`: asset_types, assets, history, restore, bulk, reminders, CSV export/import) | **none found** (no `/cdeadmin/work` string anywhere in static/js). Matches the doc: "the API has no screen". |
| health_reporter | none (only `nagios_parse.py`, `nagios_resolve.py`; not imported by any route) | **none** (no healthReporter/nagios reference in static/js). No backend route either. |
| report_engine | none (document, html, markdown writers; no importer outside itself) | **none**; not wired to any route or UI. |
| report_scheduler | no route of its own; companion worker registered via `register_companion`; used by `bi_jobs/routes.py`, `bi/alerts.py`, `workspace/monitoring_host.py` | Reached by workspace actions `report_scheduler_*` from `cdeadmin_ui/modules/bi/models/modelsClient.js` and `BIModelsTool.jsx` (Models view only). |
| report_delivery | no route of its own; imported by `bi_jobs/routes.py`, `workspace/mysql_alert_delivery.py`, `browser/server_groups/servers/__init__.py` | No direct caller. Delivery profiles are reached indirectly through Analytics delivery calls in `modules/bi_jobs/jobsClient.js` (`${ROOT}/deliveries...`). No screen for the profiles themselves (ANALYTICS_MODULE P6). |
| connection_state | no route of its own; surfaced through `user_dashboard/routes.py` (`/cdeadmin/user_dashboard/summary`) | Through the dashboard client only (`cdeadmin_ui/user_dashboard/userDashboardClient.js`). No dedicated route or Connections-tile route, as the DM doc says. |
| semantic_models | no route of its own (service on `app.extensions`); used by design_store cube routes, `bi/execution.py`, `sdk/actual_engine.py` | Reached by workspace actions `semantic_model_*` from `cdeadmin_ui/modules/bi/modelsClient.js`, `biClient.js`, `sourceCatalog.js` (Models view) and via `/cube/model`, `/bi/model` of design_store from `integrations/ddn/sharedDesignLibrary.js`. |
| design_store | `/cdeadmin/api/projects/<project_id>/designs...`, `/cdeadmin/api/designs`, `/cdeadmin/api/ddn/scene`, `/cdeadmin/api/projects/<id>/library...` (library_routes.py), `/cdeadmin/api/results/limit|usage` (result_routes.py), `/cdeadmin/api/bi-server/dashboards`, `/cdeadmin/designs/kiosk/<id>`, `/cdeadmin/api/ui/descriptor-forms`, `erd/*`, `cube/*`, `screen-mesh/usage`, `where-used` | designs, ddn/scene, cube/bi model, ERD: `integrations/ddn/sharedDesignLibrary.js`, `BIDesignerSurface.jsx`, `StudioTiledCanvas.jsx`; library: `integrations/ddn/libraryClient.js` used only by `BILibrarySurface.jsx` (the legacy library, slated for retirement); kiosk: `BIDesignerSurface.jsx`, `sharedDesignLibrary.js`; descriptor-forms: `objects/DescriptorClient.js`. **`/cdeadmin/api/results/*` (result allowance): none found. `/cdeadmin/api/bi-server/*`: none found** (only the kiosk URL form `/cdeadmin/designs/kiosk`). |
| user_dashboard | `/cdeadmin/user_dashboard/{summary,layout,attention,attention/seen,attention/<id>/acknowledge}`, `/cdeadmin/connections/favourites`, `/cdeadmin/connections/<id>/favourite` | summary/layout/attention: `user_dashboard/userDashboardClient.js`, `layout.js`, `UserDashboardHost.jsx`, `attentionBridge.js`. Favourite routes: **no literal caller found by grep** (tree reads `cde_favourite` from node metadata in `tree/ObjectExplorer/index.jsx`; setting it was not traced to a route call). |
| bi | public embed `/cdeadmin/embed/<embed_id>/{frame,data,cards/<id>/run,drill}` (`bi/embed_public.py`); other behaviour via workspace actions | embed frame URL built in `cdeadmin_ui/modules/bi/embeds.js`; workspace actions via `biClient.js`. Legacy; to be retired (P7). |
| bi_jobs | `/cdeadmin/api/bi/jobs...` (routes.py), `/cdeadmin/embed/jobs/<embed_id>/{frame,view,export}`, `/cdeadmin/kiosk/jobs/<publication_id>` | `cdeadmin_ui/modules/bi_jobs/jobsClient.js` (ROOT), consumed by `BIJobsSurface.jsx`, `index.js`; `Dialogs/FirebirdDashboardEditor.jsx` (`/jobs/import/monitoring`). Public embed/kiosk routes are for external viewers (no Studio caller expected). |
| search | none (`search/opensearch.py` is a provider helper imported by opensearch providers) | none; no HTTP surface. (`api/search` hits in BrowserComponent belong to the pgAdmin object search, not this package.) |
| config_store | none (store/bootstrap/Alembic; imported at app start in `pgadmin/__init__.py`) | none, and none expected: infrastructure. |
| migration | none (`profile.py`, `orm_target.py`; imported by `workspace/project_navigator.py`, `workspace/assets.py`) | no direct caller; reached via workspace project-navigator/assets routes (`/cdeadmin/api/project-navigator/nodes`, `/cdeadmin/api/projects/...`). The ScratchBird migration feature is kept private per owner direction 2026-12-03. |
| visual_admin | none (catalog, control_plane, experience, provider; imported by providers) | no HTTP route; provider-side library. Front end only mentions "visual_admin" in dialogs (e.g. `Dialogs/FirebirdTestData.jsx`, `FirebirdPrivilegeQueue.jsx`, `data/useNativeRowPages.jsx`) as action names, i.e. reached by workspace actions. |
| data_studio | none of its own (`init_app` registers the SQL Editor service; no `route(` in package) | no literal route; the SQL Editor reaches it through workspace actions / provider routes. Not traced to individual callers. |

Summary of packages with no reachable UI found: **work_store** (API only; waits on module shell), **health_reporter** (parser only), **report_engine** (no route, no caller). Partially reachable only via the legacy/Models paths: report_scheduler, report_delivery (no profile screen). Within design_store, `/cdeadmin/api/results/*` and `/cdeadmin/api/bi-server/*` have no front-end caller; the favourite routes have no literal caller.

Caveats: greps match string literals; URLs assembled from variables can be missed (e.g. `${ROOT}/${projectId}/library` in libraryClient was found only via its ROOT constant). Workspace-action reachability for data_studio, migration, visual_admin and search was judged from import graphs, not from tracing every action id.

## 5. Suggested order of work (easiest first)

*Ranked from the gaps above after a shallow look at the code, not from estimates. **Step one of every item is to verify its stated gap**: the specifications are sometimes stale (the Data & Engine Manager document says the Connections tile and route are not built, yet `user_dashboard/summary.py` already builds a `connections` tile from the connection state service; `REPORTING.md` lists writers that now exist).*

**Tier 1: small, no design work**

| # | Item | Why it is small | Needs from the owner |
| --- | --- | --- | --- |
| 1 | ~~Desktop unlock accepts an empty password~~ **Done** (master password when one is set; see section 2) | | |
| 2 | ~~Page and host credential references disagree~~ **Done** (keys go to the host vault; the form does not yet show that a key is stored) | | |
| 3 | **Done** (the refresh, commit `125f7da57`): make the specifications true: check each "not built" row that looks stale (DM-CONN-06/07, `REPORTING.md` section 3, `PROJECT_MANAGER.md` section 15) and correct it | reading code against the table | none |
| 4 | ~~The 4 architecture-gate violations and the lint warning~~ **Done** | | |

**Tier 2: contained, the back end already exists**

| # | Item | Why it is contained |
| --- | --- | --- |
| 5 | **Done (6 December 2026), with the limits recorded in `PROJECT_MANAGER.md` section 8.2a:** the journal now has producers for statements (request and, when the workspace is polled, the end for all six engines' result shapes; live-checked on PostgreSQL), reviewed operations, cached datasource refreshes, report sends, attachment events and page-reported ETL and CDC runs; the purge runs daily and the retention is a setting in Customise dashboard. **Not covered:** durations of ETL and CDC runs, a statement nobody polls again, Analytics job runs other than the cache refresh | the journal is built; the hooks are best effort and write only the user's own entries |
| 6 | **Deferred by the owner (tokens):** locale catalogues. 305 strings (the dashboard's 61 and the delivery, embed, publication, AI draft and kiosk dialogs') were extracted and are waiting for translation into the 14 non-English locales; the whole Analytics module (about 910 strings) is also untranslated beyond those | mechanical, 14 locales, no decisions |
| 7 | **Done (6 December 2026):** dashboard per-tile permissions: the mechanism works end to end and `change_in_flight` names `tools_schema_diff`; the other tiles name none until their modules have a view permission (`PERMISSION_REGISTER.md`) | the tile contract existed |
| 8 | **Done, with a narrower result (6 December 2026):** the two route groups were the earlier designer's, not missing Analytics screens. `/cdeadmin/api/results/*` is the legacy BI designer's result store (nothing writes to it any more) and `/cdeadmin/api/bi-server/*` is the legacy kiosk viewer page that `bi_extensions.py` builds (it is called by that page, not by the shell); both go with the earlier surfaces (AD-15), so no screen was built for them. **The real gap behind them, AN-LIB-19, is built:** Library > Trash > Trash allowance (a dialog for the per-user trash allowance) | routes and services built |
| 9 | **Done, with limits (7 December 2026):** the masking engine, rule suggestions and report (DD-TD-03 to 05), the copy executor (`data_developer/copier.py`, against real SQLite, DuckDB, PostgreSQL, MySQL, MariaDB and Firebird), the Masked copy tab and the Test data tab of the Data Developer module (`modules/data_developer/`, routes `/cdeadmin/data_developer/*`). The host serves PostgreSQL provider endpoints, SQLite, DuckDB, MySQL, MariaDB and Firebird. **Limits:** MariaDB's provider connection was not run (this environment lacks the rebuilt MariaDB connector; the adapter ran on a stand-in client); the Test data tab's opener (`connection.openTool` in `Dialogs/index.jsx`) has no test of its own and needs a browser check; the copy is synchronous with a row limit; no cancel button; an inherited-tree PostgreSQL registration is refused | the owner chose the masking engine first, then asked for the last two parts |
| 10 | **Partly done (6 December 2026):** MariaDB `privilege` and `role` grant and revoke are declared and run against a live MariaDB 12.2.2 (DM-SEC-02). `security.json` stays draft. **Still open:** the `grants.dialog` mapping and a browser click-through before it can be complete; column and package scopes; the provider round trip needs the rebuilt MariaDB connector. | descriptor work; a MariaDB test server is available |
| 11 | **Done, with limits (6 December 2026):** the Project Manager module opens with the Work Navigator as its left drawer (Assets and each type with its count) and the tabs Assets (grid, history, relationships), Import (PM-AST-04) and Home. **Limits:** the Navigator shows only what is built (no Work, Milestones, Releases, Incidents or Runbooks); no attachments panel; no browser check, and the new screens have not been looked at in the shell | descriptor work; unblocks six other rows when their screens exist |

**Tier 3: larger or waiting on something outside this repository**: the Health Reporter engine, Reporting (phases 1 to 6 built on 6 December 2026: template designer, report generation, editor, sign-off, sending, schedules, the PDF, DOCX and ODT writers and the five standard templates; unproved in Word, LibreOffice, a real mail server and a browser, with the incident record, Health Reporter and backup-proof sources still missing: see docs/REPORTING.md), cube hierarchies and time intelligence (KPIs built 6 December 2026 as model and evaluator; the explorer, designer forms for time intelligence, expressions and KPIs, and many-to-many bridges remain), Analytics phase 9 (phase 8 built in part on 6 December 2026: Monitor, read-only Settings and the result-allowance screen as dialogs; editable and per-user quotas, enforcement and the Monitor as its own surface remain), the Data Developer engine adapters (the long pole), Excel and ODS: built 6 December 2026 without a new dependency (`spreadsheet/`: our own XLSX and ODS readers, values only, bounded, and an ODS writer; the Project Manager asset import takes a workbook and a sheet; the SQL editor already exported XLSX and ODS); import into Data Developer and Analytics datasources still to do, the Windows and macOS work (platform teams), and everything that needs the SBN project.

## 6. Specification refresh (6 December 2026)

Each module specification was checked row by row against the code and its tests (seven read-only passes, each limited to its own documents) and corrected where it was stale. Every refreshed document has a **"Refresh, 6 December 2026"** section near the top listing each change with its evidence (a path, route or test) and each row that could not be decided ("unverified 2026-12-06"). I spot-checked the cited commits, test names and the `report_engine` import claim. **Nothing was clicked through in a browser and most tests were read, not run.** The generated mock-up documents (`UI_*_SCREENS.md`) were left as generated; the two notes that mattered were moved into `DESIGN_PLANNING.md` and `USER_DASHBOARD.md`.

**Corrections to sections 3 to 5 above**

| Item | Before | After (evidence in the module document) |
| --- | --- | --- |
| DM-CONN-06 Connections tile and route | "route and tile not built" | built and reachable (`user_dashboard/summary.py`, `/cdeadmin/user_dashboard/summary`, `UserDashboard.jsx`) |
| DM-CONN-07 dropped connection raises an attention item | not reported | built in code and unit tests; the "within a stated time" acceptance is unverified live |
| DM-MON-06 alerting | Gap | Partial (dropped-connection alert built; no per-connection metric alert source) |
| PM-D12 journal producers | none | the connection-state producer is built; query runs, operation receipts, job runs, attachment events, purge and retention still have no caller |
| Reporting document writers | Built, unproved in other applications | Markdown, HTML, PDF, DOCX, ODT, XLSX and CSV writers reachable through the report routes and tested; DOCX and ODT are checked as well-formed packages, not opened in Word or LibreOffice |
| Data Developer: test data | "no front-end surface" | each engine has a test-data dialog (`ui_descriptors/<engine>/tools.json`), not inside the Data Developer module, no masked copy |
| Data Developer: transfer | "transfer service built" | wrong: `workspace/transfer.py` is the tool-instance move protocol; no cross-engine data transfer service found |
| Data Developer: engine adapters | "none found: verify" | confirmed: no production code registers an adapter; Schema Comparison, CDC, Replication and ETL throw `capability_missing`; ETL also has no runner |
| Cubes | most rows "New" or "Verify" | parent-child, perspectives, translations, semi-additive built; hierarchies, time intelligence, calculated measures, many-to-many, security roles partial (model and compiler exist, the designer has no editor); KPIs none; SML and Ossie export built; importers none |
| Analytics | six "nothing is committed" lines, 36 matrix rows | commits named for P2 to P7; rows corrected (tags, recents, DuckDB jobs, delivery and embed UI, sharing, AI drafting now built; AN-DLV-07 shell badge was wrong); P8 and P9 not started |
| User Dashboard | "nothing built but the empty page" | frame, attention feed (one producer), Customise and tray built; six tile sources and the master still missing |

**Findings from the refresh**
* `accept_cube` returns a review plan and checks permission but does not block acceptance until database changes are reviewed, as `CUBES.md` / DP-D13 says it should (unverified; possible gap).
* AI drafting in Analytics was tested only against a local TLS receiver, not a live provider.
* The Customise dashboard screen has no tile settings drawer, no preview-locked mode, no per-tile refresh or permission fields; the Add-a-tile screen is not built.
* Not examined in this pass: the remaining Analytics matrix rows and sections 1 to 12 of the job model; ALPHA04 rows for Analytics, Data & Engine Manager, ScratchBird Engine, Cubes and Design & Planning; F9, F11, F12 and F13.

**Effect on the order of work in section 5.** Item 3 (make the specifications true) is done to this extent. Item 5 (journal producers) is narrower: only the connection-state producer exists, so query runs, operation receipts, job runs and report sends are the work. Item 9 (test-data surface) becomes "bring the existing dialogs into the Data Developer module and add masked copy".

### Second pass (6 December 2026): the areas the first pass left

Six more read-only passes covered the rest: the remaining Analytics matrix rows (all 149 now carry a status note) and the job model, the Data & Engine Manager "verify" rows, the work order and ScratchBird document, Project Manager, Health Reporter and Reporting in depth, and the Design, Cubes, Data Developer and Dashboard leftovers. They corrected several of the first pass's own findings.

**Corrections to the first pass and to section 5**

| Item | First pass said | Second pass found |
| --- | --- | --- |
| Dashboard Session last sign-in | has a source in code | wrong: the `User` model has no such columns and nothing sets them, so the dashboard shows dashes (a gap) |
| Health Reporter alert evaluation | none | wrong: `workspace/mysql_alerts.py` evaluates rules from MySQL-family collector samples (`test_mysql_alerts.py`); other engines unverified |
| Project Manager Git support | assets and Git "already exist in the Project Explorer" | false: the Project Explorer has no Git code; Git exists only for Analytics jobs (`bi_jobs/git_store.py`) and design-store designs |
| Work order draft operations | PostgreSQL 40 and SQLite 113 to finish | none remain (PostgreSQL 73 complete and 5 blocked, SQLite 203 and 10 blocked); the 15 blocked wait on test environments |
| Cube accept gate (DP-D13) | possible gap | confirmed: `accept_cube` applies the cube first and returns `materialization_review_plan` afterwards; no dedicated accept permission |
| ERD layout storage | to confirm | private `scratchrobin.layout` annotation, not SBN `position` and `pinned` |
| DM-MENU-03, DM-MON-05, DM-OPS-03 | Built, Gap, Partial | Partial (no database-object "where used"), Partial (viewers for Firebird, MySQL, MariaDB only), Built in code (all six engines declare a test-data opener; Firebird has no back end) |
| DM-MENU-06 | inherited tools used by other engines | wrong: no non-PostgreSQL engine uses the inherited tools |
| Data Developer `sql_dump` | unfound | DuckDB and SQLite single-stream dump (`providers/{duckdb,sqlite}/sql_dump.py`), reachable from the engine tools menus, not from Data Developer |
| Analytics matrix | 36 rows corrected | 149 checked; many rows the 2 December inventory called built are weaker for jobs (no View tab, column chooser or status pills, no Properties pane, no deprecation or run-as control, no Parameters tab, no delegated credentials; `jobsClient.write()` has no caller; the schedule-preview route has no dialog) |
| AN-NAV-08 | unverified | still broken: `restoreQuestionsTool` passes the wrong props to `BIDesignerSurface` (reached only by restoring a saved layout) |
| Foundations F6, F9, F11, F12, F13 | unstated | F6 promotion path not built; F9 operation bus built, unused by the journal; F11 no permission review (scattered pieces); F12 hand-held catalogue of 705 keys in 14 locales, no extraction tool; F13 AI, embeds, webhooks, report delivery and the monitoring archive are off by default, the BI refresh scheduler and the tray are not |

**Nothing was run live.** Python and Jest were run in places (about 700 tests across the passes, all passing; the PostgreSQL native-tool tests were skipped, 39 of them, so the native-port parity claims were not re-run). The "last reviewed" line was advanced only where every part of a document was checked (`ANALYTICS_MODULE.md`); everything else keeps its earlier date and a Refresh section that says what was and was not read.

**Still not decided anywhere** (needs a running application): the Analytics acceptance section 16.2, finding 44 (the unreadable all-levels ERD view), live behaviour of every Data & Engine Manager row, the tray in a real Electron window, AN-IMP-03 (loading a real Metabase or Superset), AN-DLV-10 (rate limiter across processes), and whether the Analytics job screens match the specification's tab structure control by control.

