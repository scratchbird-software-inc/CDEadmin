# Health Reporter: work areas, icon bars and dialogs

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Health Reporter** (navigator: Monitor Navigator). The written requirements are in `docs/HEALTH_REPORTER.md` and stay the contract: a control tagged `HR-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/HEALTH_REPORTER.md; benchmarks: Nagios XI, Zabbix, PRTG, Icinga, Datadog, SolarWinds, Grafana.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Status](#health-reporter-status) | What is up, what is down and what needs a person. | 4 | 40 | 16 | 1 / 0 |
| [Status map](#health-reporter-status-map) | Hosts laid out by their parents, drawn by the shared diagram libraries. | 3 | 21 | 15 | 0 / 0 |
| [Configure](#health-reporter-configure) | Hosts, services, groups, contacts, time periods and the rest of the configuration. | 5 | 44 | 11 | 7 / 0 |
| [Control](#health-reporter-control) | Downtime, acknowledgements, comments and switches. | 4 | 24 | 6 | 1 / 0 |
| [Reports](#health-reporter-reports) | Availability, trends, alerts and performance reports, built on Analytics. | 4 | 30 | 13 | 0 / 0 |
| [Engine](#health-reporter-engine) | The check engine itself. | 3 | 22 | 7 | 0 / 0 |
| [Import and export](#health-reporter-import-and-export) | Bringing a Nagios configuration in and writing one back out. | 3 | 15 | 3 | 1 / 0 |
| [Containment hierarchy](#health-reporter-containment-hierarchy) | Organisation, site, rack and machine levels with rolled-up status, separate from host groups. | 4 | 24 | 4 | 1 / 0 |

## <a id="health-reporter-status"></a>Status

What is up, what is down and what needs a person.

**State (audit of 2026-12-28): Partly built.** All client URLs in healthClient.js have a matching route in health_reporter/routes.py. 33 Jest tests in HealthReporterStatus.spec.jsx passed when run once (evidence, not a browser check).

Works now: Tactical overview, Problems, Hosts, Services, Groups, Outages lists with state badges, soft/hard, flapping/stale marks; Filters: unhandled, soft states, search; Acknowledge, Downtime (fixed or flexible, child hosts), Check now, Comment, Passive result; Photo and Document attachments through AttachmentsPanel; Host/service detail with recent results and state changes, remove acknowledgement, cancel downtime.

Specified but not built: Rack view, Floor plan, Status map button (disabled), Flapping/Stale filters as separate toggles, Notify now, Create incident, Create work item, My dashboard, Wall display, Sort/Group/Columns, Auto-refresh, Sound.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-status.html` of the visual specification.

### Tabbed icon bar

**Status**

* Lists: Problems `HR-NAG-VIEW-02`, Hosts, Services, Tactical overview `HR-NAG-VIEW-01`
* Views: Status map `HR-NAG-VIEW-04`, Groups `HR-NAG-VIEW-03`, Outages `HR-NAG-VIEW-05`, Rack view **[NEW]**, Floor plan **[NEW]**
* Filter: Unhandled, Soft states, Flapping **[NEW]**, Stale **[NEW]**, Search **[NEW]**

**Handle**

* Act: Acknowledge `HR-NAG-CTL-02`, Downtime `HR-NAG-CTL-01`, Check now `HR-NAG-CTL-04`, Comment `HR-NAG-CTL-03`
* Attach (shared section *Attach*): Photo `HR-ATT-01`, Document `HR-ATT-02`, Link
* Escalate: Notify now **[NEW]**, Create incident **[NEW]**, Create work item **[NEW]**

**Detail**

* Item: Host detail `HR-NAG-VIEW-02`, Service detail, Performance graph `HR-NAG-REP-07`, Check output **[NEW]**
* History (shared section *Versions and history*): State history `HR-NAG-CHK-08`, Notification history `HR-NAG-REP-05`, Comments, Downtime

**Layout**

* Dashboards: My dashboard **[NEW]**, Add widget **[NEW]**, Wall display **[NEW]**
* Sort: Sort, Group **[NEW]**, Columns **[NEW]**
* Refresh: Auto-refresh **[NEW]**, Sound on problem **[NEW]**

### Proposed additions awaiting an owner decision (16)

* Rack view (Status / Views)
* Floor plan (Status / Views)
* Flapping (Status / Filter)
* Stale (Status / Filter)
* Search (Status / Filter)
* Notify now (Handle / Escalate)
* Create incident (Handle / Escalate)
* Create work item (Handle / Escalate)
* Check output (Detail / Item)
* My dashboard (Layout / Dashboards)
* Add widget (Layout / Dashboards)
* Wall display (Layout / Dashboards)
* Group (Layout / Sort)
* Columns (Layout / Sort)
* Auto-refresh (Layout / Refresh)
* Sound on problem (Layout / Refresh)

### Dialogs opened from here

* **Acknowledge problem** (Simple input; partly built; Inline form: comment, sticky; no Notify or Photo field in the form (photo is a separate attachment panel).). Fields: Item; Comment; Sticky; Notify; Photo. Buttons: Cancel, Acknowledge.

## <a id="health-reporter-status-map"></a>Status map

Hosts laid out by their parents, drawn by the shared diagram libraries.

**State (audit of 2026-12-28): Planned.** Waiting on DDN. grep of modules/health_reporter and health_reporter backend for map/ddn/network.basic found nothing.

Works now: nothing.

Specified but not built: Everything; the ribbon control is registered disabled with the text "Waits for the status map (HR-NAG-VIEW-04)".

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-status-map.html` of the visual specification.

### Tabbed icon bar

**Map**

* Layout: Layered `HR-NAG-VIEW-04`, Circular **[NEW]**, Geographic **[NEW]**, Rack **[NEW]**
* Show: Parents, Status colours, Labels **[NEW]**, Group boxes **[NEW]**
* Zoom: Fit, Zoom in, Zoom out, Overview **[NEW]**

**Edit**

* Place: Pin **[NEW]**, Move **[NEW]**, Add background **[NEW]**
* Save: Save layout **[NEW]**, Reset layout **[NEW]**

**Share**

* Export (shared section *Export*): Export image **[NEW]**, Export PDF **[NEW]**
* Display: Wall display **[NEW]**, Full screen **[NEW]**

### Proposed additions awaiting an owner decision (15)

* Circular (Map / Layout)
* Geographic (Map / Layout)
* Rack (Map / Layout)
* Labels (Map / Show)
* Group boxes (Map / Show)
* Overview (Map / Zoom)
* Pin (Edit / Place)
* Move (Edit / Place)
* Add background (Edit / Place)
* Save layout (Edit / Save)
* Reset layout (Edit / Save)
* Export image (Share / Export)
* Export PDF (Share / Export)
* Wall display (Share / Display)
* Full screen (Share / Display)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="health-reporter-configure"></a>Configure

Hosts, services, groups, contacts, time periods and the rest of the configuration.

**State (audit of 2026-12-28): Partly built.** Time-period editor exists although configFields.js:15 comment says rows only.

Works now: Typed editors for host, service, host group, service group, template, contact, contact group, time period (weekly ranges), command, dependencies, escalations; Add, edit, duplicate, delete, check config, inherited-value display, unknown attributes kept as rows.

Specified but not built: Disable, bulk edit, scan network, add from assets, wizard, test a check, macros editor beyond attributes, compare configurations, version history, where used.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-configure.html` of the visual specification.

### Tabbed icon bar

**Objects**

* Add: Host `HR-NAG-CFG-01`, Service `HR-NAG-CFG-03`, Host group `HR-NAG-CFG-02`, Service group `HR-NAG-CFG-04`, Template `HR-NAG-CFG-09`
* Edit: Edit, Duplicate, Delete, Disable **[NEW]**, Bulk edit **[NEW]**
* Discover: Scan network **[NEW]**, Add from assets `HR-ORG-05`, Wizard **[NEW]**

**People**

* Contacts: Contact `HR-NAG-CFG-05`, Contact group `HR-NAG-CFG-06`, On-call link **[NEW]**
* Times: Time period `HR-NAG-CFG-07`, Holidays **[NEW]**
* Escalation: Escalation `HR-NAG-CFG-12`, Escalation changes who is told and how often `HR-NAG-NOT-03`, Notification rule `HR-NAG-NOT-02`
* Attach (shared section *Attach*): Attach to host, service or group `HR-ATT-01`, Attachment list `HR-ATT-02`

**Logic**

* Commands: Commands `HR-NAG-CFG-08`, Macros `HR-NAG-CFG-13`, Custom variables `HR-NAG-CFG-10`
* Rules: Dependencies `HR-NAG-CFG-11`, Event handlers `HR-NAG-EVT-01`, Flap thresholds `HR-NAG-CHK-08`
* Checks (shared section *Check*): Plugin library **[NEW]**, Test a check **[NEW]**

**Exchange**

* Files: Import `HR-NAG-IMP-01`, Export `HR-NAG-IMP-03`, Check config `HR-NAG-CFG-15`
* State (shared section *Status*): Import state `HR-NAG-IMP-04`, Export state
* Compare (shared section *Compare*): Compare configurations **[NEW]**, Version history **[NEW]**

**View**

* Show: Configuration viewer `HR-NAG-VIEW-07`, Hierarchy `HR-ORG-01`, Where used **[NEW]**
* Containment: Add level `HR-ORG-01`, Move `HR-ORG-05`

### Proposed additions awaiting an owner decision (11)

* Disable (Objects / Edit)
* Bulk edit (Objects / Edit)
* Scan network (Objects / Discover)
* Wizard (Objects / Discover)
* On-call link (People / Contacts)
* Holidays (People / Times)
* Plugin library (Logic / Checks)
* Test a check (Logic / Checks)
* Compare configurations (Exchange / Compare)
* Version history (Exchange / Compare)
* Where used (View / Show)

### Dialogs opened from here

* **Host** (Wizard; built; Typed form, not a wizard; no Test a check.). Fields: Name; Address; Parents; Check command; Intervals; Contacts; Template. Buttons: Test a check, Cancel, Save.
* **Service** (Wizard; built; Same.). Fields: Host; Description; Check command and arguments; Intervals; Contacts. Buttons: Test a check, Cancel, Save.
* **Contact** (Simple input; built; Notification periods and options as typed fields.). Fields: Name; Addresses; Notification periods and options. Buttons: Cancel, Save.
* **Time period** (Simple input; built; Weekly ranges and dates; unsupported rules kept as rows.). Fields: Name; Weekly ranges; Exceptions; Exclusions. Buttons: Cancel, Save.
* **Command** (Simple input; built; Name and command line; macros-in-use list not shown.). Fields: Name; Command line; Macros in use. Buttons: Cancel, Save.
* **Escalation** (Simple input; built; Host and service escalation kinds.). Fields: Applies to; From notification; To notification; Contacts; Interval. Buttons: Cancel, Save.
* **Enable command execution** (Destructive action; planned; Only an environment setting; no dialog, no UI.). Fields: Who may run commands; Plugin folders; What this exposes. Buttons: Cancel, Enable.

## <a id="health-reporter-control"></a>Control

Downtime, acknowledgements, comments and switches.

**State (audit of 2026-12-28): Partly built.** 

Works now: Global switches (notifications, checks, flap detection, event handlers) with differs-from-global list; Per-object switches in Handle; Downtime schedule and cancel (Engine panel and detail).

Specified but not built: Downtime calendar view, recurring, rack or group scheduling, bulk acknowledge, external command and command log.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-control.html` of the visual specification.

### Tabbed icon bar

**Downtime**

* Schedule (shared section *Schedule*): Schedule `HR-NAG-CTL-01`, Rack or group, Cancel, Recurring **[NEW]**
* Type: Fixed, Flexible, Propagate to children
* View: Calendar **[NEW]**, List

**Problems**

* Handle: Acknowledge `HR-NAG-CTL-02`, Comment `HR-NAG-CTL-03`, Check now `HR-NAG-CTL-04`, Remove acknowledgement **[NEW]**
* Bulk: Select all **[NEW]**, Acknowledge all **[NEW]**

**Switches**

* Global: Notifications `HR-NAG-CTL-04`, Active checks, Passive checks, Event handlers, Flap detection
* Per object: Per object switches `HR-NAG-CTL-04`, Force check

**Commands**

* External: External command `HR-NAG-CTL-05`, Command log **[NEW]**

### Proposed additions awaiting an owner decision (6)

* Recurring (Downtime / Schedule)
* Calendar (Downtime / View)
* Remove acknowledgement (Problems / Handle)
* Select all (Problems / Bulk)
* Acknowledge all (Problems / Bulk)
* Command log (Commands / External)

### Dialogs opened from here

* **Schedule downtime** (Simple input; partly built; Start, End, child hosts, flexible with duration; no host group/rack selector, no photo.). Fields: Hosts or groups; Start; End; Fixed or flexible; Propagate to children; Comment; Photo. Buttons: Cancel, Schedule.

## <a id="health-reporter-reports"></a>Reports

Availability, trends, alerts and performance reports, built on Analytics.

**State (audit of 2026-12-28): Partly built.** Spec says "built on Analytics"; the panel is Health Reporter own tables, not an Analytics job (not traced).

Works now: Availability, alert history, alert summary, event log with period and place scope.

Specified but not built: Trends, Histogram, Performance, SLA, forecast, anomalies, export/Add to report, schedule.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-reports.html` of the visual specification.

### Tabbed icon bar

**Reports**

* Reports: Availability `HR-NAG-REP-01`, Trends `HR-NAG-REP-02`, Alerts `HR-NAG-REP-04`, Notifications `HR-NAG-REP-05`, Histogram `HR-NAG-REP-03`, Performance `HR-NAG-REP-07`, Event log `HR-NAG-REP-06`
* SLA: SLA report **[NEW]**, Uptime target **[NEW]**, Breach list **[NEW]**

**Display**

* Period: Period, Compare periods **[NEW]**, Business hours **[NEW]**
* Options: Downtime handling, Hard states only, Initial state
* Edit: Edit, Save, Share

**Deliver**

* Send (shared section *Send*): Schedule, Export, Preview
* Output (shared section *Output*): Export PDF **[NEW]**, Export CSV **[NEW]**, Add to report **[NEW]**

**Analyse**

* Forecast: Capacity forecast **[NEW]**, Trend line **[NEW]**
* Detect: Anomaly highlight **[NEW]**, Top problems **[NEW]**, Noisiest checks **[NEW]**

### Proposed additions awaiting an owner decision (13)

* SLA report (Reports / SLA)
* Uptime target (Reports / SLA)
* Breach list (Reports / SLA)
* Compare periods (Display / Period)
* Business hours (Display / Period)
* Export PDF (Deliver / Output)
* Export CSV (Deliver / Output)
* Add to report (Deliver / Output)
* Capacity forecast (Analyse / Forecast)
* Trend line (Analyse / Forecast)
* Anomaly highlight (Analyse / Detect)
* Top problems (Analyse / Detect)
* Noisiest checks (Analyse / Detect)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="health-reporter-engine"></a>Engine

The check engine itself.

**State (audit of 2026-12-28): Partly built.** Engine settings (main options) are in SettingsPanel; command execution is CDEADMIN_HEALTH_COMMANDS_ENABLED (value not printed).

Works now: Process seen running or not, queue with next checks, overdue, comments, downtimes, results in last period.

Specified but not built: Pause/Resume/Restart, retention, plugin folders, enable command execution (an environment variable only), passive listener tokens, NRPE, distributed engines, latency and scale tests.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-engine.html` of the visual specification.

### Tabbed icon bar

**Engine**

* Engine: Status `HR-NAG-VIEW-06`, Queue, Event log
* Run: Check config, Pause, Resume, Restart **[NEW]**
* Settings: Settings `HR-NAG-CFG-14`, Retention `HR-D8`

**Performance**

* Load: Latency `HR-NAG-CHK-11`, Checks per second **[NEW]**, Plugin time **[NEW]**
* Capacity: Scale test `HR-D15`, Resource use **[NEW]**

**Security**

* Plugins: Plugin folders `HR-D9`, Enable command execution `HR-D9`, Allowed users **[NEW]**
* Passive: Passive listener `HR-D14`, Tokens **[NEW]**
* Remote: NRPE `HR-NAG-CHK-10`, Agents **[NEW]**, Distributed engines `HR-NAG-IMP-05`

### Proposed additions awaiting an owner decision (7)

* Restart (Engine / Run)
* Checks per second (Performance / Load)
* Plugin time (Performance / Load)
* Resource use (Performance / Capacity)
* Allowed users (Security / Plugins)
* Tokens (Security / Passive)
* Agents (Security / Remote)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="health-reporter-import-and-export"></a>Import and export

Bringing a Nagios configuration in and writing one back out.

**State (audit of 2026-12-28): Partly built.** 

Works now: Path entry, Preview (nothing kept), report of items not taken, Import replaces the configuration, Export as Nagios files.

Specified but not built: Choose files by dialog (a path is typed), Map macros (disabled), Merge or replace option, Import/Export state, Icinga/Zabbix formats.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-import-and-export.html` of the visual specification.

### Tabbed icon bar

**Import**

* Import (shared section *Import*): Choose files `HR-NAG-IMP-01`, Re-read, Report
* Check (shared section *Check*): Check config, Fix items
* Options: Map macros `HR-NAG-IMP-02`, Merge or replace **[NEW]**

**Export**

* Export (shared section *Export*): Export `HR-NAG-IMP-03`, Preview, Not exported
* Format: Nagios Core files, Icinga files **[NEW]**, Zabbix import file **[NEW]**

**Exchange**

* State (shared section *Status*): Export state `HR-NAG-IMP-04`, Import state

### Proposed additions awaiting an owner decision (3)

* Merge or replace (Import / Options)
* Icinga files (Export / Format)
* Zabbix import file (Export / Format)

### Dialogs opened from here

* **Import Nagios configuration** (Wizard; partly built; Inline panel, not a wizard; no macros or merge option.). Fields: Files; Macros; Merge or replace; Preflight result. Buttons: Cancel, Import. Reuses section: Import.

## <a id="health-reporter-containment-hierarchy"></a>Containment hierarchy

Organisation, site, rack and machine levels with rolled-up status, separate from host groups.

**State (audit of 2026-12-28): Partly built.** Reached from the Home Start group, not the Monitor Navigator rows.

Works now: Level names, add/rename/remove place, place hosts, roll-up status, problems-only filter.

Specified but not built: Fill from asset registry, review differences, attach photos/documents to places in this panel, scope reports and notifications, show in landscape, dashboard tile.

Window: icon bar above; Monitor Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-health-reporter-containment-hierarchy.html` of the visual specification.

### Tabbed icon bar

**Hierarchy**

* Levels: Add level `HR-ORG-01`, Rename level, Reorder levels
* Members: Add member `HR-ORG-05`, Move `HR-ORG-05`, Remove
* Fill: Fill from asset registry `HR-ORG-05`, Review differences **[NEW]**

**Status**

* Roll-up: Worst status `HR-ORG-02`, Counts `HR-ORG-02`, Drill in `HR-ORG-03`
* Filter: Problems only `HR-ORG-03`, Unhandled **[NEW]**, By level **[NEW]**

**Attach**

* Photos: Photo `HR-ATT-01`, Document `HR-ATT-02`, Link `HR-ATT-02`, Sensitive `HR-ATT-07`
* Show: Thumbnails `HR-ATT-03`, Rack view **[NEW]**

**Use**

* Scope: Scope a report `HR-ORG-07`, Scope notifications `HR-ORG-07`
* Diagrams: Show in landscape `HR-ORG-06`, Dashboard tile `HR-ORG-06`

### Proposed additions awaiting an owner decision (4)

* Review differences (Hierarchy / Fill)
* Unhandled (Status / Filter)
* By level (Status / Filter)
* Rack view (Attach / Show)

### Dialogs opened from here

* **Hierarchy levels** (Simple input; partly built; Comma-separated level names; no fill from asset registry.). Fields: Level names; Order; Fill from asset registry. Buttons: Cancel, Save.

## Audit of 2026-12-28

Code read by four reviewers against the specification data, with a sample of findings re-checked by hand. Nothing was seen running in a browser. A control counts as built only when its handler calls a back-end route that exists.

### Defects found in the code (5)

* **Important.** Empty-state message tells the user to run the flask cde-health-import command and says "the import screen is not built yet", but ImportPanel (Import and export view) exists and is reachable from Home (`web/pgadmin/static/js/cdeadmin_ui/modules/health_reporter/HealthReporterSurface.jsx:235`; Read HealthReporterSurface.jsx 228-240 and ImportPanel.jsx)
* Header says the surface "reads what the engine has kept and changes nothing" and healthClient.js:20 says "Read-only"; the same files implement acknowledge, downtime, comment, switches, passive results, config edit and import (`web/pgadmin/static/js/cdeadmin_ui/modules/health_reporter/HealthReporterSurface.jsx:11`; Read both headers against healthClient.js methods and routes)
* Comment says time periods keep rows until the calendar editor is built; TimePeriodFields.jsx and a Jest test (spec line 260) show the editor exists (`web/pgadmin/static/js/cdeadmin_ui/modules/health_reporter/configFields.js:15`; Read configFields.js:15 and TimePeriodFields.jsx)
* Monitor Navigator shows only the six Status rows with counts; Configure, Control, Reports, Engine, Containment, Import are reachable only from the Home Start group, unlike the spec where the navigator is the module tree (`web/pgadmin/static/js/cdeadmin_ui/modules/health_reporter/HealthNavigator.jsx:31`; Read HealthNavigator.jsx rows array)
* Specification says Reports are built on Analytics; the panel reads Health Reporter report routes directly. Whether this is acceptable is a spec decision (`web/pgadmin/static/js/cdeadmin_ui/modules/health_reporter/ReportsPanel.jsx`; Read ReportsPanel.jsx clients and routes.py report endpoints)

### Built but not in the specification (4)

* Notifications log (who would be told, who was kept quiet and why; nothing sent)
* Engine settings (main configuration options table)
* Passive result submission
* Health status on the user dashboard

### Not checked

* Nothing seen running in a browser.
* Whether the Hierarchy panel attaches photos/documents (HR-ATT) in the panel itself.
* Whether Reports are traceable to Analytics datasources.
* Only the HealthReporterStatus.spec.jsx run (33 passed); no pytest run.
* Plugin/NRPE/passive listener support in the engine runner (not opened).

## Requirement traceability

55 of 71 requirement ids in `docs/HEALTH_REPORTER.md` are attached to a control above.

Requirement ids with no control yet. Each needs a control or a note that no bar control applies:

* `HR-NAG-CHK-01` Active host and service checks run on a schedule with intervals, retry intervals and check periods
* `HR-NAG-CHK-02` Plugin interface: exit code 0, 1, 2, 3 and text output with optional performance data after a
* `HR-NAG-CHK-03` Check timeouts and plugin timeouts
* `HR-NAG-CHK-04` Soft and hard states; maximum check attempts; retry logic
* `HR-NAG-CHK-05` Host reachability through parent hosts (UNREACHABLE)
* `HR-NAG-CHK-06` Passive checks and freshness checking
* `HR-NAG-CHK-07` Performance data parsed and stored
* `HR-NAG-CHK-09` Obsessive-compulsive host and service processing
* `HR-NAG-NOT-01` Notifications on down, unreachable, recovery, warning, critical, unknown, flapping and downtime events
* `HR-NAG-NOT-04` Suppression: downtime, acknowledgement, flapping, dependencies, disabled notifications
* `HR-NAG-NOT-05` Notification logs
* `HR-NAG-EVT-02` Handlers run for soft and hard changes with state-type macros
* `HR-ORG-04` Containment is separate from Nagios host groups and parents, which keep their own meaning (groups for notification and reports; parents for 
* `HR-ATT-04` A photo can be added to a comment, an acknowledgement or a downtime so the person handling it sees it in place
* `HR-ATT-05` A photo can be used in a report or an incident report (Reporting image block) and linked from an incident (Project Manager)
* `HR-ATT-06` Photos are stored in the local Robin store, not in DDN or Git, and never leave Robin automatically: not in notifications, e-mail or exports 

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `HR-ATT-01` | Status / Handle / Photo; Configure / People / service or group; Containment hierarchy / Attach / Photo |
| `HR-ATT-02` | Status / Handle / Document; Configure / People / Attachment list; Containment hierarchy / Attach / Document; Containment hierarchy / Attach / Link |
| `HR-ATT-03` | Containment hierarchy / Attach / Thumbnails |
| `HR-ATT-07` | Containment hierarchy / Attach / Sensitive |
| `HR-D8` | Engine / Engine / Retention |
| `HR-D9` | Engine / Security / Plugin folders; Engine / Security / Enable command execution |
| `HR-D14` | Engine / Security / Passive listener |
| `HR-D15` | Engine / Performance / Scale test |
| `HR-NAG-CFG-01` | Configure / Objects / Host |
| `HR-NAG-CFG-02` | Configure / Objects / Host group |
| `HR-NAG-CFG-03` | Configure / Objects / Service |
| `HR-NAG-CFG-04` | Configure / Objects / Service group |
| `HR-NAG-CFG-05` | Configure / People / Contact |
| `HR-NAG-CFG-06` | Configure / People / Contact group |
| `HR-NAG-CFG-07` | Configure / People / Time period |
| `HR-NAG-CFG-08` | Configure / Logic / Commands |
| `HR-NAG-CFG-09` | Configure / Objects / Template |
| `HR-NAG-CFG-10` | Configure / Logic / Custom variables |
| `HR-NAG-CFG-11` | Configure / Logic / Dependencies |
| `HR-NAG-CFG-12` | Configure / People / Escalation |
| `HR-NAG-CFG-13` | Configure / Logic / Macros |
| `HR-NAG-CFG-14` | Engine / Engine / Settings |
| `HR-NAG-CFG-15` | Configure / Exchange / Check config |
| `HR-NAG-CHK-08` | Status / Detail / State history; Configure / Logic / Flap thresholds |
| `HR-NAG-CHK-10` | Engine / Security / NRPE |
| `HR-NAG-CHK-11` | Engine / Performance / Latency |
| `HR-NAG-CTL-01` | Status / Handle / Downtime; Control / Downtime / Schedule |
| `HR-NAG-CTL-02` | Status / Handle / Acknowledge; Control / Problems / Acknowledge |
| `HR-NAG-CTL-03` | Status / Handle / Comment; Control / Problems / Comment |
| `HR-NAG-CTL-04` | Status / Handle / Check now; Control / Problems / Check now; Control / Switches / Notifications; Control / Switches / Per object switches |
| `HR-NAG-CTL-05` | Control / Commands / External command |
| `HR-NAG-EVT-01` | Configure / Logic / Event handlers |
| `HR-NAG-IMP-01` | Configure / Exchange / Import; Import and export / Import / Choose files |
| `HR-NAG-IMP-02` | Import and export / Import / Map macros |
| `HR-NAG-IMP-03` | Configure / Exchange / Export; Import and export / Export / Export |
| `HR-NAG-IMP-04` | Configure / Exchange / Import state; Import and export / Exchange / Export state |
| `HR-NAG-IMP-05` | Engine / Security / Distributed engines |
| `HR-NAG-NOT-02` | Configure / People / Notification rule |
| `HR-NAG-NOT-03` | Configure / People / Escalation changes who is told and how often |
| `HR-NAG-REP-01` | Reports / Reports / Availability |
| `HR-NAG-REP-02` | Reports / Reports / Trends |
| `HR-NAG-REP-03` | Reports / Reports / Histogram |
| `HR-NAG-REP-04` | Reports / Reports / Alerts |
| `HR-NAG-REP-05` | Status / Detail / Notification history; Reports / Reports / Notifications |
| `HR-NAG-REP-06` | Reports / Reports / Event log |
| `HR-NAG-REP-07` | Status / Detail / Performance graph; Reports / Reports / Performance |
| `HR-NAG-VIEW-01` | Status / Status / Tactical overview |
| `HR-NAG-VIEW-02` | Status / Status / Problems; Status / Detail / Host detail |
| `HR-NAG-VIEW-03` | Status / Status / Groups |
| `HR-NAG-VIEW-04` | Status / Status / Status map; Status map / Map / Layered |
| `HR-NAG-VIEW-05` | Status / Status / Outages |
| `HR-NAG-VIEW-06` | Engine / Engine / Status |
| `HR-NAG-VIEW-07` | Configure / View / Configuration viewer |
| `HR-ORG-01` | Configure / View / Hierarchy; Configure / View / Add level; Containment hierarchy / Hierarchy / Add level |
| `HR-ORG-02` | Containment hierarchy / Status / Worst status; Containment hierarchy / Status / Counts |
| `HR-ORG-03` | Containment hierarchy / Status / Drill in; Containment hierarchy / Status / Problems only |
| `HR-ORG-05` | Configure / Objects / Add from assets; Configure / View / Move; Containment hierarchy / Hierarchy / Add member; Containment hierarchy / Hierarchy / Move; Containment hierarchy / Hierarchy / Fill from asset registry |
| `HR-ORG-06` | Containment hierarchy / Use / Show in landscape; Containment hierarchy / Use / Dashboard tile |
| `HR-ORG-07` | Containment hierarchy / Use / Scope a report; Containment hierarchy / Use / Scope notifications |
