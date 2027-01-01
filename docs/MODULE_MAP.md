# ScratchBird Studio module map

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Every document named below exists; the table of what is built was read from the code that day.*

Owner direction, 2026-12-02. These are the planned or in-progress modules. Each gets its own new or updated specification; this
page is the one place that says what each contains and where the edges are. PostgreSQL Licence.

| Module | Contents (owner's words) | Specification |
| --- | --- | --- |
| Data & Engine Manager | the data navigator, used for manual direct structure viewing and editing, and metrics | **`docs/DATA_ENGINE_MANAGER.md`** (draft for owner review, 2026-12-03); the two surfaces are in `docs/en_US/data_navigator_surfaces.rst` |
| Project Manager | scheduling, sprint management, tasks, asset management, project charting; refined 2026-12-03: work and change tracking linked to Jira and equivalents, user-defined assets, automated incident reports | **`docs/PROJECT_MANAGER.md`** (draft for owner review, 2026-12-03) |
| **Analytics** | BI Questions, Cubes, Dashboards, Library, Jobs | **`docs/ANALYTICS_MODULE.md`** (approved 2026-12-02); jobs part in `docs/ANALYTICS_JOB_MODEL.md` |
| Design & Planning | ERD, whiteboard, mind maps, SBN, documentation | **`docs/DESIGN_PLANNING.md`** (draft for owner review, 2026-12-03); ERD and SBN designer decisions are in `AGENTS.md` |
| Reporting | report designer and export format setup, including automated reports | **`docs/REPORTING.md`** (draft for owner review, 2026-12-03) |
| Data Developer | data import and export, database Git support, schema diff, screen mesh designer, data migration, CDC developer, replication | **`docs/DATA_DEVELOPER.md`** (draft for owner review, 2026-12-03) |
| Health Reporter | custom hardware and service monitoring in the class of Datadog, Dynatrace, New Relic, Prometheus and Grafana, Zabbix, Nagios Core and XI, Checkmk, PRTG, SolarWinds Observability, Netdata, LogicMonitor and Site24x7 | **`docs/HEALTH_REPORTER.md`** (draft for owner review, 2026-12-03) |

## Edges proposed so far (to be confirmed in each module's specification)

* **Analytics and Reporting.** Analytics owns analysis content (jobs, displays, dashboards) and its delivery (alerts,
  subscriptions, embeds, publication). Reporting owns report documents and export format templates, and may reuse Analytics'
  delivery engine and the one result-export service. (`ANALYTICS_MODULE.md` AD-9.)
* **Analytics and Health Reporter.** Imported monitoring dashboards stay static snapshots in Analytics; live infrastructure
  monitoring belongs to Health Reporter. Analytics keeps its own *Monitor* surface for the health of Analytics itself.
  (AD-10.)
* **Analytics and Data Developer.** Data movement stays outside Analytics (job model Q8). The screen mesh designer is Data
  Developer's and binds to analytics datasources by reference.
* **Analytics and Design & Planning.** Both use the SBN libraries; the cube design is an SBN designer and stays where it is until
  the Cube specification is revised.
* **Cubes.** Listed under Analytics. The Cube designer and the Models view are unchanged and reachable from Analytics; the cube
  explorer and cube datasource are Analytics work after the module is in place (`ANALYTICS_MODULE.md` P9).

## Cubes (owner decision, 2026-12-03)

The cube **designer** is part of Design & Planning (Design Navigator), launched from Analytics. Cube **use** (explorer, cube datasource, time-intelligence displays, query endpoint) is Analytics. Reporting stays a separate module. See `docs/CUBES.md`.

## The launcher (6 December 2026)

The side-menu launcher shows **the seven modules**, in the order of the approved mock-ups: Data & Engine Manager (application id `data-navigator`, still titled Data Navigator), Analytics, Project Manager, Health Reporter, Reporting, Data Developer, Design & Planning. Each has its own icon (`tool.module-*`, artwork in `static/assets/cdeadmin/tools/`, the glyphs of the mock-ups) and a label and hint in all 15 locales.

* **The tools the modules absorb** (ERD & Data Modelling, Cube Designer, Screen Mesh Designer, Schema Comparison, Project Explorer, Command Line) are still applications but no longer launcher entries (`launcher: false`, in `shell_authority.py` and `ProjectShell.jsx`). They open from their module's Home page, the command palette and their menus.
* **Every application and platform module belongs to one module** (`shell/moduleCatalog.js`; the placement and the choices no specification makes are in `docs/MODULE_INTEGRATION_NOTES.md`). The Applications menu has one entry per module that lists the module and its members, and anything no module claims is still listed after them.
* **A module with no screens of its own yet** (Project Manager, Health Reporter, Reporting, Data Developer, Design & Planning) opens a Home page (`shell/ModuleHome.jsx`) that lists its members with an Open button each. A module's first real surface replaces its Home page. `docs/MODULE_INTEGRATION_NOTES.md` is the list of what is missing or partial in every module.
* **Not done:** the module drawers and tabbed icon bars (the Home pages have none), the User Dashboard as the opening page's own launcher entry, and a browser check (the bundle was not rebuilt; the SBN refresh it needs is on hold).

## Shared capabilities

* **Attachments** (owner, 2026-12-03): photos, documents of any kind and links, attached to items in every module: `docs/ATTACHMENTS.md`.

## Cross-module rules that already exist

Engineering constraints on dependencies, native compilation, where calculations live and threading (owner, 2026-12-04): `docs/ENGINEERING_CONSTRAINTS.md`.

Design system only; descriptors, not code branches; every mutating dialog has a plan or SQL tab; capability governs availability;
credentials never in content; the Data Navigator's tree, toolbar and tabbed-icon-bar patterns are shared; 15 interface locales and
the colour modes switch without a restart.

## User dashboard (owner direction, 2026-12-03)

The user dashboard is shared by every module: it is the page Studio opens on and rests on (locked, minimised or covering the whole
application area), and modules feed it tiles and attention items. Its specification is `docs/USER_DASHBOARD.md` (draft for owner review).
A master coordinator for many Studio instances is a separate product; Studio is its client (section 7 of that document).

## Audiences

Who each module is for, and the order of targeting, is in `docs/AUDIENCE_AND_TARGETS.md` (working list, 2026-12-03).

## Alpha 0.4 work order

The combined plan that joins the module specifications (shared foundations, order of work, risks, the release gate) is `docs/ALPHA04_WORK_ORDER.md` (draft for owner review, 2026-12-03).

## ScratchBird support (owner, 2026-12-03)

Studio supports the ScratchBird Engine as a first-class engine, starting from the Firebird provider as a template, and later offers a compatibility lab. See `docs/SCRATCHBIRD_SUPPORT.md`.

## What exists in the code today (6 December 2026)

By directory under `web/pgadmin/cdeadmin/`, read from the tree on 6 December 2026 (first written 4 December). It says where the code is, not that a module is complete.

| Module | Code today |
| --- | --- |
| Data & Engine Manager | `providers/`, `ui_descriptors/`, `connection_state/` (live connection state, recents, and the tool-connections API that lets a tool list, check and start a connection: `tool_connections.py`), `endpoints/` (registrations and favourites), `workspace/` (the native services); the descriptor operations are complete or blocked on a registered test environment (`docs/TEST_ENVIRONMENT_NEEDS.md`) |
| Project Manager | `work_store/`: the local store `work.fdb` and the **asset registry's store and API** only (`docs/PROJECT_MANAGER.md` section 15). No module shell, no screens, no incidents, work items or planning |
| Analytics | `bi/`, `bi_jobs/` (jobs, datasources, cache, runner, scheduler, delivery, import and export) |
| Design & Planning | `modules/design_planning/` (Home, Design Navigator, work-area tabs, status pages for what is planned; 7 December 2026) over `integrations/ddn/` (`ERDDesignerSurface`, `CubeDesignerSurface`, `DiagramsNavigator`), `design_store/` (designs, SBN, the activity journal, attachments, library), `semantic_models/`; the unified list of what is unfinished is in `docs/DESIGN_PLANNING.md` |
| Reporting | `report_engine/` (document model; Markdown, HTML, PDF, DOCX, ODT, XLSX and CSV writers), `report_templates/` (template model, store, preview, generation, reports, sources, charts, sending, schedules, standard templates, routes; 6 December 2026), `report_scheduler/`, `report_delivery/`; screens: Templates (with the five standard templates), Reports (editor, sign-off, send review and log), Schedules (with recipient groups) over Home, with the Report Navigator as its left drawer; see `docs/REPORTING.md` for what is unproved |
| Data Developer | `modules/data_developer/` (Home, Streams board, limits drawer, icon bar, menus, status pages for what is planned; 7 December 2026) with `data_developer/` (masking, copier, streams), schema comparison and diff services under `workspace/`, screen mesh designs in `design_store/`; the unified list of what is unfinished is in `docs/DATA_DEVELOPER.md` |
| Health Reporter | `health_reporter/` holds **only** the Nagios configuration parser and resolver (`nagios_parse.py`, `nagios_resolve.py`); no collectors, scheduler, state engine or screens in that directory (the database monitoring collectors are in `workspace/monitoring*.py`) |
| User dashboard (shared) | `user_dashboard/` (`tiles.py`, `summary.py`, `view.py`, `layout.py`, `attention.py`, `alerts.py`, `routes.py`): the page, modes, 12 tiles (6 with a source), Customise, the attention feed and the Electron tray code (`docs/USER_DASHBOARD.md` section 10d) |
| AI governance (no module row; added 6 December 2026) | `ai_governance/`: the host's authority over what an AI may do (catalog, authorization, plans, conversations, tool loop, connectors, results, column rules, Discovery index, studio broker and routes); design in `docs/AI_HOST_AUTHORITY_DESIGN.md` |
| Shared platform (no module row; added 6 December 2026) | `core/`, `contracts/`, `sdk/`, `resources/`, `results/`, `operations/` (receipts), `security/`, `transports/`, `persistence/`, `config_store/` and `user_config_db/` (Firebird local stores), `visual_admin/`, `search/`, `migration/` (pgAdmin profile migration), `product/` (identity), `context_menu.py`, `navigator.py` |

## Visual specification (27 December 2026)

The work areas, tabbed icon bars, shared sections, dialogs and icons of every module are written out in `docs/visual-specification/` (start at its `README.md`), with one file per module, `sections.md`, `dialogs.md` and `icons.md`. The module specifications named above stay the contract; the visual specification says where each requirement appears on a screen and lists proposed additions (marked [NEW]) that await an owner decision. Per-module counts of work areas, controls and requirement-id coverage are in that README.
