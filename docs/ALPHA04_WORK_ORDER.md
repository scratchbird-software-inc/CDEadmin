# Alpha 0.4 combined work order

**Status: draft for owner review, 3 December 2026. Not approved.** Alpha 0.4 is in preparation and has no release date in this document: dates need the team and calendar, which this plan does not know (section 11), apart from the operating model of section 9.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new document, written that day from the module specifications. Partly refreshed 6 December 2026 (the section below); a second pass the same day re-read the Analytics, Data & Engine Manager, ScratchBird Engine, Cubes and Design & Planning rows and foundations F6, F9, F11, F12 and F13; the date is not advanced because the Data Developer, Health Reporter, Project Manager and Reporting rows and sections 4, 7 and 9 to 11 were not all re-read.*

## Refresh, 6 December 2026

The foundations of section 2 have no state column; their code states on 6 December 2026 are listed here (code exists / reachable from the interface / tested). Evidence is under `web/pgadmin/cdeadmin/` unless stated. Requirements, owners ("Built by"), waves and risks are unchanged.

| ID | State on 6 December 2026 | Evidence |
| --- | --- | --- |
| F1 Attention feed | Code exists, reachable (Needs attention tile), tested; **one producer** (connection state); tray and notifications code tested against a fake Electron only | `user_dashboard/attention.py`, `alerts.py`, `attention_listener`; `tools/tests/test_user_dashboard_layout_attention.py` 28 passed; `runtime/src/js/attentionTray.test.js` 7 passed. No other module calls the feed |
| F2 Connection state service | Code exists, reachable (Connections tile, My work), tested; reports from the Data Studio session layer only, not from collectors or idle drops | `connection_state/service.py`, `runtime.py`, `recents.py`, `tool_connections.py`; `data_studio/studio.py` (`report_session`); `test_connection_state.py`, `test_session_reports_state.py` |
| F3 Shared history store with rollups | **Not found.** `workspace/monitoring_history.py` is the ScratchBird monitoring archive writer (on hold); no shared embedded Firebird history store with rollups | looked at `workspace/monitoring_history.py` and grep for "rollup"; unverified beyond that |
| F4 Activity journal | Code exists (`activity_journal.fdb`, entry kinds, retention, share), tested; **only connection events are written** (listener attached by the dashboard routes); `query_run`, `operation_applied` and `job_run` have no caller outside tests; no screen reads it except My work | `design_store/activity_journal.py`, `connection_state/service.py` `journal_listener`, `user_dashboard/routes.py` `my_work`; `test_activity_journal.py` |
| F5 Report engine | **Partly built**: document model, Markdown and HTML writers, tested; DOCX, ODT, PDF writers, template model, generated-versus-edited editor and sign-off screens: not found. Delivery and scheduler exist | `report_engine/` (`document.py`, `markdown.py`, `html.py`), `report_delivery/`, `report_scheduler/`; `test_report_writers.py`, `test_cdeadmin_report_delivery.py`, `test_cdeadmin_report_scheduler.py`. Reporting module screens: none (`moduleCatalog.js` lists `reporting` with no members of its own and a Home page) |
| F6 Environment tags | Code exists, tested | `endpoints/environment_tags.py`, `ConnectionStateService.set_environment_tag`; `test_environment_tags.py`. **Promotion path not built**: `environment_tags.py` stores and reads the tag only and its docstring says the order of the environments is a separate page (DM-D18); no code for an ordered path found (grep for "promotion" in `cdeadmin/` and `cdeadmin_ui/` finds only the unrelated ERD whiteboard promotion) |
| F7 Asset registry | Store and REST API exist, tested; **no user interface** (no front-end file references `asset_types`) | `work_store/` (`store.py`, `assets.py`, `routes.py`, `asset_csv.py`); `test_work_store_assets.py` |
| F8 Check engine and state engine | **Not built.** `health_reporter/` holds only the Nagios configuration parser and resolver | `health_reporter/nagios_parse.py`, `nagios_resolve.py`; `test_nagios_config.py`. No scheduler, plugin runner or state engine found |
| F9 Operation receipts | **Exists, tested.** An operation bus with access policy, idempotency, a provider receipt readable only by owner or `receipt_readers`, event replay and a JSON store; used by the design store (ERD alter-plan and deployment review adapter). No consumer in the activity journal (F4), as F4 shows | `operations/` (`bus.py` `get_operation(include_receipt=...)`, `models.py`, `store.py`, `adapters.py`); `design_store/erd_extensions.py` `_ensure_erd_review_adapter`; `tools/tests/test_cdeadmin_operation_bus.py` 27 passed. "Receipts and records" as one product-wide record: only what the bus and the providers each keep |
| F10 Engine adapters | **Not built.** The ETL, CDC and Replication services take adapters through `*AdapterRegistry`, but nothing in production code registers one; only specs construct them | grep of `cdeadmin_ui/` for registry use: `ETLService.js`, `CDCService.js`, `ReplicationService.js` define them; `register` callers are in `regression/javascript/cdeadmin/*TestUtils.js` and specs |
| F11 Permissions | **Not built as one permission review; exists in pieces.** None of the new permissions listed in section 2 (design and send reports, sign off, define commands, tracker credentials, view journal, administer the endpoint, passive intake) has a definition: report delivery is governed by configured profiles, allowed formats and an allow-list of recipients (`report_delivery/service.py`), not a permission; the activity journal and `work_store/routes.py` check none; design acceptance takes a caller-supplied `has_scratchrobin_permission` flag (`design_store/routes.py`); BI jobs have sharing levels (`bi_jobs/access.py`); the AI gateway has its own authorization (`ai_governance/authorization.py`); the dashboard tile contract supports a `permission` field and hides a tile when it is missing (`user_dashboard/tiles.py`, `routes.py`) but no tile declares one | files named; no test run |
| F12 Locale pipeline | **Partly: a checked catalogue, no extraction step.** The interface strings live in a hand-held `ui_catalogs.json` (`shell` and `gettext` sections; 14 non-English locales plus English = 15, 705 gettext keys each) with a generated `.js` copy loaded at run time. `tools/tests/test_ui_registry_and_srf_completeness.py` checks that every locale has the same keys, none empty, and that every surface action hint is translated in every locale (2 passed, 6 Dec 2026). No script was found that extracts new strings from components into the catalogue (no tool in `tools/` references `ui_catalogs`), and no check that every new string is translated beyond the hints and the keys already in the catalogue. The separate gettext files `web/pgadmin/translations/<locale>/LC_MESSAGES/messages.po` (14 locales) are produced by `make msg-extract`, `msg-update` and `msg-compile` (pybabel) for the inherited pgAdmin strings. The user dashboard's own text is **not** in the catalogues (only the menu label and hint are); `docs/ANALYTICS_MODULE.md` records its P6 dialog strings absent too | `i18n/ui_catalogs.json`, `Makefile` lines 488 to 494, the test named |
| F13 Outward-effect switches | **Partly: switches exist for some features; there is no common mechanism or log.** Off unless an administrator sets them (`app.config`, default false): AI (`CDEADMIN_AI_ENABLED`, `CDEADMIN_BI_AI_ENABLED`, with host lists), BI embeds (`CDEADMIN_BI_EMBED_ENABLED`), the BI dashboard server (`CDEADMIN_BI_DASHBOARD_SERVER_ENABLED`), BI webhooks and external recipients (host and recipient lists, empty by default), report delivery (`CDEADMIN_REPORT_DELIVERY_PROFILES`, default none), the MySQL sandbox (`CDEADMIN_MYSQL_SANDBOX_ENABLED`) and the ScratchBird monitoring archive (`CDEADMIN_MONITORING_HISTORY`). **Not off by default:** the BI refresh scheduler starts unless `TESTING` or `CDEADMIN_BI_NO_SCHEDULER` (`bi_jobs/routes.py` line 1056); desktop notifications and the tray are raised for warning and critical items with no enabling switch found (`runtime/src/js/attentionTray.js`; quiet hours are optional in `user_dashboard/alerts.py`). Not built, so no switch: command execution, passive listener, endpoint (Health Reporter and cube endpoint); no Git-remote sending code found. That every switch is logged is unverified 2026-12-06 | grep of `CDEADMIN_*` in `cdeadmin/`; `bi_jobs/routes.py`, `bi_jobs/embeds.py`, `bi_jobs/publications.py`, `ai_governance/providers.py`, `report_delivery/__init__.py`; no test run |

**Section 1 rows changed (Starting point cell only):** User dashboard "Empty page today" -> frame, attention feed, Customise and tray built (evidence in F1 and `docs/USER_DASHBOARD.md` section "Refresh"); Project Manager -> store and asset API exist, no screens (F7); Health Reporter -> adds the Nagios parser and resolver (F8); Reporting -> adds Markdown and HTML writers (F5).

**Section 1 rows changed in the second pass (Starting point and Main risk cells; evidence in each row and in the foundation table above):** Analytics (committed phases and what P6 now reaches), Data & Engine Manager ("PostgreSQL 40 and SQLite 113 draft operations" -> no drafts, 15 blocked: recount of `operations.json` gave PostgreSQL 73 complete + 5 blocked of 78, SQLite 203 + 10 blocked of 213, MySQL 123, MariaDB 90, Firebird 41, DuckDB 34), ScratchBird support (confirmed still "no support", evidence added), Cubes and Design & Planning (what the designers now cover and what is still not found; taken from those documents' refreshes, with spot checks of `CubeDesignerSurface.jsx` `submitPerspective` and `submitTranslation`, `compiler.py` `WITH RECURSIVE` and `cube_interchange.py` `export_cube_to_ossie`). Foundation rows F6 (promotion path), F9, F11, F12 and F13 now have a state (table above).

**Other statements changed in the second pass:** risk 3 (draft operations) and the ScratchBird history dependency in section 5 carry a 6 December note (below). **Left as written, not decided (unverified 2026-12-06):** the Data & Engine Manager "39 built, 8 gaps, 8 verify" counts were not recounted (rows moved since: DM-CONN-06, DM-CONN-07, DM-MON-06); Wave 2 and section 11 item 7 still speak of finishing draft operations (the plan text is the owner's order of work; the state is in section 1); risk 1 to 2, 4 to 8, 10 to 14 are judgements about the future, not status statements, and were not changed. Risk 9 ("new strings are not yet extracted for any locale") is only partly checkable: see F12 (no extraction step found; the catalogue has 705 strings in 15 locales). Risk 11 (Analytics not closed) still true: P8 not started and the conversion report not accepted (`docs/ANALYTICS_MODULE.md`). The header "last reviewed" line is not advanced: the Data Developer, Health Reporter, Project Manager and Reporting rows and sections 4, 7 and 9 to 11 were not all re-read. Data Developer:  "no engine adapters" confirmed (F10); the rest not re-read. The "10 tiles" in the User dashboard row is requirement text; the catalogue now has 12 (`tiles.py`).

This is the one plan that joins the module specifications. It shows what the modules share, what must exist first, the order of work, the risks to the release gate, and the gate itself.
It does not replace the specifications: each module's own phases and acceptance stay in its document. Sizes are **relative** (S, M, L, XL) and come from the number of requirements and how much is new; they are not time estimates.

## 1. The scope in one table

| Workstream | Specification | Requirement rows | Starting point | Relative size | Main risk |
| --- | --- | ---: | --- | --- | --- |
| Analytics (finish) | `docs/ANALYTICS_MODULE.md` | 149 | Phases 0 to 7 built and committed (the last is `f488b4aa8`); the P6 delivery, embed, publication and AI-draft dialogs are reachable (`modules/bi_jobs/`); Monitor and settings (P8) not started (no Monitor surface found) and retirement of the older BI screens not done (earlier surfaces still members of the module, `shell/moduleCatalog.js`); cube parts moved (`CUBES.md`). Row-by-row status is in that document's refresh of 6 Dec 2026 | M | Owner acceptance of the conversion report; locale catalogue |
| Data & Engine Manager | `docs/DATA_ENGINE_MANAGER.md` | 59 | 39 rows built; 8 gaps; 8 to verify (counts as of 3 Dec; since 6 Dec DM-CONN-06 and 07 are built and DM-MON-06 partial, not recounted: unverified 2026-12-06); **no draft operations remain: `ui_descriptors/*/operations.json` now holds PostgreSQL 78 (73 complete, 5 blocked) and SQLite 213 (203 complete, 10 blocked), the 15 blocked waiting for test environments (`docs/TEST_ENVIRONMENT_NEEDS.md`)** | L | The draft operations (owner: finish all) |
| User dashboard | `docs/USER_DASHBOARD.md` | 10 tiles, 4 modes | Frame, four modes, 12-tile catalogue (6 with a source), attention feed, Customise and tray code built and tested (6 Dec 2026); six tiles and the master have no source | M | Depends on four other workstreams for its tiles |
| Project Manager | `docs/PROJECT_MANAGER.md` | 29 | Project store and the asset registry store and API exist (`work_store/`, tested; no screens, 6 Dec 2026); everything else new | L | Activity journal; ten tracker or asset integrations |
| Health Reporter | `docs/HEALTH_REPORTER.md` | 57 | Database collectors, and the Nagios configuration parser and resolver (`health_reporter/`, tested, 6 Dec 2026); **no machine monitoring, scheduler, plugin runner or state engine** | **XL** | Clean-room Nagios parity; three platforms |
| Reporting | `docs/REPORTING.md` | 13 | Template store, designer, generation, report editor, sign-off, sending, schedules and the five standard templates exist; PDF, DOCX, ODT, XLSX, CSV, Markdown and HTML writers exist (`report_engine/`, `report_templates/`; 153 tests, 27 Dec 2026); DOCX and ODT opened in LibreOffice 26.8 on 27 Dec 2026 (ODT table styles fixed), not yet in Word; screens never run in a browser | L | DOCX and ODT writers; five standard templates |
| Data Developer | `docs/DATA_DEVELOPER.md` | 31 | Back ends exist; front-end frameworks have no engine adapters | **XL** | Seven areas; CDC for six engines; ETL |
| Design & Planning | `docs/DESIGN_PLANNING.md` | 34 | ERD built (four levels, import, whiteboard promotion, alter plan, drift for deployment diagrams, server layout; reachable from the module Home page with the Cube Designer); documentation, landscape, stand-alone whiteboard, mind maps and the Chen, UML and general notations not found in code (refresh of 6 Dec 2026 in `docs/DESIGN_PLANNING.md`) | L | SBN behaviours still to confirm |
| ScratchBird support | `docs/SCRATCHBIRD_SUPPORT.md` | 15 requirements, 10 connector rows | **Not in Alpha 0.4 (owner, 31 December 2026): blocked until the ScratchBird Engine is ready.** **No ScratchBird Engine support exists** (confirmed 6 Dec 2026: no `ui_descriptors/scratchbird/` and no provider under `providers/`; the engine id `scratchbird` is deferred in the operational workspace audit and its parity-runner scenario raises `disabled pending handoff`); the Firebird provider (133 modules, `ui_descriptors/firebird/`) is the template | L | A moving target; the ScratchBird project's interfaces (section 8 of that document) |
| Cubes | `docs/CUBES.md` | 31 | First release built; in the designer since: perspectives, translations, semi-additive measures, parent-child (recursive CTE) and SML and Ossie export; partly built: hierarchies, time intelligence, calculated measures (model only, no editor), many-to-many (validates only), security roles; still new: KPIs, explorer, cube datasource, importers and an endpoint (refresh of 6 Dec 2026 in `docs/CUBES.md`) | **XL** | Both endpoint protocols |

## 2. Shared foundations

Several workstreams need the same pieces. Each is built **once**, by the workstream marked, before its consumers.

| ID | Foundation | Built by | Needed by |
| --- | --- | --- | --- |
| F1 | **Attention feed:** one feed that every module writes to; severity, seen, acknowledged; the tray or taskbar item and desktop notifications | User dashboard | Dashboard, Data & Engine Manager (dropped connection), Health Reporter (alerts), Project Manager (renewals, incidents), Data Developer (failed deploys, pipelines, lag), Reporting (reports awaiting sign-off), Analytics alerts |
| F2 | **Connection state service and events:** defined, connected, failed, by engine, and a change event | Data & Engine Manager | F1, dashboard Connections tile, Project Manager (database assets, incidents), Health Reporter, Data Developer (environments) |
| F3 | **Shared history store with rollups** (one local embedded Firebird store; **the standalone store, not only an interim one**) | Health Reporter | Database dashboards, dashboard trends, capacity (`PM-SYS-04`), Analytics data source |
| F4 | **Activity journal:** per-user record of queries run, changes applied, connections used, with times, no SQL text by default | Project Manager | Incident timeline, access review evidence pack, Reporting |
| F5 | **Report engine:** template model, document writers (PDF, DOCX, ODT, Markdown, HTML), generated-versus-edited editor, sign-off, send preview, recipient allow-list | Reporting | Incident report, access review, asset register, estate summary, availability and health, data dictionary |
| F6 | **Environment tags and promotion path** on connections | Data & Engine Manager | Data Developer, dashboard, production confirmation |
| F7 | **Asset registry** | Project Manager | Health Reporter (hosts), landscape diagrams, version currency, backup proof, estate summary |
| F8 | **Check engine and state engine** | Health Reporter | Dashboard Machines tile, landscape status, incidents, replication and capture lag as services |
| F9 | **Operation receipts and records** (exists) | Data & Engine Manager | Journal, deployments, incident timeline, access review |
| F10 | **Engine adapters** wiring the front-end frameworks to the existing back ends | Data Developer | Compare, ETL, CDC, replication |
| F11 | **New permissions:** design and send reports, sign off, define commands, tracker credentials, view journal, administer the endpoint, passive intake | Each module; one permission review | All |
| F12 | **Locale pipeline:** extraction of every new interface string for the 15 locales, run in every wave | Shell | All |
| F13 | **Outward-effect switches:** every feature that sends or listens (notifications, e-mail, commands, passive listener, endpoint, Git remotes) is off until enabled and logged | Each module | Security review |

## 3. Dependency order

```
Wave 0  verify and settle  ──────────────────────────────────────────────┐
Wave 1  F1 F2 F3 F4(design) F5(core) F6 F11 F12 ; Analytics P8 ───────────┤
Wave 2  module cores in parallel ────────────────────────────────────────┤
          dashboard frame · PM assets · HR engine · DEM draft operations
          DD source control / compare / deploy · Reporting designer
          cube modelling · D&P documentation
Wave 3  integration and the first streams ───────────────────────────────┤
          incidents and reports · trackers · HR status, control, links
          dashboard Health / Attention / Running · DD import, test data, replication, ETL
          cube explorer and datasource · landscape, whiteboard, mind maps, notations
Wave 4  hardest and last ────────────────────────────────────────────────┤
          CDC · HR database-aware services · cube endpoint and importers
          Windows and macOS engines · Organisation tile and master registration
Wave 5  acceptance, security review, documentation rewrite, gate ────────┘
```

**Critical path** (the longest chain that cannot be shortened by adding people to other work): F1 and F2 → dashboard frame and incidents → the incident report (needs F4 and F5) → acceptance. Three **independent long poles** run beside it and could each decide the gate: the Health Reporter engine (F8), the Data & Engine Manager draft operations, and the Data Developer adapters and streams (F10).

## 4. The waves

### Wave 0: verify and settle (every workstream)

* Live check of every row marked **verify** in each specification, and fill the **limits tables** (Data Developer section 10, Cubes section 9); record results in the documents.
* Confirm with the SBN team, through the owner, the behaviours listed in `docs/DESIGN_PLANNING.md` section 6.
* Confirm the Microsoft, Mondrian, dbt and Cube.js formats and versions from their published specifications (`docs/CUBES.md` CB-IMP-05).
* Resolve the Nagios parity tension (`docs/HEALTH_REPORTER.md` section 11, decision 2).
* Settle the questions of section 11 here.
* **Exit:** each specification's open items are closed or turned into dated tasks, and the sizes in section 1 are revised.

### Wave 1: foundations

F1 to F6 and F11 to F13 (section 2). **Exit:** each foundation has a documented interface, a live demonstration with one producer and one consumer, and tests. In parallel: Analytics phase 8, and the owner's review of the conversion report so the older BI screens can retire.

### Wave 2: module cores (parallel)

| Workstream | Work in this wave | Specification phase |
| --- | --- | --- |
| User dashboard | The four modes; the tile contract; Session, Connections, My work, Quick starts; the designer edit path | `USER_DASHBOARD` phase 1 |
| Project Manager | `work.fdb`; the asset registry with the grid, import and export, history, dates | `PROJECT_MANAGER` phases 1 to 2 |
| Health Reporter | Object model and store; scheduler; plugin runner under the command rules; state engine; Nagios parser and exporter | `HEALTH_REPORTER` phase 1 |
| Data & Engine Manager | Draft operations, engine by engine, with receipts; the MariaDB security descriptor; recents and favourites; dashboard viewers | `DATA_ENGINE_MANAGER` phases 1 to 3 |
| Data Developer | One engine's adapter end to end as a proof; structure as files; ordered migrations; compare; the four deploy safeguards | `DATA_DEVELOPER` phases 1 to 2 |
| Reporting | The template designer; PDF layout; the first writers | `REPORTING` phases 1 to 3 |
| Cubes | Hierarchies, calculated measures and KPIs, then time intelligence | `CUBES` phase 2 |
| Design & Planning | The ERD surface fixes; the data dictionary and Markdown documents | `DESIGN_PLANNING` phases 2 to 3 |

### Wave 3: integration and the first streams

| Workstream | Work in this wave |
| --- | --- |
| Project Manager | Incidents (the record, timeline from F4, draft report through F5); runbooks; the handover log; trackers (Jira first, then GitHub, GitLab, Azure DevOps); follow-up actions; the planning surfaces |
| Health Reporter | Configure forms, Status and Control surfaces, notifications and escalations, downtime linked to the calendar, links to incidents and runbooks |
| Dashboard | Needs attention, Running now, Database health tiles; the tray and notifications for the first two producers |
| Data Developer | Import and export; test data and masked copies; replication management; ETL pipelines |
| Reporting | Edit, review, send; approved recipients; sign-off, schedules and the incident-resolved trigger; the standard templates |
| Cubes | Parent-child, many-to-many, perspectives and translations; the cube explorer; the cube datasource; time-intelligence displays |
| Design & Planning | Model and files kept in step; landscape diagrams; whiteboard; mind maps; Chen, UML and general diagrams |
| Systems and support capabilities | Version currency, access review, backup and restore proof, recurring causes |

### Wave 4: the hardest, built last

CDC (PostgreSQL and MySQL/MariaDB first, then SQLite, Firebird and DuckDB with their stated limits); Health Reporter database-aware services; the cube endpoint (REST and XMLA) and the importers (Mondrian, dbt, Cube.js, Microsoft); the Windows and macOS check engines with the platform teams; the Organisation tile and master registration (when the master's API exists); capacity and growth once enough history exists.

### Wave 5: acceptance and gate (section 7)

## 5. Dependencies outside this repository

| Dependency | Needed for | Owner | Risk |
| --- | --- | --- | --- |
| **SBN project** | Mind maps, Chen, UML, general diagrams, SBNN notes, deployment vocabulary, layout and routing procedures, golden measurements | SBN team | Behaviours beyond the profile ids are to be confirmed |
| **Master application** (a separate product) | The Organisation tile, central tokens, shared stores, distributed monitoring | Master team | **No API exists.** Without one the Studio side can show only registration and empty states |
| **Platform teams** (Windows, macOS) | The check engine, tray and notifications, folder delivery, Git and long-running features, resident behaviour | Platform teams | No claim of Windows or macOS support until their evidence exists |
| **ScratchBird history** | The permanent history store | ScratchBird team | On hold (owner); F3 is the interim store (6 Dec 2026: the F3 store is not built; only the monitoring archive writer `workspace/monitoring_history.py` exists, off unless `CDEADMIN_MONITORING_HISTORY` is set) |
| **Published format specifications** | Microsoft, Mondrian, dbt, Cube.js importers | Us | Clean-room; versions to confirm |

## 6. Risk register

Ranked by how likely they are to move the gate. "Candidate cut" is a way to reduce the risk **if the owner decides** to; none is decided.

| # | Risk | Why | Mitigation | Candidate cut |
| --- | --- | --- | --- | --- |
| 1 | **Scope against capacity** | Nine workstreams, three XL, all in 0.4, and the plan does not know the team size or calendar | The wave checkpoints (section 8) re-size with real figures | Section 6 cuts, in the order below |
| 2 | **Health Reporter engine** | A clean-room Nagios Core engine with a graphical interface and import and export, built from nothing, on three platforms | Build the engine core as its own early stream; conformance tests against an external Nagios Core | Windows and macOS engines after 0.4; passive intake |
| 3 | **Draft operations** | PostgreSQL 40 and SQLite 113 to finish; some may not be viable on an engine (**6 Dec 2026: no draft operation remains; 15 are blocked on test environments, PostgreSQL 5 and SQLite 10, `docs/TEST_ENVIRONMENT_NEEDS.md`; the risk is now the test environments**) | Order by user value; state non-viable ones with the reason | Non-viable and low-value SQLite operations, stated plainly |
| 4 | **Data Developer breadth** | Seven areas, frameworks with no adapters, CDC on six engines | Prove one engine end to end first; CDC last | CDC for Firebird, SQLite and DuckDB; ETL transformations beyond the core set |
| 5 | **Cube endpoint and importers** | Two protocols and five importers on top of six new modelling constructs | Endpoint last; importers one at a time with loss reports | The XMLA interface; the live Analytics Services read; one importer |
| 6 | **Master API missing** | The Organisation tile and distributed work cannot be built without it | Ask the master team for the API outline in Wave 0 | The Organisation tile |
| 7 | **Platform qualification** | Windows and macOS engines, tray, and files need their teams | Agree the schedule in Wave 0 | Windows and macOS claims after 0.4 |
| 8 | **Unknowns in `verify` rows** | About 30 places across the specifications are marked verify, and the two limits tables still have many "?" cells; any of them may hide a larger gap | Wave 0 is a verification pass with a re-sizing at the end | |
| 9 | **Interface strings for 15 locales** | New strings are not yet extracted for any locale; each wave adds more | F12 in every wave | |
| 10 | **Security surface** | Notifications, e-mail, command execution, a passive listener, an endpoint and Git remotes are all outward-facing | Every one off by default and logged (F13); one security review in Wave 5, with early reviews of the command runner and the endpoint | |
| 11 | **Analytics not yet closed** | P8 and the conversion acceptance are open and other work reads from it | Keep Analytics P8 in Wave 1; owner review of the conversion report | |
| 12 | **SBN behaviours** | The profile ids exist; behaviours are to confirm | Wave 0 confirmation; fall back to "planned, not offered" (DP-D8) | The notation that is not ready |
| 13 | **Human review is the bottleneck** | Two AI critics on every change (owner) means the human sees every change's packet; a 24/7 cycle can produce more packets than a person can review | Packets are short and evidence-based; a throttle pauses authors when the review backlog passes a set size (section 9.6); reviewers sample the diff on doubt | |
| 15 | **ScratchBird Engine is a moving target** *(no longer a risk to 0.4 since 31 December 2026: support is not in 0.4)* | Under heavy development; Studio needs capability reporting, catalogue views and client guidance from the ScratchBird project that may not exist yet | Version gates; ask early (`SCRATCHBIRD_SUPPORT.md` section 8); show unknown, never supported | The distinctive management facilities |
| 14 | **Correlated errors and licence limits** | Models from one family can share blind spots; subscription licences have usage windows and concurrency limits that a 24/7 plan can exhaust | Critics are from different model families from the author and from each other; evidence of runs is required; streams are sized to the licence limits | |

**Candidate cuts in order of least harm** (for the owner's decision, not made): the XMLA interface and the live Analysis Services read; the Organisation tile; Health Reporter on Windows and macOS; CDC for Firebird, SQLite and DuckDB; passive intake; non-viable SQLite operations; mind maps; Chen and UML.
Cutting is always stated in the product as "planned" or "not viable, because", never hidden (`DD-D9`, `DP-D9`).

## 7. The release gate (consolidated acceptance)

*Since 1 January 2027 the conditions and their state are kept in `tools/status_report/release_gate.json` and shown in the status report. That day the owner set what Alpha, Beta and Gold mean, which changes conditions 1, 4, 5, 6 and 14 below. `docs/RELEASE_GATE.md` has the decisions; where it differs from this list, it applies.*

Alpha 0.4 is released when **every** item below holds. Each module's own acceptance list (its section 9, 12 or 8) is part of this; the items below are the cross-cutting ones.

1. **Each module's acceptance list passes,** with the evidence recorded in the module's document.
2. **Judged per connection, workflow and dashboard,** not per element (`AGENTS.md`, 2026-12-02).
3. **Limits are stated:** every limits table is complete, and every feature an engine cannot support says so with the reason.
4. **Resident run:** Studio runs for seven days, locked and minimised, with checks and collectors active, bounded memory, and an alert delivered to the tray.
5. **Security review** of every outward-facing feature (F13), with each off by default and logged; no credential in any file, report, plan or log.
6. **Interface:** plain language everywhere; each module installs its menus, icon bar and drawers on entry and removes them on exit; **all 15 locales** switch without a restart, with no untranslated new string.
7. **Stores:** the new local stores (`work.fdb`, the history store) create, upgrade and back up cleanly, with no data lost on upgrade from the current build.
8. **Licences:** every new dependency, and every clean-room implementation, is recorded with its licence and attribution; no code copied from Nagios, Metabase, Superset, Microsoft or other tools.
9. **Documentation:** the README, wiki and website are rewritten from `docs/AUDIENCE_AND_TARGETS.md`, with every claim marked available, in 0.4 or planned; `docs/DOCUMENTATION_STATUS.md` shows how current each document is; the findings list has no open item that contradicts a claim.
10. **Platforms:** a platform is claimed only with its own team's evidence.
11. **Honest labelling:** the product says Alpha 0.4, not for production use, promises nothing, and shows its build date and time.
12. **Standalone:** Studio installs and runs completely with **no ScratchBird server or install, no master application and no external database server**; its local stores (`user_configuration`, designs, work, history) use the bundled embedded engine (embedded FirebirdSQL now, the ScratchBird Engine's embedded engine later), and the installer includes it for each platform with its licence recorded (owner, 2026-12-03).
13. **No non-public ScratchBird detail** appears in any file. *(Changed 31 December 2026, owner: the ScratchBird native connector is no longer a condition of the 0.4 release. The number is kept.)*
14. **Installable:** a person on Linux, Windows or macOS can install and run it **without building from source** (owner, 2026-12-03). A platform is claimed only with its own evidence.
15. **Public and attributable:** the README and CONTRIBUTING state that development is AI-assisted with human review and say how contributions are handled; the changelog for the release says what it can do.

## 8. Checkpoints for the owner

* **End of Wave 0:** the revised sizes, the closed verify rows, and the decisions of section 11. The first chance to cut or to move the gate.
* **End of Wave 1:** foundations demonstrated. The second chance.
* **Middle of Wave 2:** the Health Reporter engine and the draft-operation rate are known; the long poles are visible.
* **End of Wave 3:** what remains is the hard last wave; the third chance, and the last sensible one.
* After each phase of each workstream, the owner reviews before the next starts (the existing working rule).

## 9. Operating model for 24/7 AI-assisted development (owner, 2026-12-03)

Context from the owner: multiple AI models on professional licences, multiple machines to run them on, and a 24/7 development cycle in which several AI models critically review each other's work, followed by human review.

### 9.1 Owner decisions

| # | Decision |
| --- | --- |
| OP-D1 | **Branch per stream, human merges.** Each workstream's agents commit to their own branch continuously. A human reviews a packet and merges to `master` at set points. `master` only holds reviewed work. |
| OP-D2 | **Two independent AI critics on every change** before it reaches the human. |
| OP-D3 | **The human reviews a packet** (section 9.4), not every diff, and opens the diff when the packet raises a doubt. |
| OP-D4 | **An isolated worktree per agent with its own build output, port and demo state;** shared, read-only engine containers; dedicated machines for long builds, the full test suite and the seven-day resident run. |

This replaces the present rule that every commit and push waits for a person's explicit word (it stays in force until the owner switches to this model, stream by stream).

### 9.2 Roles

* **Author:** an AI session that implements one task from a module specification.
* **Critic A and Critic B:** two AI sessions, each a **different model family from the author and from each other where the licences allow**. They review independently and cannot see each other's findings until both have reported.
* **Runner:** a machine that executes the gates and the live checks and records their output. A runner has no opinion; its output is the evidence.
* **Human reviewer:** merges, samples, decides disputes, and owns the specifications and the cuts.
* **Integration owner:** a named person or agent who resolves cross-stream conflicts at merge points, with the same review.

### 9.3 The flow of one change

1. **Task.** A task names the specification rows it satisfies and its definition of done: the code, the tests, the descriptor gate and lint, the new interface strings extracted for the locales, the specification rows' states updated, the live evidence recorded, and the documentation changed.
2. **Author checks.** The author runs the affected tests, the descriptor gate and lint, and a live check in its own worktree, and commits to the stream branch.
3. **Automated gates** on a runner: unit and interface tests, the descriptor and lint gates, the secret scan, the licence and attribution check, the locale-extraction check, and a build where the change touches the front end.
4. **Critics A and B** each receive: the specification rows, the diff, and the gate output. They do **not** receive the author's summary or conclusions. Each must run what it can (tests, a live check) and must say what it ran. A finding has a severity, the evidence (file and line, or a failing scenario) and a suggested fix; a claim without evidence is not a finding. Critics do not edit the code.
5. **Disposition.** The author resolves every finding as *fixed*, *rejected with the reason* or *deferred with a task*. The critic who raised a finding re-checks its fix. If the two critics disagree with each other or with the author's rejection, the item goes to the human in the packet.
6. **Packet** assembled automatically (section 9.4).
7. **Human review and merge** at a merge point. The human may sample the diff, run the change, or send it back.

### 9.4 The review packet

For each change or batch the human sees: the specification rows touched and their states before and after; a plain summary of the change; the gates and live runs with their results and the runner that produced them; the findings of both critics and how each was resolved; anything the change **could not verify** and why; the licences, new dependencies and new outward-facing behaviour; and the files changed.
A packet states what was *not* checked as plainly as what was.

### 9.5 Rules

* **No self-approval.** An author never approves its own change; a critic never approves a change it helped write.
* **Evidence over assertion.** A result that was not run is reported as not run.
* **Specification first.** A change to a requirement is a change to the specification, reviewed like code; code and specification are not changed silently apart.
* **No silent scope.** A change that adds behaviour outside its task is a finding.
* **Findings are kept.** Every finding and disposition is recorded (a ledger per stream), including rejected ones, so repeated disagreements and recurring defects are visible.
* **Sensitive changes get the human's closer look automatically:** security and outward-facing features (section 2, F13), data-changing operations, stores and migrations, licences and clean-room work, and anything in `AGENTS.md`'s shared-branch rules.
* **Secrets:** agents never see production credentials; test credentials come from the project's fixtures.
* **Clean-room work** (Nagios, Microsoft, Mondrian, dbt, Cube.js, Metabase, Superset): the implementing agent and the reviewing agents record what public description each behaviour came from; no copied code.

### 9.6 Keeping the cycle healthy

* **Throttle on review backlog.** When the number of packets waiting for the human passes a set size, authors in the oldest-waiting streams pause new tasks and work on re-checks or documentation.
* **Hand-off.** Each stream keeps a short ledger (what is done, what is next, what is blocked, the evidence), so a session in the next shift starts from the specifications, this work order and the ledger, not from memory of a conversation.
* **Integration cadence.** Stream branches are rebased on `master` at least daily; foundation interfaces (section 2) belong to their stream and change only by a reviewed request from another stream.
* **Licence quotas.** Streams are sized to the usage windows and concurrency limits of the licences, and quota exhaustion is a planned event with a fallback, not a surprise.
* **Measures kept:** findings per change, share of findings fixed versus rejected, rework rate, time a packet waits, and defects found after merge. They show whether the cycle is working or whether review has become a rubber stamp.

### 9.7 Machines (OP-D4)

| Role | What it does | Why separate |
| --- | --- | --- |
| **Agent worktrees** | Each agent's isolated checkout, build output, port and demo state | The frontend bundle is built into the tree and overwritten by each build; the demo uses one port and one state directory; the vendored SBN manifest changes on every build and is never committed |
| **Build runners** | The frontend build (about 8 to 10 minutes and an 8 GB heap) and the Python and interface test suites | A full interface test run takes tens of minutes; it must not block an agent |
| **Engine host** | The pinned engine containers (29 images) and the demo estate | Tests that change a database use per-agent databases and instances so agents do not overwrite one another |
| **Resident-run machines** | The seven-day locked and minimised run | Cannot share a workstation |
| **Platform machines** | Windows and macOS builds and checks, for the platform teams | Linux evidence does not qualify other platforms |
| **Documentation machine** | Screenshots at 1280 by 1024 with the browser harness | Needs a stable display and a known demo state |

### 9.8 Public development and releases (owner, 2026-12-03)

* **Goal.** A go-to, open-source leverage tool for several professions, publicly viewed and adopted while it is being built (in the way DBeaver is), and ready for ScratchBird support (`docs/SCRATCHBIRD_SUPPORT.md`).
* **Releases.** Named milestone releases (Alpha 0.4, 0.5 and so on), each **defined by what the product can do** and carrying a public changelog, plus continuous public builds from `master` for people who want the latest. No release is defined by a date.
* **Installers are part of the completeness bar** (gate item 12).
* **Contributions.** AI-assisted development is disclosed; outside contributions are accepted under the PostgreSQL Licence and go through the same two-critic review and human merge, with a provenance statement (`CONTRIBUTING.md`).

## 10. How this plan is kept current

* Update this document at each checkpoint, and record the date in its header.
* A change to a module specification that affects another module is recorded in section 2 (foundations) and section 6 (risks).
* `docs/DOCUMENTATION_STATUS.md` is regenerated with every documentation commit.

## 11. What the owner needs to supply

1. **The team and the calendar:** known so far (owner, 2026-12-03): several AI models on professional licences, several machines, a 24/7 cycle, human review. Still needed: the inventory (which models and licences, their usage and concurrency limits, which machines), how many people review and for how many hours, and how many streams run in parallel. Without this there are no dates.
2. **Ownership of the three long poles** (Health Reporter engine, draft operations, Data Developer adapters and streams).
3. **Nothing about dates.** The owner has said the goal is the final product, not a timeframe (2026-12-03). This plan orders work by dependency and value, and measures progress by completeness against the gate, never by calendar.
4. **The platform teams' schedule** for Windows and macOS.
5. **Contact and timing for the master team's API** and for the SBN confirmations.
6. **Who decides the cuts** and at which checkpoint.
7. **The order for the draft operations** (which engine and which operations first).
