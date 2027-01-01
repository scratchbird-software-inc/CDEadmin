# Reporting module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

## Rebuild to the mockups, 27 December 2026 (owner direction: every module has the full tabbed icon bar and follows the design standards)

Working to `docs/UI_REPORTING_SCREENS.md` and `docs/en_US/design_assets/reporting/`. Phase 1 (done): the icon bar (Home, then Template, Report, Send or Schedule for the screen open, then View) and the menus (Report, Template, Edit, Send, View), with 21 new three-tone icons; a control is enabled only while the open screen registers its command (`reportCommands.jsx`), the rest are disabled with their reason. The shell flags `supportsTabbedIconBar` and `supportsRightDrawer` in `BrowserComponent.jsx` must name the module or the bar is not drawn. Phase 2 (in progress): the Report Library left drawer (filters with counts, name search, matching items); block selection in the template designer and part selection in the report editor, which enable Move up, Move down, Remove, Reset part, Prompted field and Move block; the right drawer (Sources and as-of times, report and template facts, the part or block chosen); prompted fields dashed amber, gaps dotted grey, and a key to the marks. Not yet: the page-sheet layout and the "data changed since" banner, a Sent filter (reports carry no send count), Versions, Check, Sign-off, Formats, and the schedule controls Test run, Next runs and History. Save to folder, Recipients and Sensitive now drive the send section, and Run now, Pause and Delete act on the schedule row chosen in the list.

## Refresh, 27 December 2026

Checked by the Alpha 0.4 readiness audit and a run of the writers. Spec phases 1 to 6 have code and tests (153 report tests pass); phase 5 is partial (the incident-resolved trigger is raised by the Project Manager when an incident is resolved, `report_routes.py` and `work_store/routes.py`; no run has been seen against a live schedule) and phase 6 is partial (the incident and availability sections show a gap). Phase 7 (acceptance) is not done. The DOCX and ODT writers' output was opened in LibreOffice 26.8 for the first time: both open, paginate and carry headers, footers and page numbers; ODT tables had no borders, header fill or repeating header because their styles sat in `styles.xml` instead of `content.xml`, now fixed with a regression test. Not yet done: Word, a browser run of the screens, real SMTP and folder sends, the live scheduler, the 15 locales. The status line above is unchanged: the specification still awaits the owner's approval.

## Refresh, 6 December 2026

Checked against the code. Changed rows (1):
* Section 3, "Document writers for DOCX, ODT, Markdown and HTML": Gap -> split in two. Markdown and HTML writers plus the document model: built and tested (`web/pgadmin/cdeadmin/report_engine/{document,markdown,html}.py`; `tools/tests/test_report_writers.py`, 25 tests, passing on 2026-12-06), code exists only: nothing outside the tests imports `report_engine` (grep of `web/` and `tools/`), so no route or user-interface path. DOCX, ODT and PDF document layout stay Gap: no such writer in `report_engine/` (its `__init__.py` says they come later).
Checked, unchanged and true: section 3 result export (`results/renderers.py` `export_xlsx`, `export_pdf`), delivery (`report_delivery/service.py`, kinds `smtp` and `s3` only, so folder delivery is still a Gap), scheduler (`report_scheduler/`), Analytics delivery (`bi_jobs/`); section 7 Markdown and HTML lines already matched the code; DOCX, ODT stay "New".
Not decided: section 5 (RP-TPL), 6, 8, 9, 10, 12 carry no state cells; the template model, designer, editor, sign-off, event triggers and standard templates have no code (grep for `template`/`sign_off` finds no report module outside `report_engine/document.py`'s `SignOff` data type). unverified 2026-12-06 beyond that grep.
The "last reviewed" line is not changed: only the state tables were refreshed, not every proposed item.

**Second pass, 6 December 2026: what exists per group** (code exists / reachable from the interface / test).
* **Template model and designer (RP-TPL-01 to 13): none.** `report_engine/` is 745 lines: a resolved-document model (`document.py`: Heading, Paragraph, Table, Image, PageBreak, TableOfContents, Prompt, Gap, ChartUnavailable, SignOff, Meta) and the Markdown and HTML writers. It holds a finished report, not a template: no template blocks, fields, conditionals, repeats, versions, status, preview, import or export. No designer screen: grep of `web/pgadmin/static/js` for report designer, report template finds nothing; the only report code in the front end is classification of project assets of the types `cdeadmin.project.report.print.v1` and `...pdf.v1` into Print and PDF folders (`workspace/project_navigator.py`, `projects/ProjectNavigatorModel.js`), which holds no template model. Mock-ups exist (`docs/en_US/design_assets/reporting/10-template-designer.html` to `19-template-library.html`).
* **Generating, editing and sign-off (RP-RPT): partial data types only.** `document.py` has `Prompt` (a field a person must supply), `Gap` (a gap shown as a gap), `SignOff` and `SignOffEntry`; no generator fills them from sources, there is no editor, no separation of generated and edited text, no sign-off flow and no recorded status. Test: `tools/tests/test_report_writers.py` covers the writers and the types; not reachable from the interface.
* **Formats (RP-FMT):** unchanged from the first pass: Markdown and HTML writers exist (code and test, no route); XLSX, ODS, CSV, PDF, JSON, SQL exist for result export only (`results/renderers.py`); DOCX, ODT and a PDF document layout: none.
* **Delivery (section 8):** exists as before (`report_delivery/service.py`: SMTP and S3 profiles; the scheduler delivers through them; `bi_jobs/delivery.py` for job alerts and subscriptions with the outward-effect switch). No folder target, no send-review step for narrative reports, no approved-recipient-domain setting for reports, no report permission codes: none found.
* **Triggers (RP-TRG): schedule only, and not for templates.** `report_scheduler/` has five-field cron schedules with delegated grants and occurrence states (`scheduled` to `delivered`, `outcome_unknown`; `service.py`, `models.py`), subject-agnostic. Event triggers for reports: **none**; the only event code is `bi_jobs/event_watcher.py`, which listens to Firebird `POST_EVENT` to refresh a cached datasource, not to start a report. No "incident resolved" event exists (the incident record is not built). On demand and data-condition: none.
* **Standard templates (RP-LIB): none.** No incident report, access review pack, asset register, estate summary or availability template; their data sources (incident record, Health Reporter reports) are not built either.

**Could not decide:** whether the report scheduler is reachable from an interface route (its registration was found only through `bi/embeds.py` and `bi/embed_scheduler.py`, for embed delivery, and a flag in `semantic_models/service.py`); the "last reviewed" line is unchanged because sections 11 to 13 were not read row by row.

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"report designer and export format setup, including automated reports."*
Boundary already agreed with Analytics (`docs/ANALYTICS_MODULE.md` AD-9): Analytics owns analysis content and its delivery; **Reporting owns report documents** (layout, pagination, export format templates) and reuses the delivery engine and the one result-export service.

## Phases 1 and 2 built, 6 December 2026

**What exists now (template model, store, routes, designer, preview).** Reporting has its own surface: the Reporting module opens on **Templates** (the list, New template, Import a template file) over **Home**, with the **Report Navigator** as its left drawer (templates with their status and version). Code: `web/pgadmin/cdeadmin/report_templates/` (`model.py`, `preview.py`, `store.py`, `routes.py`) and `web/pgadmin/static/js/cdeadmin_ui/modules/reporting/`.
* **Template model (RP-TPL-01 to 05, 08 to 10, RP-D21 to RP-D24, RP-D29, RP-D30).** `cdeadmin.report-template.v1`: typed blocks (heading, text with picked fields, table, chart, image, page break, sign-off, table of contents, prompted field, conditional, repeat), parameters, a style, a header and footer, a classification, and a small sample data set per template. A field is picked, never typed (a parameter, a report fact, the current group of a repeat, page numbers in a footer); a condition is one of three typed forms (rows exist, a value compares to a constant, a parameter equals a value) and a repeat goes one level deep and never inside a repeat; text that looks like SQL is refused; a chart needs alternative text; limits on blocks (200), parameters, columns, sample size and image size (256 KB). The host names the path that is wrong and never the value. A template file holds no credential and no SQL.
* **Store, status and versions (RP-TPL-11, RP-D18, RP-D19).** `reports.fdb` beside the design store (`CDEADMIN_REPORT_STORE_PATH` overrides): WIP, DRAFT, PENDING, APPROVED, one step at a time; approving needs the new permission **`report.template.approve`** and a person other than the last editor, and freezes that version's content; **editing an approved template starts the next version at WIP** and the approved content stays readable; a template in review is not edited; every change carries the revision read and a stale one is refused. Names are unique; a copy starts at WIP version 1 (RP-D13); delete is refused for approved and pending templates; every move is an event.
* **Permissions (RP-D8).** `report.template.edit` to design (create, change, copy, import, delete, DRAFT and PENDING moves) and `report.template.approve` to approve, both now in the permission catalogue and enforced by the routes (an Administrator holds both); reading, previewing and exporting need only the sign-in.
* **Preview (RP-TPL-12, RP-D20, RP-D29, RP-D30).** `POST /cdeadmin/reports/templates/preview` turns the template as it is now (saved or not) into the resolved document the existing Markdown and HTML writers render, with sample data (marked) or **real data from Project Manager asset types** the person may read. A source that cannot be read is a visible gap with its reason, a prompted field shows its guidance, a sensitive block is hidden unless included, a chart is the framed "Chart unavailable" note with its alternative text. The preview writes, sends and logs nothing; it is shown in a sandboxed frame.
* **Export and import (RP-TPL-13).** A template exports as `<name>.report-template.json` (current content or an approved version) and imports as a new WIP template, checked exactly as a saved one is.
* **Designer (RP-TPL-01, 04, 06, 10, 12).** Tabs Blocks (typed form per block, move, duplicate, remove, add inside a conditional or repeat), Parameters, Page (classification, style, header and footer bands), Sample data, Preview (sample or real data, parameters, include sensitive blocks, what was found: gaps, prompted fields, sensitive and needed-to-send counts).
* **Tests.** `tools/tests/test_report_templates.py` (36, model and preview, pure), `test_report_template_store.py` (11: real embedded Firebird file and the routes through a Flask app, run: pass), Jest `ReportTemplateModel.spec.js` (9) and `ReportDesigner.spec.jsx` (16).

## Phases 3 to 6 built, 6 December 2026

**What exists now (reports, writers, sources, sending, schedules, standard templates).** The Reporting module has the tabs **Templates** (with the five standard templates above the list), **Reports**, **Schedules** and **Home**; the Report Navigator lists templates, reports and Schedules. Code: `web/pgadmin/cdeadmin/report_templates/{generate,reports,sources,charts,send,schedules,standard,report_routes}.py`, `report_engine/{pdf,docx,odt,tables,_layout}.py`, `web/pgadmin/static/js/cdeadmin_ui/modules/reporting/{ReportsTab,ReportEditor,SignOffPanel,SendPanel,SchedulesTab,StandardTemplates,reportModel}.jsx|js`.
* **Generating and editing (RP-RPT, RP-D9, RP-D10, RP-D17).** A report is made from a template and parameters as the signed-in person, kept as ordered parts with the time of its data and each part's source. Each part is **Generated**, **Edited by you** or **Written by you** (bar, outline and the word). Regenerate keeps an edit when the generated text did not change, otherwise puts it to the person (keep mine, take new, show both); prompted answers are always kept; one part can be refreshed alone; written parts are anchored and can be added, moved and removed.
* **Review and sign-off (RP-D11, RP-D18, RP-D19).** WIP, DRAFT, PENDING, APPROVED; a pending report is not edited; editing an approved report starts the next version at WIP and clears approvals; approvers sign in order, asking for changes needs a note and returns to DRAFT, the author does not approve their own report unless the template's sign-off block allows it; approvers can be added per report; permission `report.signoff`.
* **Writers (RP-D1, RP-D2).** PDF (reportlab, embedded font, header and footer bands, "Page n of m", repeating table header, bookmarks), DOCX and ODT (our own zipped XML, real tables, header and footer with page fields, images with alt text), plus Markdown, HTML, XLSX (one sheet per table) and a CSV zip. Formula-looking text is written as text.
* **Data sources (RP-TPL-05, RP-D8).** Project Manager assets; Analytics displays through `display_table` (result policy applied, so numbers equal Analytics); the person's own activity journal; registered connections; principals of a server (Security Manager reading, with the gap stated for engines that have none). A table over an Analytics display and a chart block draw real data; a chart type not drawn is a visible "Chart unavailable" with its reason.
* **Sending (section 8, RP-D7, RP-D12, RP-D15, RP-D25, RP-D26, RP-D31).** `report.send` permission; outward e-mail and folder delivery are **off until the administrator switches them on** (`CDEADMIN_REPORT_EMAIL_ENABLED`, `CDEADMIN_REPORT_FOLDER_ENABLED`, `CDEADMIN_REPORT_FOLDER_ROOT`). A send is reviewed first (files with size and checksum, recipients, blocked recipients with the reason, sensitive parts, unfilled needed prompts, conflicts) and the send must carry the review's digest and a request key; a blocked recipient stops the send until the person removes it; recipients must be on the SMTP profile's approved list; the same key never sends twice; an unconfirmable result is `outcome_unknown`, never retried, with a Confirm action; folder files are named `<template>-<date>-v<n>.<ext>` and never overwritten; the log keeps addresses, file names and checksums, never the report text; the journal records the outcome. Recipient groups are named lists whose addresses are checked like any other.
* **Schedules and triggers (section 9, RP-D14, RP-D28).** Cron in the person's time zone, relative periods (last week, last month, yesterday, last 7 or 30 days) worked out when it runs, a missed run runs once marked late, a run is a **draft only** as the person who set it up; sending after sign-off needs the template marked `automatic_send`, `CDEADMIN_REPORT_AUTO_DELIVERY` on, and every approver's sign-off, and goes through the ordinary send; drafts a schedule made and nobody reviewed for 90 days are listed, never removed.
* **Standard templates (section 10, RP-D3, RP-D13, RP-D27).** Incident report, Access review and audit evidence, Asset register and expiries, Estate summary for management, Availability and health: read-only, copied to a template of the person's own that remembers the standard version and a hash of each block; the block-by-block update (`update-plan`, `apply-update`) tells which side changed and needs a choice for blocks both sides changed.
* **Tests.** `tools/tests/test_report_{generate,writers_paginated,charts,sources,send,schedules,standard,routes}.py` and `test_reports_store.py` (155 Python tests with the template tests, run: pass, 6 December 2026, real embedded Firebird stores, a fake SMTP server and real files); Jest `ReportScreens.spec.jsx` (the editor, marks, conflicts, sign-off, send review, schedules, standard templates) with the designer specs (44 pass).

**Not built, not proved, and deviations to decide.**
* **Real-world proof is missing.** DOCX and ODT are checked as well-formed packages in tests; nobody has opened them in Word or LibreOffice. E-mail is tested against a fake SMTP server, never a real one. No browser check of the new screens (the bundle rebuild waits for SBN), and ESLint does not run here. The scheduler thread starts with the application (not under tests) and has not been run in a live application.
* **Report charts are drawn by the server-side SBN renderer** (RP-TPL-07, owner decision 6 December 2026). The earlier PIL drawing is gone: `report_templates/display_ddn.py` writes the display as an SBN `data` block and chart view, `ddn_render/scene.py` lays it out (the engine Analytics uses) and `ddn_render/raster.py` paints the scene as a PNG with PIL alone (no SVG library or external tool). Every chart type of `CHART_PROFILE_MAP` is drawn; a single number (`metric`, `kpi`, `number`) is a one-row table, a gauge needs a value of 0 to 100 (or up to the display goal). A display the renderer refuses (an error diagnostic, or only its message in place of the chart) shows the "Chart unavailable" note with the renderer's reason. SBN's chart views carry no per-display colour, axis range, value labels, number format or x axis title, so reports use SBN's palette and axes; the picture includes the SBN view frame and title. Not drawn faithfully by the rasteriser: element `opacity` is applied to fill and stroke separately, joins are always round, and text is laid out by FreeType rather than by SBN's width model.
* **A section whose source cannot be read shows a visible gap** with the reason (no access, no such incident, a source the application cannot reach). Since 28 December 2026 every source named by the standard templates exists.
* **Update flow of a standard template** has routes, a model, a screen (a banner above the designer with a block-by-block choice) and tests against a simulated newer version; the standard templates reached a real version 2 on 28 December 2026 (see the data sources bullet), and a version 1 copy is offered it, but nobody has yet taken that update in the application.
* **Schedule screen** creates draft schedules, and, when the server switch is on, send-after-sign-off schedules with their delivery settings (channel, formats, recipients or folder); the template must also be marked for automatic sending.
* **Approved recipients (RP-D7, RP-D12).** `report.recipients.approve` lets an administrator approve a domain or an address, kept beside the mail profile's own list; both lists are checked at every review. Screen: Schedules, Approved recipients.
* **Send-log retention.** The application's scheduler thread removes send-log rows older than a year once a day; sent reports are kept.
* **Git storage of templates (RP-TPL-13).** Save a template to a local managed repository (one file per template id), list its commits and bring one back as a new work-in-progress template; nothing is pushed or pulled from here. Code: `templates_git.py`, panel above the designer.
* **Named approvers** are checked against the application's user list where one exists; in the single-user release any local name is signed by whoever holds the permission, recorded under who they are.
* **Health Reporter source (28 December 2026, RP-TPL-05, RP-LIB).** A table block can read `{kind: health, report: availability|alerts, days: 1 to 366}`: the same code as the Health Reporter's own reports (`health_reporter/reports.py`), through `sources.health_adapter` (`report_routes.sources` wires it). Availability is one row per monitored object (percentage of known time, problem, scheduled-downtime and unknown minutes; **time with no known state is shown apart and an object never checked has no percentage, it is not called up**); alerts are the hard state changes and flapping, newest first. The designer offers both for 7, 30 and 90 days. The *Availability and health* standard template now fills its Availability and Alert history sections from it (last 30 days, the whole estate: a host or service filter is not applied yet, and `subject` is not used by these two tables); its Trends section stays a visible gap. Tests: `test_health_status.py::test_a_report_reads_health_reporter_availability_and_alerts_through_the_health_source`, Jest `ReportTemplateModel.spec.js`. Not seen in the running app.
* **Data sources closed (28 December 2026, RP-TPL-05, RP-LIB, RP-D28).** Code `report_templates/sources.py` (`incidents_adapter`, `backup_adapter`, health trends), `workbook_import.py`, `work_store/incidents.py`; tests `tools/tests/test_report_pm_sources.py`, `test_health_status.py` (trends), `test_report_routes.py`.
  * **Incidents** `{kind: incidents, report: list|causes|timeline}`: the person's own incidents with the response times (`list`), counts by cause with the mean and longest time to resolve (`causes`), and one incident's timeline (`timeline`, which names the template parameter that holds the incident). The timeline also carries the entries of the person's activity journal that they shared with that incident, never statement text. An incident that is not the person's is a visible gap, not an error.
  * **`incident_resolved` is raised** when an incident is resolved (`work_store/incidents.py` calls the report schedules' `emit` through the application). Every enabled trigger whose filters match makes a **draft** for the incident's owner, with the resolved incident's identifier as the `incident` parameter; nothing is sent. A trigger that fails is reported beside the resolution and never undoes it.
  * **Backup proof** `{kind: backup, report: latest|records}`: `latest` has one row for each of the person's servers with the newest backup and restore test and says **not recorded** where nothing is written down (never "ok"; an unknown result stays unknown); `records` lists them over a period, marking those made elsewhere as not verified.
  * **Health Reporter trends** `{kind: health, report: trends, days}`: one row for each monitored object and day (availability, scheduled downtime, unknown time), at most 90 days.
  * **Imported spreadsheets** `imports` of a template and `{kind: imported, name}`: a sheet of an XLSX or ODS, read by the host (values only, a formula's stored value, never its calculation), frozen in the template with the file name, sheet and time. The file is not kept and is not read again. A sheet over 2,000 rows or 30 columns is refused, never cut short. The designer's Sample data tab has the import (file, sheet, name, first rows).
  * **The standard templates are version 2**: Incident report (timeline), Access review and Estate summary (backup proof), Estate summary (incidents and causes) and Availability and health (trends) read these sources instead of showing a written-in gap. A copy made from version 1 is offered the block-by-block update, so version 2 is the first real run of that flow (its tests still use a simulated version 3).
* **Still not built:** row, column and domain security, which waits for SBsql; starting incidents automatically from an acknowledged alert (Project Manager); spreadsheet re-import that updates a set in place (import again and replace); a spreadsheet read from a path or a shared location.

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| RP-D1 | **Document templates** for Alpha 0.4: narrative documents built from blocks (headings, text with fields, tables, charts, images, page breaks, sign-off, headers and footers). A pixel-perfect banded designer is not in 0.4. |
| RP-D2 | **Output formats:** PDF, Word (DOCX), OpenDocument text (ODT), Markdown, HTML, and spreadsheet data (XLSX, ODS, CSV). |
| RP-D3 | **Standard templates shipped with 0.4:** incident report (decided in `docs/PROJECT_MANAGER.md`), access review and audit evidence pack, asset register and expiries, estate summary for management, availability and health. |
| RP-D4 | **Sign-off is optional per template.** Every generated narrative report is reviewed and sent as a separate step; a template may also require sign-off by named people, recorded with the report, using WIP, DRAFT, PENDING, APPROVED. |
| RP-D5 | **Triggers in 0.4:** on demand, on a schedule, and on an event (for example an incident resolved). A data-condition trigger ("an asset expires within 30 days") comes after 0.4. |
| RP-D6 | **Delivery in 0.4:** e-mail and save to a folder. Object storage and printing are not offered in the report interface in 0.4. |
| RP-D7 | **Sensitivity:** template blocks can be flagged sensitive; the send step shows exactly what is included and who receives it; an administrator sets the approved recipient domains; every send is logged. |
| RP-D8 | **Permissions:** a specific permission is needed to create or change a template. Anyone may generate a report from a template, but only with data they may already see. Sending needs its own permission. |

## 2. Principles

1. **Generated and edited stay separate.** The text Studio generates and the text a person adds are kept apart, so regenerating never loses an edit and the report shows what was generated and what was written.
2. **Every filled line has a source.** A field filled from data shows where it came from; a gap is shown as a gap, never filled with a guess.
3. **Nothing leaves by itself.** Generating is not sending. Sending is a reviewed act with its own permission, and outward delivery stays switched off until an administrator enables it (existing rule).
4. **Outcome unknown is a state.** If a send may have gone but cannot be confirmed, it is recorded as *outcome unknown* and never retried automatically (existing delivery rule).
5. **Credentials and secrets never appear in a template, a report or a log.**
6. **One export service.** Tables and charts reuse the existing result-export service so the numbers equal what Analytics and the grids show.
7. **A report text is single-language,** as job text is (`docs/ANALYTICS_JOB_MODEL.md`); numbers, dates and currency follow the user's locale (AD-12). The designer interface is localised like the rest of Studio.
8. **Descriptor-driven, design-system-only, plain language** (existing UI rules). No raw template text as a control; the designer is graphical.

## 3. What exists today, and what is missing

| Piece | Today | Where |
| --- | --- | --- |
| Result export: CSV, XLSX, ODS, PDF, JSON, SQL | Built | `cdeadmin/results/renderers.py` |
| Delivery: authenticated SMTP and S3-compatible storage, idempotency key, durable occurrence record, no automatic retry, *outcome unknown* | Built | `cdeadmin/report_delivery/service.py`, `docs/en_US/report_delivery.rst` |
| Scheduler with a worker and delegated credentials | Built | `cdeadmin/report_scheduler/` |
| Analytics delivery: job-keyed alerts and subscriptions, signed embeds, publication (switched off by default) | Built | `cdeadmin/bi_jobs/` |
| **Document template model and designer** | **Gap** | |
| **Document model and Markdown and HTML writers** | Built; tested; **not reachable from the interface** (no route, menu or caller outside the tests) | `cdeadmin/report_engine/` (`document.py`, `markdown.py`, `html.py`); `tools/tests/test_report_writers.py` |
| **Document writers for DOCX and ODT, and the PDF document layout** | **Gap** | No writer in `report_engine/`; only data-table PDF export (`results/renderers.py`) exists |
| **Generated-versus-edited editor, review and sign-off record** | **Gap** | |
| **Event triggers** (an incident resolved) | **Gap** | Depends on the incident record |
| **Folder delivery and the recipient allow-list** | **Gap** | Delivery profiles exist for SMTP and S3 only |

## 4. Structure of the module

* **Left drawer: the Report Navigator.** Templates (standard and own), reports (drafts, awaiting sign-off, sent), schedules, and delivery profiles.
* **Surfaces** (sub-tabs of one module):
  1. **Templates:** the document template designer.
  2. **Reports:** generate, edit, review, sign off and send.
  3. **Schedules and triggers.**
  4. **Delivery:** profiles, approved recipients, the send log.
* **Right drawer:** properties of the selected template or report, its sources, and its history.

## 5. The template (RP-TPL)

| ID | Capability | Note |
| --- | --- | --- |
| RP-TPL-01 | A template is an ordered list of **blocks**: heading, rich text with fields, table, chart, image, page break, sign-off, table of contents | Blocks are typed forms; fields are picked, not typed as code |
| RP-TPL-02 | **Header and footer** with page numbers, report name, date, classification | |
| RP-TPL-03 | **Styles:** fonts, sizes, colours, spacing, set once and used by blocks | Organisation style set can be shared |
| RP-TPL-04 | **Parameters:** period, host or database group, asset type, person; asked for when generating and used by data blocks | |
| RP-TPL-05 | **Data sources:** Analytics datasources and displays, Project Manager records (assets, incidents, items), Health Reporter results, Security Manager reports, and a connection's catalogue facts | Each block names its source; permissions apply to the person generating |
| RP-TPL-06 | **Table blocks** with columns, sort, grouping, totals, number formats | Use the shared grid and format settings |
| RP-TPL-07 | **Chart blocks** that embed an Analytics display | The same SBN drawing as in Analytics (server-side scene, rasterised to PNG) |
| RP-TPL-08 | **Prompted fields**: text a person must supply (impact, cause, resolution), with guidance | Appear as empty, marked fields in the draft |
| RP-TPL-09 | **Conditional blocks and repeats** (a section per host, shown only if there are problems) | Typed conditions, not code |
| RP-TPL-10 | **Sensitive flag** on any block (RP-D7) | Shown in the designer and in the send preview |
| RP-TPL-11 | **Versions and status** (WIP, DRAFT, PENDING, APPROVED) for templates | A sent report records the template version it used |
| RP-TPL-12 | **Preview** with sample or real data | |
| RP-TPL-13 | Templates are **project assets**, can be kept in Git, and exported and imported as files | Storage format to be decided (section 11) |

## 6. Generating and editing a report (RP-RPT)

* **Generate** runs the template's data blocks with the chosen parameters, as the signed-in person, and produces a **draft**.
* **Edit** is a document editor over the draft. Generated parts are marked; the person can edit around them, fill prompted fields, add text and reorder blocks that allow it.
* **Regenerate** refreshes the generated parts and keeps the person's edits; a conflict is shown, not overwritten.
* **Review** shows what will be sent: the final document, the sensitive blocks, the recipients and the format.
* **Sign-off** (when the template requires it): named people approve in order; each approval is recorded with person, time and the exact version approved. A signed report is frozen; a change creates a new version.
* **Send** is a separate step with its own permission (section 8).
* **Keep.** Every sent report is stored with its template version, parameters, data time, sources, recipients, and the delivery outcome.

## 7. Formats (RP-FMT, RP-D2)

| Format | Use | State |
| --- | --- | --- |
| PDF | Sending and filing | Data tables exist (`export_pdf`); the document layout is new |
| Word (DOCX) | Editable outside Studio | New |
| OpenDocument text (ODT) | Editable outside Studio | New |
| Markdown | Git, tickets, wiki, e-mail body | **Writer built** (`report_engine/markdown.py`); the template and editor that feed it are new |
| HTML | E-mail body, web | **Writer built** (`report_engine/html.py`); same note |
| XLSX, ODS, CSV | The numbers of the report's tables | Exist |

Charts are included as images in the document formats. Tables remain real tables in DOCX, ODT, HTML and Markdown.
New writers should be built on small, licence-compatible code; see section 11.

## 8. Delivery, sensitivity and permissions

* **Delivery in 0.4:** e-mail through the existing authenticated SMTP profile, and save to a chosen folder. The delivery engine's object-storage support stays in the engine but is not offered in the report interface in 0.4.
* **Approved recipients.** An administrator sets the approved recipient addresses or domains. A send to anyone else is blocked, with the reason shown.
* **The send preview** lists every sensitive block included and every recipient. The send is logged with who, when, what and to whom.
* **Permissions:** `report.template.edit` to design; generate needs only the data access the person already has; `report.send` to send; `report.signoff` to approve when named. An approver cannot approve what they generated if the template forbids it.
* **No secrets** in a report: credentials never appear, resource values are redacted, and SQL text is included only where the template deliberately includes it.
* Row, column and domain security still waits for SBsql (`AGENTS.md`).

## 9. Triggers and schedules (RP-TRG, RP-D5)

| Trigger | Behaviour |
| --- | --- |
| On demand | A person picks a template and parameters and generates a draft |
| On a schedule | Daily, weekly, monthly through the existing scheduler. The template says whether the result is only a draft awaiting review or is sent after sign-off |
| On an event | An event starts generation of a draft for the right person. First event: **an incident resolved** (`docs/PROJECT_MANAGER.md`); others follow (alert fired, access review due) |
| On a data condition | After Alpha 0.4 |

A scheduled or event-triggered report **never sends on its own** unless the template is marked for automatic sending, an administrator has enabled automatic outward delivery, and any required sign-off is recorded.

## 10. The standard templates (RP-LIB, RP-D3)

| Template | Data from | Depends on |
| --- | --- | --- |
| **Incident report** | The incident record and timeline, with prompted fields for impact, cause, root cause, resolution, follow-ups | Project Manager (`PM-INC`, `PM-REP`); the activity journal |
| **Access review and audit evidence pack** | Principals, roles and grants; the activity journal; change receipts; backup proof; sign-off block | Security Manager (`DM-SEC-01`, `PM-SYS-03`); not for SQLite and DuckDB, which have no principals, and the report says so |
| **Asset register and expiries** | The asset registry, renewals and expiries | Project Manager (`PM-AST`) |
| **Estate summary for management** | Databases and versions, support dates, backup proof, open incidents, recurring causes | `PM-SYS-01`, `PM-SYS-02`, `PM-SUP-03` |
| **Availability and health** | Availability, alert history, trends, and notifications for a host, service or group | Health Reporter reports (`HR-NAG-REP`) |

## 11. Edges and open decisions

**Edges.**
* **Analytics:** chart blocks embed Analytics displays; report data blocks use Analytics datasources; schedules and delivery share the engine. Reporting adds documents and does not duplicate dashboards.
* **Project Manager:** incident, asset and item records are data; the incident event triggers a draft; reports can be attached to an incident and linked from a ticket by reference.
* **Health Reporter:** monitoring reports are Analytics displays; Reporting embeds them.
* **Data & Engine Manager and Security Manager:** catalogue facts and access data.
* **User dashboard:** reports awaiting review or sign-off, and schedules, as tiles and attention items.
* **Master:** later, shared templates and organisation-wide styles.

**Decisions answered, 2026-12-03.**
1. **DOCX and ODT writers:** our own small writers (zipped XML) for the features templates need; no new dependency.
2. **Template file format** for Git: our own documented text format with a schema. It is not SBN.
3. **Signature:** a recorded approval (person, time, version) in 0.4; a cryptographic signature on the file later.
4. **Accessible (tagged) PDF:** later.
5. **Retention:** sent reports 2 years, the send log 1 year, each configurable.
6. **Recipient lists:** named groups, with an optional link to Project Manager contacts.
7. **Time zones:** a schedule stores its zone (default the user's); "last week" means the previous calendar week in that zone.
8. **Maximum report size:** 50 MB by default, with a clear refusal past it.
9. **Object storage and print:** after 0.4.

## 11b. Decisions from the screen review, 3 December 2026

Owner answers on the working screens (`docs/UI_REPORTING_SCREENS.md`):

* **RP-D9 Generated and edited text** are marked by a bar, an outline and a word on each part ("Generated", "Edited by you"), never by colour alone; fields waiting for a person show as dashed amber boxes and gaps as dotted grey. The unit of marking is the block part: a paragraph, a table row or a field.
* **RP-D10 Regenerate keeps the person's edits.** A banner counts what would change and names conflicts; for each conflict the person chooses *keep mine*, *take new* or *show both*. Nothing is overwritten.
* **RP-D11 Sign-off is in order.** Each approval records the person, the time and the exact version; the person who generated a report cannot approve it when the template says so.
* **RP-D12 The send preview is a dialog,** not a step that sends. It shows exactly what goes to whom; a recipient who is not approved is blocked with the reason; only an administrator can approve a domain.
* **RP-D13 Standard templates are read-only.** A copy starts at WIP and has its own life; an option notifies the owner of the copy when the standard template changes.
* **RP-D14 Scheduled and event-triggered runs produce drafts only.** The "send after sign-off" choice is shown disabled, with its reason, while automatic outward delivery is off.
* **RP-D15 A send with an unknown result** is logged as *outcome unknown* with a Confirm action and is never retried automatically.
* **RP-D16 Drawers:** the library drawer's filters change with the screen (templates, drafts, awaiting sign-off, scheduled, sent); the right drawer is the selected block's properties on the designer and the sources on the editor.

## 11c. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

* **RP-D17 "As of".** A report has **one data time**, taken when generation starts and printed in the header. A block can be **refreshed alone**; it then carries its own "as of" and the report is flagged **mixed**. A report in review **never refreshes by itself**; newer data is offered as a **new draft version**. (GAP-RP-02)
* **RP-D18 Sign-off details.** Approvers are **named per template** and can be **added per report**. An approver can **Approve** or **Ask for changes** (with a note, returning the report to DRAFT). **No delegation in 0.4.** Any edit after approval **clears the approvals** and starts the next version at WIP. **Approving a template** needs its own permission, held by administrators by default (`report.template.approve`). (GAP-RP-04)
* **RP-D19 Versions.** A template and a report each have an **integer version**, raised at each approval. An approved version is **frozen**; editing it starts the next version at WIP. The list shows number, status and date. (GAP-RP-05)

## 11d. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **RP-D20 No access to a source** (GAP-RP-03). A block whose source the person cannot see shows "No access to this data" as a visible gap (dotted grey, RP-D9), never hidden, and the send preview lists every such gap.
* **RP-D21 Header and footer** (GAP-RP-06). Fields: report title, template name and version, generated time, data "as of", page n of m, author name and classification; classification uses the default sensitivity list (Public, Internal, Confidential, Restricted, Personal); a different first page is an option, off by default.
* **RP-D22 Styles** (GAP-RP-07). The organisation style set is one named style set that is copied between templates and travels in the template file; each format names a sans-serif and a serif family and falls back to the reader's default.
* **RP-D23 Conditions and repeats** (GAP-RP-08). Conditions are typed: rows exist in a source, a value compares to a constant (equals, not equals, less, greater, contains) and a parameter equals a value, with no free expressions; a repeat groups by one column of a source, one level deep.
* **RP-D24 Prompted fields** (GAP-RP-09). "Needed to send" is a per-field setting, off by default; guidance text of the standard templates is localised with the interface locales, and a user template's guidance is in the template's own language.
* **RP-D25 Recipients** (GAP-RP-10). To, Cc and Bcc; subject and body are template text with fields; PDF, DOCX and ODT are attached by default and Markdown and HTML go in the body; a template can hold default recipients; a named group holds addresses and may link Project Manager contacts by reference.
* **RP-D26 Folder delivery** (GAP-RP-11). The folder is on the machine that runs Studio; files are named "<template>-<date>-v<n>.<ext>" and never overwritten (a number is added); writing needs the send permission and operating-system write access; the delivery is an outward switch that is off by default (F13).
* **RP-D27 Standard template updates** (GAP-RP-12). A copy shows "newer standard version available" (the notify option of RP-D13) and opens a block-by-block difference where the person picks keep mine, take new or show both, as for regenerate (RP-D10); nothing merges automatically.
* **RP-D28 Event triggers** (GAP-RP-13). Filters are severity, project, and connection or asset; the "right person" is the incident owner, else the project owner, else the user who set up the trigger; a missed schedule runs once at start-up marked "late"; unreviewed drafts are kept 90 days then listed for the person to delete, never removed automatically.
* **RP-D29 Preview** (GAP-RP-14). A real-data preview is not logged (only sends are); each template carries a small sample data set marked "sample".
* **RP-D30 Charts in documents** (GAP-RP-15). A chart block has a width as a share of the page (default full width) with a fixed aspect, a required alternative text, and shows a framed "Chart unavailable: <reason>" with that text when its display cannot be drawn.
* **RP-D31 A blocked send** (GAP-RP-16). A blocked send can go to the remaining approved recipients only after the person removes the blocked ones in the dialog by an explicit choice; nothing is sent partly without that choice.

## 12. Acceptance (proposed, Alpha 0.4)

1. A person with the design permission builds a template from blocks without typing code, previews it with real data, and saves it as a project asset.
2. The five standard templates generate from real data in the demo estate and each filled line names its source.
3. Each report exports to PDF, DOCX, ODT, Markdown and HTML, and opens correctly in an independent viewer of each format (the DOCX in a word processor, the ODT in an open-source one).
4. Regenerating keeps a person's edits; a conflict is shown.
5. A template requiring sign-off cannot be sent until every named person has approved the exact version.
6. A send to an unapproved recipient is blocked; the preview lists the sensitive blocks; a failed or unconfirmed send is recorded and not retried.
7. A resolved incident produces its draft report for the responder and sends nothing.
8. No secret or SQL text (unless deliberately included) appears in any report or log.
9. Plain language everywhere; interface installed on entry and removed on exit; fifteen locales without a restart.

## 13. Implementation plan (proposed)

Each phase is reviewed by the owner before the next.

1. **Foundations and decisions:** settle section 11; the module shell and the report store.
2. **Template model and designer:** blocks, fields, parameters, styles, header and footer, preview.
3. **Generation and writers:** data blocks, PDF layout, then DOCX, ODT, Markdown and HTML; table and chart blocks over the shared export service.
4. **Edit, review and send:** the generated-versus-edited editor, sensitive flags, the send preview, approved recipients, e-mail and folder delivery, the send log.
5. **Sign-off, schedules and events:** the sign-off workflow; scheduled reports; the incident-resolved trigger.
6. **Standard templates** in the order: incident, access review and evidence pack, asset register, estate summary, availability and health.
7. **Acceptance** (section 12). After Alpha 0.4: data-condition triggers, object storage and printing, shared templates through the master.

## Composed icons for the planned bars, 27 December 2026

Every control name on the planned tabbed icon bars (the visual specification) now has an icon: 963 were composed from recipes
(`web/pgadmin/static/js/cdeadmin_ui/icons/tibComposedRecipes.js`) by `tibComposedIcons.js` as a motif, an optional badge and, only
where two icons would otherwise match, a short text tag. They are a first draft for a designer to refine: replace a recipe, or add
a hand-drawn spec with the same key to `tibThreeToneCatalog.jsx`, which always wins. `TibComposedIcons.spec.js` checks that every
recipe is valid, that no two look alike and that the catalog exposes them.

## Visual specification (27 December 2026)

Every work area of Reporting, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/reporting.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `reporting.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.
