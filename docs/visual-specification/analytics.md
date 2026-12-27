# Analytics: work areas, icon bars and dialogs

*Documentation last reviewed: 27 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Analytics** (navigator: Analytics Navigator). The written requirements are in `docs/ANALYTICS_MODULE.md` and stay the contract: a control tagged `AN-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/ANALYTICS_MODULE.md section 9.2, extended; benchmarks: Tableau, Power BI, Metabase, Superset, Looker, Qlik, Grafana.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Library](#analytics-library) | Browsing and organising jobs and collections. | 3 | 38 | 12 | 2 / 1 |
| [Job workspace](#analytics-job-workspace) | One job: connections, data sources, displays, dashboards and delivery. | 5 | 53 | 14 | 9 / 16 |
| [Display editor](#analytics-display-editor) | One chart, table or KPI: data, query, format and policy. | 5 | 68 | 41 | 1 / 1 |
| [Dashboard designer](#analytics-dashboard-designer) | Laying out displays, filters and interaction. | 4 | 41 | 18 | 1 / 1 |
| [Dashboard viewer](#analytics-dashboard-viewer) | Using a dashboard. | 3 | 24 | 11 | 1 / 1 |
| [Query builder](#analytics-query-builder) | Structured query with CTEs and window functions, or SQL text. | 3 | 27 | 5 | 1 / 1 |
| [Models](#analytics-models) | Semantic models and cubes. | 4 | 18 | 8 | 0 / 0 |
| [Monitor](#analytics-monitor) | Usage and health of Analytics itself. | 2 | 14 | 5 | 0 / 1 |

## <a id="analytics-library"></a>Library

Browsing and organising jobs and collections.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-library.html` of the visual specification.

### Tabbed icon bar

**Library**

* Create: New job, New collection, New from template **[NEW]**
* Open: Open, Open recent **[NEW]**
* Organise: Rename, Move to, Duplicate, Pin, Bookmark, Tags
* Trash: Trash, Restore, Delete, Empty, Limits
* Exchange: Import, Export, Import from Metabase **[NEW]**, Import from Superset **[NEW]**, Import from Power BI **[NEW]**

**View**

* Presentation: Table, Cards, Thumbnails **[NEW]**
* Find and filter: Search, Filters, Clear filters, Sort
* Show: Properties, Trash view, Columns, Usage **[NEW]**

**Share**

* Access: Share, Permissions **[NEW]**, Public link **[NEW]**
* Discover: Featured **[NEW]**, Certified **[NEW]**, Recommendations **[NEW]**

### Proposed additions awaiting an owner decision (12)

* New from template (Library / Create)
* Open recent (Library / Open)
* Import from Metabase (Library / Exchange)
* Import from Superset (Library / Exchange)
* Import from Power BI (Library / Exchange)
* Thumbnails (View / Presentation)
* Usage (View / Show)
* Permissions (Share / Access)
* Public link (Share / Access)
* Featured (Share / Discover)
* Certified (Share / Discover)
* Recommendations (Share / Discover)

### Dialogs opened from here

* **New job** (Simple input; planned). Fields: Name; Type (private local, common, shared, public); Collection. Buttons: Cancel, Create.
* **Move to collection** (Simple input; changes `LibraryDialogs.jsx`). Fields: Collection tree; New collection. Buttons: Cancel, Move.

Existing dialogs and panels found in the source for this area (1): Library (`static/js/cdeadmin_ui/modules/bi_jobs/LibraryDialogs.jsx`).

## <a id="analytics-job-workspace"></a>Job workspace

One job: connections, data sources, displays, dashboards and delivery.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-job-workspace.html` of the visual specification.

### Tabbed icon bar

**Job**

* Job: New job, Refresh, Remove
* State (shared section *Status*): Status, Approve, New revision, Send back
* Exchange: Import, Export, Convert earlier designs
* Project: Attach to project
* Git: History, Settings, Project settings

**Data**

* Connections: Choose connections, Test, Remove
* DataSources: New datasource, New query, Edit, Preview, Duplicate, Remove
* Cache: Refresh now, Cache options, Clear cache
* Combine: Join, Union **[NEW]**, Blend **[NEW]**
* Prepare: Clean **[NEW]**, Pivot **[NEW]**, Calculated field **[NEW]**, Parameters

**Displays**

* Add: New display, New dashboard
* Arrange (shared section *Arrange*): Duplicate, Move, Remove
* Reuse: Copy display **[NEW]**, Template **[NEW]**

**Deliver**

* Alerts: New alert, Edit alert
* Subscriptions: New subscription, Schedule **[NEW]**
* Embed: Embed, Publish, Devices
* Preview: Test send **[NEW]**

**Quality**

* Test: Run all **[NEW]**, Data tests **[NEW]**
* Document: Description **[NEW]**, Lineage **[NEW]**, Dictionary **[NEW]**

### Proposed additions awaiting an owner decision (14)

* Union (Data / Combine)
* Blend (Data / Combine)
* Clean (Data / Prepare)
* Pivot (Data / Prepare)
* Calculated field (Data / Prepare)
* Copy display (Displays / Reuse)
* Template (Displays / Reuse)
* Schedule (Deliver / Subscriptions)
* Test send (Deliver / Preview)
* Run all (Quality / Test)
* Data tests (Quality / Test)
* Description (Quality / Document)
* Lineage (Quality / Document)
* Dictionary (Quality / Document)

### Dialogs opened from here

* **Choose connections** (Simple input; changes `ConnectionsDialog.jsx`). Fields: Open connections (icon and name); Add or remove. Buttons: Cancel, OK.
* **New datasource** (Wizard; changes `DatasourceDialog.jsx`). Fields: Table, view or procedure; Live, cached or local; Cache options. Buttons: Cancel, Back, Add.
* **Join** (Simple input; changes `JoinDialog.jsx`). Fields: Left; Right; Type; Keys; Fan-out warning. Buttons: Cancel, OK.
* **Job status** (Simple input; changes `JobStatusDialog.jsx`). Fields: Status; Reviewer; Note. Buttons: Cancel, Apply. Reuses section: Status.
* **Export job** (Wizard; changes `ExportDialog.jsx`). Fields: Format (native, Metabase, Superset); Loss report. Buttons: Cancel, Export. Reuses section: Export.
* **Import** (Wizard; changes `ImportDialog.jsx`). Fields: File; Source product; Loss report. Buttons: Cancel, Import. Reuses section: Import.
* **Share** (Simple input; changes `ShareDialog.jsx`). Fields: People or groups; Access; Public link. Buttons: Cancel, Share. Reuses section: Share.
* **Delivery** (Wizard; changes `DeliveryDialog.jsx`). Fields: Alert or subscription; Recipients; Schedule; Test send. Buttons: Cancel, Save. Reuses section: Schedule.
* **Embed and publish** (Simple input; changes `PublicationDialog.jsx`). Fields: Embed options; Publishing identity; Device tokens. Buttons: Cancel, Publish.

Existing dialogs and panels found in the source for this area (16): Dialogs (`static/js/cdeadmin_ui/modules/bi/Dialogs.jsx`); Connections (`static/js/cdeadmin_ui/modules/bi_jobs/ConnectionsDialog.jsx`); Convert (`static/js/cdeadmin_ui/modules/bi_jobs/ConvertDialog.jsx`); Datasource (`static/js/cdeadmin_ui/modules/bi_jobs/DatasourceDialog.jsx`); Delivery (`static/js/cdeadmin_ui/modules/bi_jobs/DeliveryDialog.jsx`); Embed (`static/js/cdeadmin_ui/modules/bi_jobs/EmbedDialog.jsx`); Export (`static/js/cdeadmin_ui/modules/bi_jobs/ExportDialog.jsx`); Git (`static/js/cdeadmin_ui/modules/bi_jobs/GitDialogs.jsx`); Import (`static/js/cdeadmin_ui/modules/bi_jobs/ImportDialog.jsx`); Inspect (`static/js/cdeadmin_ui/modules/bi_jobs/InspectDialogs.jsx`); Job Status (`static/js/cdeadmin_ui/modules/bi_jobs/JobStatusDialog.jsx`); Join (`static/js/cdeadmin_ui/modules/bi_jobs/JoinDialog.jsx`); Project (`static/js/cdeadmin_ui/modules/bi_jobs/ProjectDialog.jsx`); Publication (`static/js/cdeadmin_ui/modules/bi_jobs/PublicationDialog.jsx`); Settings (`static/js/cdeadmin_ui/modules/bi_jobs/SettingsDialog.jsx`); Share (`static/js/cdeadmin_ui/modules/bi_jobs/ShareDialog.jsx`).

## <a id="analytics-display-editor"></a>Display editor

One chart, table or KPI: data, query, format and policy.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-display-editor.html` of the visual specification.

### Tabbed icon bar

**Display**

* Data: Datasource, Mapping
* Chart: Type, Options, Conditional formatting
* Mode: Edit, Explore

**Chart types**

* Compare (shared section *Compare*): Bar **[NEW]**, Column **[NEW]**, Line **[NEW]**, Area **[NEW]**, Combo **[NEW]**
* Parts: Pie **[NEW]**, Donut **[NEW]**, Treemap **[NEW]**, Sunburst **[NEW]**, Funnel **[NEW]**
* Relations: Scatter **[NEW]**, Bubble **[NEW]**, Heatmap **[NEW]**, Network **[NEW]**, Sankey **[NEW]**
* Distribution: Histogram **[NEW]**, Box plot **[NEW]**, Violin **[NEW]**
* Time: Gantt chart **[NEW]**, Timeline **[NEW]**, Calendar heatmap **[NEW]**
* Specials: Gauge **[NEW]**, Waterfall **[NEW]**, Radar **[NEW]**, Map **[NEW]**, Word cloud **[NEW]**, KPI **[NEW]**

**Query**

* Builder: Stages, Windows, Expressions
* SQL: SQL text, Preview SQL, Open in SQL Editor
* Check (shared section *Check*): Run, Explain, Lineage, Parameters

**Format and layout**

* Format: Number format, Axis titles, Scale, Goal, Series, Legend
* Marks: Labels **[NEW]**, Colours **[NEW]**, Shapes **[NEW]**, Tooltips **[NEW]**
* Analytics: Trend line **[NEW]**, Forecast **[NEW]**, Reference line **[NEW]**, Annotation **[NEW]**, Outliers **[NEW]**
* Result policy: Redact columns, Export, Cache time, Page size

**Access**

* Access: Who can see **[NEW]**, Row filter **[NEW]**
* Accessibility: Alt text **[NEW]**, Colour-blind palette **[NEW]**, Data table view **[NEW]**

### Proposed additions awaiting an owner decision (41)

* Bar (Chart types / Compare)
* Column (Chart types / Compare)
* Line (Chart types / Compare)
* Area (Chart types / Compare)
* Combo (Chart types / Compare)
* Pie (Chart types / Parts)
* Donut (Chart types / Parts)
* Treemap (Chart types / Parts)
* Sunburst (Chart types / Parts)
* Funnel (Chart types / Parts)
* Scatter (Chart types / Relations)
* Bubble (Chart types / Relations)
* Heatmap (Chart types / Relations)
* Network (Chart types / Relations)
* Sankey (Chart types / Relations)
* Histogram (Chart types / Distribution)
* Box plot (Chart types / Distribution)
* Violin (Chart types / Distribution)
* Gantt chart (Chart types / Time)
* Timeline (Chart types / Time)
* Calendar heatmap (Chart types / Time)
* Gauge (Chart types / Specials)
* Waterfall (Chart types / Specials)
* Radar (Chart types / Specials)
* Map (Chart types / Specials)
* Word cloud (Chart types / Specials)
* KPI (Chart types / Specials)
* Labels (Format and layout / Marks)
* Colours (Format and layout / Marks)
* Shapes (Format and layout / Marks)
* Tooltips (Format and layout / Marks)
* Trend line (Format and layout / Analytics)
* Forecast (Format and layout / Analytics)
* Reference line (Format and layout / Analytics)
* Annotation (Format and layout / Analytics)
* Outliers (Format and layout / Analytics)
* Who can see (Access / Access)
* Row filter (Access / Access)
* Alt text (Access / Accessibility)
* Colour-blind palette (Access / Accessibility)
* Data table view (Access / Accessibility)

### Dialogs opened from here

* **Display options** (Simple input; changes `DisplayDialog.jsx`). Fields: Type; Series; Axis; Format; Conditional formatting. Buttons: Reset, Cancel, OK.

Existing dialogs and panels found in the source for this area (1): Display (`static/js/cdeadmin_ui/modules/bi_jobs/DisplayDialog.jsx`).

## <a id="analytics-dashboard-designer"></a>Dashboard designer

Laying out displays, filters and interaction.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-dashboard-designer.html` of the visual specification.

### Tabbed icon bar

**Design**

* Cards: Add display, Add text, Add metric panel, Add action, Add image **[NEW]**, Add web page **[NEW]**
* Layout: Grid, Tabs, Presets, Responsive **[NEW]**, Mobile layout **[NEW]**
* History (shared section *Versions and history*): Undo, Redo

**Filters and interaction**

* Filters: Add filter, Pin, Mapping, Date range **[NEW]**, Cascading **[NEW]**
* Interaction: Click behaviour, Auto-apply, Drill context, Drill down **[NEW]**, Highlight **[NEW]**
* Navigate: Link to dashboard **[NEW]**, Bookmarks **[NEW]**

**Layout and format**

* Format: Tab, Title, Markdown
* Presentation: Presentation, TV preset
* Theme: Theme **[NEW]**, Fonts **[NEW]**, Colours **[NEW]**, Background **[NEW]**

**Review and approve**

* Review: Checks, Where used, Compare revisions
* Approve: Send for approval **[NEW]**, Approve **[NEW]**
* Test: Preview on device **[NEW]**, Performance check **[NEW]**

### Proposed additions awaiting an owner decision (18)

* Add image (Design / Cards)
* Add web page (Design / Cards)
* Responsive (Design / Layout)
* Mobile layout (Design / Layout)
* Date range (Filters and interaction / Filters)
* Cascading (Filters and interaction / Filters)
* Drill down (Filters and interaction / Interaction)
* Highlight (Filters and interaction / Interaction)
* Link to dashboard (Filters and interaction / Navigate)
* Bookmarks (Filters and interaction / Navigate)
* Theme (Layout and format / Theme)
* Fonts (Layout and format / Theme)
* Colours (Layout and format / Theme)
* Background (Layout and format / Theme)
* Send for approval (Review and approve / Approve)
* Approve (Review and approve / Approve)
* Preview on device (Review and approve / Test)
* Performance check (Review and approve / Test)

### Dialogs opened from here

* **Dashboard settings** (Simple input; changes `DashboardDialog.jsx`). Fields: Title; Filters; Interaction defaults; Theme. Buttons: Cancel, OK.

Existing dialogs and panels found in the source for this area (1): Dashboard (`static/js/cdeadmin_ui/modules/bi_jobs/DashboardDialog.jsx`).

## <a id="analytics-dashboard-viewer"></a>Dashboard viewer

Using a dashboard.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-dashboard-viewer.html` of the visual specification.

### Tabbed icon bar

**Dashboard**

* View: Refresh all, Fullscreen, Auto-refresh
* Filters: Apply, Clear, Cross filters
* Drill: Show rows, Drill down **[NEW]**, Back **[NEW]**
* Explore: Explore display **[NEW]**, Ask a question **[NEW]**

**Share and export**

* Share (shared section *Share*): Share, Subscribe **[NEW]**, Set alert **[NEW]**
* Export (shared section *Export*): Export data, Export image, Export PDF **[NEW]**, Print
* Present: Presentation, Kiosk, Tour **[NEW]**

**Personal**

* Mine: Bookmark view **[NEW]**, Save filters **[NEW]**, Notes **[NEW]**

### Proposed additions awaiting an owner decision (11)

* Drill down (Dashboard / Drill)
* Back (Dashboard / Drill)
* Explore display (Dashboard / Explore)
* Ask a question (Dashboard / Explore)
* Subscribe (Share and export / Share)
* Set alert (Share and export / Share)
* Export PDF (Share and export / Export)
* Tour (Share and export / Present)
* Bookmark view (Personal / Mine)
* Save filters (Personal / Mine)
* Notes (Personal / Mine)

### Dialogs opened from here

* **Drill through** (Simple input; changes `DrillDialog.jsx`). Fields: Rows behind the value; Filter context. Buttons: Export, Close.

Existing dialogs and panels found in the source for this area (1): Drill (`static/js/cdeadmin_ui/modules/bi_jobs/DrillDialog.jsx`).

## <a id="analytics-query-builder"></a>Query builder

Structured query with CTEs and window functions, or SQL text.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-query-builder.html` of the visual specification.

### Tabbed icon bar

**Build**

* Tables: Add table, Join `AN-SQ`, Union **[NEW]**
* Columns (shared section *Columns*): Columns, Expression, Aggregate, Alias **[NEW]**
* Filter: Where, Having, Parameters

**Advanced**

* CTE: Add CTE `AN-SQ`, Recursive CTE `AN-SQ`
* Windows: Window function `AN-SQ`, Frame `AN-SQ`, Named window `AN-SQ`, Lag and lead `AN-SQ`
* Group: Group by, Rollup **[NEW]**, Cube **[NEW]**, Grouping sets **[NEW]**

**Check**

* Run: Run, Explain, Preview SQL, Fan-out warning `AN-SQ`
* Convert: To SQL text, From SQL text `AN-SQ`, Fidelity report `AN-SQ`

### Proposed additions awaiting an owner decision (5)

* Union (Build / Tables)
* Alias (Build / Columns)
* Rollup (Advanced / Group)
* Cube (Advanced / Group)
* Grouping sets (Advanced / Group)

### Dialogs opened from here

* **AI draft** (Simple input; changes `AiDraftDialog.jsx`). Fields: Request; Existing questions found; Draft for review. Buttons: Cancel, Use draft.

Existing dialogs and panels found in the source for this area (1): Ai Draft (`static/js/cdeadmin_ui/modules/bi_jobs/AiDraftDialog.jsx`).

## <a id="analytics-models"></a>Models

Semantic models and cubes.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-models.html` of the visual specification.

### Tabbed icon bar

**Model**

* Model: New model, Edit, Duplicate, Delete
* Open: Open cube **[NEW]**, Explore **[NEW]**

**Fields**

* Fields: Add field, Calculated field **[NEW]**, Hide **[NEW]**, Format **[NEW]**
* Relations: Join, Role-playing **[NEW]**

**Metrics and segments**

* Metrics: Add metric, Segment **[NEW]**, Time intelligence **[NEW]**

**Review and accept**

* Review: Preview, Compare, Accept

### Proposed additions awaiting an owner decision (8)

* Open cube (Model / Open)
* Explore (Model / Open)
* Calculated field (Fields / Fields)
* Hide (Fields / Fields)
* Format (Fields / Fields)
* Role-playing (Fields / Relations)
* Segment (Metrics and segments / Metrics)
* Time intelligence (Metrics and segments / Metrics)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="analytics-monitor"></a>Monitor

Usage and health of Analytics itself.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-monitor.html` of the visual specification.

### Tabbed icon bar

**Monitor**

* Refresh: Refresh state, Retry
* Schedules: Queue, Pause, Resume
* Delivery: Failures, Notifications
* Allowance: Trash, Results

**Usage**

* Use: Popular content **[NEW]**, Unused content **[NEW]**, Slow displays **[NEW]**
* Cost: Query cost **[NEW]**, Cache hit rate **[NEW]**

### Proposed additions awaiting an owner decision (5)

* Popular content (Usage / Use)
* Unused content (Usage / Use)
* Slow displays (Usage / Use)
* Query cost (Usage / Cost)
* Cache hit rate (Usage / Cost)

### Dialogs opened from here

No planned dialog recorded for this area.

Existing dialogs and panels found in the source for this area (1): Monitor (`static/js/cdeadmin_ui/modules/bi_jobs/MonitorDialog.jsx`).

## Requirement traceability

0 of 149 requirement ids in `docs/ANALYTICS_MODULE.md` are attached to a control above.

Requirement ids with no control yet. Each needs a control or a note that no bar control applies:

* `AN-LIB-01` Collection tree: All items, Library root, nested collections, depth limit 16
* `AN-LIB-02` Item list with search over title, key, tags (AND of words)
* `AN-LIB-03` Filters: kind, tag, bookmarked; clear filters
* `AN-LIB-04` Sort: edited (default), title, kind; pinned always first
* `AN-LIB-05` Presentation table or cards; double-click opens; multi-select
* `AN-LIB-06` Column chooser (title, kind, tags, version, updated, size)
* `AN-LIB-07` Properties pane (title, type, key, versions, tags, edited)
* `AN-LIB-08` Status pills: path, "N items, M selected", sort, filter, trash usage
* `AN-LIB-09` New: question, dashboard, SQL query, collection
* `AN-LIB-10` Open (one selected item)
* `AN-LIB-11` Rename (collections only today)
* `AN-LIB-12` Move to collection (items, collections; no moves into descendants)
* `AN-LIB-13` Duplicate (single item)
* `AN-LIB-14` Pin
* `AN-LIB-15` Bookmark, per user (a viewer may)
* `AN-LIB-16` Tags: add; (untag route, rename, delete have no UI)
* `AN-LIB-17` Recents
* `AN-LIB-18` Trash: move, restore, delete permanently with typed confirmation, empty trash (typed EMPTY)
* `AN-LIB-19` Per-user trash allowance (default 256 MiB, 409 when exceeded, no timed purge); limits dialog for owners
* `AN-LIB-20` Result allowance per user (256 MiB) screen; per-project quota for the results store
* `AN-LIB-21` Library state never creates a design version
* `AN-LIB-22` Role gating: owner, manager, editor, viewer; delete needs owner or manager
* `AN-LIB-23` "Shared with me" root; owned/shared split; collection search; include archived
* `AN-LIB-24` Export DDN per chosen item; import DDN, Superset ZIP, Metabase export
* `AN-LIB-25` Sibling-name uniqueness in a collection
* `AN-JOB-01` Create, edit, delete job; type; description; tags; collection
* `AN-JOB-02` Status WIP/DRAFT/PENDING/APPROVED with checks; approved job frozen; approval record (who, when, comment)
* `AN-JOB-03` New revision of an approved job starts at WIP; deprecation to a replacement or archive
* `AN-JOB-04` Run-as: current user, or a registered service account once approved and attached to an approved project
* `AN-JOB-05` Project attachment with access checks; a project reads only identity and status
* `AN-JOB-06` Git history: commit on status change, history, restore as new job, remote clone/pull/push, per-user credentials, project and override scopes
* `AN-JOB-07` Job file: DDN export and import, additive, credential-free
* `AN-JOB-08` Conversion of the earlier BI designs into a job
* `AN-DS-01` Connections chosen from the connections open in the Data Navigator
* `AN-DS-02` Datasource modes live, cached, local (editable), joined (local FirebirdSQL join, fan-out warnings)
* `AN-DS-03` Cache options: refresh by interval, schedule, server event (Firebird), Kafka, manual; retention, size, history, failure policy
* `AN-DS-04` Write-back to the local Analytics database only; keyed overlay
* `AN-DS-05` Shared cache by identity (connection, object, columns, filter)
* `AN-DS-06` DuckDB as a datasource engine
* `AN-DS-07` Kafka datasource forms (topic, group, offsets, format, schema, mapping, retention, lag); ingestion beta
* `AN-DS-08` Query datasource: a datasource defined by a structured query or SQL text
* `AN-DS-09` Row, column and domain security policies on datasources
* `AN-DS-10` DuckDB result adapter for the BI reader
* `AN-DS-11` Connection and object catalog browsing with typed columns and live preview
* `AN-Q-01` Structured query builder: joins inner/left/right with cardinality, dimensions, metrics, windows, filters, parameters, limit
* `AN-Q-02` Join fan-out warning for one-to-many and many-to-many
* `AN-Q-03` Raw SQL question: read-only single SELECT/WITH, {{param}} binding, write keywords and denied functions refused
* `AN-Q-04` SQL to structured conversion with fidelity exact / lossy / none and a loss list
* `AN-Q-05` Parameters: id, name, type (string, integer, number, boolean, date, datetime, array), required, default; bound, never spliced
* `AN-Q-06` Saved-filter-value review flags
* `AN-Q-07` Visualisation types
* `AN-Q-08` Display options: sort, top N, number format, colour, value labels, conditional formatting, axis titles, value scale, goal line, several seri
* `AN-Q-09` Axis and number formatters: standard, currency (USD, EUR, GBP, CAD), percent, compact; date grain auto/day/week/month/quarter/year
* `AN-Q-10` Accessible data table toggle
* `AN-Q-11` Result policy: redact columns, export on/off and formats, cache TTL 0..86400 (default 300), page size 1..500
* `AN-Q-12` Run against live data (defect U1); sample data clearly labelled
* `AN-Q-13` Compile to dialect SQL: SQL, bound parameters, fan-out warnings, six dialects
* `AN-Q-14` Open generated SQL in the SQL Editor (parameterised)
* `AN-Q-15` Query lineage / dataflow view
* `AN-Q-16` Undo and redo of edits
* `AN-Q-17` Edit / Explore toggle on one surface
* `AN-Q-18` Drill-through "Show rows" under the active filter context
* `AN-Q-19` Editing a query resets its verification tier to draft
* `AN-Q-20` Verification marks Draft, Accepted, Certified, Suspect
* `AN-Q-21` Time-intelligence, rollup totals, drill modes in a question
* `AN-Q-22` Semantic-model question kind (query.kind semantic)
* `AN-DASH-01` Card types: question (display), text (markdown, 20000 characters), metric panel; max 100 cards
* `AN-DASH-02` Tabs, max 16
* `AN-DASH-03` 24-column grid with drag and resize
* `AN-DASH-04` Filters: operator, default, pinned by author; filter state personal unless pinned; auto-apply
* `AN-DASH-05` Cross-filter by default, per-card override (cross_filter, highlight, none)
* `AN-DASH-06` Drill-through carries the full active filter context; the test uses a chosen card
* `AN-DASH-07` Text cards, safe markdown (no raw HTML)
* `AN-DASH-08` Links (max 64), fullscreen, auto-refresh choices, bounded concurrency 4
* `AN-DASH-09` Presentation view and TV presets
* `AN-DASH-10` Dashboard server and kiosk: display-only viewer mode, publication id, device tokens (hashed, narrowing-only fixed filters, expiry), mint/rev
* `AN-DASH-11` Metric panel cards: static monitoring snapshot, or read-only collector binding under the viewer's own authorisation
* `AN-DASH-12` Action buttons: update/insert/delete row, provider operation, through native-operation review, never direct
* `AN-DASH-13` Import a monitoring dashboard
* `AN-DASH-14` Filter-to-parameter mapping diagnostics
* `AN-DASH-15` Dashboard export (DDN, Superset, Metabase)
* `AN-DASH-16` Dashboard comparison/where-used
* `AN-EXEC-01` Execute with bound parameters only, under the runner's own connection and security context
* `AN-EXEC-02` Result cache keyed by question, revision, parameters, principal, endpoint; TTL default 300, max 86400; 64 entries; lease 10 minutes; bypass
* `AN-EXEC-03` Paging (page size 1..500, lease 600 s, poll cap 400)
* `AN-EXEC-04` Default row limit 500, maximum 10000
* `AN-EXEC-05` Query timeout
* `AN-RES-01` Result export formats csv, json, jsonl, xlsx, svg, pdf; off unless the result policy allows it
* `AN-RES-02` Column redaction in pages and exports; SQL text withheld below edit access
* `AN-RES-03` Result store bi_results.fdb (result sets, chunks, refresh sets, limits)
* `AN-IMP-01` Superset ZIP (YAML) import with loss report
* `AN-IMP-02` Metabase serialization and API JSON import with loss report
* `AN-IMP-03` Superset and Metabase export
* `AN-IMP-04` Legacy BI store import (earlier SQLite designs)
* `AN-IMP-05` DDN import and export
* `AN-IMP-06` Loss reports are explicit; credentials stripped
* `AN-IMP-07` Semantic-model migration of embedded charts and dashboards into BI content
* `AN-IMP-08` Donor fixtures from local Metabase and Superset runs
* `AN-VER-01` Save draft with optimistic locking (expected_head_version)
* `AN-VER-02` Status advance Draft → In progress → In review → Accepted
* `AN-VER-03` Branch a new draft from an accepted version
* `AN-VER-04` Accept with approval reference and comment; accepting activates nothing outward
* `AN-VER-05` Checkpoint history and diff
* `AN-VER-06` Where used
* `AN-VER-07` Git sync and drift
* `AN-VER-08` Immutable revisions; clone; archive; move; delete with expected_revision
* `AN-SHR-01` Levels view < edit < manage; owner is manage; effective = max of owner, direct and inherited
* `AN-SHR-02` Grants to users and roles; add, update, remove
* `AN-SHR-03` Inheritance from collection with per-item override
* `AN-SHR-04` Owner transfer with typed confirmation
* `AN-SHR-05` Principal search limited to the caller's roles and co-members; admin sees all; no email addresses
* `AN-SHR-06` Audit list (grant, inherit, owner transfer)
* `AN-SHR-07` View level sees redacted SQL; a card without access answers "no access"
* `AN-SHR-08` Permission keys bi.view, bi.question.create, bi.question.native, bi.dashboard.design, bi.model.edit, bi.item.accept, bi.deliver.manage, bi.p
* `AN-SHR-09` Run-as: shared content runs with the runner's own credentials; nothing lends the owner's connection
* `AN-SHR-10` Row, column and domain security
* `AN-SHR-11` Sharing between jobs of different users (Common Store types)
* `AN-DLV-01` Threshold alerts on a display: first/sum/avg/min/max (and row count) against a constant, previous value, or previous percent; operators > >=
* `AN-DLV-02` Subscriptions to a dashboard or display: schedule, formats csv, xlsx, pdf, svg
* `AN-DLV-03` Schedules: hourly, daily, weekdays, weekly, cron, IANA zone, server-side preview
* `AN-DLV-04` Channels in-app, email (SMTP profile), S3 (profile), signed webhook (HMAC-SHA256, public-address check, host allow-list)
* `AN-DLV-05` Delegated owner credentials (30 days default, one year max), auto-pause reasons, at-most-once delivery with outcome_unknown, misfire recorde
* `AN-DLV-06` Test evaluate, run now (one per 15 s), mute 1 min to 90 days, re-arm, pause, resume, history (200)
* `AN-DLV-07` Notification centre and shell badge
* `AN-DLV-08` Signed embeds: HS256 tokens (aud, exp, jti one-time, claims), key rotation, origin allow-list, themes, off by default
* `AN-DLV-09` Embed parameter modes locked, editable, hidden (client also lists off)
* `AN-DLV-10` Embed hardening: exact frame-ancestors, cookies stripped, rate limits, whitelisted responses, daily counts only
* `AN-DLV-11` Public link as a reviewed switch under Publish, off by default
* `AN-DLV-12` Dashboard server publication and device fleet
* `AN-DLV-13` Outward-effect switches (subscription, embed, dashboard server) reviewed by a human; agents cannot approve
* `AN-DLV-14` Convert a model's scheduled report to a subscription
* `AN-DLV-15` "Subscriptions & Alerts" in the designer as a config-only switch
* `AN-MDL-01` Models view: model, dimensions, measures, parameters and filters, security, materializations, try it, charts and reports, lineage, revisions
* `AN-MDL-02` Cube designer (DDN designer, accept pushes the cube into the semantic store, SML and Ossie export, try-query)
* `AN-MDL-03` Semantic compile, cellset, capabilities service
* `AN-MDL-04` Cube explorer: pivot, slice, drill, time intelligence as an Analytics display or view
* `AN-MDL-05` Cube datasource: choose measures and dimensions of a published model
* `AN-AI-01` BYOK AI drafting: searches existing items first; produces a draft or diff only; never accepts, merges or publishes; key never stored
* `AN-MON-01` BI Monitor: usage and health of Analytics (refreshes, schedules, delivery, devices)
* `AN-ADM-01` BI Settings (donor J, FM52–FM54)
* `AN-ADM-02` Configuration keys (CDEADMIN_BI_*)
* `AN-NAV-01` One application id analytics; one launcher icon; one Analytics menu group
* `AN-NAV-02` Menu items bound to handlers
* `AN-NAV-03` Context menu entry "BI questions..." on connections (five engines; MySQL missing)
* `AN-NAV-04` Navigator and toolbar match the Data Navigator (icon-only buttons with localised hover text, same tree)
* `AN-NAV-05` Colour modes, schemes, 15 locales without restart
* `AN-NAV-06` Forms carry SR-F-nnnnnn references; FM01–FM54 assigned
* `AN-NAV-07` Icons: placeholder ribbon icons replaced; new icons only with licence recorded (DN-24)
* `AN-NAV-08` Mis-wired entry: the Questions tool surface passes the wrong props

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `AN-SQ` | Query builder / Build / Join; Query builder / Advanced / Add CTE; Query builder / Advanced / Recursive CTE; Query builder / Advanced / Window function; Query builder / Advanced / Frame; Query builder / Advanced / Named window and 4 more |
