# Reporting: work areas, icon bars and dialogs

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Reporting** (navigator: Report Library). The written requirements are in `docs/REPORTING.md` and stay the contract: a control tagged `RP-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/REPORTING.md; benchmarks: Crystal Reports, SSRS and Power BI paginated, JasperReports, Telerik, FastReport, BIRT, Word and Google Docs.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Template designer](#reporting-template-designer) | A full report designer: pages, bands, sections, data, charts, diagrams and formatting. Data sources added 28 December 2026: incidents, backup proof, Health Reporter trends and imported spreadsheets (on the Sample data tab). | 9 | 153 | 101 | 11 / 0 |
| [Report editor](#reporting-report-editor) | A generated report: edited by hand where needed, signed off, then sent. | 5 | 45 | 28 | 3 / 0 |
| [Send](#reporting-send) | Choosing how and to whom, and reviewing before anything leaves. | 3 | 19 | 7 | 1 / 0 |
| [Schedules](#reporting-schedules) | Reports made on a timetable or when an event happens. | 3 | 23 | 15 | 1 / 0 |
| [Library](#reporting-library) | Finding templates and reports, and bringing in designs from other tools. | 3 | 23 | 12 | 1 / 0 |

## <a id="reporting-template-designer"></a>Template designer

A full report designer: pages, bands, sections, data, charts, diagrams and formatting. Data sources added 28 December 2026: incidents, backup proof, Health Reporter trends and imported spreadsheets (on the Sample data tab).

**State (audit of 2026-12-28): Partly built.** The visual spec lists far more [NEW] controls than the 11 block types the back end validates; most of the Page, Sections, Insert, Logic, Style and Arrange tabs are planned.

Works now: Template: New, Save, Copy, Export (file), Import (JSON file), Status moves (Mark WIP/draft, send for approval, approve), Preview (sample or real data, parameters, include sensitive), Sample data tab, imported spreadsheet data sets, Git save/list/restore, standard-template update plan; Blocks (11 types): heading, text with fields, table (columns, sort, group, totals, formats), chart (Analytics job display), image, page break, sign-off, table of contents, prompted field, show-if, repeat-for-each; move up/down, duplicate, remove, nesting; Header and footer bands (left/centre/right segments with fields), classification, style (body size, colour, spacing, fonts); Data sources: sample, Project Manager assets, Analytics display, journal, connections, principals, Health Reporter, incidents, backup proof, imported spreadsheets; Parameters (key, label, type, choices, default, required).

Specified but not built: Page: page size, orientation, margins, columns, bleed (template model has no page settings: BLOCK_TYPES/META_FIELDS in model.py:28-41); Report footer, first-page-different, odd/even, Page n of m as a control, Watermark, Border, Letterhead; Sections group (detail, group header/footer, summary, cover page, index, sub-report), Flow, Arrange (hide/suppress); Insert: cross-tab, list, running total, gantt, gauge, sparkline, KPI tile, map, logo, line, box, barcode, QR, diagrams from Design and Planning, frame/columns/spacer/divider, formula field; Data: Query source, cascading parameters, Shape (join/filter/sort/distinct), Calculate (formula, variable, expression builder); Logic: hyperlink, bookmark, drill-through, document map, toggle, redact; Style: themes, table style, banding, borders, shading, number/date/conditional formats, locale/RTL; Arrange: align, distribute, order, grid, snap, rulers; Run: Page view, Print layout, Export Excel from designer, accessibility/fonts/locale checks; Versions and Check ribbon buttons are disabled placeholders (wait()).

Window: icon bar above; Report Library on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-reporting-template-designer.html` of the visual specification.

### Tabbed icon bar

**Template**

* Template: New `RP-TPL-13`, Save, Save as, Versions `RP-TPL-11`, Copy, Export, Import
* Status (shared section *Status*): Mark WIP, Mark draft, Send for approval, Approve `RP-TPL-11`
* Check (shared section *Check*): Check template, Preview `RP-TPL-12`, Sample data

**Page**

* Setup: Page size **[NEW]**, Orientation **[NEW]**, Margins **[NEW]**, Columns **[NEW]**, Bleed and crop marks **[NEW]**
* Header and footer: Report header `RP-TPL-02`, Report footer **[NEW]**, Page header `RP-TPL-02`, Page footer `RP-TPL-02`, First page different **[NEW]**, Odd and even pages **[NEW]**
* Numbers: Page number `RP-TPL-02`, Page n of m **[NEW]**, Date and time **[NEW]**, Classification `RP-TPL-02`
* Background: Watermark **[NEW]**, Page border **[NEW]**, Letterhead **[NEW]**

**Sections**

* Add: Section **[NEW]**, Detail section **[NEW]**, Group header and footer **[NEW]**, Repeating section `RP-TPL-09`, Sub-report **[NEW]**
* Special: First section once **[NEW]**, Summary section **[NEW]**, Cover page **[NEW]**, Table of contents **[NEW]**, Index **[NEW]**
* Flow: Page break **[NEW]**, Keep together **[NEW]**, New page after **[NEW]**, Section columns **[NEW]**
* Arrange (shared section *Arrange*): Move up, Move down, Hide section **[NEW]**, Suppress if empty **[NEW]**

**Insert**

* Text: Heading `RP-TPL-01`, Paragraph, Rich text with fields `RP-TPL-01`, Field `RP-TPL-04`, Formula field **[NEW]**, Prompted field `RP-TPL-08`, Special field **[NEW]**
* Data: Table `RP-TPL-06`, Cross-tab **[NEW]**, List **[NEW]**, Group and totals `RP-TPL-06`, Running total **[NEW]**
* Charts: Chart `RP-TPL-07`, Gantt chart **[NEW]**, Gauge **[NEW]**, Sparkline **[NEW]**, KPI tile **[NEW]**, Map **[NEW]**
* Graphics: Image `RP-TPL-01`, Logo **[NEW]**, Line **[NEW]**, Box **[NEW]**, Barcode **[NEW]**, QR code **[NEW]**
* Diagrams: Diagram from Design and Planning **[NEW]**, Landscape **[NEW]**, ERD **[NEW]**, Org chart **[NEW]**
* Layout: Frame **[NEW]**, Columns block **[NEW]**, Spacer **[NEW]**, Divider **[NEW]**

**Data**

* Sources: Data sources `RP-TPL-05`, Analytics datasource `RP-TPL-05`, Project Manager records `RP-TPL-05`, Health Reporter **[NEW]**, Query **[NEW]**
* Parameters: Parameters `RP-TPL-04`, Cascading parameters **[NEW]**, Default values **[NEW]**
* Shape: Join **[NEW]**, Filter **[NEW]**, Sort **[NEW]**, Group **[NEW]**, Distinct **[NEW]**
* Calculate: Formula **[NEW]**, Variable **[NEW]**, Calculated column **[NEW]**, Expression builder **[NEW]**

**Logic**

* Show: Show if `RP-TPL-09`, Repeat for each `RP-TPL-09`, Suppress if blank **[NEW]**, Switch case **[NEW]**
* Interactive: Hyperlink **[NEW]**, Bookmark **[NEW]**, Drill-through **[NEW]**, Document map **[NEW]**, Toggle section **[NEW]**
* Sensitive: Sensitive flag `RP-TPL-10`, Redact **[NEW]**

**Style**

* Styles: Fonts `RP-TPL-03`, Sizes, Colours, Spacing, Themes **[NEW]**, Style sets `RP-TPL-03`
* Table: Table style **[NEW]**, Banding **[NEW]**, Borders **[NEW]**, Shading **[NEW]**
* Format: Number format **[NEW]**, Date format **[NEW]**, Alignment **[NEW]**, Conditional formatting **[NEW]**
* Locale: Language **[NEW]**, Right to left **[NEW]**, Number locale **[NEW]**

**Arrange**

* Align: Align left **[NEW]**, Align centre **[NEW]**, Distribute **[NEW]**, Same size **[NEW]**
* Order: Bring forward **[NEW]**, Send back **[NEW]**, Group **[NEW]**, Lock **[NEW]**
* Guides: Grid **[NEW]**, Snap **[NEW]**, Rulers **[NEW]**, Guides **[NEW]**

**Run**

* Preview: Preview `RP-TPL-12`, Page view **[NEW]**, Print layout **[NEW]**, Sample data, Real data
* Output (shared section *Output*): Export PDF, Export Word, Export ODT, Export HTML, Export Markdown, Export Excel
* Quality: Check accessibility **[NEW]**, Check fonts **[NEW]**, Locale preview **[NEW]**

### Proposed additions awaiting an owner decision (101)

* Page size (Page / Setup)
* Orientation (Page / Setup)
* Margins (Page / Setup)
* Columns (Page / Setup)
* Bleed and crop marks (Page / Setup)
* Report footer (Page / Header and footer)
* First page different (Page / Header and footer)
* Odd and even pages (Page / Header and footer)
* Page n of m (Page / Numbers)
* Date and time (Page / Numbers)
* Watermark (Page / Background)
* Page border (Page / Background)
* Letterhead (Page / Background)
* Section (Sections / Add)
* Detail section (Sections / Add)
* Group header and footer (Sections / Add)
* Sub-report (Sections / Add)
* First section once (Sections / Special)
* Summary section (Sections / Special)
* Cover page (Sections / Special)
* Table of contents (Sections / Special)
* Index (Sections / Special)
* Page break (Sections / Flow)
* Keep together (Sections / Flow)
* New page after (Sections / Flow)
* Section columns (Sections / Flow)
* Hide section (Sections / Arrange)
* Suppress if empty (Sections / Arrange)
* Formula field (Insert / Text)
* Special field (Insert / Text)
* Cross-tab (Insert / Data)
* List (Insert / Data)
* Running total (Insert / Data)
* Gantt chart (Insert / Charts)
* Gauge (Insert / Charts)
* Sparkline (Insert / Charts)
* KPI tile (Insert / Charts)
* Map (Insert / Charts)
* Logo (Insert / Graphics)
* Line (Insert / Graphics)
* Box (Insert / Graphics)
* Barcode (Insert / Graphics)
* QR code (Insert / Graphics)
* Diagram from Design and Planning (Insert / Diagrams)
* Landscape (Insert / Diagrams)
* ERD (Insert / Diagrams)
* Org chart (Insert / Diagrams)
* Frame (Insert / Layout)
* Columns block (Insert / Layout)
* Spacer (Insert / Layout)
* Divider (Insert / Layout)
* Health Reporter (Data / Sources)
* Query (Data / Sources)
* Cascading parameters (Data / Parameters)
* Default values (Data / Parameters)
* Join (Data / Shape)
* Filter (Data / Shape)
* Sort (Data / Shape)
* Group (Data / Shape)
* Distinct (Data / Shape)
* Formula (Data / Calculate)
* Variable (Data / Calculate)
* Calculated column (Data / Calculate)
* Expression builder (Data / Calculate)
* Suppress if blank (Logic / Show)
* Switch case (Logic / Show)
* Hyperlink (Logic / Interactive)
* Bookmark (Logic / Interactive)
* Drill-through (Logic / Interactive)
* Document map (Logic / Interactive)
* Toggle section (Logic / Interactive)
* Redact (Logic / Sensitive)
* Themes (Style / Styles)
* Table style (Style / Table)
* Banding (Style / Table)
* Borders (Style / Table)
* Shading (Style / Table)
* Number format (Style / Format)
* Date format (Style / Format)
* Alignment (Style / Format)
* Conditional formatting (Style / Format)
* Language (Style / Locale)
* Right to left (Style / Locale)
* Number locale (Style / Locale)
* Align left (Arrange / Align)
* Align centre (Arrange / Align)
* Distribute (Arrange / Align)
* Same size (Arrange / Align)
* Bring forward (Arrange / Order)
* Send back (Arrange / Order)
* Group (Arrange / Order)
* Lock (Arrange / Order)
* Grid (Arrange / Guides)
* Snap (Arrange / Guides)
* Rulers (Arrange / Guides)
* Guides (Arrange / Guides)
* Page view (Run / Preview)
* Print layout (Run / Preview)
* Check accessibility (Run / Quality)
* Check fonts (Run / Quality)
* Locale preview (Run / Quality)

### Dialogs opened from here

* **Page setup** (Simple input; planned). Fields: Page size; Orientation; Margins; Columns; Bleed and marks. Buttons: Reset, Cancel, OK.
* **Header and footer** (Simple input; partly built; Left/centre/right segments with fields; no Report footer, First page different, Odd and even. Inline panel, not a dialog.). Fields: Report header; Page header; Page footer; Report footer; First page different; Odd and even. Buttons: Cancel, OK.
* **Section properties** (Simple input; planned). Fields: Type (once, detail, group, repeating, summary, sub-report); Page break rules; Suppress if empty; Columns. Buttons: Cancel, OK.
* **Data sources** (Wizard; partly built; Chosen per block from a list; no wizard, no Joins, no connection selector or ad hoc query source.). Fields: Source (Analytics, Project Manager, Health Reporter, query); Connection (selector); Fields; Joins. Buttons: Cancel, Back, Add.
* **Parameters** (Simple input; partly built; Key, Label, Type, Choices, Default, Required present; no 'Cascades from' and no separate Prompt field.). Fields: Name; Type; Prompt; Default; Cascades from. Buttons: Cancel, OK.
* **Expression builder** (Simple input; planned; No formula blocks in model.py.). Fields: Expression; Fields; Functions; Test value. Buttons: Cancel, OK.
* **Chart or diagram block** (Wizard; partly built; Analytics display only; no diagram source and no page-behaviour option.). Fields: Source (Analytics display, diagram); Size; Caption; Page behaviour. Buttons: Cancel, Insert.
* **Table block** (Simple input; built; Editor panel on the selected block, not a dialog.). Fields: Columns; Sort; Group; Totals; Number formats. Buttons: Cancel, OK. Reuses section: Columns.
* **Prompted field** (Simple input; built). Fields: Label; Guidance; Required. Buttons: Cancel, OK.
* **Save template** (Unsaved changes; partly built; No unsaved-changes dialog (no Don't save / Cancel / Save prompt found by grep).). Fields: Template name. Buttons: Don’t save, Cancel, Save.
* **Send for approval** (Simple input; partly built; A status button; no Approver or Note fields.). Fields: Approver; Note. Buttons: Cancel, Send. Reuses section: Status.

## <a id="reporting-report-editor"></a>Report editor

A generated report: edited by hand where needed, signed off, then sent.

**State (audit of 2026-12-28): Partly built.** Report-level Excel and CSV exist server-side (_DOWNLOADS) and as links in ReportEditor.jsx:192 but not in the ribbon.

Works now: Generate (from a template with parameters), Regenerate keeping edits with per-part conflict choice, Refresh one part; Edit: prompted-field answers, Put back (reset part), Add a heading/paragraph, Move part up/down, Remove, Rename; Review: Review (send for sign-off), Sign-off panel (approvers, approve, ask for changes with note); Export: PDF, Word, ODT, Markdown, HTML (ribbon) and XLSX/CSV links (download route).

Specified but not built: Report group: Save and Versions are disabled placeholders; Data (Refresh data, Data as of, Show changes), Compare versions, Accept changes [NEW]; Format: Bold, Italic, List, Table, Image [NEW]; Review: Comment, Suggest change, Resolve; Checks: Check report, Accessibility; Approvers: order of approval; Page: view, zoom, header/footer, document map, find, go to page; PDF options: PDF/A, tagged, password, digital signature; Print and Print setup.

Window: icon bar above; Report Library on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-reporting-report-editor.html` of the visual specification.

### Tabbed icon bar

**Report**

* Report: Generate, Regenerate, Save, Versions
* Data: Refresh data **[NEW]**, Data as of **[NEW]**, Show changes **[NEW]**
* Compare (shared section *Compare*): Compare versions **[NEW]**, Accept changes **[NEW]**

**Edit**

* Edit: Prompted field, Reset part, Add text, Move block
* Format: Bold **[NEW]**, Italic **[NEW]**, List **[NEW]**, Table **[NEW]**, Image **[NEW]**
* Review: Comment **[NEW]**, Suggest change **[NEW]**, Resolve **[NEW]**

**Review**

* Review: Review, Sign-off, Send preview
* Checks (shared section *Check*): Check report, Accessibility **[NEW]**
* Approvers: Add approver **[NEW]**, Order of approval **[NEW]**

**Page**

* View: Page view **[NEW]**, Zoom **[NEW]**, Header and footer **[NEW]**
* Navigate: Document map **[NEW]**, Find **[NEW]**, Go to page **[NEW]**

**Export**

* Export (shared section *Export*): Export PDF, Export Word, Export ODT, Export Markdown, Export HTML
* PDF: PDF/A **[NEW]**, Tagged PDF **[NEW]**, Password **[NEW]**, Digital signature **[NEW]**
* Print: Print **[NEW]**, Print setup **[NEW]**

### Proposed additions awaiting an owner decision (28)

* Refresh data (Report / Data)
* Data as of (Report / Data)
* Show changes (Report / Data)
* Compare versions (Report / Compare)
* Accept changes (Report / Compare)
* Bold (Edit / Format)
* Italic (Edit / Format)
* List (Edit / Format)
* Table (Edit / Format)
* Image (Edit / Format)
* Comment (Edit / Review)
* Suggest change (Edit / Review)
* Resolve (Edit / Review)
* Accessibility (Review / Checks)
* Add approver (Review / Approvers)
* Order of approval (Review / Approvers)
* Page view (Page / View)
* Zoom (Page / View)
* Header and footer (Page / View)
* Document map (Page / Navigate)
* Find (Page / Navigate)
* Go to page (Page / Navigate)
* PDF/A (Export / PDF)
* Tagged PDF (Export / PDF)
* Password (Export / PDF)
* Digital signature (Export / PDF)
* Print (Export / Print)
* Print setup (Export / Print)

### Dialogs opened from here

* **Generate report** (Wizard; partly built; Inline form; no Data as of option.). Fields: Template; Parameters; Data as of. Buttons: Cancel, Generate.
* **Sign-off** (Simple input; partly built; No digital signature; panel not dialog; no Jest spec names SignOffPanel.). Fields: Approvers in order; Note; Digital signature. Buttons: Cancel, Sign off. Reuses section: Status.
* **Export** (Wizard; partly built; Download links only; no PDF options (PDF/A, tagged, password) and no destination choice.). Fields: Format; PDF options (PDF/A, tagged, password); Destination. Buttons: Cancel, Export. Reuses section: Export.

## <a id="reporting-send"></a>Send

Choosing how and to whom, and reviewing before anything leaves.

**State (audit of 2026-12-28): Partly built.** Outward e-mail and folder delivery are off until the administrator enables them (report_routes.py docstring); real SMTP/folder sends were not run (REPORTING.md says so too).

Works now: Send preview ('Review what would be sent'), Send now, Save to folder channel, e-mail channel with To/Cc/Bcc/Subject/Message, formats, recipient groups, sensitive-parts confirmation, Send log with Confirm delivered / not delivered (outcome unknown never retried), approved recipients and groups (managed in the Schedules tab).

Specified but not built: Print and Network share channels [NEW]; message Templates [NEW]; Delivery status and Resend [NEW]; Formats ribbon button is a disabled placeholder; delivery profile management (New/Test/Edit/Delete profile in UI_REPORTING_SCREENS.md screen 18) has no UI: profiles come from config CDEADMIN_REPORT_DELIVERY_PROFILES; 'Safety: Approved recipients' lives on the Schedules tab, not on Send.

Window: icon bar above; Report Library on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-reporting-send.html` of the visual specification.

### Tabbed icon bar

**Send**

* Send (shared section *Send*): Send, Send preview, Save to folder
* Check (shared section *Check*): Recipients, Sensitive, Formats
* Message: Subject **[NEW]**, Message **[NEW]**, Templates **[NEW]**

**Delivery**

* Channel: E-mail, Folder, Print **[NEW]**, Network share **[NEW]**
* Safety: Approved recipients `RP-D7`, Blocked recipients, Confirm sensitive `RP-D7`

**History**

* Log: Send log, Delivery status **[NEW]**, Resend **[NEW]**

### Proposed additions awaiting an owner decision (7)

* Subject (Send / Message)
* Message (Send / Message)
* Templates (Send / Message)
* Print (Delivery / Channel)
* Network share (Delivery / Channel)
* Delivery status (History / Log)
* Resend (History / Log)

### Dialogs opened from here

* **Review and send** (Wizard; built; A panel on the report, not a wizard dialog.). Fields: Recipients; Subject; Message; What is sent; Sensitive items. Buttons: Cancel, Send. Reuses section: Send.

## <a id="reporting-schedules"></a>Schedules

Reports made on a timetable or when an event happens.

**State (audit of 2026-12-28): Partly built.** The live scheduler worker was not exercised (REPORTING.md says the same).

Works now: Schedule: New schedule (name, template, trigger time or event, cron or period, time zone, formats, send-by, folder, recipients), Run now, Turn on/off (Pause), Delete; Event: on incident resolved (with severity filter), now raised from the work store; Rules: 'Drafts nobody reviewed' keep rule.

Specified but not built: Check: Test run, Next runs, History are disabled placeholders (wait()); Time: Daily/Weekly/Monthly/Custom/Calendar pickers [NEW] (only Period and Cron fields); Event: On alert, On approval [NEW]; Rules: Skip holidays, Skip if no data; Parameters: Relative period, Saved values, Per recipient; Burst by recipient/group; Duplicate.

Window: icon bar above; Report Library on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-reporting-schedules.html` of the visual specification.

### Tabbed icon bar

**Schedule**

* Schedule (shared section *Schedule*): New schedule, Run now, Pause, Delete, Duplicate **[NEW]**
* Check (shared section *Check*): Test run, Next runs, History

**Triggers**

* Time: Daily **[NEW]**, Weekly **[NEW]**, Monthly **[NEW]**, Custom time **[NEW]**, Calendar **[NEW]**
* Event: On incident resolved `RP-D5`, On alert **[NEW]**, On approval **[NEW]**
* Rules: Skip holidays **[NEW]**, Skip if no data **[NEW]**

**Parameters**

* Values: Relative period **[NEW]**, Saved values **[NEW]**, Per recipient **[NEW]**
* Burst: Burst by recipient **[NEW]**, Burst by group **[NEW]**

### Proposed additions awaiting an owner decision (15)

* Duplicate (Schedule / Schedule)
* Daily (Triggers / Time)
* Weekly (Triggers / Time)
* Monthly (Triggers / Time)
* Custom time (Triggers / Time)
* Calendar (Triggers / Time)
* On alert (Triggers / Event)
* On approval (Triggers / Event)
* Skip holidays (Triggers / Rules)
* Skip if no data (Triggers / Rules)
* Relative period (Parameters / Values)
* Saved values (Parameters / Values)
* Per recipient (Parameters / Values)
* Burst by recipient (Parameters / Burst)
* Burst by group (Parameters / Burst)

### Dialogs opened from here

* **New schedule** (Wizard; partly built; No Burst; parameters by rule not offered; Destination via Send by/Folder.). Fields: Report; Trigger (time or event); Parameters; Burst; Destination. Buttons: Cancel, Back, Save. Reuses section: Schedule.

## <a id="reporting-library"></a>Library

Finding templates and reports, and bringing in designs from other tools.

**State (audit of 2026-12-28): Partly built.** There is no separate Library tab in the ribbon: reportingTib.js builds Home, Template, Report, Send, Schedule and View only.

Works now: Left drawer Report Library (filters with counts, search, matching items), Home with attention feed, Standard templates (copy to my templates), New template, Import template file, Copy/Duplicate, Export; Git save/list/restore of templates.

Specified but not built: Folders, Tags, Pin [NEW]; Trash/Restore for templates (no restore route; reports have soft delete only); Import from Crystal Reports, SSRS, JasperReports, Word [NEW]; Export as package; Share, Publish [NEW]; Recent, Sort controls, Open recent [NEW].

Window: icon bar above; Report Library on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-reporting-library.html` of the visual specification.

### Tabbed icon bar

**Library**

* Open: Open, New from template **[NEW]**, Standard templates `RP-D3`
* Organise: Folders **[NEW]**, Tags **[NEW]**, Pin **[NEW]**, Duplicate
* Trash: Trash, Restore, Delete

**Exchange**

* Import (shared section *Import*): Import template `RP-TPL-13`, Import from Crystal Reports **[NEW]**, Import from SSRS **[NEW]**, Import from JasperReports **[NEW]**, Import from Word **[NEW]**
* Export (shared section *Export*): Export template, Export as package **[NEW]**
* Share (shared section *Share*): Share **[NEW]**, Publish **[NEW]**

**Find**

* Find (shared section *Find*): Search, Filters, Sort, Recent **[NEW]**

### Proposed additions awaiting an owner decision (12)

* New from template (Library / Open)
* Folders (Library / Organise)
* Tags (Library / Organise)
* Pin (Library / Organise)
* Import from Crystal Reports (Exchange / Import)
* Import from SSRS (Exchange / Import)
* Import from JasperReports (Exchange / Import)
* Import from Word (Exchange / Import)
* Export as package (Exchange / Export)
* Share (Exchange / Share)
* Publish (Exchange / Share)
* Recent (Find / Find)

### Dialogs opened from here

* **Import template** (Wizard; partly built; Only the native JSON template file; no Crystal Reports, SSRS, JasperReports or Word, and no conversion report.). Fields: Source (file, Crystal Reports, SSRS, JasperReports, Word); Report of what could not be converted. Buttons: Cancel, Import. Reuses section: Import.

## Audit of 2026-12-28

Code read by four reviewers against the specification data, with a sample of findings re-checked by hand. Nothing was seen running in a browser. A control counts as built only when its handler calls a back-end route that exists.

### Defects found in the code (7)

* **Important.** sources() imports 'from pgadmin.cdeadmin.bi_jobs.cache import CacheEngine', but the module is bi_jobs/cache_engine.py (no cache.py exists). The import sits inside a try/except Exception: pass (lines ~115-132), so the failure is swallowed and the Analytics 'display' source adapter is never set in production: tables and charts that read an Analytics display will report the source unavailable. Tests bypass the code with app._cdeadmin_report_sources, and test_report_sources.py builds display_adapter by hand, so none exercises this path. A second flaw in the same block: read_job maps denial by checking 'forbidden' in the exception class name, but the denial classes are NotPermitted (bi_jobs/errors.py:13) and BIPermissionDenied (bi/access.py:49), so a no-access error would become 'unavailable' rather than 'no access'. (`web/pgadmin/cdeadmin/report_templates/report_routes.py:119`; ls bi_jobs shows cache_engine.py only; grep of 'bi_jobs.cache' across web/pgadmin and tools finds only this line; read errors.py class names. The route was not run.)
* **Important.** Reports.list(), get() and document() take no user id, and report_routes.py routes /items, /items/<id>, /items/<id>/download/<fmt>, /send/preview and /sends (lines 250-380) check only the sign-in. Any signed-in user can list, open and download any other user's report by id, including with include_sensitive=1 (no permission check at report_routes.py:349-361). The report holds data the author could read, not data the reader may read (RP-D8 says generation uses only data the person may see; reading is open by documented design 'Reading and generating need only the sign-in', so this contradicts the confidentiality intent of RP-D7/RP-D8 rather than the written permission list). (`web/pgadmin/cdeadmin/report_templates/reports.py:67`; Read reports.py:61-82, send.py:140,219,406 and report_routes.py:158-380; no owner or access filter appears. Not run.)
* **Important.** TemplateDesigner, BlockEditors, ReportEditor, SendPanel, SignOffPanel, SchedulesTab, ReportsTab, StandardTemplates, TemplateExtras, SpreadsheetImports and SegmentsEditor contain no gettext calls (count 0): all labels are hard-coded English. Only the ribbon, Home, navigator and right drawer are wrapped. REPORTING.md section 11 and the owner rule require the designer interface to be localised in the 15 locales; REPORTING.md says the locales are not done. (`web/pgadmin/static/js/cdeadmin_ui/modules/reporting/TemplateDesigner.jsx:1`; grep -c gettext over modules/reporting/*.jsx gives 0 for those files.)
* Ribbon controls built with wait() are permanently disabled placeholders: template Versions and Check, report Save and Versions, Sign-off, Formats, and schedule Test run, Next runs, History. The back end already has /templates/<id>/versions/<n> and /events, /items/<id>/events, so Versions and History could be wired. (`web/pgadmin/static/js/cdeadmin_ui/modules/reporting/reportingTib.js:56`; Read reportingTib.js wait(...) calls and WAITS text; routes listed in routes.py:223-233 and report_routes.py:274.)
* The 27 December refresh says the incident-resolved trigger 'can be saved but nothing raises it'. report_routes.py:464-469 sets app._cdeadmin_incident_resolved and work_store/routes.py:39 passes it as on_resolved, and commit b22800b8a states it is now raised. The text contradicts the code. (`docs/REPORTING.md:14`; Read the three code locations and the REPORTING.md line.)
* MODULES_WITH_HOME comment says these modules' surfaces are not built yet, and MODULE_MEMBERS.reporting is empty, while BrowserComponent.jsx:4774 routes 'reporting' to ReportingSurface. Stale labelling only; behaviour works through the shared branch. (`web/pgadmin/static/js/cdeadmin_ui/shell/moduleCatalog.js:40`; Read moduleCatalog.js:28-40 and BrowserComponent.jsx:4755-4777.)
* No Jest spec file mentions SignOffPanel or SegmentsEditor by name (SendPanel, SchedulesTab, ReportEditor are named in at least one spec; coverage depth not checked). (`web/regression/javascript/cdeadmin`; grep -rl of component names over web/regression/javascript/cdeadmin.)

### Built but not in the specification (6)

* Imported spreadsheet data sets (xlsx/ods) as template sources
* Standard-template update plan (block-by-block choices)
* Templates in Git (save, commits, bring back as new template)
* Recipient groups and approved recipients/domains administration
* Reporting Home with attention feed and customisable bands
* Report XLSX and CSV downloads

### Not checked

* Anything running in a browser; no report was generated, sent or scheduled.
* Back-end tests (153 report tests claimed in REPORTING.md) were not run; only ReportingTib.spec.js and AnalyticsShell.spec.jsx were run (pass).
* DOCX/ODT/PDF output quality (REPORTING.md says opened in LibreOffice 26.8; not repeated).
* That the owner-scoping gap is not enforced elsewhere (for example by a per-user store path); read only the report_templates store and routes.
* Whether health/incident/backup sources work at runtime, since the same try/except pattern hides failures in sources().
* The exact current permission list in the catalogue (report.send, report.signoff, report.template.edit) beyond what the route code names.

## Requirement traceability

13 of 13 requirement ids in `docs/REPORTING.md` are attached to a control above.

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `RP-D3` | Library / Library / Standard templates |
| `RP-D5` | Schedules / Triggers / On incident resolved |
| `RP-D7` | Send / Delivery / Approved recipients; Send / Delivery / Confirm sensitive |
| `RP-TPL-01` | Template designer / Insert / Heading; Template designer / Insert / Rich text with fields; Template designer / Insert / Image |
| `RP-TPL-02` | Template designer / Page / Report header; Template designer / Page / Page header; Template designer / Page / Page footer; Template designer / Page / Page number; Template designer / Page / Classification |
| `RP-TPL-03` | Template designer / Style / Fonts; Template designer / Style / Style sets |
| `RP-TPL-04` | Template designer / Insert / Field; Template designer / Data / Parameters |
| `RP-TPL-05` | Template designer / Data / Data sources; Template designer / Data / Analytics datasource; Template designer / Data / Project Manager records |
| `RP-TPL-06` | Template designer / Insert / Table; Template designer / Insert / Group and totals |
| `RP-TPL-07` | Template designer / Insert / Chart |
| `RP-TPL-08` | Template designer / Insert / Prompted field |
| `RP-TPL-09` | Template designer / Sections / Repeating section; Template designer / Logic / Show if; Template designer / Logic / Repeat for each |
| `RP-TPL-10` | Template designer / Logic / Sensitive flag |
| `RP-TPL-11` | Template designer / Template / Versions; Template designer / Template / Approve |
| `RP-TPL-12` | Template designer / Template / Preview; Template designer / Run / Preview |
| `RP-TPL-13` | Template designer / Template / New; Library / Exchange / Import template |
