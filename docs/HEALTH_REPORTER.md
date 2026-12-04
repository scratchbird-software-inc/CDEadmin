# Health Reporter module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"custom hardware and service monitoring in the class of Datadog, Dynatrace, New Relic,
Prometheus and Grafana, Zabbix, Nagios Core and XI, Checkmk, PRTG, SolarWinds Observability, Netdata, LogicMonitor and Site24x7."*
Refined in the planning session of 2026-12-03: **focused, leveraging existing tools.**

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| HR-D1 | **Focused.** Health Reporter monitors the machines and services that Robin's databases depend on, and ties them to those databases. It uses existing tools and formats for remote monitoring, and expands if there is demand. It does not try to be the whole Datadog or Zabbix class. |
| HR-D2 | **The support rule.** If Robin offers support for a tool, it offers **all** of that tool's utilities, **without the painful text scripts** (a graphical interface instead), and **with import of that tool's existing configuration**. A tool whose feature list is not complete is not described as supported. |
| HR-D3 | **Alpha 0.4 tool: Nagios Core only.** Its feature set is complete in 0.4 (section 5). Prometheus exporter reading follows after 0.4 and is not called supported until its own feature list is complete. |
| HR-D4 | **Robin is the engine.** Robin schedules and runs the checks itself, keeps the states, and provides the graphical configuration. No Nagios server is needed. |
| HR-D5 | **Target feature set: Nagios Core.** Nagios XI's extra features are not copied. |
| HR-D6 | **Import and export of Nagios configuration:** import hosts, services, commands, contacts, time periods and templates from Nagios files, edit graphically, and export back to Nagios files so people can leave or run both. |
| HR-D7 | **Checks run in Robin only** in 0.4, including while locked or minimised. The master application coordinates monitoring across the organisation later. |
| HR-D8 | **History in a local store with rollups:** recent samples in full, older ones as hourly and daily summaries, with set retention. |
| HR-D9 | **Command execution is off until an administrator enables it, and is restricted:** a specific permission to define commands; commands run only from configured plugin folders, as the Robin user, with macro values escaped and every run logged. |
| HR-D10 | **Engines on Linux, Windows and macOS** in 0.4. The platform teams qualify the Windows and macOS engines (section 9). |
| HR-D11 | **Database-aware checks are built in** as service types (section 6). |
| HR-D12 | **Nagios-style reports are built on Analytics:** the monitoring history is an Analytics data source and the reports are displays over it. |
| HR-D14 | **Passive results in 0.4:** intake of check results pushed by other systems, on a listener that is **off by default** and authenticated by a **token per sender** (answers 2026-12-03, section 11). |
| HR-D15 | **Scale target:** one Robin on a workstation handles **500 hosts and 5,000 services**, tested over a seven-day run. |
| HR-D13 | **Prometheus exporters** are in the 0.4 source list (owner) but not offered as "supported" until complete (HR-D2); see section 8. |

## 2. Principles

1. **Clean room.** Nagios Core is GPL; Robin is under the PostgreSQL Licence. Nothing is copied from Nagios code, documentation text or its plugins. The configuration file format and the documented behaviour are reproduced from public descriptions, with the behaviour proved by tests (section 12). Third-party items need their licence and attribution recorded (`AGENTS.md`, 2026-11-29).
2. **Plugins are not bundled.** The Nagios check plugins are separate programs, usually installed from the operating system's monitoring-plugins package. Robin runs the ones installed and does not ship them (`AGENTS.md`, 2026-11-13: no bundled vendor utilities, host binary path passthrough).
3. **Graphical first.** Every Nagios object and option has a typed form control. No raw configuration text box; the text format exists only for import and export.
4. **Honest states.** UNKNOWN and *stale* are real states, never shown as OK. A check that has not run shows "not yet checked".
5. **Standalone.** Nothing requires the master. Passing results to a master is later.
6. **Display-only dashboards; collectors independent of viewers** (existing direction). Checks keep running while Robin is locked or minimised.
7. **Credentials** for remote checks live in the encrypted store, never in the configuration files or exports.
8. **Nothing outward by itself.** Notifications that leave the machine (e-mail, commands) follow the same reviewed, switched-on rule as other outward effects.
9. **Descriptor-driven, design-system-only, plain language** (existing UI rules).

## 3. Structure of the module

* **Left drawer: the Monitor Navigator.** Hosts and host groups, services and service groups, contacts, time periods, commands, templates. Status colours on each.
* **Surfaces** (sub-tabs of one module):
  1. **Status:** the tactical overview, host and service lists, problems, the map.
  2. **Configure:** forms for every object; import and export.
  3. **Control:** downtime, acknowledgements, comments, forced checks, enable and disable.
  4. **Reports:** the Nagios-style reports as Analytics displays.
  5. **Engine:** the monitoring process status, performance, scheduling queue and event log.
* **Right drawer:** properties and history of the selected host or service.
* **Existing foundation:** the collector and monitoring back end for databases (`workspace/monitoring_host.py`, `monitoring_fleet.py`, `monitoring_findings.py`, `monitoring_delegation.py`), the report scheduler and report delivery, dashboard definitions, and the Analytics display model. There is **no** machine, process or service monitoring today, and no check scheduler, plugin runner or alert evaluation.

## 4. What Robin adds to Nagios

* **Databases as first-class services** tied to the host that carries them (section 6).
* **Plain-language forms** and validation instead of configuration text, with an explanation of each option.
* **Reports as editable Analytics displays**, sharing and scheduling included.
* **Incidents and on-call:** an alert starts an incident (Project Manager, `docs/PROJECT_MANAGER.md`); maintenance windows and on-call rotations from Project Manager apply (section 7).
* **The attention feed, tray and user dashboard** (`docs/USER_DASHBOARD.md`), so a failure on a monitored machine reaches a person who has Robin minimised.

## 5. Nagios Core parity matrix (HR-NAG)

Every row is **in Alpha 0.4** (HR-D2, HR-D3). The disposition says how Robin provides it. "Form" means a typed graphical control. Rows are from the public description of Nagios Core; any feature found missing from this list is a defect in this document.

### 5.1 Objects and configuration (HR-NAG-CFG)

| ID | Nagios feature | Robin |
| --- | --- | --- |
| HR-NAG-CFG-01 | Hosts: address, parents, check command, check period, intervals, attempts, notifications, flapping, custom variables | Form; parents shown as a dependency tree |
| HR-NAG-CFG-02 | Host groups | Form; membership by pick-list |
| HR-NAG-CFG-03 | Services: host, description, check command and arguments, intervals, attempts, notifications, flapping, custom variables | Form; arguments as named fields per command |
| HR-NAG-CFG-04 | Service groups | Form |
| HR-NAG-CFG-05 | Contacts: addresses, notification options and periods, commands | Form; may link to a Robin user and to an on-call rotation |
| HR-NAG-CFG-06 | Contact groups | Form |
| HR-NAG-CFG-07 | Time periods, including exceptions and exclusions | Calendar-style editor |
| HR-NAG-CFG-08 | Commands (check, notification, event handler) with macros | Form; macro picker; command subject to HR-D9 |
| HR-NAG-CFG-09 | Templates with inheritance (use, register off) | Template objects; inherited values shown with their source |
| HR-NAG-CFG-10 | Custom variables (`_NAME`) | Named custom fields |
| HR-NAG-CFG-11 | Host and service dependencies | Form; shown in the dependency view |
| HR-NAG-CFG-12 | Host and service escalations | Form |
| HR-NAG-CFG-13 | Macros: standard, on-demand, custom, resource (`$USERn$`) | Macro reference in the form; resource macros held as protected values |
| HR-NAG-CFG-14 | Main configuration options (intervals, timeouts, retention, logging, performance data, freshness, flap detection, event handlers, external commands) | **Engine settings** form with every option explained |
| HR-NAG-CFG-15 | Configuration verification (the preflight check) | A "check configuration" action that lists errors and warnings in plain language |

### 5.2 Checking (HR-NAG-CHK)

| ID | Nagios feature | Robin |
| --- | --- | --- |
| HR-NAG-CHK-01 | Active host and service checks run on a schedule with intervals, retry intervals and check periods | The check scheduler |
| HR-NAG-CHK-02 | Plugin interface: exit code 0, 1, 2, 3 and text output with optional performance data after a `|` | Plugin runner, run under HR-D9 |
| HR-NAG-CHK-03 | Check timeouts and plugin timeouts | Engine settings |
| HR-NAG-CHK-04 | Soft and hard states; maximum check attempts; retry logic | State engine |
| HR-NAG-CHK-05 | Host reachability through parent hosts (UNREACHABLE) | Dependency-aware state engine |
| HR-NAG-CHK-06 | Passive checks and freshness checking | Intake of passive results (section 11, decision) |
| HR-NAG-CHK-07 | Performance data parsed and stored | Parsed into the history store; units, warning and critical values, minimum and maximum |
| HR-NAG-CHK-08 | Flap detection with low and high thresholds and state-change history | State engine |
| HR-NAG-CHK-09 | Obsessive-compulsive host and service processing | Provided for completeness (hands results to a command); off by default |
| HR-NAG-CHK-10 | Remote execution (NRPE) client, and agents on Windows (NSClient++) reached through it | Built-in client; no agent of Robin's own |
| HR-NAG-CHK-11 | Scheduling: initial spread, check latency, parallelisation, reaper | Engine settings and the scheduling queue view |

### 5.3 Notifications and alert logic (HR-NAG-NOT)

| ID | Nagios feature | Robin |
| --- | --- | --- |
| HR-NAG-NOT-01 | Notifications on down, unreachable, recovery, warning, critical, unknown, flapping and downtime events | Notification rules per contact; command-based delivery under HR-D9, plus the built-in tray and e-mail |
| HR-NAG-NOT-02 | Notification intervals, first-notification delay, notification periods, and which states notify | Form |
| HR-NAG-NOT-03 | Escalations | As HR-NAG-CFG-12 |
| HR-NAG-NOT-04 | Suppression: downtime, acknowledgement, flapping, dependencies, disabled notifications | State engine |
| HR-NAG-NOT-05 | Notification logs | Event log and notification report |

### 5.4 Event handlers (HR-NAG-EVT)

| ID | Nagios feature | Robin |
| --- | --- | --- |
| HR-NAG-EVT-01 | Global and per-object event handlers on state change | Form; commands under HR-D9, **off by default** |
| HR-NAG-EVT-02 | Handlers run for soft and hard changes with state-type macros | State engine |

### 5.5 Control: downtime, acknowledgements, comments, commands (HR-NAG-CTL)

| ID | Nagios feature | Robin |
| --- | --- | --- |
| HR-NAG-CTL-01 | Scheduled downtime for hosts and services, fixed and flexible, with propagation to child hosts | Form; **linked to the Project Manager window calendar** |
| HR-NAG-CTL-02 | Acknowledgements (sticky or not, with notification, persistent) | Buttons on the problem; the acknowledgement is also the first step of an incident |
| HR-NAG-CTL-03 | Comments on hosts and services | Form |
| HR-NAG-CTL-04 | Force an immediate check; enable or disable checks, notifications, flap detection, event handlers, passive checks, per object or globally | Buttons and a global control panel |
| HR-NAG-CTL-05 | The external command interface (all named commands) | Provided as a Robin **action interface** with the same effects. The local file or pipe intake is **not in 0.4** (decision 2, with the parity tension noted there) |

### 5.6 Status views (HR-NAG-VIEW)

| ID | Nagios view | Robin |
| --- | --- | --- |
| HR-NAG-VIEW-01 | Tactical overview | The Status surface and a user dashboard tile |
| HR-NAG-VIEW-02 | Host detail, service detail, problem views (unhandled, all) | Lists with filters, colours and sorting |
| HR-NAG-VIEW-03 | Host group and service group overview, summary and grid | Group views |
| HR-NAG-VIEW-04 | Status map (layout of hosts by parent) | Rendered by the shared diagram libraries; the old 3-D map is not copied |
| HR-NAG-VIEW-05 | Network outages (hosts causing unreachable children) | Problems view |
| HR-NAG-VIEW-06 | Comments, downtime, scheduling queue, process and performance information | Control and Engine surfaces |
| HR-NAG-VIEW-07 | Configuration viewer | Read-only view of every object |

### 5.7 Reports (HR-NAG-REP; HR-D12, built on Analytics)

| ID | Nagios report | Robin |
| --- | --- | --- |
| HR-NAG-REP-01 | Availability for hosts, services and groups over a period, with scheduled downtime and assumed states | Analytics display |
| HR-NAG-REP-02 | Trends (state over time) | Analytics display |
| HR-NAG-REP-03 | Histogram of alerts | Analytics display |
| HR-NAG-REP-04 | Alert history and alert summary | Analytics display and list |
| HR-NAG-REP-05 | Notification history | Analytics display and list |
| HR-NAG-REP-06 | Event log | Engine surface |
| HR-NAG-REP-07 | Performance graphs from performance data | Analytics display over the rollups |

### 5.8 Import, export and the ecosystem (HR-NAG-IMP)

| ID | Capability | Robin |
| --- | --- | --- |
| HR-NAG-IMP-01 | Import object definition files (hosts, services, commands, contacts, time periods, groups, templates, dependencies, escalations) and the main configuration | Import with a preview and a plain-language report of anything not imported or changed |
| HR-NAG-IMP-02 | Import resource macros | Held as protected values; never exported in clear |
| HR-NAG-IMP-03 | Export the same objects back to files that Nagios Core accepts | Export; round-trip tests (section 12) |
| HR-NAG-IMP-04 | Import and export of state retention | Optional |
| HR-NAG-IMP-05 | Distributed monitoring (several engines reporting to one) | Provided later through the master (HR-D7) |

### 5.9 Containment hierarchy (HR-ORG; owner, 2026-12-03)

The Monitor Navigator is a tree because the estate is nested: a database with a locking problem is in a server, which is in a rack, in a point of presence, in a division of a company, owned by a larger organisation. One machine can also be monitored for many states and only one may be failing, so the person drills in from the top to the exact detail.

| ID | Capability | Note |
| --- | --- | --- |
| HR-ORG-01 | A **containment hierarchy with user-defined levels** (for example organisation, division, site or point of presence, rack, server, service or database) | Levels and their names are the user's; a small estate can have two levels |
| HR-ORG-02 | **Status rolls up:** every parent shows the worst status of everything below it, with counts (1 critical of 240) | Unknown and stale are shown as such and roll up as their own state |
| HR-ORG-03 | **Drill in** from the top to the failing object and its detail; the tree can be filtered to problems | The default view opens to the problems |
| HR-ORG-04 | Containment is **separate from Nagios host groups and parents,** which keep their own meaning (groups for notification and reports; parents for reachability) | A host may be in several groups and one place in the hierarchy |
| HR-ORG-05 | The hierarchy can be **filled from the asset registry** (racks, sites, servers) and edited by hand | `PM-AST`; changes show as differences, never silently overwrite |
| HR-ORG-06 | The same hierarchy drives the **landscape diagrams** and the user dashboard's Machines tile | `docs/DESIGN_PLANNING.md` |
| HR-ORG-07 | Reports and notifications can be scoped to a point in the hierarchy ("everything in this site") | Availability and alert reports by level |

### 5.10 Attachments on items (HR-ATT; owner, 3 December 2026)

**This is Health Reporter's use of the shared attachment capability in `docs/ATTACHMENTS.md`** (owner: one capability for every module, any kind of document or image, and links, for example a manual PDF or a vendor drivers page). The rules there apply; the rows below name the Health Reporter items and uses.

Owner: *"We should allow images to be attached to items; many times a photo has been a godsend when explaining things to a remote tech."* Mockup: `docs/en_US/design_assets/health_reporter/11-host-detail.html` (Photos tab and card; Handle > Attach photo on every Status screen).

| ID | Requirement | Note |
| --- | --- | --- |
| HR-ATT-01 | A **photo can be attached to any monitored item**: host, service, host or service group, and any level of the containment hierarchy (site, rack, and so on) | Typical uses: the rack front, cabling, a device label, a screen, a fault light |
| HR-ATT-02 | Attach **photos, documents of any kind (for example a user-manual PDF) and links (for example a vendor drivers page)** by choosing a file, pasting or dragging in; each has a title or caption, who added it and when | Types, limits and the deny list are set in `docs/ATTACHMENTS.md` (AT-02, AT-06, AT-08) |
| HR-ATT-03 | Photos **show as thumbnails** on the item's detail, on its rack or site, and open full size with the caption; they can be removed by their owner and by an administrator | Removing a photo is recorded in the activity journal |
| HR-ATT-04 | A photo can be **added to a comment, an acknowledgement or a downtime** so the person handling it sees it in place | Comments keep their text; the photo is a linked attachment |
| HR-ATT-05 | A photo can be **used in a report or an incident report** (Reporting image block) and **linked from an incident** (Project Manager) | The report names the photo and its date; a photo is never included in a send without the sender choosing it |
| HR-ATT-06 | Photos are **stored in the local Robin store**, not in DDN or Git, and **never leave Robin automatically**: not in notifications, e-mail or exports unless the person chooses | Outward effects stay off by default (as for every outward effect in this module) |
| HR-ATT-07 | A photo can be marked **sensitive** (for example a server room or a screen showing names); sensitive photos are hidden from roles without the permission and are left out of reports unless chosen | Location data in the file is offered for removal when the photo is attached (**proposed**) |

**Decided (owner, 3 December 2026): one shared capability for every module,** specified in `docs/ATTACHMENTS.md`.

## 6. Database-aware services (HR-DB, HR-D11)

Built-in service types on Robin's own drivers, tied to the host that carries the database and usable in any Nagios object (service, dependency, escalation, report):

* Connection up and latency.
* Replication lag and replica state.
* Backup age and last restore-drill result (shares data with `PM-SYS-02` and `DM-OPS-06`).
* Long-running transactions, lock waits, session counts.
* Disk and size growth for the database.
* Version and support end date (`PM-SYS-01`).

A database service and its host's services appear together, so "database slow while the host is out of memory" is one view.

## 7. Connections to other modules

| Module | Connection |
| --- | --- |
| Project Manager | Windows from the calendar become scheduled downtime; on-call rotations say who a notification addresses; an acknowledged alert starts an incident; runbooks open beside the alert; assets are the hosts (a host can link to its asset) |
| Data & Engine Manager | Database metrics stay there; this module adds host metrics and joins them; connection state feeds the same attention feed |
| Analytics | Owns the report displays; monitoring history is a data source (HR-D12) |
| Reporting | Scheduled monitoring reports use the report scheduler and delivery |
| User dashboard | Status tiles, problems, and the tray alert for a failure on a monitored machine |
| Master | Later: aggregation across Robins, distributed monitoring, shared configuration |

## 8. Prometheus (after Alpha 0.4)

The owner included Prometheus exporters in the source list. Under HR-D2 it is not called supported until its feature list is complete. A separate parity matrix will be written for it (scraping, labels, queries, alert rules, recording rules, targets) before it is offered. Until then Robin may read an exporter's metrics as a plain check source **without** claiming Prometheus support.

## 9. Platforms (HR-D10)

* The check scheduler, state engine and store are one cross-platform engine in the Robin process, independent of the user interface.
* **Linux:** built and checked here. **Windows and macOS:** the platform teams must supply and qualify the engine, the plugin-folder rules, the escaping of macro values for each shell, and the resident behaviour. Plugins that are Unix programs will not run on Windows; Windows targets are checked remotely (NRPE with NSClient++) or with Windows-native plugins the user installs.
* No claim of Windows or macOS support is made until their evidence exists.

## 10. Security

* **Command execution is off until an administrator turns it on** (HR-D9); defining a command needs a specific permission; commands run only from configured folders; the Robin user runs them; macro values are escaped for the command's shell; every run is logged with who defined the command.
* Credentials for NRPE, SSH-style access or SNMP-style access are in the encrypted store, referenced by id.
* An exported configuration never contains a credential or a resource macro value.
* Intake of passive results (HR-NAG-CHK-06) needs a network listener on the Robin machine: off by default, authenticated, with a token per sender (section 11).
* Checks are read-only by design; event handlers that change things are the user's own commands under the rules above.
* Row, column and domain security still waits for SBsql.

## 11. Decisions answered, 2026-12-03

1. **Passive results:** in 0.4, off by default, token per sender (HR-D14).
2. **External command interface** (a local file or pipe taking Nagios external commands): **not in 0.4.** Robin's action interface provides the same effects (HR-NAG-CTL-05). **Tension to resolve:** HR-D2 says a supported tool is supported in full. Until the file interface exists, Robin must not describe its Nagios support as complete; it says "Nagios Core compatible, except the external command file interface". The owner may prefer to include the interface in 0.4.
3. **Scale target:** 500 hosts and 5,000 services (HR-D15).
4. **Retention defaults:** full samples 14 days, hourly summaries 90 days, daily summaries 2 years, each configurable.
5. **Contacts:** may be linked to a Robin user or be a plain address.
6. **Plugin sourcing** on Windows and macOS: documented installation of the monitoring-plugins package for each system; Windows targets through NSClient++.
7. **Conformance:** a real Nagios Core may be run as an external comparison in tests, never shipped.
8. **Status map:** in 0.4, on `network.basic@1` with hosts and their parents.

## 11b. Decisions from the screen review, 3 December 2026

Owner answers on the working screens (`docs/UI_HEALTH_REPORTER_SCREENS.md`; the screens are approved):

9. **Monitor Navigator:** one drawer with a Containment / Objects switch (resolves the difference between section 3 and HR-ORG).
10. **Acknowledge offers to start an incident**, ticked by default for a CRITICAL or DOWN hard state and unticked for warnings; the incident is created only after Acknowledge is pressed.
11. **Import continues past errors:** objects with errors are skipped, listed and can be re-imported.
12. **A flapping host counts as a warning** in roll-ups and the Home figures while its Nagios state stays UP; the status word is FLAPPING.
13. **Rack downtime includes dependent (child) hosts by default** and offers a Project Manager window link; fixed or flexible follows Nagios.
14. **Attachments on items** (photos, documents, links; section 5.10, HR-ATT), as a shared capability for all modules (`docs/ATTACHMENTS.md`).
15. **Reports are Analytics displays** with the Nagios options as chips (period, downtime handling, hard states only), not a separate options page.
16. **The import wizard has no left drawer.**
17. **Still undecided:** the Nagios external command file (decision 2 above remains the working position; the tension with HR-D2 is unresolved).

## 11c. Decisions from the parity-screen review, 3 December 2026

Owner answers on the added parity screens (`docs/UI_HEALTH_REPORTER_SCREENS.md`, screens 21 to 34):

* **HR-D17 Command "try it":** *Show what would run* (macros expanded, nothing run) is always available; *Run once* is available only when command execution is on (administrator, Engine settings).
* **HR-D18 Event handlers** (HR-NAG-EVT-01) need three gates: command execution on, the handler switch on, and an **approved command version**. A changed command is a new draft that is not active until an **administrator** approves it.
* **HR-D19 Dependencies are separate from parents:** a parent makes its children UNREACHABLE; a dependency only holds back checks or messages while the child keeps its last state and the log says why.
* **HR-D20 Stale passive results:** a passive check that stops reporting shows **UNKNOWN, STALE: not heard since <time>**, never OK, and counts as **unknown time** in availability reports. Freshness is an engine setting with an extra wait per object.
* **HR-D21 Checks switched off on one object** show **UNKNOWN "checks off"**, never OK, and count as unknown time.
* **HR-D22 Export to Nagios format omits Robin-only items** (the built-in database services have no plugin); they are listed in the export preview as *not exported*. Containment is written as a custom field `_PLACE` (**proposed**).
* **HR-D23 The passive listener is off by default** (HR-D14); the export and import wizards have no left drawer; the full event log is on the Engine surface.

## 11d. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

* **HR-D24 "Unhandled"** (HR-NAG-VIEW-02; GAP-HR-02). A problem is **unhandled** when it is in a problem state (hosts: DOWN or UNREACHABLE; services: WARNING, CRITICAL or UNKNOWN), is **not acknowledged**, is **not in scheduled downtime**, and, for a service, its **host is UP**. Hard and soft states both count and the state type is shown.
* **HR-D25 Stale passive checks** (HR-NAG-CHK-06; GAP-HR-12). "Expected every" is set in **minutes** per passive check; the extra wait defaults to **60 seconds** (as Nagios freshness); at stale time the state becomes **UNKNOWN, STALE** (HR-D20) and **notifies under the object's normal UNKNOWN rules**.
* **HR-D26 Passive intake** (HR-D14; GAP-HR-19). An **HTTPS listener in the style of NRDP**: a sender token plus a list of results (host, service, state, output, performance data). **Off by default.** Robin generates the certificate, which an administrator can replace; the **administrator sets the port** (none until then). Each token lists the **hosts or groups it may report for**; other results are rejected and logged. A fixed per-sender rate limit applies. The older NSCA wire format is not offered.
* **HR-D27 Control permissions** (GAP-HR-05, GAP-HR-15). **Acknowledge, schedule downtime and force a check** are held by ordinary users (editors). **Switching global features, defining commands, approving a command version, running a command once and enabling event handlers** are administrator-only. Keys are in `docs/PERMISSION_REGISTER.md`.
* **HR-D28 Acknowledge to incident** (GAP-HR-04; with PM-D25). The incident is created with the title "<object>: <state>", severity from the state (CRITICAL or DOWN high, WARNING medium), the current on-call name as assignee, the object's runbook link if one exists, and the acknowledge time as its start.
* **HR-D29 Main configuration options** (HR-NAG-CFG-14, HR-NAG-IMP-01; GAP-HR-10, GAP-HR-17). Every valid `nagios.cfg` option that Robin does not map to an Engine settings field is **kept as a carried setting**: stored unchanged, shown read-only in Engine settings, and written back on export, so a round trip loses nothing. Each option's disposition (Mapped, Kept, Skipped, Obsolete) is listed in section 5.11.

## 12. Acceptance (proposed)

1. **Import and round trip.** A set of real Nagios configurations (small, medium and one with templates, dependencies and escalations) imports with a report of anything changed, and exports to files Nagios Core accepts that behave the same.
2. **Behaviour conformance.** For the same configuration and a scripted sequence of plugin results, Robin's soft and hard state changes, flapping, notifications, escalations, downtime effects and reachability decisions match a reference run of Nagios Core (the reference is an external test oracle, not shipped).
3. **Parity.** Every row of section 5 is built, reachable from a menu, and has a test.
4. **Database services.** Each service in section 6 works for each of the six supported engines, or says plainly that the engine cannot provide it.
5. **Resident.** A seven-day run, minimised and locked, with a stated check load and bounded memory, keeps checking and delivers an alert to the tray.
6. **Security.** With commands disabled nothing runs; with commands enabled only configured folders run; macro injection tests fail safely; an export contains no secrets.
7. **Reports.** The availability, trend, histogram and alert reports match Nagios figures for the same history.
8. **Interface.** Plain language everywhere; installed on entry and removed on exit; fifteen locales without a restart.

## 13. Implementation plan (proposed)

Each phase is reviewed by the owner before the next.

1. **Engine core:** the object model, the store and rollups, the check scheduler, plugin runner under HR-D9, state engine (soft and hard, flapping, reachability), the Nagios parser and exporter.
2. **Configure:** forms for every object, templates, the preflight check, import with report and export.
3. **Status and control:** the Status surface, downtime, acknowledgements, comments, forced checks, the attention feed and the tray alert.
4. **Notifications and escalations,** event handlers, the Project Manager links (windows, on-call, incidents, runbooks).
5. **Database-aware services** for the six engines.
6. **Reports** as Analytics displays; the Engine surface.
7. **Platforms:** Windows and macOS engines with the platform teams.
8. **Conformance and acceptance** (section 12). After Alpha 0.4: the Prometheus matrix, passive intake if deferred, and the master's distributed monitoring.
