# Analytics module specification

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released): the status and build state were checked against Git and the code tree; the parity matrix rows (section 5) and the acceptance list were not re-verified one by one.*

**Status: APPROVED by the owner, 2026-12-02** (decisions AD-1 to AD-15 all answered, section 14). **Built so far (checked against Git on 4 December 2026):** phases 0 to 7 were committed on 2 December 2026 (the last, phase 7, is `f488b4aa8`: conversion of the earlier BI content with its equivalence proof and `docs/ANALYTICS_CONVERSION_REPORT.md`). **The earlier surfaces are not retired**: that waits for the owner to accept the conversion report (AD-15). Phases 8 (Monitor, settings, residuals) and 9 (cube) have no commits. The implementation follows the phases of section 15. This document does not implement anything by itself. Owning requirement set for everything that was "BI Questions &
Dashboards", "BI Library" and "BI Jobs"; the Models view and the Cube designer keep their own documents and are only connected here.

Owner direction, 2026-12-02: *one Analytics module with one set of Analytics controls, absorbing every feature of the BI
Questions & Dashboards designer, the BI Library and BI Jobs; the SQL builders must cover CTE and window-function queries; when the
specification is in place it is implemented in full; the Cube designer and the other modules are left as they are for now.*

Evidence base: five read-only code and document inventories made 2026-12-02 (designer, library with sharing/alerts/embeds, SQL
builders, models and cubes, existing specifications). Statements about what the legacy code does are from reading it, not from
running it; where an inventory was unsure, this document says so. A row marked *verify* needs a live check before the
implementation relies on it.

## 1. Documents this one owns, supersedes and keeps

| Document | Relationship |
| --- | --- |
| `docs/ANALYTICS_JOB_MODEL.md` (approved 2026-12-01) | **Kept as the Jobs part of this specification** (sections 4 to 9 there stay normative for jobs, connections, datasources, cache, statuses, credentials, Git, import/export). Where it and this document disagree, section 13 here says which wins. |
| `docs/en_US/analytics_ui_specification.rst` (draft 2026-11-29) | **Superseded in structure** (its seven surfaces, menus and tabs are replaced by section 9). **Kept in identifiers**: donor function IDs A01–J14, form IDs FM01–FM54, permission keys, Data Navigator IDs DN-nn, owner answers D1–D12. |
| `docs/en_US/analytics_ui_donor_review.rst`, `analytics_ui_decision_sheet.rst`, `analytics_ui_design_definition.rst` | **Kept** as normative annexes for the function and form IDs and the owner answers. Dispositions change only where section 13 says. |
| `docs/en_US/analytics_saved_questions.rst`, `analytics_dashboards.rst`, `analytics_permissions.rst`, `analytics_alerts.rst`, `analytics_embedding.rst`, `analytics_data_structures.rst` | **Kept** as the behaviour and schema reference of the existing backends, which the new module reuses (section 12). |
| `docs/en_US/analytics_dashboard_ui.rst`, `analytics_query_builder_ui.rst` | **Retired with the legacy surfaces** (section 15, phase 7). Their gaps are rows in section 5. |
| `docs/en_US/analytics_models_view.rst`, Cube documents | **Kept unchanged.** Connection points only (section 10). |
| `docs/en_US/sql_builder.rst` | **Kept**, with its wrong "no window functions" limit corrected; its future is section 8 here. |
| `docs/ANALYTICS_QA_REVIEW.md` | **Kept as the defect tracker**; U1–U3 are folded into the job model, U4–U8 are acceptance items (section 16). |

## 2. Module map (owner, 2026-12-02)

| Module | Contents (owner's words) |
| --- | --- |
| Data & Engine Manager | the Data Navigator: manual, direct structure viewing and editing, metrics |
| Project Manager | scheduling, sprint management, tasks, asset management, project charting |
| **Analytics** | **BI Questions / Cubes / Dashboards / Library / Jobs** (this specification) |
| Design & Planning | ERD, whiteboard, mind maps, DDN, documentation |
| Reporting | report designer and export format setup, including automated reports |
| Data Developer | data import and export, database Git support, schema diff, screen mesh designer, data migration, CDC developer, replication |
| Health Reporter | custom hardware and service monitoring (Datadog, Dynatrace, New Relic, Prometheus and Grafana, Zabbix, Nagios, Checkmk, PRTG, SolarWinds, Netdata, LogicMonitor, Site24x7 class) |

Each module gets its own new or updated specification. Boundaries this document needs, and proposes (decisions AD-9 and AD-10):

* **Analytics and Reporting.** Analytics owns *analysis content* (jobs, displays, dashboards) and the delivery of that content
  (alerts, subscriptions, embeds, publication). Reporting owns *report documents* (layout, pagination, export format templates) and
  may reuse Analytics' delivery engine (schedules, channels). Both use the one result-export service.
* **Analytics and Health Reporter.** Imported monitoring dashboards stay static snapshots in Analytics (owner, 2026-11-10); live
  infrastructure monitoring belongs to Health Reporter. The "BI Monitor" surface (donor decision D11) is *usage and health of
  Analytics itself* (refresh state, schedules, delivery failures) and stays in Analytics.
* **Analytics and Data Developer.** Data movement stays outside Analytics (Q8, 2026-12-01). The screen mesh designer is Data
  Developer's; it can bind to analytics datasources by reference only.
* **Cubes.** The Cube designer is unchanged and is *reachable from* the Analytics module (section 10); the module map lists Cubes
  under Analytics, and the cube *explorer* and *cube datasource* are part of Analytics (rows MDL-04, MDL-05).

## 3. Principles

1. **One module, one set of controls.** One application id (`analytics`), one launcher icon, one menu set, one tabbed icon bar
   system. The legacy ids (`bi`, `bi-designer`, `bi-library`, `bi-jobs`) stop appearing in the interface (section 9).
2. **The job is the unit** (job model, 2026-12-01). Questions and dashboards are no longer separate designs; a question is a
   *display over a datasource* inside a job, a dashboard is a layout of a job's displays.
3. **Nothing is lost silently.** Every legacy feature has a row in section 5 with a disposition: *Keep* (unchanged behaviour),
   *Adapt* (same purpose, new place), *Replace* (superseded by a named feature), *Defer* (owner-deferred, with the reason) or
   *Drop* (with the reason and the owner decision that allows it). A feature with no row is a defect in this document.
4. **Declarative, design-system only** (AGENTS.md UI rules): forms, tree, operations, menu placement in descriptors; no engine
   branches in shared UI code; every mutating dialog has a SQL or plan tab where it changes a database.
5. **Credentials never in content** (job model section 6): not in DDN, Git, the library, exports or the Common Store.
6. **Security enforcement waits for SBsql** (Q5, owner 2026-12-02). Policies are recorded and referenced; no application-level
   stand-in filter is built. Sharing and permission checks on *objects* (who may open or change a job) are not row security and are
   in scope.
7. **Honest data.** A display never invents data; sample data is labelled; a failed refresh shows stale or unavailable, never an
   empty success (job model section 3).
8. **Behaviour before backend.** Backends that exist (alerts, embeds, sharing, kiosk, result cache) are reused, not rebuilt; what is
   missing is the interface that was never mounted (section 12).

## 4. Structure of the module

### 4.1 Navigator

One navigator (the Data Navigator's tree component, N8) with these top-level groups, each a *view over the same content*:

| Group | Meaning |
| --- | --- |
| My jobs | Type → Job (job model Q1): Private local now; Private common, Private shared, Public common greyed (beta) |
| Collections | user-made folders; a job lives in one collection (or the root) |
| Favourites | bookmarked jobs, pinned first |
| Recents | jobs and displays the user opened (new; donor A-series) |
| Shared with me | jobs granted by others (rows SHR) |
| Models | semantic models and cubes (connection point, section 10) |
| Trash | trashed jobs and collections, with the per-user allowance |

Under a job the tree shows its parts: Connections, DataSources, Displays, Dashboards (job model section 7). A *display* or
*dashboard* is also a library item for search, tags and recents, but it is created, moved and trashed *with its job*; reuse of a
display in another job is a new display or a copy, never a reference (owner, AD-1).

### 4.2 Surfaces

| Surface | Purpose | Replaces |
| --- | --- | --- |
| **Library** | browse, search, filter, sort, organise jobs and collections | BI Library; BI Jobs job list |
| **Job workspace** | one job: Job, Connections, DataSources, Displays, Dashboards, Delivery tabs | BI Jobs app; most of BI Questions & Dashboards |
| **Display editor** | one display: datasource, query, mapping, options, preview; Edit/Explore toggle (D2) | Question surface of the designer; Jobs display dialog |
| **Dashboard designer and viewer** | grid layout, tabs, filters, interaction; presentation and TV | Dashboard designer; Jobs dashboard dialog and viewer |
| **Query builder** | structured query with CTEs and windows, or SQL text, for a query datasource | both SQL builders for analytics use (section 8) |
| **Delivery** (the Deliver tab of the job workspace) | alerts, subscriptions, embeds, publication, devices | Subscriptions & Alerts, Embed Switch, Dashboard Server |
| **Models** | semantic models (retained unchanged) | `bi.models` |
| **Monitor** | usage and health of Analytics (D11) | none (new) |

### 4.3 Content model (what a job holds)

```
Job (type, status WIP/DRAFT/PENDING/APPROVED, revision, project, run-as)
 ├─ Connections                      (chosen from open Data Navigator connections)
 ├─ DataSources                      live | cached | local | joined | query (new)
 │    └─ query: structured (unified query model, section 8) or SQL text
 ├─ Displays                         chart/table/KPI over one datasource, with options and interaction
 ├─ Dashboards                       tabs, cards (display | text | metric panel | action), filters, links
 ├─ Parameters                       typed, named, bound (never spliced)
 └─ Delivery (outward, off until switched on): alerts, subscriptions, embeds, publication
```

Everything above serialises to the job's DDN (credential-free); the store of record is the configuration store plus the local BI
database; Git holds history (job model sections 8 and 9).

## 5. Parity matrix

How to read it. **ID**: new, stable (`AN-<area>-<nn>`); never reused. **Source**: where the feature exists today
(`DES` = design-store designer, `bi-designer`; `WSB` = workspace `bi_*` actions and `cdeadmin/bi/*`; `LIB` = `bi-library`;
`JOBS` = BI Jobs; `MDL` = Models view; `DOC` = a document only) with the legacy identifiers it keeps. **Today**: `built` (works
in the named place), `logic` (backend or pure client logic, no mounted interface), `partial`, `none`. **Disposition**: Keep,
Adapt, Replace, Defer, Drop. **Lands in**: surface (section 4.2) and control. Donor function groups (all dispositions in the donor
review stay unless section 13 says otherwise): library A01–A10 and B01–B15; data sources C01–C17; query E01–E17; visualisation
F01–F17; dashboards G01–G18; sharing, embedding, export H01–H07; alerts I01–I07; administration J01–J14.

### 5.1 Library and organisation (AN-LIB)

| ID | Feature | Source and legacy ids | Today | Disp. | Lands in / notes |
| --- | --- | --- | --- | --- | --- |
| AN-LIB-01 | Collection tree: All items, Library root, nested collections, depth limit 16 | LIB `bi-library`; D4 (collections and tags) | built (LIB) | Adapt | Library: Collections group; a job sits in one collection. Collections become folders for jobs |
| AN-LIB-02 | Item list with search over title, key, tags (AND of words) | LIB `visibleItems`; B-series | built (LIB) | Adapt | Library list; also searches display and dashboard names inside jobs |
| AN-LIB-03 | Filters: kind, tag, bookmarked; clear filters | LIB `bi-library.filters`, `.clear_filters` | built (LIB) | Adapt | Library > View > Find & Filter. Kinds become job, display, dashboard, query, model (cube later) |
| AN-LIB-04 | Sort: edited (default), title, kind; pinned always first | LIB `bi-library.sort` | built (LIB) | Keep | Library > View |
| AN-LIB-05 | Presentation table or cards; double-click opens; multi-select | LIB `bi-library.presentation` | built (LIB) | Keep | Library > View > Presentation |
| AN-LIB-06 | Column chooser (title, kind, tags, version, updated, size) | LIB `bi-library.columns` | built (LIB) | Adapt | Adds status, revision, project, last refresh |
| AN-LIB-07 | Properties pane (title, type, key, versions, tags, edited) | LIB `bi-library.properties` | partial (read-only, no history/where-used) | Adapt | Inspector views Properties, Fields, History, Usage, Checks, Help (analytics_ui_specification 6) |
| AN-LIB-08 | Status pills: path, "N items, M selected", sort, filter, trash usage | LIB `statusPills`; analytics_ui_specification 6.1 | built (LIB) | Keep | Status line |
| AN-LIB-09 | New: question, dashboard, SQL query, collection | LIB `NEW_ITEMS`; DES navigator modes `new_question`, `new_dashboard`, `from_sql` | partial ("SQL query" loses its kind) | Replace | New job, New display, New dashboard, New query datasource, New collection (one New menu) |
| AN-LIB-10 | Open (one selected item) | LIB `bi-library.open`; DES `bi.designer.open` | built | Keep | Library; opens the job workspace at that part |
| AN-LIB-11 | Rename (collections only today) | LIB `bi-library.rename` | partial | Adapt | Rename job, display, dashboard, collection; job rename keeps its Git path (stable id) |
| AN-LIB-12 | Move to collection (items, collections; no moves into descendants) | LIB `bi-library.move_to` | built | Keep | Library > Organise |
| AN-LIB-13 | Duplicate (single item) | LIB `bi-library.duplicate`; WSB `bi_*_clone` | built | Adapt | Duplicate job (new id, status WIP, no approval, caches empty) |
| AN-LIB-14 | Pin | LIB `bi-library.pin` | built | Keep | Library > Organise |
| AN-LIB-15 | Bookmark, per user (a viewer may) | LIB `bi-library.bookmark` | built | Keep | Favourites group |
| AN-LIB-16 | Tags: add; (untag route, rename, delete have no UI) | LIB `bi-library.tags`; routes `tags`, `untag` | partial | Adapt | Tag dialog gains remove, rename, delete (closes the gap) |
| AN-LIB-17 | Recents | donor A-series; analytics_ui_specification navigator group | none | Adapt | Recents group (new) |
| AN-LIB-18 | Trash: move, restore, delete permanently with typed confirmation, empty trash (typed `EMPTY`) | LIB `bi-library.trash/.restore/.delete/.empty`; D5 | built | Keep | Library > Trash; an approved job cannot be deleted (job model), it is archived |
| AN-LIB-19 | Per-user trash allowance (default 256 MiB, 409 when exceeded, no timed purge); limits dialog for owners | LIB `bi-library.trash_limits`; analytics_data_structures | built | Keep | Library > Trash > Limits |
| AN-LIB-20 | Result allowance per user (256 MiB) screen; per-project quota for the results store | analytics_data_structures section 8 (not done) | none | Adapt | Monitor surface and Settings (AN-ADM-01) |
| AN-LIB-21 | Library state never creates a design version | analytics_data_structures decision | built | Keep | Same rule for jobs: organising never changes a revision |
| AN-LIB-22 | Role gating: owner, manager, editor, viewer; delete needs owner or manager | LIB `canEdit`, `canDelete` | built | Adapt | Merged with sharing levels (AN-SHR-01, decision AD-3) |
| AN-LIB-23 | "Shared with me" root; owned/shared split; collection search; include archived | WSB `collectionTree.js`, `bi_shared_with_me` | logic | Adapt | Shared with me group |
| AN-LIB-24 | Export DDN per chosen item; import DDN, Superset ZIP, Metabase export | LIB export; import hint says three formats but the handler only starts a new design | partial | Adapt | Library > Exchange; import and export go through the job import/export (AN-IMP) |
| AN-LIB-25 | Sibling-name uniqueness in a collection | LIB `_sibling_exists` | built | Keep | Library |

### 5.2 Jobs, connections and datasources (AN-JOB, AN-DS)

The job model owns the detail; each row is *Keep* with the job model section named.

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-JOB-01 | Create, edit, delete job; type; description; tags; collection | JOBS; job model 4 | built | Keep | |
| AN-JOB-02 | Status WIP/DRAFT/PENDING/APPROVED with checks; approved job frozen; approval record (who, when, comment) | JOBS | built | Keep | Replaces the designer's Draft/In progress/In review/Accept names (13) |
| AN-JOB-03 | New revision of an approved job starts at WIP; deprecation to a replacement or archive | JOBS; N2, N3 | built | Keep | |
| AN-JOB-04 | Run-as: current user, or a registered service account once approved and attached to an approved project | JOBS; job model 6 | partial (service-account store is beta) | Keep | |
| AN-JOB-05 | Project attachment with access checks; a project reads only identity and status | JOBS | built | Keep | |
| AN-JOB-06 | Git history: commit on status change, history, restore as new job, remote clone/pull/push, per-user credentials, project and override scopes | JOBS | built (no SSH keys, no Windows credential prompt, https login untested) | Keep | The designer's Git Sync / drift (AN-VER-07) merges here |
| AN-JOB-07 | Job file: DDN export and import, additive, credential-free | JOBS | built | Keep | |
| AN-JOB-08 | Conversion of the earlier BI designs into a job | JOBS `convert_legacy` | built for every question form (phase 7); single-table questions stay table datasources, anything richer becomes a query datasource over `sqlmodel@2` | Replace | The earlier surfaces are retired after the owner accepts `docs/ANALYTICS_CONVERSION_REPORT.md` (AD-15) |
| AN-DS-01 | Connections chosen from the connections open in the Data Navigator | JOBS | built | Keep | |
| AN-DS-02 | Datasource modes live, cached, local (editable), joined (local FirebirdSQL join, fan-out warnings) | JOBS | built | Keep | |
| AN-DS-03 | Cache options: refresh by interval, schedule, server event (Firebird), Kafka, manual; retention, size, history, failure policy | JOBS | built except Kafka | Keep | Kafka forms not built (AN-DS-07) |
| AN-DS-04 | Write-back to the local Analytics database only; keyed overlay | JOBS; N1, N9 | built | Keep | |
| AN-DS-05 | Shared cache by identity (connection, object, columns, filter) | job model 5.2 | none | Defer | Beta (Common Store) |
| AN-DS-06 | DuckDB as a datasource engine | job model 3 | blocked: BI reader gets no rows from columnar results | Keep | Requirement stays; needs a DuckDB result adapter (AN-DS-10) |
| AN-DS-07 | Kafka datasource forms (topic, group, offsets, format, schema, mapping, retention, lag); ingestion beta | job model 5.3 | none | Keep | Forms in the alpha |
| AN-DS-08 | **Query datasource**: a datasource defined by a structured query or SQL text | DES structured builder, raw SQL; WSB `query.kind` | none in JOBS | Adapt | New datasource kind; section 8 |
| AN-DS-09 | Row, column and domain security policies on datasources | job model Q5, N4 | none (names only) | Defer | Waits for SBsql (principle 6); policy format stays engine-neutral |
| AN-DS-10 | DuckDB result adapter for the BI reader | inventory finding | none | Adapt | Required to close AN-DS-06 |
| AN-DS-11 | Connection and object catalog browsing with typed columns and live preview | JOBS | built | Keep | |

### 5.3 Questions and displays (AN-Q)

| ID | Feature | Source and legacy ids | Today | Disp. | Lands in / notes |
| --- | --- | --- | --- | --- | --- |
| AN-Q-01 | Structured query builder: joins inner/left/right with cardinality, dimensions, metrics, windows, filters, parameters, limit | DES `openQueryBuilder`, `sbsql@1`; donor E | built (DES, sample data) | Adapt | Query builder (section 8); datasource kind query |
| AN-Q-02 | Join fan-out warning for one-to-many and many-to-many | DES `analyze_sbsql_fanout`; JOBS join warnings | built | Keep | Query builder and join builder |
| AN-Q-03 | Raw SQL question: read-only single SELECT/WITH, `{{param}}` binding, write keywords and denied functions refused | WSB `bi/sqltext.py`; DES `from_sql` | built (WSB) | Adapt | Query datasource kind `sql` |
| AN-Q-04 | SQL to structured conversion with fidelity `exact` / `lossy` / `none` and a loss list | DES `sql_to_bi_question_model`; WSB `convert.py` | built | Adapt | Query builder > Import SQL; widened for CTEs and windows (SQ-14) |
| AN-Q-05 | Parameters: id, name, type (string, integer, number, boolean, date, datetime, array), required, default; bound, never spliced | DES `paramRows`; WSB `validate_parameters` | built | Adapt | Job-level Parameters tab; dashboards map filters to them (AN-DASH-14) |
| AN-Q-06 | Saved-filter-value review flags | DES `collect_saved_filter_value_flags` | built | Keep | Job Checks; a flag blocks nothing but shows at approval |
| AN-Q-07 | Visualisation types | DES 14 profiles (`CHART_TYPE_OPTIONS`); WSB 8; JOBS 14; D6 decision 19 first release; job model "everything Metabase and Superset support" | built (3 different sets) | Replace | One catalogue, fixed in section 14.1 (decision AD-6): 23 types in tier 1 and 6 in tier 2; the older type names stay as aliases for import and conversion |
| AN-Q-08 | Display options: sort, top N, number format, colour, value labels, conditional formatting, axis titles, value scale, goal line, several series (stacked, grouped, 100%, lines), legend | JOBS | built | Keep | Display editor > Options |
| AN-Q-09 | Axis and number formatters: standard, currency (USD, EUR, GBP, CAD), percent, compact; date grain auto/day/week/month/quarter/year | DES `visualization_format` | built (DES) | Adapt | Merges into display options; currency list widens (AD-12); date grain added to JOBS options |
| AN-Q-10 | Accessible data table toggle | DES `showAccessibleTable` | built (DES) | Keep | Display editor and viewer; also in embeds and kiosk |
| AN-Q-11 | Result policy: redact columns, export on/off and formats, cache TTL 0..86400 (default 300), page size 1..500 | WSB `validate_result_policy` | logic (no UI) | Adapt | Display editor > Result policy (AN-RES) |
| AN-Q-12 | Run against live data (defect U1); sample data clearly labelled | ANALYTICS_QA_REVIEW U1; DES preview is sample only | none in DES | Replace | Job displays run on real caches or live (built); labelled preview where no data |
| AN-Q-13 | Compile to dialect SQL: SQL, bound parameters, fan-out warnings, six dialects | DES `compile_sql` | built | Keep | Display editor > View SQL; Query builder > Preview SQL |
| AN-Q-14 | Open generated SQL in the SQL Editor (parameterised) | DES `handleOpenInSqlEditor` | built | Keep | Display editor > Open in SQL Editor |
| AN-Q-15 | Query lineage / dataflow view | DES `query_ddn`, `renderQueryDataflow` | built | Keep | Display editor > Lineage; for CTE queries one stage per CTE (SQ-16) |
| AN-Q-16 | Undo and redo of edits | DES `handleUndoBi/RedoBi` | built (DES) | Keep | Applies to every editor in the module |
| AN-Q-17 | Edit / Explore toggle on one surface | D2; analytics_ui_specification | none | Keep | Display editor |
| AN-Q-18 | Drill-through "Show rows" under the active filter context | JOBS; DES `drill_context` | built | Keep | Viewer |
| AN-Q-19 | Editing a query resets its verification tier to draft | analytics_saved_questions 2026-11-10 | built (WSB) | Keep | Job status rules cover it; a changed query on an approved job needs a new revision |
| AN-Q-20 | Verification marks Draft, Accepted, Certified, Suspect | analytics_ui_specification 6 | none | Adapt | Job status plus Certified/Suspect marks on displays (AD-11) |
| AN-Q-21 | Time-intelligence, rollup totals, drill modes in a question | MDL query panel only | none for questions | Defer | Cube explorer (AN-MDL-04) |
| AN-Q-22 | Semantic-model question kind (`query.kind semantic`) | WSB `semantic_to_query` | built (WSB, no UI) | Adapt | Cube datasource (AN-MDL-05) |

### 5.4 Dashboards (AN-DASH)

| ID | Feature | Source and legacy ids | Today | Disp. | Lands in / notes |
| --- | --- | --- | --- | --- | --- |
| AN-DASH-01 | Card types: question (display), text (markdown, 20000 characters), metric panel; max 100 cards | DES; `dashboard_models.py` | built | Keep | Cards reference a display of the same job by name |
| AN-DASH-02 | Tabs, max 16 | DES view options; WSB `dashboardState.js` | partial (no add-tab control) | Adapt | Dashboard designer: tabs bar |
| AN-DASH-03 | 24-column grid with drag and resize | WSB `dashboardLayout.js` (logic); DES card list only; JOBS 1 to 4 columns | partial | Replace | Dashboard designer: real grid editor (AD-7); the 1–4 column layout becomes a preset |
| AN-DASH-04 | Filters: operator, default, pinned by author; filter state personal unless pinned; auto-apply | DES `openFiltersAndPinningModal`; JOBS column filters | partial (DES overwrites filter types and targets on save: defect) | Adapt | Designer > Filters; save must preserve type, widget and targets |
| AN-DASH-05 | Cross-filter by default, per-card override (cross_filter, highlight, none) | DES; JOBS | built | Keep | |
| AN-DASH-06 | Drill-through carries the full active filter context; the test uses a chosen card | DES (first card only); JOBS | partial | Adapt | Card picker added |
| AN-DASH-07 | Text cards, safe markdown (no raw HTML) | `modules/bi/markdown.js` (used by another module) | logic | Adapt | Text card editor |
| AN-DASH-08 | Links (max 64), fullscreen, auto-refresh choices, bounded concurrency 4 | WSB `dashboardViewer.js` | logic | Adapt | Viewer |
| AN-DASH-09 | Presentation view and TV presets | analytics_ui_specification; DDN view surfaces | partial | Adapt | Viewer > Presentation |
| AN-DASH-10 | Dashboard server and kiosk: display-only viewer mode, publication id, device tokens (hashed, narrowing-only fixed filters, expiry), mint/revoke, fleet | DES `bi_extensions`, routes `bi-server`, `kiosk`; D12 | built (DES) | Adapt | Delivery > Publication; runs under a publishing identity chosen at publication |
| AN-DASH-11 | Metric panel cards: static monitoring snapshot, or read-only collector binding under the viewer's own authorisation | DES `collector-panel`; AGENTS 2026-11-10/11 | built (DES) | Keep | Imported monitoring panels stay static; live collector binding stays read-only |
| AN-DASH-12 | Action buttons: update/insert/delete row, provider operation, through native-operation review, never direct | DES `action-review` | built (DES) | Defer | Conflicts with N1 (write-back local only); decision AD-8 |
| AN-DASH-13 | Import a monitoring dashboard | analytics_dashboard_ui; WSB `bi_dashboard_from_ddn` | built (WSB) | Keep | Import dialog; static snapshots |
| AN-DASH-14 | Filter-to-parameter mapping diagnostics | WSB `dashboardMapping.js` | logic | Adapt | Designer > Filters |
| AN-DASH-15 | Dashboard export (DDN, Superset, Metabase) | JOBS; DES | built | Keep | Job export |
| AN-DASH-16 | Dashboard comparison/where-used | DES `where_used` | built | Keep | Inspector > Usage |

### 5.5 Execution, results and export (AN-EXEC, AN-RES)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-EXEC-01 | Execute with bound parameters only, under the runner's own connection and security context | WSB `BIExecutor` | built (WSB) | Adapt | Job runs use the same discipline; no lending of credentials |
| AN-EXEC-02 | Result cache keyed by question, revision, parameters, principal, endpoint; TTL default 300, max 86400; 64 entries; lease 10 minutes; bypass | WSB `bi_cache_*` | built | Adapt | Display cache; distinct from the datasource cache (job model 5) |
| AN-EXEC-03 | Paging (page size 1..500, lease 600 s, poll cap 400) | WSB `bi_question_page` | built | Keep | |
| AN-EXEC-04 | Default row limit 500, maximum 10000 | WSB `queryState.js` | built | Keep | |
| AN-EXEC-05 | Query timeout | none found | none | Adapt | Required (SQ-20): a per-query timeout and cancellation |
| AN-RES-01 | Result export formats csv, json, jsonl, xlsx, svg, pdf; off unless the result policy allows it | WSB `bi_question_export` | built (no UI) | Adapt | Display editor and viewer > Export; one export service shared with Reporting |
| AN-RES-02 | Column redaction in pages and exports; SQL text withheld below edit access | WSB | built | Keep | |
| AN-RES-03 | Result store `bi_results.fdb` (result sets, chunks, refresh sets, limits) | analytics_data_structures | built | Adapt | One local BI store (decision AD-4 on the `bi_results.fdb` / `bi_local.fdb` split) |

### 5.6 Import, export and conversion (AN-IMP)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-IMP-01 | Superset ZIP (YAML) import with loss report | JOBS; DES `import_superset_zip` | built both | Replace | JOBS importer is the one |
| AN-IMP-02 | Metabase serialization and API JSON import with loss report | JOBS; DES `import_metabase_bundle` | built both | Replace | JOBS importer is the one |
| AN-IMP-03 | Superset and Metabase export | JOBS | built | Keep | Neither loaded into a real tool yet (verify) |
| AN-IMP-04 | Legacy BI store import (earlier SQLite designs) | DES `import_legacy_bi_store`; JOBS convert | built | Replace | Folded into conversion (AN-JOB-08) |
| AN-IMP-05 | DDN import and export | DES `exportDesign`; JOBS job file | built | Keep | |
| AN-IMP-06 | Loss reports are explicit; credentials stripped | all importers | built | Keep | |
| AN-IMP-07 | Semantic-model migration of embedded charts and dashboards into BI content | WSB `model_migration.py` (reports and schedules not migrated) | built | Keep | Stays reachable from Models |
| AN-IMP-08 | Donor fixtures from local Metabase and Superset runs | N7 | partial | Keep | Test fixtures |

### 5.7 Versions, statuses and governance (AN-VER)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-VER-01 | Save draft with optimistic locking (`expected_head_version`) | DES `handleSaveDraft` | built | Keep | Jobs already use `expected_version` |
| AN-VER-02 | Status advance Draft → In progress → In review → Accepted | DES; AGENTS 2026-11-10 | built | Replace | Job statuses (section 13); stored as DDN statuses (Q3) |
| AN-VER-03 | Branch a new draft from an accepted version | DES `handleBranchDraft` | built | Replace | New revision (AN-JOB-03) |
| AN-VER-04 | Accept with approval reference and comment; accepting activates nothing outward | DES `accept_bi_design`; AGENTS 2026-11-10 | built | Adapt | Approve with comment (AN-JOB-02); outward effects stay separate switches (AN-DLV-13) |
| AN-VER-05 | Checkpoint history and diff | DES `DesignCheckpointHistoryDrawer` | built | Adapt | Job Git history plus revision compare (adds field-level diff of two revisions) |
| AN-VER-06 | Where used | DES `WhereUsedDialog` | built | Keep | Inspector > Usage |
| AN-VER-07 | Git sync and drift | DES `handleGitAction` | built | Replace | Job Git (AN-JOB-06) |
| AN-VER-08 | Immutable revisions; clone; archive; move; delete with `expected_revision` | WSB `bi_*_history/_revision/_clone/_status/_move/_delete` | built | Replace | Job revisions and library actions |

### 5.8 Sharing and permissions (AN-SHR)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-SHR-01 | Levels view < edit < manage; owner is manage; effective = max of owner, direct and inherited | WSB `BIAccess` | logic (no UI) | Adapt | Applied to jobs and collections (decision AD-3 on the two permission models) |
| AN-SHR-02 | Grants to users and roles; add, update, remove | WSB `bi_grant_*` | logic | Adapt | Share dialog |
| AN-SHR-03 | Inheritance from collection with per-item override | WSB `bi_access_inherit` | logic | Keep | Share dialog |
| AN-SHR-04 | Owner transfer with typed confirmation | WSB `bi_transfer_owner` | logic | Keep | Share dialog |
| AN-SHR-05 | Principal search limited to the caller's roles and co-members; admin sees all; no email addresses | WSB `bi_principal_search` | logic | Keep | Share dialog |
| AN-SHR-06 | Audit list (grant, inherit, owner transfer) | WSB `bi_audit_list` | logic | Keep | Inspector > History / Settings |
| AN-SHR-07 | View level sees redacted SQL; a card without access answers "no access" | WSB | built | Keep | Viewer |
| AN-SHR-08 | Permission keys `bi.view`, `bi.question.create`, `bi.question.native`, `bi.dashboard.design`, `bi.model.edit`, `bi.item.accept`, `bi.deliver.manage`, `bi.publish.manage`, `bi.admin` | analytics_ui_specification | none | Keep | Same keys, product-level permissions (decision AD-3) |
| AN-SHR-09 | Run-as: shared content runs with the runner's own credentials; nothing lends the owner's connection | analytics_permissions | built | Keep | |
| AN-SHR-10 | Row, column and domain security | Q5 | none | Defer | Waits for SBsql |
| AN-SHR-11 | Sharing between jobs of different users (Common Store types) | job model | none | Defer | Beta |

### 5.9 Delivery: alerts, subscriptions, embeds, publication (AN-DLV)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-DLV-01 | Threshold alerts on a display: first/sum/avg/min/max (and row count) against a constant, previous value, or previous percent; operators `> >= < <= == !=` and between; edge-triggered by default | WSB `bi/alerts.py` | built backend; no mounted UI | Adapt | Delivery > Alerts on a display |
| AN-DLV-02 | Subscriptions to a dashboard or display: schedule, formats csv, xlsx, pdf, svg | WSB | built backend | Adapt | Delivery > Subscriptions |
| AN-DLV-03 | Schedules: hourly, daily, weekdays, weekly, cron, IANA zone, server-side preview | WSB `alerts.js PRESETS` | logic | Keep | Shared with job cache schedules and Reporting |
| AN-DLV-04 | Channels in-app, email (SMTP profile), S3 (profile), signed webhook (HMAC-SHA256, public-address check, host allow-list) | WSB | built backend | Keep | |
| AN-DLV-05 | Delegated owner credentials (30 days default, one year max), auto-pause reasons, at-most-once delivery with `outcome_unknown`, misfire recorded not run late | WSB | built | Keep | |
| AN-DLV-06 | Test evaluate, run now (one per 15 s), mute 1 min to 90 days, re-arm, pause, resume, history (200) | WSB | built backend | Keep | Alert panel |
| AN-DLV-07 | Notification centre and shell badge | WSB `bi_notification_*`; docs "not built" | partial | Keep | Shell badge built here |
| AN-DLV-08 | Signed embeds: HS256 tokens (aud, exp, jti one-time, claims), key rotation, origin allow-list, themes, off by default | WSB `embeds.py`, public blueprint | built backend; no mounted UI | Keep | Delivery > Embeds; server mode only |
| AN-DLV-09 | Embed parameter modes locked, editable, hidden (client also lists `off`) | WSB | built | Keep | Not a defect: the legacy client removes `off` before sending (it means not exposed); job embeds offer three modes only |
| AN-DLV-10 | Embed hardening: exact `frame-ancestors`, cookies stripped, rate limits, whitelisted responses, daily counts only | WSB | built | Keep | Per-process rate limiter is a residual risk (verify before multi-process) |
| AN-DLV-11 | Public link as a reviewed switch under Publish, off by default | D12 | none | Defer | Contradicts "no public links" in analytics_permissions and analytics_embedding (AD-5) |
| AN-DLV-12 | Dashboard server publication and device fleet | DES | built | Adapt | Same as AN-DASH-10; under Publication |
| AN-DLV-13 | Outward-effect switches (subscription, embed, dashboard server) reviewed by a human; agents cannot approve | DES `review_outward_effect` | built | Keep | Approving a job activates none of them |
| AN-DLV-14 | Convert a model's scheduled report to a subscription | MDL TODO | none | Defer | After alerts/subscriptions are mounted |
| AN-DLV-15 | "Subscriptions & Alerts" in the designer as a config-only switch | DES | built (config only) | Replace | Superseded by the real engine (AN-DLV-01, 02) |

### 5.10 Models, cubes, AI, monitoring, administration (AN-MDL, AN-AI, AN-MON, AN-ADM)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-MDL-01 | Models view: model, dimensions, measures, parameters and filters, security, materializations, try it, charts and reports, lineage, revisions, advanced JSON; clone, publish, archive; revision compare | MDL `bi.models` | built | Keep | Mounted under Analytics > Models, unchanged (owner: leave as is) |
| AN-MDL-02 | Cube designer (DDN designer, accept pushes the cube into the semantic store, SML and Ossie export, try-query) | integrations/ddn `CubeDesignerSurface`, `cube/*` routes | built | Keep | Unchanged; launched from Analytics > Models |
| AN-MDL-03 | Semantic compile, cellset, capabilities service | `SemanticModelService`, `semantic_*` actions | built | Keep | Called, not modified |
| AN-MDL-04 | **Cube explorer**: pivot, slice, drill, time intelligence as an Analytics display or view | none (Models "try it" and cube try-query only) | none | Adapt | After the module (phase 9) |
| AN-MDL-05 | **Cube datasource**: choose measures and dimensions of a published model | WSB semantic question kind | logic | Adapt | After the module (phase 9) |
| AN-AI-01 | BYOK AI drafting: searches existing items first; produces a draft or diff only; never accepts, merges or publishes; key never stored | DES `propose_ai_draft`; D10 | partial (no model call; placeholder) | Keep | TiB group hidden unless a key is configured |
| AN-MON-01 | BI Monitor: usage and health of Analytics (refreshes, schedules, delivery, devices) | D11 | none | Adapt | Monitor surface |
| AN-ADM-01 | BI Settings (donor J, FM52–FM54) | analytics_ui_specification | none | Adapt | Settings page; includes quotas, delivery profiles |
| AN-ADM-02 | Configuration keys (`CDEADMIN_BI_*`) | analytics_alerts, analytics_embedding | built | Keep | Listed in Settings |

### 5.11 Interface (AN-NAV)

| ID | Feature | Source | Today | Disp. | Notes |
| --- | --- | --- | --- | --- | --- |
| AN-NAV-01 | One application id `analytics`; one launcher icon; one Analytics menu group | three icons, menu ids `bi.*`, `bi-library.*`, `bi-jobs.*`, `bi-designer` | built (three) | Replace | Section 9 |
| AN-NAV-02 | Menu items bound to handlers | DES menu ids `bi.palette.cards`, `.save_checkpoint`, `.history`, `.where_used` | inert (no command registered) | Replace | Each menu id has a handler or does not exist |
| AN-NAV-03 | Context menu entry "BI questions..." on connections (five engines; MySQL missing) | analytics_query_builder_ui; analytics_ui_mysql_handoff | partial | Replace | "Analytics..." on every supported engine |
| AN-NAV-04 | Navigator and toolbar match the Data Navigator (icon-only buttons with localised hover text, same tree) | N8 | built (Jobs) | Keep | |
| AN-NAV-05 | Colour modes, schemes, 15 locales without restart | job model 11 | built | Keep | |
| AN-NAV-06 | Forms carry `SR-F-nnnnnn` references; FM01–FM54 assigned | analytics_ui_specification 7 | partial | Keep | Re-assigned to the surfaces of 4.2 (table in 9.3) |
| AN-NAV-07 | Icons: placeholder ribbon icons replaced; new icons only with licence recorded (DN-24) | U4; spec 9 | partial | Keep | |
| AN-NAV-08 | Mis-wired entry: the Questions tool surface passes the wrong props | inventory finding | broken | Replace | Gone with the legacy surface |

## 6. Permissions and sharing

Two permission systems exist today and they are not connected: the **project library** gates by project role (owner, manager, editor,
viewer), the **endpoint BI content** gates by grants (view, edit, manage) on collections, questions and dashboards, keyed by
connection. The module needs one.

Proposed (decision AD-3): **object-level levels on jobs and collections are the one model.**

| Level | May |
| --- | --- |
| view | open and run; sees SQL redacted; may bookmark and set a personal filter state |
| edit | change, move, duplicate, restore; edit a WIP job; request approval |
| manage | delete, grant, set inheritance, transfer ownership, switch on outward effects (subject to AN-DLV-13), approve when policy allows |

* The owner is manage. Effective level = the highest of owner, direct grant, inherited grant; an override turns inheritance off.
* A job attached to a project: the project role maps to a level (viewer → view, editor → edit, manager or owner → manage) and the
  highest of that and any direct grant applies. Project roles keep governing project assets (Git settings, attachment).
* Principals are users and roles; principal search sees only the caller's roles and co-members (administrator sees all); no email
  addresses are returned.
* Running shared content uses the *runner's* connection and credentials. A card without access answers "no access".
* Product permissions (donor keys, unchanged): `bi.view`, `bi.question.create`, `bi.question.native`, `bi.dashboard.design`,
  `bi.model.edit`, `bi.item.accept` (approve), `bi.deliver.manage`, `bi.publish.manage`, `bi.admin`.
* Audit: every grant, inheritance change and ownership transfer is recorded; the audit list needs manage.
* **Not in this specification:** row, column and domain security (waits for SBsql, principle 6).

## 7. Storage

| Store | Holds | Notes |
| --- | --- | --- |
| Configuration store (`user_configuration.fdb` / `cdeadmin.fdb`) | jobs, connections, collections and grants, alerts, embeds, notifications, Git settings and credentials | tables already exist for jobs, Git, alerts, embeds, grants; library organisation for jobs is new (AD-2) |
| Local Analytics database (`bi_local.fdb`) | cache tables, refresh logs, local editable tables, result sets and chunks | proposed to absorb `bi_results.fdb` (AD-4); one retention and allowance policy |
| Design store (`designs.fdb`) | legacy designs and their library tables until conversion is proven | read-only to the new module after phase 7; not deleted |
| Git | job DDN history | never credentials |

## 8. SQL builders: CTE and window-function support

### 8.1 Position

Today there are four query shapes: the SQL Editor builder's neutral model (A), the unified BI structured query `sbsql@1` (B), the
legacy saved-question builder state (C) and the semantic cube query (D). A is the most capable (CTEs including recursive,
materialisation hints, CYCLE, set operations, ROLLUP/CUBE/GROUPING SETS, partial windows) but is available only for SQLite, DuckDB,
MySQL and MariaDB. B writes its own SQL separately from A's generator, has no CTEs, no HAVING, no OR, no OFFSET, and its parser
refuses any WITH. C is a thin builder. D is the cube compiler with fixed trailing frames. `docs/en_US/sql_builder.rst` wrongly says
"no window functions".

**Requirement.** Analytics has **one query model, one generator and one builder** (SQ-01 to SQ-24). It is model A, extended
(`sqlmodel@2`); `sbsql@1` and the legacy builder state are read through a lossless migration and no longer written. D is not
changed; it shares the window function vocabulary. The SQL Editor's *Build query* dialog and the Analytics query builder are the
same component mounted in two places.

### 8.2 Requirements

| ID | Requirement |
| --- | --- |
| SQ-01 | **Canonical model.** `sqlmodel@2`: structured, names and values only, never SQL text or credentials; unknown keys refused; sizes bounded (select operands 8, CTEs 16, nesting depth 8, expression nodes 2000). The existing property "the model never carries SQL text" is kept. |
| SQ-02 | **One generator.** `cdeadmin/sdk/sql_builder.build` is the only SQL writer. The hand-written generator in `compile_bi_question_sql` is removed; its tests become parity tests against the generator. A dialect is chosen from the connected provider, never from a request body. |
| SQ-03 | **Expressions.** Column, literal, typed parameter, arithmetic (`+ - * / %`, unary minus), string concatenation, function call from a per-engine allow-list, `CASE` (searched and simple), `COALESCE`, `NULLIF`, `CAST` (gated per engine), scalar subquery (gated), and any aggregate or window as defined below. Aggregates take expressions, not only columns; `COUNT(*)`, `DISTINCT`, and `FILTER (WHERE ...)` (gated). |
| SQ-04 | **Predicates.** Comparison, `BETWEEN`, `LIKE` / `NOT LIKE` (case-insensitive form gated), `IN (list)`, `IN (subquery)`, `EXISTS`, `IS [NOT] NULL`, `IS [NOT] DISTINCT FROM` (gated), `AND`/`OR`/`NOT` to the depth limit; parameters allowed on the right. |
| SQ-05 | **Select shape.** `DISTINCT`, `DISTINCT ON` (gated), `GROUP BY` columns or expressions, `ROLLUP`, `CUBE`, `GROUPING SETS`, `GROUP BY ALL` (gated), `HAVING`, `ORDER BY` expressions with `NULLS FIRST/LAST` (emulated where an engine lacks it), `LIMIT` and `OFFSET` (engine forms: `LIMIT/OFFSET`, `ROWS`, `FETCH FIRST`). |
| SQ-06 | **Sources.** Relation, CTE reference, **derived table** (subquery in FROM), `VALUES` list (gated), `LATERAL` (gated). Joins inner, left, right, full, cross, natural; `ON` with any predicate, or `USING`. The fan-out analysis (cardinality declared, one-to-many and many-to-many warned) stays. |
| SQ-07 | **Set operations.** `UNION [ALL]`, `INTERSECT [ALL]`, `EXCEPT [ALL]`; operands may be parenthesised selects; `ORDER BY` and `LIMIT/OFFSET` on the compound; a compound may be a CTE body or a derived table. |
| SQ-08 | **CTEs.** Multiple `WITH` items (limit 16), optional column lists, later items see earlier ones, `MATERIALIZED` / `NOT MATERIALIZED` (gated), `RECURSIVE` (the validator requires a non-recursive anchor before the recursive member, `UNION` or `UNION ALL`), `SEARCH` and `CYCLE` clauses (gated), a CTE inside a derived table (gated). A CTE that modifies data is refused. A recursive query without a termination predicate gets a builder warning, and execution is bounded by the timeout and row cap (SQ-20). |
| SQ-09 | **Window functions.** Ranking (`row_number`, `rank`, `dense_rank`, `percent_rank`, `cume_dist`, `ntile`), offset (`lag`, `lead` with offset and default), value (`first_value`, `last_value`, `nth_value`), and aggregates over a window (`sum`, `avg`, `count`, `count distinct` (gated), `min`, `max`). Arguments are expressions. The `OVER` specification takes multiple `PARTITION BY` expressions, multiple `ORDER BY` items with direction and nulls, and a **frame**: `ROWS`, `RANGE` or `GROUPS` (gated) `BETWEEN` the bounds `UNBOUNDED PRECEDING`, *n* `PRECEDING`, `CURRENT ROW`, *n* `FOLLOWING`, `UNBOUNDED FOLLOWING`; `EXCLUDE` (gated); `IGNORE NULLS` (gated); a **named `WINDOW` clause** with reuse and extension (`OVER w`, `OVER (w ORDER BY ...)`) (gated). The cube compiler's window operations (`running_sum`, `moving_average`, `lag`, `delta`, `percent_change`, `rank`, ...) are expressible as presets of these. |
| SQ-10 | **Filtering on window results.** The model has a `qualify` predicate on a select. The generator emits native `QUALIFY` where the engine has it (DuckDB), and otherwise wraps the select in a derived table with the identical semantics. *Preview SQL* shows exactly what runs. A window function in `WHERE`, `GROUP BY` or `HAVING` is refused with an explanation that names `qualify`. |
| SQ-11 | **Engine coverage and capability descriptors.** The builder works on PostgreSQL, Firebird, MySQL, MariaDB, SQLite and DuckDB. Today PostgreSQL and Firebird have no builder descriptor and no identifier-quoting helper for the builder; both are added. Each option is declared per engine and version in the engine's descriptor (`sql_builder.options`: available, version, reason) and re-checked on the server. Initial expectations, **to be settled by capability tests, not assumed**: SQLite CTE 3.8.3, `MATERIALIZED` 3.35, windows 3.25, `GROUPS` frames 3.28, `FILTER` and `NULLS FIRST/LAST` 3.30; MySQL CTE and windows 8.0; MariaDB CTE and windows 10.2, no `GROUPS` frames; PostgreSQL all of it, `GROUPS` 11, `MATERIALIZED` 12, `CYCLE`/`SEARCH` 14; DuckDB all, with native `QUALIFY`; Firebird CTE 2.1, windows 3.0, named windows to be verified for the supported versions. |
| SQ-12 | **Parameters.** Typed named parameters are bound through the dialect's placeholder (`%s`, `?`, named); a value is never concatenated into SQL. The MySQL-family hex-literal rule for literal text containing a backslash stays for literals typed in the SQL Editor. |
| SQ-13 | **Validation and read-only.** Strict shape validation (unknown keys refused, every option must be available for the engine). The model cannot express a write. Raw SQL text still passes the read-only checker, which is extended so that `WITH` does not admit a data-modifying CTE (`DELETE`, `INSERT`, `UPDATE`, `MERGE` inside a CTE), file or network functions, or `FOR UPDATE`. |
| SQ-14 | **SQL to model.** A parser covers single and compound selects, joins, `WHERE` with `OR`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT/OFFSET`, CTEs including recursive, window functions with frames and named windows, `CASE` and casts. What it cannot parse falls back to a raw-SQL query with fidelity `exact`, `lossy` or `none` and a list of the losses. Property test: for the supported subset, model → SQL → model is identity. |
| SQ-15 | **The builder (one component).** Stage-based: a list of CTE stages (add, rename, reorder by dependency, mark recursive) plus the final select; per stage: sources and derived tables, joins, a column and expression editor, nested `AND`/`OR` filters, group by, having, a **Windows panel** (function, arguments, partition, order, frame, named windows), `qualify`, order, limit and offset; a set-operation composer; *Preview SQL*; per-stage row preview with a row cap; a dataflow view. Options an engine lacks are disabled with the reason. No JSON editing. Keyboard and screen-reader operable. Mounted in the SQL Editor and in the Analytics query datasource. |
| SQ-16 | **Lineage.** The dataflow view draws one node per stage (CTE, derived table, set operand, window wrapper). |
| SQ-17 | **Local queries.** A query datasource can run *remotely* on its connection or *locally* in the local Analytics database over cached copies of the job's datasources (FirebirdSQL, which has CTEs and windows); local queries are how a window or CTE is applied to cached data and to a join of several connections. The engine in use is shown. |
| SQ-18 | **Query datasource.** Kind `query`: structured (`sqlmodel@2`) or SQL text, with parameters, run remotely or locally (SQ-17), cached under the ordinary datasource cache rules, with the join fan-out analysis. It is a datasource: displays, dashboards and jobs use it like any other. |
| SQ-19 | **Guard rails.** Row cap on every run, optional *Explain* tab where the engine supports it, and a visible warning for queries the fan-out analysis flags. |
| SQ-20 | **Time and cancellation.** A per-query timeout (default 60 s, configurable) and a cancel action in the UI and API, for remote and local runs. The recursion guard of SQ-08 uses it. |
| SQ-21 | **Safety.** Read-only; denied function list per engine (file reads, network, administrative); parameter values never in SQL text; the model and any SQL stored in a job file contain no credentials. |
| SQ-22 | **Migration.** Every stored `sbsql@1` query and legacy builder state converts to `sqlmodel@2` with no loss (tests over the seeded samples and the legacy import corpus); the revision records the migration. Nothing is rewritten in an approved (frozen) job; a new revision carries the migrated form. |
| SQ-23 | **Acceptance corpus.** At least 30 queries, each with golden SQL per engine, execution on all six live engines against a reference result, and a refusal test for every gated option: running total; moving average with a `ROWS` frame; top *N* per group through `qualify` (native and wrapped); year-over-year with `lag`; `ntile` buckets; percent of total; recursive org tree; recursive date series; bill of materials with a cycle guard; multi-stage CTE pipeline; set operations over CTEs; named windows reused; `RANGE` frame by date; `HAVING` with `OR`; derived-table join; `CASE` bucketing; local window over a cross-connection join. Plus an injection corpus (values never spliced) and round-trip, UI render and interaction tests. |
| SQ-24 | **Documentation.** `sql_builder.rst` is corrected (windows are partly supported now, fully after this) and its capability table is generated from the descriptors. |

## 9. Menus, controls and the tabbed icon bar

### 9.1 One application

* Application id `analytics`; launcher icon `tool.bi`-family (one icon); label "Analytics"; menu group "Analytics" (index 30 in the
  Design menu area becomes the application's own menu set). The ids `bi`, `bi-designer`, `bi-library`, `bi-jobs` are not
  registered after phase 7; during phases 1 to 6 the legacy launchers are hidden and the old surfaces are reachable only from
  inside Analytics (Library > Exchange > "Open earlier designs").
* Action ids follow `analytics.<surface>.<verb>` (for example `analytics.library.new`, `analytics.display.run`). Every id in a menu
  or ribbon has a registered handler; an id with no handler is a failing test (closes AN-NAV-02).
* Menus (analytics_ui_specification pattern, indices kept): Library (10), Edit (20), View (30), Query (40, display editor and query builder
  only), Dashboard (45, designer and viewer), **Share & Deliver (50)**, then the merged Applications (60, adds *Analytics
  Settings...*), Window (70) and Help (80, adds Analytics Reference, Chart Reference, Expression and Window Function Reference,
  Keyboard Shortcuts).

### 9.2 Tabbed icon bars (3 to 4 tabs per surface, icon-only buttons with localised hover text)

Machine-readable on purpose (`tools/generate_analytics_traceability.py` reads it): a surface's tabs are separated by ` // `; a tab is
`Name: group; group`; a group is `Name (control, control)`, or just `Name` when the group is a single control. A surface marked
*unchanged* keeps its own tabs and controls (counted as tabs only).

| Surface | Tabs, groups and controls |
| --- | --- |
| Library | Library: Create (New job, New collection); Open; Organise (Rename, Move to, Duplicate, Pin, Bookmark, Tags); Trash (Trash, Restore, Delete, Empty, Limits); Exchange (Import, Export) // View: Presentation (Table, Cards); Find & Filter (Search, Filters, Clear filters, Sort); Show (Properties, Trash view, Columns) |
| Job workspace | Job: Job (New job, Refresh, Remove); State (Status, Approve, New revision, Send back); Exchange (Import, Export, Convert earlier designs); Project (Attach to project); Git (History, Settings, Project settings) // Data: Connections (Choose connections, Test, Remove); DataSources (New datasource, New query, Edit, Preview, Duplicate, Remove); Cache (Refresh now, Cache options, Clear cache); Combine (Join builder, Kafka source); Write (Edit local rows) // Display: Display (New display, Open editor, Duplicate, Remove); Dashboard (New dashboard, Open designer, Remove) // Deliver: Alerts (New alert, Test, Mute, Re-arm); Subscriptions (New subscription, Run now); Embeds (New embed, Rotate key, Revoke); Publication (Publish, Mint device token, Revoke device) |
| Display editor | Display: Data (Datasource, Mapping); Chart (Type, Options, Conditional formatting); Mode (Edit, Explore) // Query: Builder (Stages, Windows, Expressions); SQL (SQL text, Preview SQL, Open in SQL Editor); Check (Run, Explain, Lineage, Parameters) // Format & Layout: Format (Number format, Axis titles, Scale, Goal, Series, Legend); Result policy (Redact columns, Export, Cache time, Page size); Accessibility (Accessible table) // Share & Export: Share; Export (Export data, Export image); Deliver (Alert, Subscription) |
| Dashboard designer | Design: Cards (Add display, Add text, Add metric panel, Add action); Layout (Grid, Tabs, Presets); History (Undo, Redo) // Filters & Interaction: Filters (Add filter, Pin, Mapping); Interaction (Click behaviour, Auto-apply, Drill context) // Layout & Format: Format (Tab, Title, Markdown); Presentation (Presentation, TV preset) // Review & Approve: Review (Checks, Where used, Compare revisions); Approve (Approve, Send back) |
| Dashboard viewer | Dashboard: View (Refresh all, Fullscreen, Auto-refresh); Filters (Apply, Clear, Cross filters); Drill (Show rows) // Share & Export: Share; Export (Export data, Export image, Print); Present (Presentation, Kiosk) |
| Models (unchanged) | Model // Fields // Metrics & Segments // Review & Accept |
| Monitor | Monitor: Refresh (Refresh state, Retry); Schedules (Queue, Pause, Resume); Delivery (Failures, Notifications); Allowance (Trash, Results) |

*Delivery* is the **Deliver** tab of the job workspace; the forms of the earlier Delivery surface map to it.

### 9.3 Forms and identifiers

Every form id `FM01`–`FM54` keeps its id and moves to the surface that owns its function: Library → Library; Question → Display
editor; Dashboard Viewer → Dashboard viewer; Dashboard Designer → Dashboard designer; Model → Models; Delivery → Job workspace
(Deliver); BI Monitor → Monitor. `SR-F-nnnnnn` references are assigned when a form is built. The traceability counts of the
earlier specification are regenerated by the tool (AD-13), which first *verifies* the old counts against `spec_data.py`.

New forms, numbered after FM54 (also read by the tool):

| Form | Name | Surface |
| --- | --- | --- |
| FM55 | Job status | Job workspace |
| FM56 | Connections | Job workspace |
| FM57 | Datasource (source, mode and cache, refresh, account and security) | Job workspace |
| FM58 | Join builder | Job workspace |
| FM59 | Kafka datasource | Job workspace |
| FM60 | Display | Display editor |
| FM61 | Dashboard | Dashboard designer |
| FM62 | Import dashboards | Job workspace |
| FM63 | Export dashboards | Job workspace |
| FM64 | Convert earlier designs | Job workspace |
| FM65 | Drill rows | Dashboard viewer |
| FM66 | Git settings | Job workspace |
| FM67 | Git history | Job workspace |
| FM68 | Project | Job workspace |
| FM69 | Project Git settings | Job workspace |
| FM70 | Query builder stage | Display editor |
| FM71 | Window specification | Display editor |
| FM72 | Query datasource | Job workspace |
| FM73 | Share | Library |
| FM74 | Alert | Job workspace |
| FM75 | Subscription | Job workspace |
| FM76 | Embed | Job workspace |
| FM77 | Publication and device tokens | Job workspace |
| FM78 | Tag manager | Library |
| FM79 | Collection | Library |
| FM80 | Result policy | Display editor |
| FM81 | Revision compare | Dashboard designer |

The mockup kit (`docs/en_US/design_assets/analytics/`, pages 01 to 23) gets new pages 24 to 32 for the Library over jobs, the query builder
with CTE and window stages, the dashboard grid designer, Delivery, Share, Monitor and the generated tabbed-bar sheet (English and
French).

> **Amendment, 2026-12-03 (owner).** The **cube designer** moves to **Design & Planning** and is launched from Analytics > Cubes; **cube use** (the explorer, the cube datasource, time-intelligence displays) stays in Analytics, and a cube query endpoint is added. Rows AN-MDL-02, -04 and -05 and phase P9 are now governed by `docs/CUBES.md`. The Models view stays in Analytics unchanged.

## 10. Connection points to Models and Cubes (nothing changes there)

* **Launch.** Analytics > Models opens the existing Models view (`bi.models`) and Analytics > Models > Cube designer opens the
  existing cube designer through its existing commands. Neither is modified in this specification's implementation.
* **Interfaces used later** (AN-MDL-04, AN-MDL-05), from the Models inventory: `SemanticModelService` (`list`, `get`, `compile`,
  `cellset`, `capabilities`), the `semantic_*` workspace actions, and `compile_semantic_query`. A cube becomes visible to Analytics
  only when its design is *accepted* (it is then a published runtime model); drafts are invisible.
* **Gap.** There is no cube explorer: the Models "try it" panel has a basic cellset grid with transpose and drill, and the cube
  designer has a try-query modal. The explorer and the cube datasource are scheduled for phase 9, after the module is in place.
* **Limits stated for questions:** time intelligence, rollup totals and drill modes are not expressible in a question; they stay in
  cube terms (AN-Q-21).

## 11. Quality attributes (carried from the existing specifications)

Capability governs availability (a control exists only where the engine and version support it); honest data (no invented
numbers, stale and unavailable marked, sample data labelled); read-only by default; preferences per user; sessions stay with their
owners; keyboard operable and accessible (an accessible table for every chart); design system only; 15 interface locales,
colour modes and schemes switchable without a restart; a job's own text is single-language (job model 11); credentials never in
content; every mutating dialog that changes a database has a plan or SQL tab; agents never approve, merge or publish.

## 12. Reuse of existing backends, and what is missing in front of them

| Backend (kept) | State of its interface | Work in this specification |
| --- | --- | --- |
| Alerts and subscriptions (`bi/alerts.py`, scheduler, delivery, webhook) | pure client logic, no mounted screens found | mount (phase 6) |
| Embeds (`bi/embeds.py`, tokens, public blueprint) | same | mount (phase 6) |
| Sharing and permissions (`bi/access.py`) | same | mount, re-keyed to jobs (phase 4; AD-3) |
| Result cache, paging, export (`bi_question_execute/page/export`) | no UI in the library surface | mount in display and viewer (phase 5) |
| Dashboard server and kiosk (`bi_extensions.py`, `bi-server` routes) | mounted in the legacy designer only | move to Delivery (phase 6) |
| Collector panels and action review | mounted in the legacy designer only | move to the dashboard designer (phase 5); action buttons per AD-8 |
| Library service (`design_store/library*.py`) | mounted for design-store items only | organisation over jobs is new (AD-2) |
| Importers (Superset, Metabase, legacy store) | duplicated in the design store and in BI Jobs | BI Jobs importers are the one; the design-store ones are retired after conversion |

Inventory defects to carry as acceptance items (section 16): the legacy Questions tool surface is mis-wired; four menu ids have no
handler; the designer's filters dialog overwrites filter type, widget and targets on save; its drill-through test uses only the
first card; its AI draft has no model call; its card editor has no layout grid; the embed `off` mode exists only in the client;
the library's New menu loses the "SQL query" kind and its import handler does not import.

## 13. Conflicts between earlier documents, and how this specification resolves them

**R** = already decided by the owner; **P** = proposed here, needs approval (section 14).

| # | Conflict | Resolution |
| --- | --- | --- |
| C1 | Questions and dashboards separate designs referenced by design id (AGENTS 2026-11-10) vs everything in a job | **R** (2026-12-01): job. A question is a display over a datasource |
| C2 | Status vocabulary Draft / In progress / In review / Accepted vs WIP / DRAFT / PENDING / APPROVED | **R** (Q3): job statuses; stored as DDN Draft and In-progress for WIP and DRAFT; the designer's names retire |
| C3 | "Accept version" menu and Review & Accept tabs | follows C2: **Approve**; outward effects stay separate switches |
| C4 | First-release chart list of 19 (D6) vs "everything Metabase and Superset support" | **R** (job model): the larger scope; final catalogue AD-6 **P** |
| C5 | Donor items deferred or excluded (F07, F09, F15, B13, J03, G16, C14, C17) vs the alpha scope | **R**: in unless enterprise-only or free CSS/HTML; B13/J03 (security) wait for SBsql; G16 per AD-8 |
| C6 | Public link as a reviewed switch (D12) vs "no public links" (permissions and embedding docs) | **P** AD-5: no public links in the alpha |
| C7 | Row, column and domain security: in scope vs deferred | **R** (2026-12-02): in scope, enforcement waits for SBsql |
| C8 | "No BI write-back in the first release" (AGENTS 2026-11-10) vs write-back to the local Analytics database (N1) vs action buttons through native-operation review (2026-11-11) | **R**: N1 (local only) is in; **P** AD-8: remote action buttons stay deferred |
| C9 | Collector bindings deferred (AGENTS) vs implemented read-only (2026-11-11) | the newer document and the code win: read-only bindings kept; monitoring dashboards stay display-only |
| C10 | The seven surfaces of `analytics_ui_specification` vs the job navigator | section 4.2 and 9 |
| C11 | `designs.db` (2026-11-10 notes) vs `designs.fdb` | `designs.fdb` (owner amendment 2026-11-29) |
| C12 | `bi_results.fdb` vs `bi_local.fdb` | **P** AD-4: one local Analytics database |
| C13 | AGENTS defers parent-child hierarchies, perspectives, translations, semi-additive measures and SML/Ossie; the Models document 2026-11-11 delivers them | the code and the later document win; AGENTS note to be updated when the Cube specification is revised (not in this work) |
| C14 | Icon counts (decision sheet 52 vs specification 53; 255 vs 94 existing) | regenerate from the icon registry at phase 0 |
| C15 | Question surface: one with Edit/Explore (D2, owner A) vs the decision sheet's suggestion of a separate viewer | D2 as answered: one surface |
| C16 | Several BI docs are missing from `docs/en_US/index.rst` | add them (phase 0) |
| C17 | Trash vs archive: library trashes, the question tool only archives | a job that is not approved is trashed; an approved job is archived (job model) |

## 14. Decisions

Owner answers, 2026-12-02. AD-2 follows the recommendation; AD-3 to AD-15 are agreed as recommended; AD-1 is
decided in the stronger form shown. All fifteen are answered.

| ID | Decision | Owner answer and recommendation |
| --- | --- | --- |
| AD-1 | May a display be reused (referenced) by several jobs? | **No.** A display is not shared by reference between jobs; a new display or a copy may exist in a separate job. Sharing in the Common Store shares whole jobs |
| AD-2 | Where do collections, tags, pins, bookmarks and trash of *jobs* live? | **Agreed (recommendation).** Configuration store (job-owned); the design-store library stays for legacy designs until conversion is proven |
| AD-3 | One permission model | **Agreed.** Object-level levels on jobs and collections (section 6); project roles map onto them |
| AD-4 | One local Analytics database | **Agreed.** `bi_local.fdb` absorbs `bi_results.fdb` |
| AD-5 | Public links | **Agreed.** None in the alpha; signed embeds only; D12 revisited in the beta |
| AD-6 | Final chart catalogue | **Agreed.** The union of the designer's 14, the 19 of D6 and the job model's scope, mapped to DDN profiles; **list fixed in section 14.1** |
| AD-7 | Dashboard layout | **Agreed.** 24-column grid editor; the 1 to 4 column layout becomes a preset |
| AD-8 | Action buttons | **Agreed.** Defer remote write actions; allow only actions on local tables under N1, through the native-operation review |
| AD-9 | Reporting boundary | **Agreed.** Analytics delivers analysis content; Reporting owns report documents and may reuse the delivery engine |
| AD-10 | Health Reporter boundary | **Agreed.** Analytics keeps imported monitoring panels (static) and its own Monitor surface; live infrastructure monitoring is Health Reporter's |
| AD-11 | Certified and Suspect marks | **Agreed.** Keep both as display marks, set by a manager |
| AD-12 | Currencies and number formats | **Agreed.** Follow the user's locale and a wider currency list than USD, EUR, GBP, CAD |
| AD-13 | Where the generated traceability tables live | **Agreed (recommendation).** A tool reads section 9 and prints the surface, tab, group, control, menu and form counts and the form-to-surface table into `docs/en_US/design_assets/analytics/`; the numbers are never hand-edited, so they cannot drift from this specification |
| AD-14 | Canonical query model | **Agreed.** Extend the SQL Editor neutral model (`sqlmodel@2`); `sbsql@1` becomes read-only legacy |
| AD-15 | When the legacy surfaces are retired | **Agreed.** Phase 7, after the conversion report shows no unconverted legacy content or after the owner accepts the losses |

### 14.1 Chart catalogue (AD-6, fixed at phase 0, 2026-12-02)

The union of the designer's 14 profiles, the 19 types of owner answer D6 and the job model's scope, each mapped to a DDN chart
profile. Older names stay valid as aliases when importing and converting (`kpi` and `metric` → *number*; `bar` with horizontal
orientation → *row*).

| Tier | Types |
| --- | --- |
| **1: built in phase 5** (23) | table, pivot, number, trend, progress, gauge, bar, row, line, area, combo, waterfall, scatter, pie, donut, funnel, treemap, heatmap, box plot, histogram, timeline, graph, vector-neighbours |
| **2: in the alpha scope of the job model; each needs a DDN dialect expansion request first** (6) | map (region), map (pin), flow (Sankey), small multiples, forecast, annotations |

Tier 2 items are tracked as sub-rows of AN-Q-07 when their DDN change request exists (the request goes outside this repository, as
for the other DDN needs). Maps, flows, small multiples, forecast and annotations were deferred by D6 and are brought in by the
job model's "everything Metabase and Superset support" scope; nothing is dropped.

## 15. Implementation plan

The specification is implemented in full; the Cube designer, the Models view and the other modules are not touched. Each phase has
exit criteria, and no phase starts before the previous one's gate is passed.

| Phase | Content | Exit criteria |
| --- | --- | --- |
| **P0 Specification and design** | owner approval of sections 4 to 14; decisions AD-1 to AD-15; new mockup pages; generated traceability tables and the parity checker (`tools/check_analytics_parity.py`: every `AN-` row has a disposition and, for Keep/Adapt rows, a test reference once built); add BI documents to the index; update AGENTS and the plan documents | approval recorded; checker passes on the document |
| **P1 Shell** | one application id, one icon, one menu set and the tabbed bars of 9.2; navigator groups of 4.1 over existing jobs; legacy launchers hidden; every menu id has a handler; context menu "Analytics..." for all supported engines | no `bi-*` id visible; handler coverage test; navigator and viewer QA defects closed |
| **P2 Query engine** | SQ-01 to SQ-14, SQ-17 (engine part), SQ-20 to SQ-22: `sqlmodel@2`, single generator, PostgreSQL and Firebird descriptors, parser, timeouts, migration | corpus SQ-23 passes on all six engines; `sbsql@1` migration tests pass |
| **P3 Query builder and query datasource** | SQ-15, SQ-16, SQ-18, SQ-19; the same component in the SQL Editor; DuckDB result adapter (AN-DS-10) | builder interaction tests; a window and a recursive CTE built in the UI and run live; DuckDB feeds a cache |
| **P4 Library and sharing** | AN-LIB rows over jobs, recents, tag management, trash and allowances for jobs; sharing UI mounted and re-keyed (AN-SHR) | every AN-LIB and AN-SHR Keep/Adapt row has a passing test; permission matrix test |
| **P5 Displays and dashboards** | AN-Q and AN-DASH rows: grid editor, tabs, filters fix, result policy and export UI, formats, accessible table, text cards, presentation, metric panels, monitoring import, undo and redo, where-used, revision compare, Kafka forms | parity rows pass; QA defects U4–U8 closed; screenshots reviewed by the owner |
| **P6 Delivery** | alerts, subscriptions, embeds, publication, devices mounted under Deliver; notification badge; outward-effect switches; AI draft with a real completer | live test of each channel with a test endpoint; embed tokens verified; no outward effect without the switch |
| **P7 Conversion and retirement** | conversion widened to every legacy question and dashboard (CTE and window forms now expressible); a conversion report over the seeded legacy content; legacy surfaces, ids and importers retired; docs updated | conversion report accepted by the owner; no `bi-designer`, `bi-library` or legacy `bi` ids left; matrix complete |
| **P8 Monitor, settings, residuals** | Monitor surface, Analytics Settings, allowance screens, remaining Common-Store-independent rows | all rows Keep/Adapt built or explicitly Deferred with an owner decision |
| **P9 Cube (separate decision)** | cube explorer and cube datasource; the Cube designer itself is a separate specification | not in this implementation |

**Status of the phases (updated as they complete).**

| Phase | Status |
| --- | --- |
| P0 Specification and design | **Complete, 2026-12-02.** Approval and decisions AD-1 to AD-15 recorded; chart catalogue fixed (14.1); AGENTS and plan documents updated; BI documents added to the index; mockup pages 24 to 31 (English and French) and generated page 32; `tools/check_analytics_parity.py` and `tools/generate_analytics_traceability.py` pass. The generator verified the earlier counts: surfaces 7, tabs 18, groups 68 and controls 213 are right; the 54 forms are 51 assigned to surfaces plus FM52–FM54 (now Analytics Settings). Not done and not part of P0: test references on the parity rows (they are added as rows are built) |
| P1 Shell | **Complete, 2026-12-02** (owner QA of the navigator and viewer in the running demo remains an acceptance item, section 16.5). Application `analytics` in the server catalogue, shell catalogue, role lists, translations (15 locales) and placement engine; the three earlier launchers kept but hidden (`launcher: false`) and reachable through Library > Exchange > Open earlier designs; tabs Library, Job, Data, Display with `analytics.<surface>.<verb>` ids; menus Library, Edit, View, Dashboard and Share & Deliver; the Query menu arrives with the builder and display editor (P3, P5) and the Share and Deliver items with P4 and P6; navigator groups of 4.1 (greyed until their phases) and the DEPRECATED marker; context menu "Analytics..." on all 13 engines in place of "BI questions..."; handler coverage test (`AnalyticsShell.spec.jsx`). Checked live in the demo: the single launcher, the four tabs and the menu bar, the navigator groups and the DEPRECATED marker; **not** exercised live: the "Analytics..." context entry and Open earlier designs (covered by tests only). **Recorded exceptions (owner, 2026-12-02: leave and record), each closes in the named phase:** the table context entry "New BI question from this table..." (13 engines) and the SQL Editor "Save as BI question" still open the earlier designer, and become "New query datasource" in P3; the Firebird dashboard editor still opens it, closes in P5 |
| P2 Query engine | **Complete, 2026-12-02** (pending your review; nothing is committed). `sqlmodel@2` in the one generator `sdk/sql_builder.py` (SQ-01 to SQ-10, SQ-12, SQ-13): expressions, parameters, windows with frames, named windows and `QUALIFY` (native on DuckDB, a derived table elsewhere), derived tables, `VALUES`, `LATERAL`, CTE `SEARCH`/`CYCLE`, `FETCH FIRST`, emulated `NULLS FIRST/LAST`; per-engine forms in `sdk/sql_dialects.py` for all six engines, PostgreSQL and Firebird newly wired (SQ-11); capabilities run by `tools/sql_probes.py` against live engines and written into the descriptors; the SQL parser `sdk/sql_parser.py` with fidelity (SQ-14); the time limit and cancellation `sdk/query_guard.py` (SQ-20); migration `design_store/sqlmodel_migration.py` (SQ-22); the structured question compiler of `bi_ddn.py` now writes through the generator (SQ-02); `sql_builder.rst` table generated from the descriptors (SQ-24). Corpus SQ-23: 36 queries, golden SQL per engine and rows equal to hand-written reference SQL on all six live engines (`tools/tests/test_sql_corpus.py`). **Recorded gaps:** each engine's options were run on one version only (SQLite 3.53.0, DuckDB 1.5.2, MySQL 9.7.0, MariaDB 12.2.2, PostgreSQL 18.3, Firebird 5.0.4); older supported versions are not run and no version gate was added for them; the cube compiler's window presets are not written; the guard and the parser are not yet reached from the interface (P3: SQ-15 to SQ-19); the PostgreSQL builder path through the provider-tree route was tested with a stub provider, not live through the application; the raw-SQL question path of `bi_ddn` still has its own checks (`sqltext.py`), not the generator |
| P3 Query builder and query datasource | **Built, 2026-12-02** (pending your review; nothing is committed). **The builder** (`editors/SqlBuilderDialog.jsx`, one component, mounted in the SQL Editor and in the datasource dialog; the shared form pieces are in `queryBuilderParts.jsx`, the expression, condition and window forms in `QueryExprEditors.jsx`, their model in `queryExpr.js`): expressions of every kind of SQ-03 except a scalar subquery (column, value, parameter, arithmetic, join text, function, `CASE` searched and simple, first non-null, null-if, convert type, aggregate with `FILTER`, window); nested `AND`/`OR`/`NOT` conditions for `WHERE`, `HAVING`, join `ON`, `CASE` and `FILTER` (SQ-04 except `EXISTS` and `IN (subquery)`); the Windows panel (function, argument, offset and default, ignore nulls, multiple partitions and orders with direction and nulls, `ROWS`/`RANGE`/`GROUPS` frames with bounds and `EXCLUDE`, named windows and extending them) and `QUALIFY` (SQ-09, SQ-10); options an engine lacks are disabled with the reason; *Read existing SQL into the form* (the parser, SQ-14, with its fidelity and losses); a saved model is read back into the form (`fromModel`) and what the form cannot edit is named, never dropped; *Explain* where the engine's dialect declares a plan statement (SQLite, DuckDB, MySQL, MariaDB, PostgreSQL; Firebird has none the builder can run); per-stage row preview; lineage draws one node per CTE, derived table, set operand (also inside a CTE, so anchor and recursive member) and window wrapper (SQ-16, `workspace/query_builder_ddn.py`). **The query datasource** (SQ-17, SQ-18, SQ-19): object kind `query` in `bi_jobs/datasource.py`, structured (`sqlmodel@2`) or read-only SQL text, run on the connection (written by the one generator for that engine, read as a derived table so filter, sort, limit, paging and the cache apply; its columns and types come from the result's own description) or locally (`bi_jobs/local_query.py` and `CacheEngine.read_query`: FirebirdSQL over the cached copies of named datasources of the job, row cap 5,000, time limit by `query_guard`); the datasource dialog's Source tab builds and edits it; routes `/query/remote` and `/<job>/query/builder`. **DuckDB result adapter** (AN-DS-10): `_bi_job_run` and the builder's preview read DuckDB's paged columnar results; checked against the real driver's pages and a real refresh into the local cache (600 rows in three windows, types kept). **Entry points** (the P1 exceptions): the table menu entry on all 13 engines is now "New query datasource from this table..." and the SQL Editor's Save as is "Analytics query datasource"; both ask which WIP job takes it, then open the datasource dialog with the query filled in (`queryIntent.js`). Tests: `queryExpr.spec.js`, `QueryBuilderCorpus.spec.js` (the SQ-23 corpus read into the form and written back), `SqlBuilder.spec.jsx`, `AnalyticsQueryDatasource.spec.jsx`, `AnalyticsQueryIntent.spec.js`, `BIJobModel.spec.js`, `test_query_builder_cases.py` (every form case written and run live on the six engines; Explain live on five), `test_bi_query_datasource.py` (local queries on the real local Firebird: window, `QUALIFY`, recursion, row cap, time limit), `test_bi_duckdb_reader.py`. **Recorded gaps:** (1) not exercised in the running demo: it still runs the earlier code, and I did not restart it while you review, so *a window and a recursive CTE built in the browser and run live* is covered by the form tests plus the live engine runs, not by a click-through; (2) the form does not edit derived tables, `VALUES` and `LATERAL` sources, scalar subqueries, `EXISTS`, `IN (subquery)`, `GROUP BY` an expression, a numeric conversion with precision, or CTE `SEARCH` (the generator has them; `fromModel` names the part and the query stays as saved; fixed list in `QueryBuilderCorpus.spec.js`); (3) a locally run query is computed when read and is not itself cached (cached copies of a local result need a keyed refresh design), and it must be structured, not SQL text; (4) the join fan-out analysis shows in the builder's lineage view but not as a warning on the datasource in the job; (5) raw SQL text of a query datasource takes no parameters; (6) a recursive CTE on Firebird stops at the engine's own depth limit of about 1,000 levels and reports it, the time limit covers the others; (7) the *Query* menu of the Analytics application (section 4) is not added yet; (8) keyboard and screen-reader operation is covered by role-based tests, not by an assistive-technology pass |
| P4 Library and sharing | **Built, 2026-12-02** (pending your review; nothing is committed after P3, `eb7326642`). Owner decisions this phase: any job in the configuration store may be granted (Common Store sharing stays beta); a cache is the owner's alone: anyone else reads and refreshes a private copy of their own, never a shared one. **Access** (`bi_jobs/access.py`, AD-3): `BIAccess` over new job tables (migration `cde_bi_jobs_v4`, schema 65: collections, placement, tags, per-user state, trash, allowance, grants, overrides; the audit table is reused); levels view < edit < manage; owner, direct grant, role grant, collection grant with per-item override, and the project role (viewer to view, editor to edit, manager and owner to manage), the highest applies; no access answers like a missing job. Service gates: view reads (SQL and model of a query datasource are replaced by a marker, AN-SHR-07), edit changes, moves, tags, duplicates, exports and imports, manage deletes, shares, approves, retires, sets the run-as and the type, pushes and pulls. **Library** (`bi_jobs/library.py`, AN-LIB): collections (16 deep, unique sibling names, no move into a descendant, deleted when empty), placement, rename (not when frozen), duplicate (WIP, no approval, caches empty), tags (add, remove, rename, delete across what the user may edit), pin and bookmark per user (a viewer may), recents, search as an AND of words, trash with a 256 MiB allowance (409 when full, never a timed purge), restore, permanent delete with the job's name typed, empty with `EMPTY`; an approved job is archived, never trashed. Organising never changes a job's revision or version, so a frozen job can be organised. **Routes**: library, collections, tags, trash, and for jobs and collections access, grants, inheritance, owner transfer, audit and principal search (principals are the caller's roles and co-members, never an email address). **Permission matrix** (`test_bi_job_permission_matrix.py`): every route has a recorded decision (a new route without one fails); each job route is called as owner, manager, editor, viewer, no access and the three project roles and is allowed exactly when the level is high enough; found and fixed on the way: import and convert read their input before checking the level, Git restore and run-as needed a higher level, project-role managers could not use the sharing screens. **Interface**: the navigator groups Collections, Favourites, Recents, Shared with me and Trash are live (Models waits for P9); Library tab groups Organise and Trash; Share dialog (levels, grants, inheritance, owner transfer with typed name, history, principal search); collection, move, tags and typed-confirmation dialogs; Delete job became Move to trash. Tests: `test_bi_job_access.py`, `test_bi_job_library.py`, `test_bi_job_permission_matrix.py`, `AnalyticsLibrary.spec.jsx`, `BIJobModel.spec.js`. **Recorded gaps:** (1) not clicked through in the running demo (it was not restarted); (2) a user other than the owner has no way yet to map a job's connection to one of their own, so on a shared job they read live data and refresh their own cache only where they hold the same server id; until then shared jobs are for reading definitions, displays and local data; (3) local datasources are per-user copies for everyone but the owner (shared editable local tables arrive with the Common Store); (4) the collections tree shows folders but there is no drag and drop, and no list or card view with the column chooser, the filter chips and the status pills of AN-LIB-02 to AN-LIB-08 (the library list API supports them: `/library/items`); (5) the trash allowance can be set by the API but has no Limits dialog; (6) the product permission keys of AN-SHR-08 are not yet checked per action; (7) `test_config_store_firebird.py` crashes the interpreter on this machine with or without these changes |
| P5 Displays and dashboards | **Built, 2026-12-02** (committed as `d9b91190c` and `3425fa54a`; what is listed under "Completed in the last step" is not yet). **Built:** **Dashboard model v2** (`bi_jobs/display.py`, AN-DASH-01 to 08): tabs (1 to 16), a 24-column grid of cards (a display, markdown text up to 20,000 characters with raw HTML refused, or a static metric panel), up to 100 cards, no overlap on a tab, auto-placement; filters that keep their kind (values, text, number, date), control, default, author's pin and target displays through a save (the QA defect where the earlier designer overwrote them); links (http and https only, up to 64); auto refresh (off, 30 s, 1, 5, 15, 30 min, 1 h); the earlier form (displays in 1 to 4 columns) is still read and becomes cards, stored dashboards are upgraded on read, and imports rename the displays of cards and filter targets. Filters now search text and range over numbers and dates on the server, not only pick values. **Designer** (`DashboardDialog.jsx`, `dashboardLayout.js`): tabs bar, scaled grid, every card moved and resized by labelled buttons (keyboard and screen-reader operable; a move that leaves the grid or covers a card is refused with the reason), card inspector, filters, links and refresh, undo and redo (AN-Q-16). **Viewer** (`DashboardView.jsx`): tabs, the grid, filter controls by kind, defaults and pinned values, cross filters kept, links, automatic refresh, full screen, a presentation mode without controls, text as markdown through React elements (never markup), metric panels labelled as snapshots. **Result policy and export** (AN-Q-10, AN-Q-11, AN-RES-01, AN-RES-02): per display, columns nobody may see or export (removed before anything is drawn, paged or exported; a filter on a hidden column is ignored so it cannot be probed), exports off unless allowed and then only the allowed formats (csv, json, jsonl, xlsx, svg, pdf through the export service Reporting shares; csv cells that start a formula are escaped), result reuse time 0 to 86,400 s and page size 1 to 500 stored; the display view offers an accessible data table of the same rows and the export buttons; the permission matrix covers the new export route. Tests: `test_bi_job_display.py` (dashboard v2, typed filters, policy, export), `DashboardLayout.spec.js`, `AnalyticsDashboard.spec.jsx`, `AnalyticsDisplayPolicy.spec.jsx`, `BIJobModel.spec.js`. **Added after that commit:** chart types donut, gauge, progress, number and trend, and the real funnel profile (DDN `chart.funnel`, `chart.gauge`, `chart.basic` donut), checked by the DDN verifier; currency list of 20 and a date grain (day, week, month, quarter, year) that groups dates on the server before a display is drawn (AN-Q-09); undo and redo in the display editor; where used (datasource, display, dashboard; AN-DASH-16, AN-VER-06) and a revision compare by name (AN-VER-05) with their dialogs and routes, both in the permission matrix; the conversion of earlier dashboards now keeps tabs, positions, text cards, links and monitoring metric panels (as static snapshots, one card per measure) and keeps raw HTML as plain text; the display's page size now sets the drill-through default. Kafka forms already exist in the datasource dialog (the refresh trigger takes a topic; receiving messages is beta). **Completed in the last step:** the rendering rule (owner, 2026-12-02): ScratchRobin renders DDN itself, on the host, and never runs the DDN project's example runtime. The display view is `DDNViewerSurface` over `robin_scene_engine` (layout, routing and the tile pyramid are computed in Python), and the display route now returns the host-compiled scene with the first tiles so the browser only paints tiles; a test guards that no Analytics module imports the DDN runtime. **Chart types, corrected 2026-12-02 after two findings.** (a) The DDN verifier checks syntax only, not a profile's options, so "accepted by the verifier" proved nothing; and the canvas drew only bar, line, area, pie, table and metric, so every other type in the selector (donut, gauge, progress, number, trend, funnel, histogram, scatter, row, heatmap, box plot, treemap) was being drawn as a bar. That claim in the earlier text of this row was wrong. (b) DDN supports more than its profile list shows: combo through `layers`, waterfall and Pareto through `transform`, bubble through `size`, with trend lines and error bars; the change request was corrected. Now: `design_store/bi_chart_marks.py` computes the marks of **row, scatter, bubble, donut, gauge, progress, number, trend, funnel, histogram, heatmap, box plot (R-7 quartiles, Tukey whiskers, outliers), treemap, waterfall, Pareto and combo** on the host (scaling, binning, quartiles, arcs and layout); the scene engine attaches them to the card and `HostMarks.jsx` only paints them, with the same click, selection and dimming as before; bar, line, area, pie, table and metric keep the canvas's own drawing. The display writes the DDN options for them too (`layers`, `transform`, `size`), but nothing checks those against DDN's rules yet, because the only rule checker is DDN's own runtime, which ScratchRobin does not run. Remaining for the DDN team (change request): horizontal bars (row draws as horizontal marks here, but DDN has no orientation property), a second value axis, step and smoothed lines, bullet, sparkline, a true pivot table, Gantt, small multiples, forecast bands and annotations. The display result cache (`result_cache.py`, AN-EXEC-02): a computed display is reused for its policy's time (default 300 s, up to 86,400, 0 = never), per user, display, filters and job version, 64 entries, dropped by a refresh or a write, `fresh=1` bypasses. Drag and drop on the dashboard grid (cards and their corner), TV presets for the presentation view (normal, 1080p, 4K). The Firebird, PostgreSQL, MySQL, MariaDB, DuckDB and SQLite dashboard editor now imports the dashboard into Analytics as a new WIP job of static metric cards (`monitoring_import.py`; read from the dashboard's observations block on the host; a measure with no value is left out; no binding, no credential): the P1 exception for that entry point is closed. A dashboard may now hold text and metric cards alone. QA defects: U4 (the new library, trash, share and inspect commands each have their own glyph; guarded by a test), U5 (the error banner clears on the next successful action and when another item is chosen), U7 (the accessible table toggle shows its state; there is no Branch Draft: a new revision replaces it), U8 (the navigator has no \"(question)\" suffix and folders and jobs have different icons). **Owner decisions that stand, so not gaps:** read-only collector bindings on metric panels are deferred (2026-11-10: imported monitoring panels hold static snapshots); action buttons are deferred (AD-8); Kafka messages arrive in the beta. **Still open:** (1) the items of the change request that DDN does not have (listed above) are not built; (2) QA defect U6 (the shell drawers have no way back once collapsed) belongs to the shell, was reported by the reviewer and could not be reproduced without the running demo; (3) the owner's screenshot review of the displays and dashboards, and a click-through in the running demo, which was not restarted (owner, 2026-12-02: no other testing until phase 5 is complete); (4) the TV presets scale the grid and text, they are not separate layouts per screen |
| P6 Delivery | **Built apart from the locale catalogues, 2026-12-02** (committed through `0f1c03b91`; AI drafting is not yet committed). **Built and tested (backend):** job-keyed alerts and subscriptions (`bi_jobs/delivery.py`, tables `cde_bi_job_delivery`, `_event`, `_notification`, migration `cde_bi_jobs_v5`, SCHEMA_VERSION 66). The condition, schedule, channel and webhook code is the earlier module's, reused unchanged; what is new is the re-keying to a job's displays and dashboards, one result pipeline shared with the viewer (`bi_jobs/runner.py`: result policy first, so a recipient never gets a column viewing would hide, and a subscription export must be one the display's policy allows), at-most-once claiming, misfires recorded not run late, automatic pause (5 failures; a closed connection does not count), minimum 5-minute interval, 50 deliveries per user, an editor sees outcomes but not destinations. **The outward-effect switch (AN-DLV-13):** a delivery is created off; only a person with manage access turns it on; a caller that declares itself an agent is refused; approving a job turns nothing on; changing what leaves (target, filters, channels, format, profile endpoint) turns it off again. Owner decision 2026-12-02: the switch works at any job status. Delivery profiles (SMTP, S3) come from the existing report delivery store, with the endpoint chosen per delivery. Project roles are now evaluated for the user asked about (`project_access_for`), not the signed-in user, which delivery needs for owners and recipients. Routes are in the permission matrix (every role; a viewer or stranger sees no delivery that is not theirs). **Evidence:** `test_bi_job_delivery.py` (32 tests, real Firebird store, channel senders stubbed: logic only); `test_bi_job_delivery_channels.py` (7 tests): the production report delivery service, SMTP and S3 adapters and the signed-webhook channel send over real sockets with TLS to local receivers (SMTP with AUTH, an S3-style store, a webhook receiver that checks the HMAC), and the production webhook channel is shown still refusing a loopback receiver. Two test seams only: the adapters' injected connection factories and the webhook channel's `resolver` and `transport` arguments. **UI built for alerts and subscriptions (Jest-tested, not yet seen in the running demo):** `DeliveryDialog.jsx` (list with state, New alert, New subscription, Edit, Test, Run now, Switch on and off, Mute, Re-arm, Pause, Resume, History, Remove; the form with condition, schedule, filters and the four channels; the switch-on step shows where it will send and does nothing until confirmed), `NotificationsDialog`, `deliveryModel.js` (form state to API definition, problems in words), client methods, menu items under Share & Deliver and a Deliver group in the Job tab with a handler for every id. **Two deviations to decide:** (1) the design rule is 3 to 4 tabs per surface and the merged Analytics surface already has four, so the mockup's Deliver *tab* is a Deliver *group in the Job tab* until the Library and Job workspace surfaces are split; (2) the shell has no badge support, so the unread count is part of the Notifications button's label ("Notifications (3)"), polled every minute; a real badge needs a shell change. **Embeds built (AN-DLV-08 to AN-DLV-10, tested):** `bi_jobs/embeds.py`, `embed_public.py`, `embed_render.py`, tables `cde_bi_job_embed`, `_key`, `_jti`, `_day` (migration `cde_bi_jobs_v6`, SCHEMA_VERSION 67). The signed-token, claims, key-ring, rate-limit and definition code is the earlier module's, reused unchanged. An embed is created off, with its signing secret shown once and stored encrypted under the worker key ring; the server switch `CDEADMIN_BI_EMBED_ENABLED` is off by default; only a person with manage access enables it (an agent is refused), and an embed with no allowed origin cannot be enabled; changing what is exposed switches it off again; it turns itself off if its owner loses manage access or its target is removed. The public endpoint (`/cdeadmin/embed/jobs/<id>/frame|view|export`) reads and sets no cookies, answers every failure with the same 404, sets `frame-ancestors` to exactly the allowed origins, and returns a picture drawn on the host (every chart type, text escaped, no script of the dashboard, no rows or column names), run as the owner under the display's result policy; a one-time token opens once and a replay is refused; key rotation keeps the previous key until it is retired; revoking destroys the keys. Downloads need the server setting, the embed's switch and the display's export policy. Evidence: `test_bi_job_embeds.py` (25), the embed cases of the permission matrix (every role) and the HTTP-level tests of the public endpoint. UI: `EmbedDialog.jsx` (list, form with origins, parameters in the three modes, lifetime, theme, one-time, downloads; switch on and off, rotate, retire, test token, revoke), 14 Jest tests. **AN-DLV-09 corrected:** the earlier specification called the legacy client's `off` parameter mode a defect against the server. It is not: the legacy client removes `off` before sending (it means "not exposed"), so the server never sees it. Job embeds offer only locked, editable and hidden. **Known limits of embeds:** the request budgets are per process (behind several workers the effective limit is the configured one times the workers, as before); the picture shows the first measure of a multi-series chart; the frame page is the only script and it only paints the picture. **Publication and devices built (AN-DASH-10, AN-DLV-12, tested):** `bi_jobs/publications.py`, `kiosk_public.py`, tables `cde_bi_job_publication` and `cde_bi_job_device` (migration `cde_bi_jobs_v7`, SCHEMA_VERSION 68); the picture code was split out of the embed service (`embeds.render_target`) so both share it. The dashboard server is a display-only viewer mode of this process and is off by default (`CDEADMIN_BI_DASHBOARD_SERVER_ENABLED`). A publication is created off; only a person with manage access switches it on (an agent is refused); changing the dashboard, fixed filters, theme, title or border switches it off again; it turns itself off if its publisher loses manage access or the dashboard is removed. **Publishing identity:** a publication runs as the person who published it, through their open connections, and says so; nobody can publish as another person, and a service account is refused with the reason that the service-account store is beta (AN-JOB-04). A publication created by an editor cannot be switched on (the identity it runs as must manage the job). **Devices:** a token is `srdt_` plus 32 random bytes, shown once, with only its SHA-256 stored; it has an expiry (1 to 365 days) and a cap per publication; it is revoked at once; the fleet shows prefix, state, expiry, last seen and views. A device can only narrow: it may add filters on columns the publication does not fix, a publication's fixed value always wins, and a viewer passes no filter. The kiosk page (`/cdeadmin/kiosk/jobs/<id>`) is the same for any id, reads the token from the URL fragment (never sent to the server or logged), reads and sets no cookies, cannot be framed, and the view call returns a picture only; every failure is the same 404. Evidence: `test_bi_job_publications.py` (28), the publication cases of the permission matrix (every role) and HTTP-level kiosk tests, `PublicationDialog` with 9 Jest tests. **Limits:** row, column and domain security are not applied (they wait for SBsql); the request budgets are per process; a device on a closed application or a closed connection shows the last picture or an error until it is open again (alpha, like the cache refresh). **AI drafting built (AN-AI-01, tested; owner decision 2026-12-02: support the popular providers, user-configurable, survive changes to their APIs):** `bi_jobs/ai/` (`families.py`, `registry.py`, `transport.py`, `drafting.py`), table `cde_bi_ai_provider` (migration `cde_bi_jobs_v8`, SCHEMA_VERSION 69). **Provider families** are versioned protocols (`name@version`): `anthropic.messages@1`, `openai.chat@1` (also Kimi and every OpenAI-compatible server), `openai.responses@1` (Codex), `gemini.generate@1`, `ollama.chat@1`. A family is pure: it builds a request and parses a response, never opens a connection, holds a key or logs. When a provider changes its API in a breaking way a new version sits beside the old one and provider records move to it one at a time; a record pinned to the old version keeps working; an unknown or unversioned family is refused, never guessed. **Provider records** are data (family, base address, models, non-secret headers, timeout, token limit, options) and never hold a key; there are built-in records (Anthropic with `claude-opus-5-5`, `claude-sonnet-5-5` and `claude-haiku-5-5`; OpenAI chat; OpenAI Responses; Kimi; Gemini; Ollama) and each user may add their own. For the non-Anthropic built-ins the model list is empty and the person types the model name: I could not verify current names for those providers and did not guess; the Kimi address `https://api.moonshot.ai/v1` is my understanding of its OpenAI-compatible endpoint and should be checked before relying on it. **Where the server may connect is the administrator's decision, not a user's:** AI is off until `CDEADMIN_BI_AI_ENABLED`; the built-in hosts are allowed then, over https only; any other host (a company gateway, a local model) must be listed in `CDEADMIN_BI_AI_HOSTS` (`{host: {port, scheme, allow_private}}`); only a host listed as private may resolve to a private address or use plain http. The transport resolves once, requires every answer to be public, pins the connection to it, never follows a redirect, limits the answer and hides what went wrong. **The key** is typed for a request, travels in the `X-AI-Key` header, is used for that one call and is never stored, logged or returned (it is scrubbed from every provider error; a provider record that contains a key is refused; the dialog forgets it when it closes). **It only drafts:** the result is a display for a person to review in the display editor; the service has no way to save, accept, approve or publish. It searches the job's existing displays first and returns what looks like the request, and shows what a same-named display would change. Only the names and types of columns and the person's request are sent, never rows. The model's answer is read as data: one JSON object, validated by the display model and checked against the real columns; text around it is discarded; a bad one is a problem report, not a display. A request cannot change the instructions (it is fenced as `<request>`). Drafting needs edit access to the job and is rate limited. **Anthropic specifics (current API):** `POST /v1/messages` with `x-api-key` and `anthropic-version: 2023-06-01`; no sampling parameters, no prefill, no thinking switch (thinking is on and adaptive on these models); server-side refusal fallbacks (`anthropic-beta: server-side-fallback-2026-07-01`, `fallbacks: "default"`) are on by default for the models that have them and never sent to ones that do not (Haiku). **Deviation to decide:** the Anthropic skill's default is the official SDK, and Python code that calls Claude is expected to use it. Here every provider family is a raw request builder behind one transport, because the owner requires a provider-neutral, user-configurable layer with the server-side address controls above, which an SDK client (its own HTTP stack and address handling) cannot give. If you would rather the Anthropic family use the official SDK for its own calls, the address policy would then have to wrap the SDK's HTTP client. Evidence: `test_bi_job_ai_families.py` (29, pure contracts for every family, record validation, host policy, transport), `test_bi_job_ai_draft.py` (16, the production service over TLS to a local receiver that answers in each provider's shape: the request each API documents, schema and no data, the key only in its own header, validated drafts, nothing saved, key scrubbed from errors and logs, access and rate limits), the matrix cases for the AI routes, and `AiDraftDialog` with 11 Jest tests. These prove what is sent and what is done with the answer; they do not prove that any real provider accepts it, and no live call was made. The control is hidden from the ribbon when AI is not available. **Not built yet:** extracting the new strings into the 15 locale catalogues (the strings use gettext like the other Analytics dialogs) (AN-DLV-08 to AN-DLV-10, AN-DASH-10, AN-DLV-12), the dashboard-server device fleet, and AI drafting (AN-AI-01). The webhook and SMTP/S3 profiles are configured by the administrator in the application configuration; there is no screen for them yet. **Known limit:** whether a caller is a person or an agent is what the caller declares (`actor_kind`), as in the design store; the server cannot yet verify it. Runs happen only while the application is open and the owner's connection is open (alpha, like the cache refresh). |
| P7 Conversion and retirement | **Conversion built; retirement waits for you, 2026-12-02** (nothing committed yet). **Built and tested:** `bi_jobs/legacy_convert.py` converts every earlier question. A question over one table with at most one grouping and one measure stays a display over a cached table datasource, as before. Anything richer (joins, filters, windows, sorting, several measures or groupings, `distinct`, saved SQL including a CTE) becomes a **query datasource** whose structured query is the question read as `sqlmodel@2` (`design_store/sqlmodel_migration.py`), with its parameters kept as fixed values; what has no place in the new form is named in the loss report, and a question the new form cannot read is skipped with the reason, never rewritten on a guess. Dashboard filters now see the columns of query datasources too. **A defect found and fixed on the way:** the migration reported `between` filters as a loss (they read back as `>=` and `<=`, the same query), which would have told you something was left out when nothing was; its comparison now treats the two as equal. **Evidence:** `test_bi_legacy_equivalence.py` runs each earlier question with its own compiler and its conversion as a job would run it, on the same SQLite data, and compares the rows: the six seeded questions (on the demonstration database) and seven richer forms (join with filter, group, window, order and limit; five measures; two groupings; `in` and `between`; sorted and limited rows; `distinct`; saved SQL with a CTE) all return the **same rows, with nothing left out** (13 of 13); `test_bi_legacy_convert.py` (11) and `test_bi_conversion_report.py` keep the generated report `docs/ANALYTICS_CONVERSION_REPORT.md` in step with the code. Limits: compared on SQLite only (the generator is tested on all six engines separately), the seeded content is small, and no real user's content was read: **Convert earlier designs** with apply off shows the same report for a real project before anything is written. **Retirement is not done, on purpose (AD-15 needs your acceptance of the report first), and it is larger than "delete the legacy ids":** the earlier `bi` package is not all earlier. The Analytics delivery, embed, publication and access code imports symbols from `bi/access`, `alert_models`, `alert_delivery`, `embed_models`, `embed_tokens`, `embeds` (five small symbols from a 1,288-line module), `embed_public`, `models`, `sqltext` and `webhook`; those must move to a package of their own before the rest is deleted. The report lists them symbol by symbol, the nine modules nothing in Analytics imports, the Python and JavaScript files outside both packages that would need editing, the three earlier surfaces and 39 files of `modules/bi/` (of which Analytics still uses `markdown.js`), and the sixteen source files that name `bi-designer` or `bi-library`. **Waiting on you:** accept the report or name the losses you accept; then retirement is a separate, reviewed change (I will tell you before deleting anything). |
| P8 to P9 | not started |

Dependencies: P2 before P3 and P7; P1 before P4 to P6; P4 before the sharing parts of P6; P7 last. The work order within a phase
is specification, then descriptors, then backend, then interface, then tests (AGENTS: specification first).

## 16. Acceptance

1. **Parity gate.** The checker passes: every `AN-` row has a disposition; every Keep or Adapt row built in this implementation
   names a test; every Defer row names the owner decision that defers it.
2. **Evidence rule.** A row is complete only when the behaviour works in the running application, not when its backend passes a
   test; refusal-only and stub tests do not count.
3. **SQL.** The acceptance corpus SQ-23 passes on SQLite, DuckDB, MySQL, MariaDB, PostgreSQL and Firebird; engines that cannot
   run an option refuse it with the documented reason.
4. **Legacy defects.** Section 12's list and ANALYTICS_QA_REVIEW U4–U8 are closed.
5. **Interface QA.** Navigator, dashboards, dialogs and every tabbed bar are reviewed by the owner in the running demo; the demo
   seeds (`demo.sh seed-bi`) are extended to exercise every row.
6. **Nothing lost.** After conversion, every legacy design is either converted or listed in the conversion report with its loss and
   an owner decision.
7. **Untouched.** The cube designer, the Models view and the other modules pass their existing tests unchanged.

## 17. Appendix: what the inventories found that is not a feature row

* Two parallel library systems and two permission systems, not connected (section 6).
* Backends with no mounted interface: alerts, subscriptions, embeds, sharing, result export, saved-question builder state,
  dashboard viewer logic, dashboard-from-DDN import (section 12).
* The design-store designer cannot run a question against live data and shows sample rows; its preview is labelled accordingly in
  the replaced interface (AN-Q-12).
* `execute_bi_question_connection` is exported with no caller.
* The generator duplication in the BI compile path (SQ-02).
* BI jobs cannot read DuckDB results (AN-DS-06, AN-DS-10), found and made an explicit error on 2026-12-02.
* The remote reader truncated caches larger than one result page; fixed 2026-12-02 (job model section 13).
