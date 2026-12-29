# Analytics: work areas, icon bars and dialogs

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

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

**State (audit of 2026-12-28): Partly built.** Search, filter and sort exist server-side but no control calls them (matches ANALYTICS_MODULE.md 6 Dec note on AN-LIB-02..08). Left drawer: BrowserComponent sets supportsLeftDrawer:false for 'analytics'; the navigator is drawn inside the surface, not in the shell drawer the mock-up names 'Analytics Navigator'.

Works now: Create: New job, New collection, Duplicate job; Open: navigator tree (My jobs by type, Collections, Favourites, Recents, Shared with me, Trash) and AnalyticsHome; Organise: Move to collection, Rename, Rename or move collection, Tags (add/remove/rename/delete across library), Pin, Bookmark; Trash: Move to trash, Restore, Delete permanently (typed name), Empty trash (typed EMPTY), Trash allowance dialog; Exchange: Import dashboards (Superset, Metabase, job DDN), Export dashboards, Open earlier designs; Share: Share dialog (grants, inherit, owner transfer, audit).

Specified but not built: Open recent [NEW] as a control (Recents exist only as a navigator node); New from template [NEW]; Import from Power BI [NEW]; View tab entirely: Table/Cards/Thumbnails, Search, Filters, Clear filters, Sort, Properties, Columns, Usage view; Public link / Permissions as separate controls [NEW]; Discover: Featured, Certified, Recommendations [NEW].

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

* **New job** (Simple input; partly built; Inline dialog with Name and Description only. Spec fields Type and Collection are absent (text says 'a new job is private and local').). Fields: Name; Type (private local, common, shared, public); Collection. Buttons: Cancel, Create.
* **Move to collection** (Simple input; partly built; replaces `LibraryDialogs.jsx`; Move exists (client.moveJob); 'New collection' is a separate dialog, not inside this one. Whether the collection picker is a tree was not checked.). Fields: Collection tree; New collection. Buttons: Cancel, Move.

Existing dialogs and panels found in the source for this area (1): Library (`static/js/cdeadmin_ui/modules/bi_jobs/LibraryDialogs.jsx`).

## <a id="analytics-job-workspace"></a>Job workspace

One job: connections, data sources, displays, dashboards and delivery.

**State (audit of 2026-12-28): Partly built.** The back end is broad (delivery, embeds, publications, Git, import/export all routed). The gap against the visual spec is the many [NEW] proposals and the structure: displays/dashboards are inline tables below the datasource table, not a separate Display group.

Works now: Job: New job, Refresh job list, Move to trash; State: Job status (WIP/DRAFT/PENDING/APPROVED with checks), New revision; Exchange: Import, Export, Convert earlier designs; Project: Attach to project; Git: History, Settings, Project settings; Data: Choose connections, New datasource (live/cached/local, cache options, query datasource via SqlBuilderDialog), Edit, Show rows (Preview), Remove, Refresh now, Join builder; Deliver: Alerts, Subscriptions (New/Edit), Embeds, Dashboard server publications with devices, Notifications, Test (delivery test); Quality: Where used (usage), Compare with earlier revision.

Specified but not built: Send back (no reviewer step; JobStatusDialog has Move to + Comment only); Cache: Clear cache; Combine: Union [NEW], Blend [NEW]; Prepare: Clean, Pivot, Calculated field [NEW], Parameters; Displays group: Arrange (Duplicate, Move), Reuse (Copy display, Template [NEW]); Deliver: Schedule [NEW] as a control, Test send (preview) [NEW]; Quality: Run all, Data tests, Description, Lineage, Dictionary [NEW]; Run-as and deprecation controls (routes exist, no client method); Edit local rows (client.write has no caller).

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

* **Choose connections** (Simple input; built; replaces `ConnectionsDialog.jsx`; No Jest spec names it.). Fields: Open connections (icon and name); Add or remove. Buttons: Cancel, OK.
* **New datasource** (Wizard; built; replaces `DatasourceDialog.jsx`; Cache options, Back button and query builder present.). Fields: Table, view or procedure; Live, cached or local; Cache options. Buttons: Cancel, Back, Add.
* **Join** (Simple input; built; replaces `JoinDialog.jsx`; Fan-out is a declared cardinality warning; no Jest spec names JoinDialog.). Fields: Left; Right; Type; Keys; Fan-out warning. Buttons: Cancel, OK.
* **Job status** (Simple input; partly built; replaces `JobStatusDialog.jsx`; No Reviewer field.). Fields: Status; Reviewer; Note. Buttons: Cancel, Apply. Reuses section: Status.
* **Export job** (Wizard; built; replaces `ExportDialog.jsx`). Fields: Format (native, Metabase, Superset); Loss report. Buttons: Cancel, Export. Reuses section: Export.
* **Import** (Wizard; built; replaces `ImportDialog.jsx`; Real Metabase/Superset load is a 'verify' item in the spec (AN-IMP-03); not run.). Fields: File; Source product; Loss report. Buttons: Cancel, Import. Reuses section: Import.
* **Share** (Simple input; partly built; replaces `ShareDialog.jsx`; No 'Public link' in this dialog; public access is the separate Embeds and Dashboard server dialogs.). Fields: People or groups; Access; Public link. Buttons: Cancel, Share. Reuses section: Share.
* **Delivery** (Wizard; partly built; replaces `DeliveryDialog.jsx`; A list-plus-form dialog, not the Back/Save wizard the row names.). Fields: Alert or subscription; Recipients; Schedule; Test send. Buttons: Cancel, Save. Reuses section: Schedule.
* **Embed and publish** (Simple input; built; replaces `PublicationDialog.jsx`; Two dialogs (EmbedDialog and PublicationDialog) cover the one planned row.). Fields: Embed options; Publishing identity; Device tokens. Buttons: Cancel, Publish.

Existing dialogs and panels found in the source for this area (16): Dialogs (`static/js/cdeadmin_ui/modules/bi/Dialogs.jsx`); Connections (`static/js/cdeadmin_ui/modules/bi_jobs/ConnectionsDialog.jsx`); Convert (`static/js/cdeadmin_ui/modules/bi_jobs/ConvertDialog.jsx`); Datasource (`static/js/cdeadmin_ui/modules/bi_jobs/DatasourceDialog.jsx`); Delivery (`static/js/cdeadmin_ui/modules/bi_jobs/DeliveryDialog.jsx`); Embed (`static/js/cdeadmin_ui/modules/bi_jobs/EmbedDialog.jsx`); Export (`static/js/cdeadmin_ui/modules/bi_jobs/ExportDialog.jsx`); Git (`static/js/cdeadmin_ui/modules/bi_jobs/GitDialogs.jsx`); Import (`static/js/cdeadmin_ui/modules/bi_jobs/ImportDialog.jsx`); Inspect (`static/js/cdeadmin_ui/modules/bi_jobs/InspectDialogs.jsx`); Job Status (`static/js/cdeadmin_ui/modules/bi_jobs/JobStatusDialog.jsx`); Join (`static/js/cdeadmin_ui/modules/bi_jobs/JoinDialog.jsx`); Project (`static/js/cdeadmin_ui/modules/bi_jobs/ProjectDialog.jsx`); Publication (`static/js/cdeadmin_ui/modules/bi_jobs/PublicationDialog.jsx`); Settings (`static/js/cdeadmin_ui/modules/bi_jobs/SettingsDialog.jsx`); Share (`static/js/cdeadmin_ui/modules/bi_jobs/ShareDialog.jsx`).

## <a id="analytics-display-editor"></a>Display editor

One chart, table or KPI: data, query, format and policy.

**State (audit of 2026-12-28): Partly built.** Whether the DDN renderer draws all 25 types was not verified.

Works now: DisplayDialog: Datasource, Display as (25 chart types), Sort, Top N, Colour, Series stacking, Legend, Axis titles, Scale min/max, Goal line, Currency/decimals/prefix/suffix, Date grain, Conditional formatting rules, Result policy (redact columns, export formats, cache time, page size), click behaviour, aggregate/group/series mapping, Undo/Redo; Draft with AI (opens the same dialog in draft mode); DisplayView: live rows, stale banner, data table toggle.

Specified but not built: Mode: Edit/Explore switch; Query group in the display editor (Builder is only on the query datasource; no Stages/Windows/Expressions inside the display; no Explain, Lineage, Open in SQL Editor); Chart types in the spec not offered: Column, Sunburst, Network, Sankey, Violin, Gantt, Calendar heatmap, Radar, Map, Word cloud; 'graph' is accepted by the back end (CHART_PROFILE_MAP) but absent from the picker; Marks: Labels (only 'Show the values'), Shapes, Tooltips; Analytics: Trend line, Forecast, Reference line, Annotation, Outliers; Access: Who can see, Row filter (waits for SBsql, owner 2 Dec); Accessibility: Alt text, Colour-blind palette (Data table view exists).

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-display-editor.html` of the visual specification.

### Tabbed icon bar

**Display**

* Data: Datasource, Mapping
* Chart: Type, Options, Conditional formatting
* Mode: Edit, Explore

**Chart types**

* Comparison charts: Bar **[NEW]**, Column **[NEW]**, Line **[NEW]**, Area **[NEW]**, Combo **[NEW]**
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

* Bar (Chart types / Comparison charts)
* Column (Chart types / Comparison charts)
* Line (Chart types / Comparison charts)
* Area (Chart types / Comparison charts)
* Combo (Chart types / Comparison charts)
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

* **Display options** (Simple input; built; replaces `DisplayDialog.jsx`; Type, Series, Axis, Format, Conditional formatting all present.). Fields: Type; Series; Axis; Format; Conditional formatting. Buttons: Reset, Cancel, OK.

Existing dialogs and panels found in the source for this area (1): Display (`static/js/cdeadmin_ui/modules/bi_jobs/DisplayDialog.jsx`).

## <a id="analytics-dashboard-designer"></a>Dashboard designer

Laying out displays, filters and interaction.

**State (audit of 2026-12-28): Partly built.** A modal dialog edits the dashboard; it is not a canvas surface with drag and drop.

Works now: DashboardDialog: tabs (add/remove), cards for display, text (markdown), metric panel; 24-column grid with move/size buttons; filters (kind, control, default, pinned, applies-to); click behaviour per card; links; auto-refresh; Undo/Redo.

Specified but not built: Layout presets, Responsive, Mobile layout; Add image, Add web page, Add action; Filter: Cascading, Date range as separate [NEW]; Navigate group (Link to dashboard, Bookmarks); Format: Title/Tab/Markdown groups, Theme, Fonts, Colours, Background; Review: Checks and Where used are job-level only; Approve is job-level (JobStatusDialog), not on the designer; Test: Preview on device, Performance check.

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

* **Dashboard settings** (Simple input; partly built; replaces `DashboardDialog.jsx`; Title, Filters and interaction defaults present; no Theme.). Fields: Title; Filters; Interaction defaults; Theme. Buttons: Cancel, OK.

Existing dialogs and panels found in the source for this area (1): Dashboard (`static/js/cdeadmin_ui/modules/bi_jobs/DashboardDialog.jsx`).

## <a id="analytics-dashboard-viewer"></a>Dashboard viewer

Using a dashboard.

**State (audit of 2026-12-28): Partly built.** Still rendered inline below the datasource/display/dashboard tables (see earlier finding 21).

Works now: DashboardView inline in the job page: filters (apply/clear), cross filters, full screen, presentation with TV size presets, auto-refresh with 'Refreshes every', links, show as data table; Drill: DrillDialog rows behind a mark with the filter context carried over; Export per display (formats allowed by the display policy: csv, json, jsonl, xlsx, svg, pdf in display.py).

Specified but not built: Refresh all as an explicit control; Kiosk and Tour; Print; Drill down/Back [NEW]; Explore display, Ask a question [NEW]; Subscribe/Set alert from the viewer [NEW]; Personal: Bookmark view, Save filters, Notes [NEW]; Export PDF/image as a dashboard-level control.

Window: icon bar above; Analytics Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-analytics-dashboard-viewer.html` of the visual specification.

### Tabbed icon bar

**Dashboard**

* View: Refresh all, Fullscreen, Auto-refresh
* Filters: Apply, Clear, Cross filters
* Drill: Show rows, Drill down **[NEW]**, Back **[NEW]**
* Explore: Explore display **[NEW]**, Ask a question **[NEW]**

**Share and export**

* Share (shared section *Share*): Share, Subscribe **[NEW]**, Set alert **[NEW]**
* Export (shared section *Export*): Export, Export image, Export PDF **[NEW]**, Print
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

* **Drill through** (Simple input; partly built; replaces `DrillDialog.jsx`; No Export button on the dialog (spec lists Export).). Fields: Rows behind the value; Filter context. Buttons: Export, Close.

Existing dialogs and panels found in the source for this area (1): Drill (`static/js/cdeadmin_ui/modules/bi_jobs/DrillDialog.jsx`).

## <a id="analytics-query-builder"></a>Query builder

Structured query with CTEs and window functions, or SQL text.

**State (audit of 2026-12-28): Partly built.** Feature coverage of the builder against SQ-01..SQ-24 was not itemised here.

Works now: Shared SqlBuilderDialog (editors/SqlBuilderDialog.jsx) mounted in the datasource dialog and the SQL Editor: expressions, conditions, window functions and frames, CTE, stage preview, source text; Back-end routes /query/builder (local) and /query/remote; Parse/convert with fidelity (parse op).

Specified but not built: No Analytics-level Query builder surface or tab; reachable only inside 'New datasource > query'; Group: Rollup, Cube, Grouping sets [NEW]; Union [NEW]; Alias [NEW]; Fan-out warning in the builder (declared on the join dialog only; builder check not confirmed).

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

* **AI draft** (Simple input; built; replaces `AiDraftDialog.jsx`; Hidden unless a provider is configured; the key is not stored. No live model call was made.). Fields: Request; Existing questions found; Draft for review. Buttons: Cancel, Use draft.

Existing dialogs and panels found in the source for this area (1): Ai Draft (`static/js/cdeadmin_ui/modules/bi_jobs/AiDraftDialog.jsx`).

## <a id="analytics-models"></a>Models

Semantic models and cubes.

**State (audit of 2026-12-28): Partly built.** Per owner direction the Models view is left as it is; Analytics only connects (phase 9 not started).

Works now: The legacy Models tool exists (modules/bi/models/BIModelsTool.jsx: model list, editor, fields, metrics, query panel) and is registered as surface 'bi.models' via the object tree.

Specified but not built: Not reachable from the Analytics app: the 'Models' navigator node is a disabled placeholder (FUTURE_GROUPS), 'Use a cube' on AnalyticsHome is disabled; Open cube, Explore, Calculated field, Hide, Format, Role-playing, Segment, Time intelligence [NEW].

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

**State (audit of 2026-12-28): Partly built.** Matches ANALYTICS_MODULE.md P8 'built in part, 6 December'.

Works now: MonitorDialog tabs: Refresh state with Retry (client.refresh), Schedules/queue with Pause/Resume (deliveryAction), Delivery failures, Allowance (trash and result allowance, shown not enforced); Analytics Settings dialog (read-only); Monitor tab in the ribbon.

Specified but not built: Usage: Popular, Unused, Slow displays [NEW]; Cost: Query cost, Cache hit rate [NEW]; Notifications as a Monitor control (it is under Job > Deliver); Monitor as its own surface (a dialog); Allowance enforcement.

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

## Audit of 2026-12-28

Code read by four reviewers against the specification data, with a sample of findings re-checked by hand. Nothing was seen running in a browser. A control counts as built only when its handler calls a back-end route that exists.

### Defects found in the code (9)

* Routes PUT /<id>/run-as (514), PUT /<id>/type (534), POST /<id>/deprecation (547), POST /<id>/datasources/<name>/write (683) and POST /import/monitoring (361) have no client method and no control; run-as, deprecation, move-type and local row editing are unreachable from the UI (AN-JOB-03, AN-JOB-04, AN-DS-04). DatasourceDialog does show run-as text, but nothing calls the route. (`web/pgadmin/cdeadmin/bi_jobs/routes.py:514`; Listed every api.get/post/put/delete URL in jobsClient.js and compared with @route lines; grep for client.write( and deprecation in modules/bi_jobs found no caller.)
* DELETE /<job_id> calls service().delete(), which removes the job row and caches at once, bypassing the trash and the typed-name confirmation of delete-permanently. It needs manage level and refuses APPROVED, and jobsClient.remove() (line 56) is not called by the UI, but the API can bypass the trash step. (`web/pgadmin/cdeadmin/bi_jobs/routes.py:243`; Read routes.py:243-251 and service.py:852-863 versus library.py:359-366; grep client.remove( in bi_jobs.)
* **Important.** The new module still imports the legacy bi package: bi.access (BIAccess, NAMES, PRINCIPAL_TYPES, RANK, BIPermissionDenied), bi.models.BIError, bi.embeds (EmbedDenied, EmbedRateLimited, TokenBuckets, _PLACEHOLDER), bi.embed_models, bi.embed_tokens, bi.embed_public.EmbedIsolation, bi.alert_delivery, bi.alert_models, bi.webhook.WebhookChannel, bi.sqltext.assert_read_only_select (also bi_jobs/embeds.py:34-38, embed_public.py:24-26, kiosk_public.py:23-24, delivery.py:33-34, publications.py:38-39, datasource.py:278-279, routes.py:69-123,847). It also imports design_store.bi_ddn, ddn_elements, bi_chart_marks, sqlmodel_migration and robin_scene_engine (job_ddn.py:29-30, display.py:25, legacy_convert.py:30-31, legacy_read.py:16). On the front end modules/bi_jobs/MarkdownView.jsx:16 imports modules/bi/markdown and DisplayView.jsx:20-21 imports integrations/ddn. Retiring the legacy bi package (P7, AD-15) means moving these first. (`web/pgadmin/cdeadmin/bi_jobs/access.py:28`; grep of 'from ..bi' / 'cdeadmin.bi' and design_store imports in bi_jobs/*.py and import lines of modules/bi_jobs/*.jsx.)
* Selected rows use var(--sr-selection, #dbeafe) (also 462, 480; DrillDialog, LibraryDialogs, PublicationDialog). No stylesheet or theme file in static/js, scss or css defines --sr-selection, so the light blue fallback is used in every theme; other surfaces use --sr-surface-selected (ProjectExplorer.jsx:123). Earlier finding 24 (dark mode selected row) is therefore still expected. (`web/pgadmin/static/js/cdeadmin_ui/modules/bi_jobs/BIJobsSurface.jsx:442`; grep for '--sr-selection' definitions found none; usages open in the files named. Dark-mode rendering was not seen.)
* CHART_TYPES lists 'metric' and 'gauge' both with the label 'Gauge' (and 'kpi' beside 'number'), so the picker shows two identical entries; ANALYTICS_MODULE.md 14.1 says kpi and metric are aliases of number. 'graph' (accepted by the back end) is missing from the picker, while the spec tier-1 list includes graph and vector-neighbours. (`web/pgadmin/static/js/cdeadmin_ui/modules/bi_jobs/jobModel.js:28`; Read jobModel.js:25-37 and design_store/bi_ddn.py:93-130.)
* 'trashJob' is listed in TIB_HANDLERS and defined in BIJobsSurface.jsx but no control uses it (Move to trash uses deleteJob). Harmless but dead. (`web/pgadmin/static/js/cdeadmin_ui/modules/bi_jobs/jobsTib.js:21`; grep trashJob in jobsTib.js and BIJobsSurface.jsx.)
* Library > Open earlier designs opens app 'bi-designer'; moduleCatalog.js:28 still lists bi-designer, bi-library and bi-jobs as Analytics members, so the module still has three launchers' worth of surfaces. Retirement waits for owner acceptance (AD-15), consistent with the memory note. (`web/pgadmin/static/js/cdeadmin_ui/modules/bi_jobs/BIJobsSurface.jsx:284`; Read BIJobsSurface.jsx:284 and shell/moduleCatalog.js:28.)
* No Jest spec file mentions ProjectDialog, GitDialogs, ConvertDialog, JoinDialog, DrillDialog, JobStatusDialog or ConnectionsDialog by name (they may be exercised through BIJobsNavigator or AnalyticsShell; not checked). (`web/regression/javascript/cdeadmin`; grep -rl of the component names across web/regression/javascript/cdeadmin/*.js*; counts of 0.)
* The P1 row says tabs Library, Job, Data, Display and the 'Refresh' note calls it a single four-tab surface; jobsTib.js now builds five tabs (adds Monitor). The visual spec (full_bars.mjs) describes eight separate work areas that the code does not have. (`docs/ANALYTICS_MODULE.md`; Read jobsTib.js ribbonTabs and the P1/P8 rows of ANALYTICS_MODULE.md section 15.)

### Built but not in the specification (10)

* Git dialogs: history, settings, project settings, credentials
* Attach to project dialog
* Convert earlier BI designs dialog (legacy conversion)
* Where used and Compare with earlier revision dialogs
* Trash allowance, tags manager, collection dialog, typed-confirm dialogs
* Notifications dialog with unread count in the ribbon label
* Analytics Settings (read-only) and Monitor dialogs
* Monitoring dashboard import as static metric-panel job (server only, no UI)
* AnalyticsHome landing page
* Context-menu hand-off from SQL Editor (queryIntent)

### Not checked

* Anything running in a browser (all UI claims are from source).
* That the DDN renderer draws all 25 chart types.
* That the real Metabase/Superset bundles import (AN-IMP-03) and the multi-process embed limiter (AN-DLV-10).
* Contents of docs/ANALYTICS_CONVERSION_REPORT.md and the equivalence proof (not read).
* Whether modules/bi/module.js passes the wrong props to the legacy designer (AN-NAV-08); not traced.
* Per-field contents of the Move to collection dialog and the SqlBuilderDialog against SQ-01..SQ-24.
* Back-end test results (none run).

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
