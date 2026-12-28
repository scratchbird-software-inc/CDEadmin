# Project Manager: work areas, icon bars and dialogs

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Project Manager** (navigator: Work Navigator). The written requirements are in `docs/PROJECT_MANAGER.md` and stay the contract: a control tagged `PM-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/PROJECT_MANAGER.md sections 5 to 8; benchmarks: MS Project, Jira, Asana, Smartsheet, ServiceNow.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Work items](#project-manager-work-items) | The local work list, with links to tickets and database objects. | 6 | 71 | 26 | 4 / 0 |
| [Plan](#project-manager-plan) | Roadmap, calendar of windows and renewals, and the on-call rota. | 5 | 50 | 22 | 2 / 0 |
| [Assets](#project-manager-assets) | The asset registry that replaces the spreadsheet. | 5 | 58 | 13 | 5 / 0 |
| [Import assets](#project-manager-import-assets) | Bringing a spreadsheet in, with a column map and a report of rows not imported. | 4 | 29 | 7 | 1 / 0 |
| [Rotations and escalation](#project-manager-rotations-and-escalation) | Under the Support tab: who is on by tier, the rotations with the next four weeks, overrides and swaps, and the escalation policies; under an open incident a Record escalation button. Built 28 December 2026; none of it is on the icon bar yet. | 1 | 6 | 0 | 0 / 0 |
| [Schedules](#project-manager-schedules) | A Schedules tab: the chores that run every so often (remind of expiring assets, check database assets, read a people source), with next and last run, Run now, Switch off and Remove. Built 28 December 2026. | 1 | 5 | 0 | 0 / 0 |
| [Database state](#project-manager-database-state) | A Connection block in the asset details: the linked connection, its live state, Check now, Unlink and Link to a connection. Built 28 December 2026; Start several and a Stop are not on the icon bar yet. | 1 | 4 | 0 | 0 / 0 |
| [Sharing](#project-manager-sharing) | A Shared with block under an incident (and later under other records): who it is shared with and at what level, a form to share with a team, a user or everyone, and Stop on each share. Built 28 December 2026; there is no icon-bar control for it yet. | 1 | 2 | 0 | 0 / 0 |
| [People and teams](#project-manager-people-and-teams) | The directory of people, teams and groups and the management tree. Built 28 December 2026 as a People tab: Add person, Add team, Add source and Refresh are on the icon bar; sources are planned before they are applied. | 2 | 12 | 0 | 0 / 0 |
| [Incident](#project-manager-incident) | A live incident with its timeline. Built 28 December 2026 as an Incidents tab (list, start, move through the four states, cause, notes, timeline and response times; resolving starts the matching report triggers) and, from the incident gaps work, its own tab on the icon bar: Start incident, Add note, Add earlier activity, Add follow-up, Draft report and Refresh are built; an incident also lists its linked runbooks, your activity in its window and its follow-up actions, and an acknowledged alert starts one. The rest of the controls below are the planned bar; Responders and Page on call cannot be built before the master (PM-D6). | 4 | 32 | 10 | 2 / 0 |
| [Incident report](#project-manager-incident-report) | The generated incident report, sent only when a person chooses. | 4 | 27 | 7 | 0 / 0 |
| [Runbook](#project-manager-runbook) | Step-by-step procedures linked to alerts and assets. | 4 | 30 | 12 | 0 / 0 |
| [Systems checks](#project-manager-systems-checks) | Version currency, backup proof, access review and capacity. | 5 | 31 | 11 | 2 / 0 |
| [Handover log](#project-manager-handover-log) | The shift log for the incoming on-call person. Built 28 December 2026 on the Support tab with the on-call rota, the linked runbooks and the work items (Add shift, Write handover, Link runbook, Add work item, Refresh); the rest of the controls below are the planned bar. | 3 | 19 | 7 | 1 / 0 |

## <a id="project-manager-work-items"></a>Work items

The local work list, with links to tickets and database objects.

**State (audit of 2026-12-28): Partly built.** Work items are a small list inside the Support tab, not a Work items surface with the listed tabs. Nothing seen running in a browser.

Works now: New item (Add work item, title/assignee/due, Support tab); Set status (done checkbox only); Link ticket (paste issue URL); Open in tracker (link); Remove link (Unlink); Refresh tickets; Stale marker.

Specified but not built: Edit, Duplicate, Delete item (route exists, no client/UI); Set owner/due date after creation; Labels/Type/Priority controls; Add link to a target (server supports link_kind/link_id; form has none); Depends/Blocked by on work items (dependencies exist on plan items only); Comment, Photo; View tab: Board, Timeline, Linked board, Search, Saved filters, Group, Sort, Columns, Custom fields; Plan/Time/Bulk tabs; Connect tracker with credentials/Test/Projects/Boards/Search issues/Refresh interval (links are by pasted URL, read-only).

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-work-items.html` of the visual specification.

### Tabbed icon bar

**Work**

* Item: New item `PM-WI-01`, Edit, Duplicate, Delete, Set status `PM-WI-01`, Set owner, Set due date
* Labels: Labels, Type, Priority **[NEW]**
* Links: Add link `PM-WI-02`, Link ticket `PM-LINK`, Open target, Open in tracker, Remove link
* Depends: Add dependency **[NEW]**, Blocked by **[NEW]**, Remove dependency **[NEW]**
* Attach (shared section *Attach*): Attach file `PM-AST-10`, Photo, Comment **[NEW]**

**View**

* Presentation: List, Calendar `PM-WI-03`, Board **[NEW]**, Timeline **[NEW]**, Gantt chart **[NEW]**, Linked board `PM-WI-03`
* Find (shared section *Find*): Search, Saved filters, Save filter, Clear filters
* Arrange (shared section *Arrange*): Group, Sort, Columns, Density **[NEW]**
* Fields: Custom fields **[NEW]**, Status set `PM-WI-01`

**Plan**

* Milestones: New milestone `PM-WI-04`, Edit, Delete
* Items: Assign items, Remove from milestone, Progress
* Schedule (shared section *Schedule*): Start and end dates **[NEW]**, Estimate **[NEW]**, Baseline **[NEW]**, Critical path **[NEW]**

**Time**

* Track: Start timer **[NEW]**, Log time **[NEW]**, Timesheet **[NEW]**
* Reports: Burndown **[NEW]**, Burnup **[NEW]**, Workload `PM-WI-06`, Velocity **[NEW]**

**Bulk**

* Edit: Bulk edit **[NEW]**, Move **[NEW]**, Archive **[NEW]**
* Exchange: Import CSV **[NEW]**, Import from tracker **[NEW]**, Export CSV, Export MS Project file **[NEW]**

**Trackers**

* Connect: Connect tracker `PM-LINK`, Test, Remove
* Read: Projects, Boards, Search issues, Refresh tickets, Refresh interval
* Snapshot: Stale marker, Open in tracker

### Proposed additions awaiting an owner decision (26)

* Priority (Work / Labels)
* Add dependency (Work / Depends)
* Blocked by (Work / Depends)
* Remove dependency (Work / Depends)
* Comment (Work / Attach)
* Board (View / Presentation)
* Timeline (View / Presentation)
* Gantt chart (View / Presentation)
* Density (View / Arrange)
* Custom fields (View / Fields)
* Start and end dates (Plan / Schedule)
* Estimate (Plan / Schedule)
* Baseline (Plan / Schedule)
* Critical path (Plan / Schedule)
* Start timer (Time / Track)
* Log time (Time / Track)
* Timesheet (Time / Track)
* Burndown (Time / Reports)
* Burnup (Time / Reports)
* Velocity (Time / Reports)
* Bulk edit (Bulk / Edit)
* Move (Bulk / Edit)
* Archive (Bulk / Edit)
* Import CSV (Bulk / Exchange)
* Import from tracker (Bulk / Exchange)
* Export MS Project file (Bulk / Exchange)

### Dialogs opened from here

* **New work item** (Simple input; partly built; Inline form: title, assignee, due only; no Type/Priority/Labels.). Fields: Title; Type; Priority; Owner; Due date; Labels. Buttons: Cancel, Create.
* **Link ticket** (Simple input; partly built; Inline form with pasted URL; no ticket search or preview.). Fields: Tracker; Ticket search; Preview. Buttons: Cancel, Link.
* **Connect tracker** (Wizard; planned; Trackers read by URL on declared hosts; no connect wizard, credentials or test.). Fields: Tracker kind; Address; Credentials; Projects; Refresh interval. Buttons: Test, Cancel, Connect.
* **Delete work item** (Destructive action; planned; Route exists; no client method or control.). Fields: Item; Linked tickets; Consequence. Buttons: Cancel, Delete.

## <a id="project-manager-plan"></a>Plan

Roadmap, calendar of windows and renewals, and the on-call rota.

**State (audit of 2026-12-28): Partly built.** Spec Plan area mixes the Plan tab and the Support tab (rotations, handover live under Support).

Works now: Add to plan (icon bar and panel); Dependencies add/remove; Gantt/roadmap/calendar/workload views; Handover log (Support tab); Milestone, Window, Release (kinds in Add to plan); Refresh; Roadmap, Gantt, Calendar, Workload views (DDN); Rotation, Override, Swap, Tier (RotationsPanel, in Support tab); Tasks, milestones, releases, windows, dependencies.

Specified but not built: Renewal date and Holiday kinds; Recurring window/Copy plan templates; Range tab: Today, Zoom, Step, Go to; Edit tab: Indent, Link tasks, Fixed date, Lag, Slack; Layers, Baseline, Actual vs plan; Export image/calendar file/PDF; Reminders/Notify on call; Edit item in place (client updatePlanItem unused).

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-plan.html` of the visual specification.

### Tabbed icon bar

**Create**

* Plan: Milestone `PM-WI-04`, Window `PM-SCH-01`, Release `PM-WI-05`, Renewal date, Holiday **[NEW]**
* On call: Rotation `PM-SCH-02`, Override, Swap, Tier **[NEW]**, Handover log `PM-SUP-02`
* Templates: Recurring window **[NEW]**, Copy plan **[NEW]**

**Show**

* Views: Roadmap `PM-WI-05`, Gantt chart **[NEW]**, Calendar `PM-SCH-01`, Milestones, Renewals, On call, Resource view **[NEW]**
* Layers: Windows, Releases, Items, Renewals, Dependencies **[NEW]**
* Compare (shared section *Compare*): Baseline **[NEW]**, Actual vs plan **[NEW]**

**Range**

* Range: Today, Zoom in, Zoom out, Fit
* Step: Day **[NEW]**, Week, Month, Quarter, Year **[NEW]**
* Go to: Date **[NEW]**, Next event **[NEW]**

**Edit**

* Arrange (shared section *Arrange*): Indent **[NEW]**, Outdent **[NEW]**, Link tasks **[NEW]**, Unlink **[NEW]**
* Constraints: Fixed date **[NEW]**, Lag **[NEW]**, Slack **[NEW]**

**Share**

* Export (shared section *Export*): Export image, Export calendar file, Export PDF **[NEW]**
* Remind: Reminders `PM-AST-08`, Attention feed, Notify on call **[NEW]**

### Proposed additions awaiting an owner decision (22)

* Holiday (Create / Plan)
* Tier (Create / On call)
* Recurring window (Create / Templates)
* Copy plan (Create / Templates)
* Gantt chart (Show / Views)
* Resource view (Show / Views)
* Dependencies (Show / Layers)
* Baseline (Show / Compare)
* Actual vs plan (Show / Compare)
* Day (Range / Step)
* Year (Range / Step)
* Date (Range / Go to)
* Next event (Range / Go to)
* Indent (Edit / Arrange)
* Outdent (Edit / Arrange)
* Link tasks (Edit / Arrange)
* Unlink (Edit / Arrange)
* Fixed date (Edit / Constraints)
* Lag (Edit / Constraints)
* Slack (Edit / Constraints)
* Export PDF (Share / Export)
* Notify on call (Share / Remind)

### Dialogs opened from here

* **New window or milestone** (Simple input; partly built; Inline form; no Repeat or Applies to.). Fields: Kind; Title; Start; End; Repeat; Applies to. Buttons: Cancel, Create.
* **On-call rotation** (Simple input; partly built; Inline forms for rotation, override and swap; tiers via tier field. Not a dialog.). Fields: People in order; Length; Overrides; Tiers. Buttons: Cancel, Save.

## <a id="project-manager-assets"></a>Assets

The asset registry that replaces the spreadsheet.

**State (audit of 2026-12-28): Partly built.** Disabled Paste/Fill/History/Edit types buttons are not built controls; the underlying cell paste and fill do work through the grid.

Works now: New asset (name only, then edit in cell); Delete (reversible); Types listed as chips; Paste (Ctrl+V on cell) and Fill down; Bulk change (previewed); Sort/Filter/Group/Frozen columns; Saved views (browser local) and Save view; Import (opens Import tab); Export CSV and Export Excel; Link connection/Check now/Unlink (AssetStatePanel); History and Restore version (AssetDetails); Attach file (AttachmentsPanel pm.asset); Link asset relationships shown (read only).

Specified but not built: Edit types/New type/Fields UI (routes gated pm.assets.types exist; no client method; button disabled); Restore deleted (route exists, no client/UI); Fill from connections, Show differences, Accept; Mark renewal/Due soon/Reminders controls (reminders route has no UI); Compare versions; Checks buttons Backup proof/Access review/Currency are disabled placeholders; Type permissions (not built, stated in docs); Find and replace, Row height, Share view, Conditional colours, Totals, Scan network, CMDB import, Print label, QR code, cost fields.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-assets.html` of the visual specification.

### Tabbed icon bar

**Asset**

* Asset: New asset `PM-AST-02`, Duplicate, Delete, Restore deleted `PM-AST-09`
* Types: New type `PM-AST-01`, Edit types `PM-AST-01`, Fields, Starter types `PM-AST-02`
* Relationships: Link asset `PM-AST-06`, Link connection, Link ticket, Link incident, Show map **[NEW]**

**Grid**

* Edit: Paste `PM-AST-03`, Fill down `PM-AST-03`, Bulk change `PM-AST-11`, Undo, Find and replace **[NEW]**
* Arrange (shared section *Arrange*): Sort, Filter, Group, Freeze columns `PM-AST-03`, Columns, Row height **[NEW]**
* Views: Saved views, Save view, Share view **[NEW]**
* Format: Conditional colours **[NEW]**, Totals row **[NEW]**

**Data**

* Import (shared section *Import*): Import `PM-AST-04`, Choose file
* Export (shared section *Export*): Export CSV `PM-AST-05`, Export Excel `PM-AST-05`, Export PDF **[NEW]**
* Connections: Fill from connections `PM-AST-07`, Show differences, Accept
* Discover: Scan network **[NEW]**, Import from CMDB **[NEW]**

**Dates and history**

* Dates: Mark renewal `PM-AST-08`, Mark expiry, Due soon, Reminders
* History (shared section *Versions and history*): History `PM-AST-09`, Restore version, Compare
* Attach (shared section *Attach*): Attach file `PM-AST-10`, Photo, Link
* Labels: Print label **[NEW]**, QR code **[NEW]**

**Checks**

* Checks (shared section *Check*): Version currency `PM-SYS-01`, Backup proof `PM-SYS-02`, Access review `PM-SYS-03`, Capacity `PM-SYS-04`
* Permissions: Type permissions `PM-AST-12`
* Cost: Cost and depreciation **[NEW]**, Contract value **[NEW]**

### Proposed additions awaiting an owner decision (13)

* Show map (Asset / Relationships)
* Find and replace (Grid / Edit)
* Row height (Grid / Arrange)
* Share view (Grid / Views)
* Conditional colours (Grid / Format)
* Totals row (Grid / Format)
* Export PDF (Data / Export)
* Scan network (Data / Discover)
* Import from CMDB (Data / Discover)
* Print label (Dates and history / Labels)
* QR code (Dates and history / Labels)
* Cost and depreciation (Checks / Cost)
* Contract value (Checks / Cost)

### Dialogs opened from here

* **New asset** (Simple input; partly built; Name box only; fields edited in the grid; no type chooser dialog.). Fields: Type; Name; Fields of the type. Buttons: Cancel, Create.
* **Edit asset types** (Wizard; planned; Gated routes exist; no client method or UI (Edit types is a disabled control).). Fields: Types; Fields; Starter types; Permissions. Buttons: Cancel, Save.
* **Bulk change** (Simple input; built; Inline preview then Apply to all; not a dialog.). Fields: Rows chosen; Field; New value; Preview. Buttons: Cancel, Apply.
* **Delete asset** (Destructive action; partly built; Delete selected works (reversible server side); no confirmation dialog with relationships, no restore UI.). Fields: Asset; Relationships; Restorable for. Buttons: Cancel, Delete.
* **Fill from connections** (Wizard; planned; No code found for filling assets from connections.). Fields: Connections (selector); Differences found; Accept. Buttons: Cancel, Accept.

## <a id="project-manager-import-assets"></a>Import assets

Bringing a spreadsheet in, with a column map and a report of rows not imported.

**State (audit of 2026-12-28): Partly built.** 

Works now: Choose file (CSV/XLSX/ODS), Choose sheet; Preview, Import, Undo import; Map column and Key column and Date format (table, auto-match on read); Add or update, duplicate keys skipped and listed; Back/Next/Cancel.

Specified but not built: Save/Load mapping; Auto-match/Clear buttons (disabled placeholders); Export report, Fix rows, Print; Clean tab (Trim, Case, Split, Merge, Validate); Re-read.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-import-assets.html` of the visual specification.

### Tabbed icon bar

**Import**

* Source: Choose file, Choose sheet, Re-read
* Step: Back, Next, Cancel
* Result: Preview, Import, Undo import

**Mapping**

* Columns (shared section *Columns*): Auto-match, Map column, New field, Clear
* Saved: Save mapping, Load mapping
* Rows: Key column, Date format, Add or update, Skip duplicates **[NEW]**

**Clean**

* Fix: Trim spaces **[NEW]**, Change case **[NEW]**, Split column **[NEW]**, Merge columns **[NEW]**
* Check (shared section *Check*): Find duplicates **[NEW]**, Validate **[NEW]**

**Report**

* Not imported: Rows not imported `PM-AST-04`, Fix rows
* Export (shared section *Export*): Export report, Print

### Proposed additions awaiting an owner decision (7)

* Skip duplicates (Mapping / Rows)
* Trim spaces (Clean / Fix)
* Change case (Clean / Fix)
* Split column (Clean / Fix)
* Merge columns (Clean / Fix)
* Find duplicates (Clean / Check)
* Validate (Clean / Check)

### Dialogs opened from here

* **Rows not imported** (Simple input; partly built; Preview lists rows; Export report and Fix are disabled placeholders.). Fields: Row; Reason; Fix. Buttons: Export report, Close.

## <a id="project-manager-rotations-and-escalation"></a>Rotations and escalation

Under the Support tab: who is on by tier, the rotations with the next four weeks, overrides and swaps, and the escalation policies; under an open incident a Record escalation button. Built 28 December 2026; none of it is on the icon bar yet.

**State (audit of 2026-12-28): Built.** Writes gated by pm.oncall.edit.

Works now: Add rotation; Add override; Swap; Remove (rotation, override); Add policy; Record escalation (under open incident); Next four weeks timeline; On now by tier.

Specified but not built: nothing.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-rotations-and-escalation.html` of the visual specification.

### Tabbed icon bar

**Support**

* Rotations: Add rotation `PM-D22`, Add override `PM-D22`, Swap `PM-D22`, Remove
* Escalation: Add policy `PM-D22`, Record escalation `PM-D22`

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-schedules"></a>Schedules

A Schedules tab: the chores that run every so often (remind of expiring assets, check database assets, read a people source), with next and last run, Run now, Switch off and Remove. Built 28 December 2026.

**State (audit of 2026-12-28): Built.** The scheduler loop only runs when CDEADMIN_WORK_SCHEDULER is set (routes.py init_app), so jobs do not run by themselves otherwise; Run now always works.

Works now: Add schedule; Run now; Switch off/on; Remove; Refresh.

Specified but not built: nothing.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-schedules.html` of the visual specification.

### Tabbed icon bar

**Schedules**

* Schedules: Add schedule `PM-SCH-03`, Run now, Switch off, Remove
* List: Refresh

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-database-state"></a>Database state

A Connection block in the asset details: the linked connection, its live state, Check now, Unlink and Link to a connection. Built 28 December 2026; Start several and a Stop are not on the icon bar yet.

**State (audit of 2026-12-28): Partly built.** The spec data lists Start several under built controls; no UI reaches it.

Works now: Link; Check now; Unlink; State shown.

Specified but not built: Start several (client startAssets and route exist; no control calls it).

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-database-state.html` of the visual specification.

### Tabbed icon bar

**Assets**

* Connection: Link `PM-AST-13`, Check now `PM-AST-13`, Unlink, Start several `PM-AST-13`

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-sharing"></a>Sharing

A Shared with block under an incident (and later under other records): who it is shared with and at what level, a form to share with a team, a user or everyone, and Stop on each share. Built 28 December 2026; there is no icon-bar control for it yet.

**State (audit of 2026-12-28): Built.** Only used under an incident; docs say other kinds are shareable server-side but no other panel mounts SharePanel.

Works now: Share (person, team, everyone); Stop sharing; Level view/edit/manage.

Specified but not built: nothing.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-sharing.html` of the visual specification.

### Tabbed icon bar

**Incidents**

* Sharing: Share `PM-D6`, Stop sharing

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-people-and-teams"></a>People and teams

The directory of people, teams and groups and the management tree. Built 28 December 2026 as a People tab: Add person, Add team, Add source and Refresh are on the icon bar; sources are planned before they are applied.

**State (audit of 2026-12-28): Partly built.** 

Works now: Add person; Add team; Make inactive/active; Set manager; Add source (database); Plan, Apply, Remove source; Management tree, Teams, Resources columns (all shown at once); Team members add/remove.

Specified but not built: File source cannot be read from the UI (kind offered but no rows input, no Plan/Apply); Edit team/Delete team (client updateTeam/deleteTeam unused); View switch People/Tree/Teams/Resources (all sections always shown).

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-people-and-teams.html` of the visual specification.

### Tabbed icon bar

**People**

* People: Add person `PM-D17`, Add team `PM-D17`, Make inactive, Set manager
* Sources: Add source `PM-D17`, Plan, Apply, Remove source

**View**

* Show: People, Management tree, Teams, Resources

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-incident"></a>Incident

A live incident with its timeline. Built 28 December 2026 as an Incidents tab (list, start, move through the four states, cause, notes, timeline and response times; resolving starts the matching report triggers) and, from the incident gaps work, its own tab on the icon bar: Start incident, Add note, Add earlier activity, Add follow-up, Draft report and Refresh are built; an incident also lists its linked runbooks, your activity in its window and its follow-up actions, and an acknowledged alert starts one. The rest of the controls below are the planned bar; Responders and Page on call cannot be built before the master (PM-D6).

**State (audit of 2026-12-28): Partly built.** 

Works now: Start incident; Add note; Add earlier activity; Add follow-up; Draft report; Refresh; State moves (Mark acknowledged/investigating/mitigated/resolved/reopen); Cause; Linked runbooks, follow-ups, activity in window; Escalation and Sharing blocks.

Specified but not built: Set severity after start; Link ticket/asset/runbook controls on an incident; Responders/Assign lead/Page on call (cannot be built before master); Timeline view modes, Entries edit/remove, Communicate tab, My journal.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-incident.html` of the visual specification.

### Tabbed icon bar

**Incident**

* Incident: Start incident `PM-INC-01`, Add note, Add earlier activity, Attach `PM-AST-10`
* State (shared section *Status*): Mark mitigated, Resolve, Reopen, Set severity
* Link: Link ticket, Link asset, Link runbook `PM-SUP-01`
* People: Add responder **[NEW]**, Assign lead **[NEW]**, Page on call **[NEW]**

**Timeline**

* Show: Filter sources `PM-INC-02`, Durations `PM-SUP-05`, Unconfirmed
* Entries: Edit entry, Remove entry, Mark outcome unknown
* View: Vertical **[NEW]**, Horizontal **[NEW]**, Swimlanes **[NEW]**

**Communicate**

* Status (shared section *Status*): Status update **[NEW]**, Status page **[NEW]**
* Notify: Notify stakeholders **[NEW]**, Templates **[NEW]**

**Report**

* Report: Report draft `PM-REP`, Runbook, Follow-ups `PM-SUP-04`
* Journal: My journal `PM-D12`, Privacy

### Proposed additions awaiting an owner decision (10)

* Add responder (Incident / People)
* Assign lead (Incident / People)
* Page on call (Incident / People)
* Vertical (Timeline / View)
* Horizontal (Timeline / View)
* Swimlanes (Timeline / View)
* Status update (Communicate / Status)
* Status page (Communicate / Status)
* Notify stakeholders (Communicate / Notify)
* Templates (Communicate / Notify)

### Dialogs opened from here

* **Start incident** (Simple input; built; Inline form (title, severity, start, alert, asset); lead not offered.). Fields: Title; Severity; Linked alert or ticket; Lead. Buttons: Cancel, Start.
* **Resolve incident** (Simple input; partly built; Mark resolved plus Cause select; no impact/resolution fields.). Fields: Impact; Cause; Resolution. Buttons: Cancel, Resolve.

## <a id="project-manager-incident-report"></a>Incident report

The generated incident report, sent only when a person chooses.

**State (audit of 2026-12-28): Planned.** No Project Manager surface; the Draft report action is part of Incident.

Works now: nothing.

Specified but not built: Everything listed: the draft is made in Reporting; PM only has the Draft report button.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-incident-report.html` of the visual specification.

### Tabbed icon bar

**Draft**

* Draft: Regenerate `PM-REP`, Edit text, Choose cause `PM-SUP-03`, Prompted fields
* Sections: Add section, Move up, Move down, Hide section **[NEW]**
* Insert: Timeline chart **[NEW]**, Impact chart **[NEW]**, Image **[NEW]**

**Review**

* Review: Preview, Check, Sign-off
* Compare (shared section *Compare*): Show changes, Compare versions **[NEW]**

**Output**

* Output (shared section *Output*): Print, Export PDF, Export Word, Export ODT, Export file
* Page: Header and footer **[NEW]**, Cover page **[NEW]**

**Send**

* Send (shared section *Send*): Review and send, Delivery settings
* Follow-ups: Make work items `PM-SUP-04`, Link to work

### Proposed additions awaiting an owner decision (7)

* Hide section (Draft / Sections)
* Timeline chart (Draft / Insert)
* Impact chart (Draft / Insert)
* Image (Draft / Insert)
* Compare versions (Review / Compare)
* Header and footer (Output / Page)
* Cover page (Output / Page)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-runbook"></a>Runbook

Step-by-step procedures linked to alerts and assets.

**State (audit of 2026-12-28): Partly built.** 

Works now: New runbook (Create), Save, Delete; Steps as text with expected result; Publish, Retire; Link (to alert type, connection, asset); Used by incidents (listed); Open (hands to Design & Planning).

Specified but not built: Open as notebook, Duplicate; Reference query, Checklist, Insert image/diagram/table; Git commit/history/compare/branch; Review/approve/verify, Practise run, Print, Export PDF (Markdown route exists, no client).

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-runbook.html` of the visual specification.

### Tabbed icon bar

**Runbook**

* Runbook: New runbook `PM-SUP-01`, Open as notebook, Save, Delete, Duplicate **[NEW]**
* Steps: Add step, Move up, Move down, Reference query, Checklist **[NEW]**
* Insert: Image **[NEW]**, Diagram **[NEW]**, Table **[NEW]**

**Link**

* Link: To alert, To asset, To connection, To incident
* Default: Set default, Used by incidents

**Project**

* Git: Commit, History, Compare, Branch
* Review: Request review **[NEW]**, Approve **[NEW]**, Mark verified **[NEW]**

**Use**

* Drill: Practise run **[NEW]**, Record outcome **[NEW]**
* Print: Print **[NEW]**, Export PDF **[NEW]**

### Proposed additions awaiting an owner decision (12)

* Duplicate (Runbook / Runbook)
* Checklist (Runbook / Steps)
* Image (Runbook / Insert)
* Diagram (Runbook / Insert)
* Table (Runbook / Insert)
* Request review (Project / Review)
* Approve (Project / Review)
* Mark verified (Project / Review)
* Practise run (Use / Drill)
* Record outcome (Use / Drill)
* Print (Use / Print)
* Export PDF (Use / Print)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="project-manager-systems-checks"></a>Systems checks

Version currency, backup proof, access review and capacity.

**State (audit of 2026-12-28): Partly built.** Second entry with the same name; spec text of the planned four-check bar.

Works now: Systems tab with Refresh; version currency table; Version currency report.

Specified but not built: Backup proof, Access review, Capacity; Set support dates control (entered as asset field); Remind (route /systems/version-currency/remind exists, no client); Upgrade plan, Export, Print, Schedule report.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-systems-checks.html` of the visual specification.

### Tabbed icon bar

**Currency**

* Version currency: Set support dates `PM-SYS-01`, Report, Remind
* Estate: By engine **[NEW]**, By environment **[NEW]**, Upgrade plan **[NEW]**

**Backup proof**

* Record: Record backup `PM-SYS-02`, Restore test, Backup result
* Nights: Last seven nights, Unknown
* Policy: Set target **[NEW]**, Missed backup alert **[NEW]**

**Access review**

* Review: Start review `PM-SYS-03`, Keep, Query, Not decided, Refresh from engine
* Sign-off: Sign off, Past reviews, Request removal
* Compare (shared section *Compare*): Since last review **[NEW]**, Privileged accounts **[NEW]**

**Capacity**

* Capacity: Size trend `PM-SYS-04`, Projection, Growth rate **[NEW]**
* Thresholds: Set threshold **[NEW]**, Forecast alert **[NEW]**

**Report**

* Report: Export, Print, Schedule **[NEW]**

### Proposed additions awaiting an owner decision (11)

* By engine (Currency / Estate)
* By environment (Currency / Estate)
* Upgrade plan (Currency / Estate)
* Set target (Backup proof / Policy)
* Missed backup alert (Backup proof / Policy)
* Since last review (Access review / Compare)
* Privileged accounts (Access review / Compare)
* Growth rate (Capacity / Capacity)
* Set threshold (Capacity / Thresholds)
* Forecast alert (Capacity / Thresholds)
* Schedule (Report / Report)

### Dialogs opened from here

* **Access review sign-off** (Simple input; planned; No code.). Fields: Accounts: keep, query, not decided; Note. Buttons: Cancel, Sign off.
* **Record backup** (Simple input; planned; No code.). Fields: Database; Date; Result; Restore test. Buttons: Cancel, Record.

## <a id="project-manager-handover-log"></a>Handover log

The shift log for the incoming on-call person. Built 28 December 2026 on the Support tab with the on-call rota, the linked runbooks and the work items (Add shift, Write handover, Link runbook, Add work item, Refresh); the rest of the controls below are the planned bar.

**State (audit of 2026-12-28): Partly built.** Spec text already says the rest is planned.

Works now: Add entry (Write handover); Open incidents listed; Add shift; Link runbook; Add work item; Refresh.

Specified but not built: Acknowledge/Edit entry; Start shift/End shift; Photo/Voice note; Follow-ups tab, Escalate/Reassign, recurring causes, response times, Export/Print.

Window: icon bar above; Work Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-project-manager-handover-log.html` of the visual specification.

### Tabbed icon bar

**Log**

* Entry: Add entry `PM-SUP-02`, Acknowledge, Edit, Link ticket
* Shift: Start shift, End shift, Handover to
* Attach (shared section *Attach*): Photo **[NEW]**, Voice note **[NEW]**

**Incidents**

* Open: Open incidents, Follow-ups `PM-SUP-04`
* Escalate: Escalate **[NEW]**, Reassign **[NEW]**

**Analyse**

* Causes: Recurring causes `PM-SUP-03`, Raise problem
* Times: Response times `PM-SUP-05`, Compare periods **[NEW]**
* Share (shared section *Share*): Export **[NEW]**, Print **[NEW]**

### Proposed additions awaiting an owner decision (7)

* Photo (Log / Attach)
* Voice note (Log / Attach)
* Escalate (Incidents / Escalate)
* Reassign (Incidents / Escalate)
* Compare periods (Analyse / Times)
* Export (Analyse / Share)
* Print (Analyse / Share)

### Dialogs opened from here

* **Handover** (Simple input; built; Inline form: author, what happened, still open, next person.). Fields: To; Open incidents; Notes. Buttons: Cancel, Hand over.

## Audit of 2026-12-28

Code read by four reviewers against the specification data, with a sample of findings re-checked by hand. Nothing was seen running in a browser. A control counts as built only when its handler calls a back-end route that exists.

### Defects found in the code (9)

* Home panel text says sharing with a team waits for the master, but sharing is built (SharePanel, access.py grants). Also the Open work items figure is hard-coded unknown (line 49) although workItems() exists and the Support tab lists them; header comment (line 11) still says work items, incidents and on call are not built. (`web/pgadmin/static/js/cdeadmin_ui/modules/project_manager/ProjectManagerHome.jsx:54`; Read the file and SharePanel/access.py; not run.)
* Disabled Currency/Backup/Access buttons say "backup proof, access review and version currency are specified, not built" (WAITS.checks, line 20) but version currency is built on the Systems tab; header comment (line 12) says Plan has no screen. (`web/pgadmin/static/js/cdeadmin_ui/modules/project_manager/projectManagerTib.js:20`; Read file and SystemsPanel.jsx.)
* **Important.** The "Refresh, 6 December 2026" section (lines 8-43) still states that no code calls /cdeadmin/work/, work_store holds only assets, Excel, scheduler and incidents are not built; the code and the later sections show all of them built. Line 324 says Plan and Incidents have no screens; line 340 says writing a runbook is not built; line 412 says permissions on directory edits are not built (routes are gated pm.people.edit). (`docs/PROJECT_MANAGER.md:12`; Compared doc lines with work_store/routes.py gates and the panels listed above.)
* The Add source form offers kind "file" but there is no way to supply rows (Plan/Apply buttons shown only for kind database, line 150-ish; client has no method for /people/sources/<id>/plan or /apply; server sync refuses non-database kinds, routes.py:131). (`web/pgadmin/static/js/cdeadmin_ui/modules/project_manager/PeoplePanel.jsx:170`; Read PeoplePanel.jsx, workClient.js, routes.py:128-148,822-848.)
* link() deletes any existing asset_connection row for the asset regardless of owner (DELETE ... WHERE asset_id = ?), so a second user linking a shared asset silently removes the first user's link and check state. (`web/pgadmin/cdeadmin/work_store/asset_state.py:63`; Read asset_state.py:63-95; not run.)
* Routes with no client method or control, so the features are unreachable: asset type create/update/delete, asset restore, work item delete, version-currency remind, assets reminders refresh, plan calendar, runbook markdown, trackers refresh. Client methods updateTeam, deleteTeam, updatePlanItem, startAssets are never called. (`web/pgadmin/cdeadmin/work_store/routes.py:314`; Listed every @api.route and every WorkClient method and cross-checked by grep of the module JSX files.)
* The scheduler loop starts only when app.config CDEADMIN_WORK_SCHEDULER is set; the Schedules tab and docs present schedules as running, with no indication in the panel when the loop is off. (`web/pgadmin/cdeadmin/work_store/routes.py:229`; Read routes.py:229-230 and SchedulePanel.jsx; not run.)
* access.py grants cover incident, work item, runbook link, on-call rota and handover log, but SharePanel is mounted only under incidents, so the other kinds cannot be shared from the UI. (`web/pgadmin/static/js/cdeadmin_ui/modules/project_manager/IncidentsPanel.jsx:161`; grep of SharePanel usage in modules/project_manager.)
* Two surfaces are named "Systems checks" (one built Refresh-only, one planned four-check bar) and "Planning" duplicates "Plan"; area keys in areas_extra.mjs use the name so they collide. (`/home/dcalford/SandBox/temp-workarea/icon-review/data/full_bars.mjs`; grep of surface names in full_bars.mjs and areas_extra.mjs:30.)

### Built but not in the specification (9)

* Project Manager Home (assets at a glance, expiring, open incidents)
* Work Navigator left drawer (asset types tree)
* Asset details right drawer (history, relationships, attachments)
* Capabilities pm.people.edit, pm.assets.types, pm.oncall.edit, pm.share
* Incident started from an acknowledged alert; activity in the incident window; response times
* Schedule jobs: asset reminders, asset checks, people sync, version reminders, tracker refresh
* People directory resources view (hours and open work per person)
* Attention-feed producers: asset expiry and unsupported versions
* Server-only APIs with no client: plan/calendar, runbook-docs markdown, version-currency remind, assets/due, assets/reminders/refresh, assets restore/purge, work item DELETE, trackers/refresh, rotations PUT

### Not checked

* Nothing was run in a browser
* Per-control disabled/enabled state at runtime (read from code only)
* Whether a trackers refresh or scheduler actually runs in the app
* Tests were not run except PlanPanel and PeoplePanel specs (10 passed)

## Requirement traceability

29 of 29 requirement ids in `docs/PROJECT_MANAGER.md` are attached to a control above.

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `PM-AST-01` | Assets / Asset / New type; Assets / Asset / Edit types |
| `PM-AST-02` | Assets / Asset / New asset; Assets / Asset / Starter types |
| `PM-AST-03` | Assets / Grid / Paste; Assets / Grid / Fill down; Assets / Grid / Freeze columns |
| `PM-AST-04` | Assets / Data / Import; Import assets / Report / Rows not imported |
| `PM-AST-05` | Assets / Data / Export CSV; Assets / Data / Export Excel |
| `PM-AST-06` | Assets / Asset / Link asset |
| `PM-AST-07` | Assets / Data / Fill from connections |
| `PM-AST-08` | Plan / Share / Reminders; Assets / Dates and history / Mark renewal |
| `PM-AST-09` | Assets / Asset / Restore deleted; Assets / Dates and history / History |
| `PM-AST-10` | Work items / Work / Attach file; Assets / Dates and history / Attach file; Incident / Incident / Attach |
| `PM-AST-11` | Assets / Grid / Bulk change |
| `PM-AST-12` | Assets / Checks / Type permissions |
| `PM-AST-13` | Database state / Assets / Link; Database state / Assets / Check now; Database state / Assets / Start several |
| `PM-D6` | Sharing / Incidents / Share |
| `PM-D12` | Incident / Report / My journal |
| `PM-D17` | People and teams / People / Add person; People and teams / People / Add team; People and teams / People / Add source |
| `PM-D22` | Rotations and escalation / Support / Add rotation; Rotations and escalation / Support / Add override; Rotations and escalation / Support / Swap; Rotations and escalation / Support / Add policy; Rotations and escalation / Support / Record escalation |
| `PM-INC-01` | Incident / Incident / Start incident |
| `PM-INC-02` | Incident / Timeline / Filter sources |
| `PM-LINK` | Work items / Work / Link ticket; Work items / Trackers / Connect tracker |
| `PM-REP` | Incident / Report / Report draft; Incident report / Draft / Regenerate |
| `PM-SCH-01` | Plan / Create / Window; Plan / Show / Calendar |
| `PM-SCH-02` | Plan / Create / Rotation |
| `PM-SCH-03` | Schedules / Schedules / Add schedule |
| `PM-SUP-01` | Incident / Incident / Link runbook; Runbook / Runbook / New runbook |
| `PM-SUP-02` | Plan / Create / Handover log; Handover log / Log / Add entry |
| `PM-SUP-03` | Incident report / Draft / Choose cause; Handover log / Analyse / Recurring causes |
| `PM-SUP-04` | Incident / Report / Follow-ups; Incident report / Send / Make work items; Handover log / Incidents / Follow-ups |
| `PM-SUP-05` | Incident / Timeline / Durations; Handover log / Analyse / Response times |
| `PM-SYS-01` | Assets / Checks / Version currency; Systems checks / Currency / Set support dates |
| `PM-SYS-02` | Assets / Checks / Backup proof; Systems checks / Backup proof / Record backup |
| `PM-SYS-03` | Assets / Checks / Access review; Systems checks / Access review / Start review |
| `PM-SYS-04` | Assets / Checks / Capacity; Systems checks / Capacity / Size trend |
| `PM-WI-01` | Work items / Work / New item; Work items / Work / Set status; Work items / View / Status set |
| `PM-WI-02` | Work items / Work / Add link |
| `PM-WI-03` | Work items / View / Calendar; Work items / View / Linked board |
| `PM-WI-04` | Work items / Plan / New milestone; Plan / Create / Milestone |
| `PM-WI-05` | Plan / Create / Release; Plan / Show / Roadmap |
| `PM-WI-06` | Work items / Time / Workload |
