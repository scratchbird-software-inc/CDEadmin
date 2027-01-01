# Health Reporter module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

## Refresh, 6 December 2026

Checked against the code. Changed rows: 0 states changed (this document's tables carry no state cells); one status statement annotated (section 3, "Existing foundation").
* HR-NAG-IMP-01 / HR-NAG-CFG-01 to 15 (reading): code exists, covered by tests, **not reachable from the interface**. `web/pgadmin/cdeadmin/health_reporter/nagios_parse.py` (object and `nagios.cfg` parser, loader, `split_command_call`) and `nagios_resolve.py` (template inheritance, reference checks); `tools/tests/test_nagios_config.py` (passing 2026-12-06). Nothing outside the tests imports `health_reporter` (grep of `web/` and `tools/`): no route, form, menu or descriptor. It covers reading and checking only: no exporter (HR-NAG-IMP-03), no resource-macro handling (IMP-02), no forms, no preflight action in the interface (CFG-15 exists as library findings only).
* Section 3 "no check scheduler, plugin runner or alert evaluation": still true (grep for plugin runner or check scheduler in `web/pgadmin/cdeadmin` finds only MySQL backup/check schedules). The `workspace/monitoring_*.py` foundation files exist.
* Section 12 and the V-HR-05 rule check (`docs/VERIFY_CHECKLIST.md`): the parser rules are tested against the author's own expectations only; no external Nagios comparison was run. unverified 2026-12-06.
* Not decided: every other row (state engine, notifications, control, status views, reports, containment, attachments, database-aware services, platforms) has no code that I found by grep; left as specified.
The "last reviewed" line is not changed: rows were not individually refreshed.

**Second pass, 6 December 2026: state per requirement group** ("none" = no code found by reading the monitoring files and by grep of `web/` and `tools/` for nagios, check_command, host_check, service_check, downtime, acknowledg; "partial" names the evidence; interface = reachable from a route or screen; test = a test file covers it).
* **HR-NAG-CFG (5.1): partial, library only.** Reading and checking of the object files and `nagios.cfg` exists (`health_reporter/nagios_parse.py`, `nagios_resolve.py`), tested (`tools/tests/test_nagios_config.py`), no interface, no forms, no store, no editing. CFG-01 to 13 as forms: none. CFG-14 (main options) and CFG-15 (preflight): reading and findings only.
* **HR-NAG-CHK (5.2): none.** No plugin runner, no state engine (soft/hard, attempts, flapping, reachability), no passive intake, no NRPE client. The only scheduler is the database collector sampler `workspace/monitoring.py` (`MonitoringRuntime`, process-local, interval sampling, `retain_samples` ring of 120 samples); it samples databases, it does not run plugins or keep Nagios states.
* **HR-NAG-NOT (5.3): none for Nagios notification logic; partial neighbour.** `workspace/mysql_alerts.py` (`MySQLAlerts`: rules, transitions, silence, delivery admission from collector samples; `tools/tests/test_mysql_alerts.py`) exists for MySQL-family collector metrics, wired in `workspace/mysql_monitoring_host.py`. It has no notification periods, intervals, escalations or contacts. `user_dashboard/attention.py` is the attention feed (route `/cdeadmin/user_dashboard/attention`, tests `test_user_dashboard_layout_attention.py`), the destination the module plans to use; nothing from Health Reporter posts to it.
* **HR-NAG-EVT (5.4): none.**
* **HR-NAG-CTL (5.5): none for hosts and services.** No downtime, comment, forced-check or external-command code (grep). The only acknowledgement is the attention feed item acknowledgement (`attention.py` `acknowledge`, route `/cdeadmin/user_dashboard/attention/<item_id>/acknowledge`), a different object from a host or service acknowledgement. The shared status vocabulary carries `downtime` and `acknowledged` flags as marks only (`static/js/cdeadmin_ui/status/statusVocabulary.js`, `StatusMark.jsx`, `web/regression/javascript/cdeadmin/StatusVocabulary.spec.jsx`), with no producer.
* **HR-NAG-VIEW (5.6): none** as Monitor Navigator, Status, map or configuration viewer; no such files under `static/js/cdeadmin_ui`. Partial neighbour: engine collector views for databases, routes `/cdeadmin/api/monitoring/{firebird,postgresql,mysql,mariadb,...}` (`workspace/monitoring_host.py`, `postgresql_monitoring_host.py`, `mysql_monitoring_host.py` and siblings) and the fleet projection (`monitoring_fleet.py`); these are database samples, not host and service states.
* **HR-NAG-REP (5.7): none.** No availability, trend, histogram or alert-history report. The only monitoring-to-Analytics path is `bi_jobs/monitoring_import.py` (static snapshot cards from a dashboard's observations, not history; `tools/tests/test_bi_monitoring_import.py`). `workspace/monitoring_history.py` is the ScratchBird archive of collector samples, not the local store with hourly and daily rollups of HR-D8.
* **HR-NAG-IMP (5.8): partial.** IMP-01 reading only (library, test, no interface). IMP-02, IMP-03, IMP-04, IMP-05: none.
* **HR-ORG (5.9): none.** No user-defined containment hierarchy or roll-up code.
* **HR-ATT (5.10): none in code.** The shared back end exists (`design_store/attachments.py`, `docs/ATTACHMENTS.md` section 6) but nothing in Health Reporter or elsewhere calls it. The host detail mock-up (`docs/en_US/design_assets/health_reporter/11-host-detail.html`) shows an Attachments tab, and the Status, group views and acknowledge mock-ups show an Attach action; the downtime mock-up (`16-control-downtime.html`) does not mention attachments (HR-ATT-04 names downtimes).
* **HR-DB (6): partial, as collectors, not as services.** Collectors for the six engines sample session, lock, long-transaction, replication and collector-availability data (which engine has which was read for PostgreSQL and MySQL only) and have routes and tests: PostgreSQL `providers/postgresql/monitoring.py` (locks, oldest transaction, replication lag; `tools/tests/test_postgresql_monitoring*.py`), MySQL and MariaDB hosts and `mysql_alerts.py` metrics (connection usage, oldest transaction, lock waits, replication errors, collector unavailable), Firebird (`workspace/monitoring_host.py`, `providers/firebird/monitoring.py`), SQLite and DuckDB hosts. `workspace/monitoring_findings.py` raises warnings (old transaction, backup state duration and so on). Not built: the services as Nagios objects usable in dependencies, escalations and reports; backup age and restore-drill result; version and support end date as a service (the PostgreSQL support policy `providers/postgresql/support_policy.py` exists as a table); host-and-database combined view.
* **Section 3 correction:** the sentence "no check scheduler, plugin runner or alert evaluation" is true for Nagios checks but not for databases: collector interval sampling (`MonitoringRuntime`) and MySQL-family alert evaluation (`MySQLAlerts`) exist. The statement of 6 December above ("still true") is corrected by this.

**Could not decide:** whether the PostgreSQL, Firebird, SQLite and DuckDB collectors have alert rules like `mysql_alerts.py` (only MySQL's was read); whether `monitoring_findings.py` is reachable from a screen; platform behaviour (section 9), the resident run and scale target (HR-D15): no evidence either way. The "last reviewed" line is still not changed: sections 5.11 (nagios.cfg mapping), 7 to 11e and 13 were not read row by row.

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"custom hardware and service monitoring in the class of Datadog, Dynatrace, New Relic,
Prometheus and Grafana, Zabbix, Nagios Core and XI, Checkmk, PRTG, SolarWinds Observability, Netdata, LogicMonitor and Site24x7."*
Refined in the planning session of 2026-12-03: **focused, leveraging existing tools.**

## Engine core, 10 December 2026

Section 13 phase 1 exists in `web/pgadmin/cdeadmin/health_reporter/` and is **reachable from the command line only** (`flask cde-health-import`, `cde-health-run`, `cde-health-status`, `cde-health-export`); no screen, form or menu reaches it, and it does not start with the application. The sections above that say there is no engine describe the state before this date.

* **Built:** the object model (templates, groups, parents, dependencies, weekly time periods and exclusions); the local store `health.fdb` with hourly and daily summaries and retention; the check scheduler; the plugin runner under HR-D9 (off by default, no shell, plugin folders only, bare environment, time limit, resource values masked and never stored); soft and hard states, reachability, flapping, dependency execution criteria; export with a round trip through the parser. Tests: `tools/tests/test_health_engine.py`, `test_nagios_config.py`.
* **Not built:** notifications, escalations, event handlers, downtime, acknowledgements, comments, passive results and freshness (the staleness rule exists as a function and nothing calls it), NRPE, database services, reports, dated time-period rules other than a plain ISO date (each is reported on import), restoring the schedule over a restart, flexible `nagios.cfg` options beyond intervals, timeouts, spread and flap thresholds.
* **Not verified:** behaviour against a real Nagios Core (acceptance 12.2); the seven-day run; Windows and macOS. A run with 500 hosts and 5,000 services used a stand-in plugin runner (about 77 results a second into the store on this workstation, against about 18 a second needed at 5-minute intervals), so process start-up cost at that scale is not measured.

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| HR-D1 | **Focused.** Health Reporter monitors the machines and services that Studio's databases depend on, and ties them to those databases. It uses existing tools and formats for remote monitoring, and expands if there is demand. It does not try to be the whole Datadog or Zabbix class. |
| HR-D2 | **The support rule.** If Studio offers support for a tool, it offers **all** of that tool's utilities, **without the painful text scripts** (a graphical interface instead), and **with import of that tool's existing configuration**. A tool whose feature list is not complete is not described as supported. |
| HR-D3 | **Alpha 0.4 tool: Nagios Core only.** Its feature set is complete in 0.4 (section 5). Prometheus exporter reading follows after 0.4 and is not called supported until its own feature list is complete. |
| HR-D4 | **Studio is the engine.** Studio schedules and runs the checks itself, keeps the states, and provides the graphical configuration. No Nagios server is needed. |
| HR-D5 | **Target feature set: Nagios Core.** Nagios XI's extra features are not copied. |
| HR-D6 | **Import and export of Nagios configuration:** import hosts, services, commands, contacts, time periods and templates from Nagios files, edit graphically, and export back to Nagios files so people can leave or run both. |
| HR-D7 | **Checks run in Studio only** in 0.4, including while locked or minimised. The master application coordinates monitoring across the organisation later. |
| HR-D8 | **History in a local store with rollups:** recent samples in full, older ones as hourly and daily summaries, with set retention. |
| HR-D9 | **Command execution is off until an administrator enables it, and is restricted:** a specific permission to define commands; commands run only from configured plugin folders, as the Studio user, with macro values escaped and every run logged. |
| HR-D10 | **Engines on Linux, Windows and macOS** in 0.4. The platform teams qualify the Windows and macOS engines (section 9). |
| HR-D11 | **Database-aware checks are built in** as service types (section 6). |
| HR-D12 | **Nagios-style reports are built on Analytics:** the monitoring history is an Analytics data source and the reports are displays over it. |
| HR-D14 | **Passive results in 0.4:** intake of check results pushed by other systems, on a listener that is **off by default** and authenticated by a **token per sender** (answers 2026-12-03, section 11). |
| HR-D15 | **Scale target:** one Studio on a workstation handles **500 hosts and 5,000 services**, tested over a seven-day run. |
| HR-D13 | **Prometheus exporters** are in the 0.4 source list (owner) but not offered as "supported" until complete (HR-D2); see section 8. |

## 2. Principles

1. **Clean room.** Nagios Core is GPL; Studio is under the PostgreSQL Licence. Nothing is copied from Nagios code, documentation text or its plugins. The configuration file format and the documented behaviour are reproduced from public descriptions, with the behaviour proved by tests (section 12). Third-party items need their licence and attribution recorded (`AGENTS.md`, 2026-11-29).
2. **Plugins are not bundled.** The Nagios check plugins are separate programs, usually installed from the operating system's monitoring-plugins package. Studio runs the ones installed and does not ship them (`AGENTS.md`, 2026-11-13: no bundled vendor utilities, host binary path passthrough).
3. **Graphical first.** Every Nagios object and option has a typed form control. No raw configuration text box; the text format exists only for import and export.
4. **Honest states.** UNKNOWN and *stale* are real states, never shown as OK. A check that has not run shows "not yet checked".
5. **Standalone.** Nothing requires the master. Passing results to a master is later.
6. **Display-only dashboards; collectors independent of viewers** (existing direction). Checks keep running while Studio is locked or minimised.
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
* **Existing foundation:** the collector and monitoring back end for databases (`workspace/monitoring_host.py`, `monitoring_fleet.py`, `monitoring_findings.py`, `monitoring_delegation.py`), the report scheduler and report delivery, dashboard definitions, and the Analytics display model. There is **no** machine, process or service monitoring today, and no check scheduler, plugin runner or alert evaluation. *(6 December 2026: still true, apart from the Nagios configuration reader in `health_reporter/`, see the refresh section.)*

## 4. What Studio adds to Nagios

* **Databases as first-class services** tied to the host that carries them (section 6).
* **Plain-language forms** and validation instead of configuration text, with an explanation of each option.
* **Reports as editable Analytics displays**, sharing and scheduling included.
* **Incidents and on-call:** an alert starts an incident (Project Manager, `docs/PROJECT_MANAGER.md`); maintenance windows and on-call rotations from Project Manager apply (section 7).
* **The attention feed, tray and user dashboard** (`docs/USER_DASHBOARD.md`), so a failure on a monitored machine reaches a person who has Studio minimised.

## 5. Nagios Core parity matrix (HR-NAG)

Every row is **in Alpha 0.4** (HR-D2, HR-D3). The disposition says how Studio provides it. "Form" means a typed graphical control. Rows are from the public description of Nagios Core; any feature found missing from this list is a defect in this document.

### 5.1 Objects and configuration (HR-NAG-CFG)

| ID | Nagios feature | Studio |
| --- | --- | --- |
| HR-NAG-CFG-01 | Hosts: address, parents, check command, check period, intervals, attempts, notifications, flapping, custom variables | Form; parents shown as a dependency tree |
| HR-NAG-CFG-02 | Host groups | Form; membership by pick-list |
| HR-NAG-CFG-03 | Services: host, description, check command and arguments, intervals, attempts, notifications, flapping, custom variables | Form; arguments as named fields per command |
| HR-NAG-CFG-04 | Service groups | Form |
| HR-NAG-CFG-05 | Contacts: addresses, notification options and periods, commands | Form; may link to a Studio user and to an on-call rotation |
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

| ID | Nagios feature | Studio |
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
| HR-NAG-CHK-10 | Remote execution (NRPE) client, and agents on Windows (NSClient++) reached through it | Built-in client; no agent of Studio's own |
| HR-NAG-CHK-11 | Scheduling: initial spread, check latency, parallelisation, reaper | Engine settings and the scheduling queue view |

### 5.3 Notifications and alert logic (HR-NAG-NOT)

| ID | Nagios feature | Studio |
| --- | --- | --- |
| HR-NAG-NOT-01 | Notifications on down, unreachable, recovery, warning, critical, unknown, flapping and downtime events | Notification rules per contact; command-based delivery under HR-D9, plus the built-in tray and e-mail |
| HR-NAG-NOT-02 | Notification intervals, first-notification delay, notification periods, and which states notify | Form |
| HR-NAG-NOT-03 | Escalations | As HR-NAG-CFG-12 |
| HR-NAG-NOT-04 | Suppression: downtime, acknowledgement, flapping, dependencies, disabled notifications | State engine |
| HR-NAG-NOT-05 | Notification logs | Event log and notification report |

### 5.4 Event handlers (HR-NAG-EVT)

| ID | Nagios feature | Studio |
| --- | --- | --- |
| HR-NAG-EVT-01 | Global and per-object event handlers on state change | Form; commands under HR-D9, **off by default** |
| HR-NAG-EVT-02 | Handlers run for soft and hard changes with state-type macros | State engine |

### 5.5 Control: downtime, acknowledgements, comments, commands (HR-NAG-CTL)

| ID | Nagios feature | Studio |
| --- | --- | --- |
| HR-NAG-CTL-01 | Scheduled downtime for hosts and services, fixed and flexible, with propagation to child hosts | Form; **linked to the Project Manager window calendar** |
| HR-NAG-CTL-02 | Acknowledgements (sticky or not, with notification, persistent) | Buttons on the problem; the acknowledgement is also the first step of an incident |
| HR-NAG-CTL-03 | Comments on hosts and services | Form |
| HR-NAG-CTL-04 | Force an immediate check; enable or disable checks, notifications, flap detection, event handlers, passive checks, per object or globally | Buttons and a global control panel |
| HR-NAG-CTL-05 | The external command interface (all named commands) | Provided as a Studio **action interface** with the same effects. The local file or pipe intake is **not in 0.4** (decision 2, with the parity tension noted there) |

### 5.6 Status views (HR-NAG-VIEW)

| ID | Nagios view | Studio |
| --- | --- | --- |
| HR-NAG-VIEW-01 | Tactical overview | The Status surface and a user dashboard tile |
| HR-NAG-VIEW-02 | Host detail, service detail, problem views (unhandled, all) | Lists with filters, colours and sorting |
| HR-NAG-VIEW-03 | Host group and service group overview, summary and grid | Group views |
| HR-NAG-VIEW-04 | Status map (layout of hosts by parent) | Rendered by the shared diagram libraries; the old 3-D map is not copied |
| HR-NAG-VIEW-05 | Network outages (hosts causing unreachable children) | Problems view |
| HR-NAG-VIEW-06 | Comments, downtime, scheduling queue, process and performance information | Control and Engine surfaces |
| HR-NAG-VIEW-07 | Configuration viewer | Read-only view of every object |

### 5.7 Reports (HR-NAG-REP; HR-D12, built on Analytics)

| ID | Nagios report | Studio |
| --- | --- | --- |
| HR-NAG-REP-01 | Availability for hosts, services and groups over a period, with scheduled downtime and assumed states | Analytics display |
| HR-NAG-REP-02 | Trends (state over time) | Analytics display |
| HR-NAG-REP-03 | Histogram of alerts | Analytics display |
| HR-NAG-REP-04 | Alert history and alert summary | Analytics display and list |
| HR-NAG-REP-05 | Notification history | Analytics display and list |
| HR-NAG-REP-06 | Event log | Engine surface |
| HR-NAG-REP-07 | Performance graphs from performance data | Analytics display over the rollups |

### 5.8 Import, export and the ecosystem (HR-NAG-IMP)

| ID | Capability | Studio |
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
| HR-ATT-06 | Photos are **stored in the local Studio store**, not in DDN or Git, and **never leave Studio automatically**: not in notifications, e-mail or exports unless the person chooses | Outward effects stay off by default (as for every outward effect in this module) |
| HR-ATT-07 | A photo can be marked **sensitive** (for example a server room or a screen showing names); sensitive photos are hidden from roles without the permission and are left out of reports unless chosen | Location data in the file is offered for removal when the photo is attached (**proposed**) |

**Decided (owner, 3 December 2026): one shared capability for every module,** specified in `docs/ATTACHMENTS.md`.

### 5.11 Main configuration options (nagios.cfg) mapping (HR-NAG-CFG-14, HR-NAG-IMP-01)

**To verify:** the Nagios default values in this table, and whether a few options exist in every 4.x release (`enable_embedded_perl`, `use_embedded_perl_implicitly`, `check_for_updates`, `query_socket`, `host_down_disable_service_checks`, `service_check_timeout_state`), were written from memory of the public documentation, not checked against it. Check them against the Nagios Core documentation, or a real Nagios Core run as an external comparison (decision 7), before the table is relied on (`docs/VERIFY_CHECKLIST.md` V-HR-04). `p1_file` is marked Skipped, not Obsolete.

Section 5.1 promises an Engine settings form for the main-configuration options (HR-NAG-CFG-14, screen 25) and an import that reports what it did not take (HR-NAG-IMP-01). This table gives every main-configuration directive of Nagios Core 4.x a fixed fate, so that importing a main configuration file and exporting it again loses nothing (owner decision, 3 December 2026). Each option has one of four dispositions:

* **Mapped:** Studio has a named field for it on the Engine settings form, in the group where the screen puts it (Checking; Remembering; Stale results and flapping; Commands and outward effects). Where the screen shows no such field yet, the group is named and the entry says "field to be added".
* **Kept:** a valid option Studio does not map to a field. It is stored unchanged as a read-only *carried setting*, shown in the unmapped list on the Engine settings screen, and written back unchanged on export.
* **Skipped:** not applicable to Studio, with the reason given. It is listed on import and still written back on export when the source file had it.
* **Obsolete:** removed or ignored in Nagios Core 4. It is reported on import and not stored.

Rules for every row. Importing a value never switches on an outward effect: command execution (HR-D9), event handlers (HR-D18), the passive listener (HR-D14) and notices stay off until an administrator turns them on in Engine settings, and the import report shows what the file asked for. Defaults are those of the public Nagios documentation and sample file and are shown so an absent option can be told from a set one. Studio's own fields not found in Nagios (Allow commands to run, Plugin folders, the retention days, Plugin timeout, Looks back over) have no row here, because they have no `nagios.cfg` option. A directive missing from this table is a defect in this document.

| Option | Default in Nagios | Disposition | Studio field or reason | Note |
| --- | --- | --- | --- | --- |
| `log_file` | none (sample: a path under the Nagios var folder) | Skipped | Studio keeps its event log in its own store (Remembering, Event log, days kept). | Written back unchanged on export. |
| `cfg_file` | none | Skipped | Studio holds objects in its design store, not in a list of files. | Import reads each named file; export writes new files. |
| `cfg_dir` | none | Skipped | As cfg_file: folders of object files are an import source only. | Subfolders found on import are listed in the import preview. |
| `object_cache_file` | none | Skipped | Nagios writes a flattened copy of its objects; Studio's effective-configuration view (screen 27) takes its place. | Never read as a source of truth. |
| `precached_object_file` | none | Skipped | Speeds up Nagios start-up; Studio loads from its store. | Written back if present. |
| `resource_file` | none | Skipped | The path is not used; the resource macros inside it are imported as protected values (HR-NAG-IMP-02). | Never exported in clear. |
| `temp_file` | none | Skipped | Scratch file of the Nagios daemon. | Studio uses its own work area. |
| `temp_path` | none | Skipped | As temp_file (listed on screen 25). |  |
| `status_file` | none | Skipped | The Nagios web interface reads this file; Studio's status screens read the live state. |  |
| `status_update_interval` | 10 seconds | Skipped | Only controls how often that file is rewritten. |  |
| `nagios_user` | none | Skipped | No daemon user: checks run as the Studio user (HR-D9). |  |
| `nagios_group` | none | Skipped | As nagios_user. |  |
| `lock_file` | none | Skipped | Studio is not a daemon and needs no lock file (listed on screen 25). |  |
| `daemon_dumps_core` | 0 | Skipped | Concerns a crashing daemon process. |  |
| `sleep_time` | 0.25 seconds | Skipped | Internal pause of the Nagios main loop; Studio's scheduler has its own timing. |  |
| `use_large_installation_tweaks` | 0 | Skipped | Nagios speed trade-offs; Studio's scheduler is sized for the 5,000-service target (HR-D15) without them. | Listed on screen 25. |
| `p1_file` | none (sample: a path to p1.pl) | Skipped | Helper script for Nagios embedded Perl. Studio starts each plugin directly as a separate program. | Listed on screen 25. |
| `event_broker_options` | 0 | Skipped | Studio has no broker (event module) interface; outside tools use the action interface instead. | The import report names any broker module found. |
| `broker_module` | none | Skipped | As event_broker_options; the module is not loaded. | Import reports the module by name so the person knows what stops working. |
| `query_socket` | none | Skipped | Nagios query-handler socket for add-on tools; Studio offers its action interface instead. | Not in the older option lists; seen in 4.x sample files. |
| `debug_file` | none | Skipped | Studio has its own diagnostics. |  |
| `debug_level` | 0 | Skipped | As debug_file. |  |
| `debug_verbosity` | 1 | Skipped | As debug_file. |  |
| `max_debug_file_size` | 1000000 bytes | Skipped | As debug_file. |  |
| `log_rotation_method` | n (none) | Skipped | Studio trims its event log by age, not by switching files (Remembering, Event log). |  |
| `log_archive_path` | none | Skipped | As log_rotation_method. |  |
| `use_syslog` | 1 | Skipped | Studio's event log is its own store; the specification names no system-log output. |  |
| `log_notifications` | 1 | Kept | The event log (screen 31) records notices in full; no switch is specified. | Field to be added if a choice is wanted. |
| `log_service_retries` | 1 | Kept | Soft-state retries appear in the event log; no switch is specified. |  |
| `log_host_retries` | 1 | Kept | As log_service_retries, for hosts. |  |
| `log_event_handlers` | 1 | Mapped | Commands and outward effects: Log every command run (always on). | Studio always logs; an imported 0 is shown but not honoured (HR-D9). |
| `log_initial_states` | 0 | Kept | Whether the first state after a start is logged; no switch is specified. |  |
| `log_current_states` | 1 | Kept | Whether current states are logged at each restart; no switch is specified. |  |
| `log_external_commands` | 1 | Kept | Logging of commands arriving by the external command file. | Depends on the open decision about the external command file. |
| `log_passive_checks` | 1 | Kept | Whether pushed results are logged; the passive intake screen (33) records what arrived and what was refused. | Field to be added if a choice is wanted. |
| `check_external_commands` | 1 (sample: 1) | Kept | Whether the external command file is read. | Depends on the open decision about the external command file. |
| `command_file` | none | Kept | Path of the command file or pipe. | Depends on the open decision about the external command file. |
| `command_check_interval` | 60 seconds | Kept | How often the command file is read. | Depends on the open decision about the external command file. |
| `external_command_buffer_slots` | 4096 | Kept | Size of the command intake buffer. | Depends on the open decision about the external command file. |
| `enable_notifications` | 1 | Mapped | Commands and outward effects: Send notices (field to be added). The live switch is on Control, Global. | Imported value is recorded; outward effects stay off until an administrator turns them on. |
| `execute_service_checks` | 1 | Mapped | Checking: Run service checks (field to be added). Live switch on Control, Global. |  |
| `execute_host_checks` | 1 | Mapped | Checking: Run host checks (field to be added). Live switch on Control, Global. |  |
| `accept_passive_service_checks` | 1 | Mapped | Commands and outward effects: Passive results listener. | Listener stays off after import (HR-D14, HR-D23); the file's value is shown as requested. |
| `accept_passive_host_checks` | 1 | Mapped | Commands and outward effects: Passive results listener. | As accept_passive_service_checks. |
| `enable_event_handlers` | 1 | Mapped | Commands and outward effects: Event handlers. | Stays off after import; running a handler needs the three gates of HR-D18. |
| `global_host_event_handler` | none | Mapped | Commands and outward effects: Event handlers (choice of command, field to be added). | Needs an approved command version (HR-D18). |
| `global_service_event_handler` | none | Mapped | Commands and outward effects: Event handlers (choice of command, field to be added). | As global_host_event_handler. |
| `retain_state_information` | 1 | Mapped | Remembering: Keep state over a restart. |  |
| `state_retention_file` | none | Skipped | Studio keeps state in its own store; reading an old Nagios retention file is the optional HR-NAG-IMP-04. | The path is not used. |
| `retention_update_interval` | 60 minutes | Mapped | Remembering: Keep state over a restart, how often to save (field to be added). |  |
| `use_retained_program_state` | 1 | Mapped | Remembering: Keep state over a restart. | One switch covers all three use_retained settings. |
| `use_retained_scheduling_info` | 0 (sample: 1) | Mapped | Remembering: Keep state over a restart. | As use_retained_program_state. |
| `retention_scheduling_horizon` | 900 seconds | Kept | Limit on moving checks that were scheduled during a restart. |  |
| `retained_host_attribute_mask` | 0 | Kept | Which host settings an old retention file may override. | Meaningful only to the Nagios retention format. |
| `retained_service_attribute_mask` | 0 | Kept | As retained_host_attribute_mask, for services. |  |
| `retained_process_host_attribute_mask` | 0 | Kept | As above, for engine-wide host settings. |  |
| `retained_process_service_attribute_mask` | 0 | Kept | As above, for engine-wide service settings. |  |
| `retained_contact_host_attribute_mask` | 0 | Kept | As above, for contact host settings. |  |
| `retained_contact_service_attribute_mask` | 0 | Kept | As above, for contact service settings. |  |
| `interval_length` | 60 seconds | Kept | Length of one interval unit; every interval in the object files is a count of these. | Import uses it to turn object intervals into real time, so values are not misread. |
| `service_inter_check_delay_method` | s (smart) | Skipped | Studio decides how to spread checks (Checking, Checks at the same time: Studio decides). |  |
| `host_inter_check_delay_method` | s (smart) | Skipped | As service_inter_check_delay_method. |  |
| `max_service_check_spread` | 30 minutes | Mapped | Checking: Spread first checks over. | Studio has one spread field; a differing host value is carried and noted. |
| `max_host_check_spread` | 30 minutes | Mapped | Checking: Spread first checks over. | See max_service_check_spread. |
| `service_interleave_factor` | s (smart) | Skipped | Studio's scheduler orders checks itself. |  |
| `max_concurrent_checks` | 0 (no limit) | Mapped | Checking: Checks at the same time. | 0 maps to Studio decides. |
| `check_result_reaper_frequency` | 10 seconds | Mapped | Checking: Collect results every. |  |
| `max_check_result_reaper_time` | 30 seconds | Kept | Longest single result-collection pass. | Field to be added in Checking if wanted. |
| `check_result_path` | none | Skipped | Nagios passes results between processes as files; Studio keeps results in its own store (listed on screen 25). |  |
| `max_check_result_file_age` | 3600 seconds | Skipped | Age limit for those result files. |  |
| `cached_host_check_horizon` | 15 seconds | Kept | How old a host state may be and still be reused instead of checking again. |  |
| `cached_service_check_horizon` | 15 seconds | Kept | As cached_host_check_horizon, for services. |  |
| `enable_predictive_host_dependency_checks` | 1 | Kept | Extra host checks to settle dependencies. | Dependencies are separate from parents (HR-D19). |
| `enable_predictive_service_dependency_checks` | 1 | Kept | Extra service checks to settle dependencies. |  |
| `soft_state_dependencies` | 0 | Kept | Whether dependencies count soft states. |  |
| `time_change_threshold` | 900 seconds | Kept | Size of a system clock jump that triggers a reschedule. |  |
| `auto_reschedule_checks` | 0 | Skipped | Nagios marks this experimental; Studio's scheduler balances load itself. |  |
| `auto_rescheduling_interval` | 30 seconds | Skipped | As auto_reschedule_checks. |  |
| `auto_rescheduling_window` | 180 seconds | Skipped | As auto_reschedule_checks. |  |
| `check_for_orphaned_services` | 1 | Kept | Detection of service checks that started and never returned. |  |
| `check_for_orphaned_hosts` | 1 | Kept | As above, for hosts. |  |
| `translate_passive_host_checks` | 0 | Kept | Whether a pushed host result is judged by its reachability, not taken as given. | Applies to passive intake. |
| `passive_host_checks_are_soft` | 0 | Kept | Whether a pushed host result starts as a soft state. | Applies to passive intake. |
| `enable_environment_macros` | 1 | Kept | Whether macro values are also given to plugins as environment variables. | Studio's macro escaping under HR-D9 still applies. |
| `allow_empty_hostgroup_assignment` | 0 | Kept | Whether a group may be empty when an object names it. | Used by Check config (HR-NAG-CFG-15). |
| `service_check_timeout` | 60 seconds | Mapped | Checking: Service check timeout. |  |
| `service_check_timeout_state` | c (critical) | Kept | The state given to a service whose check timed out. | Field to be added in Checking if wanted. |
| `host_check_timeout` | 30 seconds | Mapped | Checking: Host check timeout. |  |
| `host_down_disable_service_checks` | 0 | Kept | Stop checking a host's services while it is down. | Seen only in later 4.x releases. |
| `event_handler_timeout` | 30 seconds | Mapped | Commands and outward effects: Event handlers, time allowed (field to be added). |  |
| `notification_timeout` | 30 seconds | Mapped | Commands and outward effects: Send notices, time allowed (field to be added). |  |
| `ocsp_timeout` | 15 seconds | Mapped | Commands and outward effects: Hand each result to a command, time allowed (field to be added). |  |
| `ochp_timeout` | 15 seconds | Mapped | Commands and outward effects: Hand each result to a command, time allowed (field to be added). |  |
| `perfdata_timeout` | 5 seconds | Kept | Time allowed for a performance-data command. |  |
| `obsess_over_services` | 0 | Mapped | Commands and outward effects: Hand each result to a command. | Off by default (HR-NAG-CHK-09). |
| `ocsp_command` | none | Mapped | Commands and outward effects: Hand each result to a command (command choice, field to be added). | Needs command execution on. |
| `obsess_over_hosts` | 0 | Mapped | Commands and outward effects: Hand each result to a command. | As obsess_over_services. |
| `ochp_command` | none | Mapped | Commands and outward effects: Hand each result to a command (command choice, field to be added). | Needs command execution on. |
| `process_performance_data` | 0 | Mapped | Remembering: Performance data. | Studio parses and stores it for graphs (HR-NAG-CHK-07). |
| `host_perfdata_command` | none | Kept | A command that receives each host's performance data. | Studio stores the data itself; no hand-off command in 0.4. |
| `service_perfdata_command` | none | Kept | As host_perfdata_command, for services. |  |
| `host_perfdata_file` | none | Skipped | Studio does not write performance-data files for outside graphers. |  |
| `service_perfdata_file` | none | Skipped | As host_perfdata_file. |  |
| `host_perfdata_file_template` | (built-in line) | Skipped | Layout of those files. |  |
| `service_perfdata_file_template` | (built-in line) | Skipped | As above. |  |
| `host_perfdata_file_mode` | a (append) | Skipped | Write mode of those files. |  |
| `service_perfdata_file_mode` | a (append) | Skipped | As above. |  |
| `host_perfdata_file_processing_interval` | 0 (never) | Skipped | How often those files are handed on. |  |
| `service_perfdata_file_processing_interval` | 0 (never) | Skipped | As above. |  |
| `host_perfdata_file_processing_command` | none | Skipped | The command that handles those files. |  |
| `service_perfdata_file_processing_command` | none | Skipped | As above. |  |
| `check_service_freshness` | 1 | Mapped | Stale results and flapping: Check freshness. | Stale means UNKNOWN, not heard, never OK (HR-D20). |
| `check_host_freshness` | 0 | Mapped | Stale results and flapping: Check freshness. | As check_service_freshness. |
| `service_freshness_check_interval` | 60 seconds | Mapped | Stale results and flapping: Check freshness, how often to look (field to be added). | Unit of the per-object wait is still open (screens, open items). |
| `host_freshness_check_interval` | 60 seconds | Mapped | Stale results and flapping: Check freshness, how often to look (field to be added). | As above. |
| `additional_freshness_latency` | 15 seconds | Mapped | Stale results and flapping: Extra wait before stale. |  |
| `enable_flap_detection` | 1 | Mapped | Stale results and flapping: Detect flapping. | A flapping object counts as a warning in roll-ups (decision 12). |
| `low_service_flap_threshold` | 20.0 percent | Mapped | Stale results and flapping: Services start / stop at (stop value). |  |
| `high_service_flap_threshold` | 30.0 percent | Mapped | Stale results and flapping: Services start / stop at (start value). |  |
| `low_host_flap_threshold` | 20.0 percent | Mapped | Stale results and flapping: Hosts start / stop at (stop value). |  |
| `high_host_flap_threshold` | 30.0 percent | Mapped | Stale results and flapping: Hosts start / stop at (start value). | Studio's Looks back over 21 checks has no Nagios option; Nagios fixes it at 21. |
| `date_format` | us | Skipped | Studio shows dates in the person's own language and format (15 locales). |  |
| `use_timezone` | none (system zone) | Kept | The time zone given to the engine and to macros. |  |
| `illegal_object_name_chars` | (sample list of symbols) | Kept | Characters not allowed in object names. | Import reports names that break it. |
| `illegal_macro_output_chars` | (sample list of symbols) | Kept | Characters removed from macro values before a command runs. | Studio's own escaping (HR-D9) applies as well. |
| `use_regexp_matching` | 0 | Kept | Whether object files may use pattern matching in names. | Import honours it when reading the files. |
| `use_true_regexp_matching` | 0 | Kept | Whether such patterns are full regular expressions. | As use_regexp_matching. |
| `admin_email` | none | Kept | Value of the $ADMINEMAIL$ macro. | Used when commands are shown or run. |
| `admin_pager` | none | Kept | Value of the $ADMINPAGER$ macro. |  |
| `check_for_updates` | 1 | Obsolete | Removed in later 4.x releases; Studio never contacts Nagios sites. |  |
| `bare_update_check` | 0 | Obsolete | Removed together with check_for_updates. |  |
| `enable_embedded_perl` | 1 | Obsolete | Embedded Perl left Nagios Core in 4.x. |  |
| `use_embedded_perl_implicitly` | 1 | Obsolete | As enable_embedded_perl. |  |
| `free_child_process_memory` | 1 | Obsolete | Ignored by Nagios Core 4. |  |
| `child_processes_fork_twice` | 1 | Obsolete | Ignored by Nagios Core 4. |  |
| `service_reaper_frequency` | 10 seconds | Obsolete | Old name of check_result_reaper_frequency. | If found, its value is reported next to the current option. |
| `aggregate_status_updates` | 1 | Obsolete | Removed in Nagios Core 3 and later. |  |
| `downtime_file` | none | Obsolete | Replaced by state retention in Nagios Core 3 and later. |  |
| `comment_file` | none | Obsolete | As downtime_file. |  |
| `use_aggressive_host_checking` | 0 | Obsolete | Removed in Nagios Core 4 (older spelling use_agressive_host_checking). | Reported for either spelling. |

**Not decided here.** These options wait on open decisions; they are Kept, so nothing is lost either way:

* `log_external_commands`, `check_external_commands`, `command_file`, `command_check_interval`, `external_command_buffer_slots`: the Nagios external command file (decision 2 and 17). The working position is that the file interface is not in 0.4; if the owner includes it, these become Mapped to fields in the group Commands and outward effects.
* `accept_passive_service_checks`, `accept_passive_host_checks`, `translate_passive_host_checks`, `passive_host_checks_are_soft`: the wire format and handling of the passive listener are not specified (screen 33 open items).
* `check_service_freshness`, `check_host_freshness`, `service_freshness_check_interval`, `host_freshness_check_interval`, `additional_freshness_latency`: the unit of "expected every" and what the state engine does at stale time are not specified beyond HR-D20.
* `state_retention_file`, `retain_state_information` and the `retained_*_attribute_mask` options: whether and how an old Nagios retention file is read depends on the optional HR-NAG-IMP-04.
* `enable_event_handlers`, `global_host_event_handler`, `global_service_event_handler`, `ocsp_command`, `ochp_command`: they hold a command, so they follow HR-D9 and the approval of HR-D18 once the command is imported.

**Count summary** (140 directives): Mapped 38, Kept 44, Skipped 47, Obsolete 11.

## 6. Database-aware services (HR-DB, HR-D11)

Built-in service types on Studio's own drivers, tied to the host that carries the database and usable in any Nagios object (service, dependency, escalation, report):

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

The owner included Prometheus exporters in the source list. Under HR-D2 it is not called supported until its feature list is complete. A separate parity matrix will be written for it (scraping, labels, queries, alert rules, recording rules, targets) before it is offered. Until then Studio may read an exporter's metrics as a plain check source **without** claiming Prometheus support.

## 9. Platforms (HR-D10)

* The check scheduler, state engine and store are one cross-platform engine in the Studio process, independent of the user interface.
* **Linux:** built and checked here. **Windows and macOS:** the platform teams must supply and qualify the engine, the plugin-folder rules, the escaping of macro values for each shell, and the resident behaviour. Plugins that are Unix programs will not run on Windows; Windows targets are checked remotely (NRPE with NSClient++) or with Windows-native plugins the user installs.
* No claim of Windows or macOS support is made until their evidence exists.

## 10. Security

* **Command execution is off until an administrator turns it on** (HR-D9); defining a command needs a specific permission; commands run only from configured folders; the Studio user runs them; macro values are escaped for the command's shell; every run is logged with who defined the command.
* Credentials for NRPE, SSH-style access or SNMP-style access are in the encrypted store, referenced by id.
* An exported configuration never contains a credential or a resource macro value.
* Intake of passive results (HR-NAG-CHK-06) needs a network listener on the Studio machine: off by default, authenticated, with a token per sender (section 11).
* Checks are read-only by design; event handlers that change things are the user's own commands under the rules above.
* Row, column and domain security still waits for SBsql.

## 11. Decisions answered, 2026-12-03

1. **Passive results:** in 0.4, off by default, token per sender (HR-D14).
2. **External command interface** (a local file or pipe taking Nagios external commands): **not in 0.4.** Studio's action interface provides the same effects (HR-NAG-CTL-05). **Tension to resolve:** HR-D2 says a supported tool is supported in full. Until the file interface exists, Studio must not describe its Nagios support as complete; it says "Nagios Core compatible, except the external command file interface". The owner may prefer to include the interface in 0.4.
3. **Scale target:** 500 hosts and 5,000 services (HR-D15).
4. **Retention defaults:** full samples 14 days, hourly summaries 90 days, daily summaries 2 years, each configurable.
5. **Contacts:** may be linked to a Studio user or be a plain address.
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
* **HR-D22 Export to Nagios format omits Studio-only items** (the built-in database services have no plugin); they are listed in the export preview as *not exported*. Containment is written as a custom field `_PLACE` (**proposed**).
* **HR-D23 The passive listener is off by default** (HR-D14); the export and import wizards have no left drawer; the full event log is on the Engine surface.

## 11d. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

* **HR-D24 "Unhandled"** (HR-NAG-VIEW-02; GAP-HR-02). A problem is **unhandled** when it is in a problem state (hosts: DOWN or UNREACHABLE; services: WARNING, CRITICAL or UNKNOWN), is **not acknowledged**, is **not in scheduled downtime**, and, for a service, its **host is UP**. Hard and soft states both count and the state type is shown.
* **HR-D25 Stale passive checks** (HR-NAG-CHK-06; GAP-HR-12). "Expected every" is set in **minutes** per passive check; the extra wait defaults to **60 seconds** (as Nagios freshness); at stale time the state becomes **UNKNOWN, STALE** (HR-D20) and **notifies under the object's normal UNKNOWN rules**.
* **HR-D26 Passive intake** (HR-D14; GAP-HR-19). An **HTTPS listener in the style of NRDP**: a sender token plus a list of results (host, service, state, output, performance data). **Off by default.** Studio generates the certificate, which an administrator can replace; the **administrator sets the port** (none until then). Each token lists the **hosts or groups it may report for**; other results are rejected and logged. A fixed per-sender rate limit applies. The older NSCA wire format is not offered.
* **HR-D27 Control permissions** (GAP-HR-05, GAP-HR-15). **Acknowledge, schedule downtime and force a check** are held by ordinary users (editors). **Switching global features, defining commands, approving a command version, running a command once and enabling event handlers** are administrator-only. Keys are in `docs/PERMISSION_REGISTER.md`.
* **HR-D28 Acknowledge to incident** (GAP-HR-04; with PM-D25). The incident is created with the title "<object>: <state>", severity from the state (CRITICAL or DOWN high, WARNING medium), the current on-call name as assignee, the object's runbook link if one exists, and the acknowledge time as its start.
* **HR-D29 Main configuration options** (HR-NAG-CFG-14, HR-NAG-IMP-01; GAP-HR-10, GAP-HR-17). Every valid `nagios.cfg` option that Studio does not map to an Engine settings field is **kept as a carried setting**: stored unchanged, shown read-only in Engine settings, and written back on export, so a round trip loses nothing. Each option's disposition (Mapped, Kept, Skipped, Obsolete) is listed in section 5.11.

## 11e. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **HR-D30 Per-object switches** (GAP-HR-06). Per-object switches are state, not configuration: stored in the state store, kept over a restart as Nagios retains them, left out of the Nagios export, no switch-back time in 0.4; "Differs from global" lists the objects whose switch differs.
* **HR-D31 Report options** (GAP-HR-07). Start with the chips of decision 15 (period, downtime handling, hard states only) plus Nagios's assumed initial state and assumed state during program downtime (both defaulting to unspecified and "yes"), and top 25 for summaries; add the other Nagios options (histogram statistics and breakdown, trends zoom) as each report is built.
* **HR-D32 Time periods** (GAP-HR-08). The editor holds weekly ranges per day, date exceptions, excluded periods and a time zone (default the Studio user's); daylight saving follows the zone rules.
* **HR-D33 Contact channels** (GAP-HR-09). Each contact has channels (tray, e-mail, command), each with its own period, states and notification options as in Nagios; the command channel works only when command execution is on (HR-D9).
* **HR-D34 Contact groups screen** (GAP-HR-11). Draw the one row without a screen (contact groups, CFG-06) next to the contacts screen; the rest are covered.
* **HR-D35 Group views** (GAP-HR-13). Service groups appear in the grid as one row per group listing its member services with their states, as the Nagios group grid does.
* **HR-D36 Dependencies** (GAP-HR-14). Use the Nagios meanings in plain words: execution and notification failure criteria are each a set of states, inheritance through a chain is off by default (as `inherits_parent`), and the dependency period is optional.
* **HR-D37 Export** (GAP-HR-22). Export writes one file per object type in Nagios definition syntax; Studio-only fields are left out and the preview lists them as "not exported"; built-in database services are omitted (HR-D22); `_PLACE` carries containment as proposed in HR-D22.

## 12. Acceptance (proposed)

1. **Import and round trip.** A set of real Nagios configurations (small, medium and one with templates, dependencies and escalations) imports with a report of anything changed, and exports to files Nagios Core accepts that behave the same.
2. **Behaviour conformance.** For the same configuration and a scripted sequence of plugin results, Studio's soft and hard state changes, flapping, notifications, escalations, downtime effects and reachability decisions match a reference run of Nagios Core (the reference is an external test oracle, not shipped).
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

## Visual specification (27 December 2026)

Every work area of Health Reporter, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/health-reporter.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `health-reporter.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.

## Status views built, 27 December 2026

The first work area of the visual specification (`docs/visual-specification/health-reporter.md`, Status) is built and reachable from the Health Reporter window. It reads what the engine keeps in `health.fdb` and changes nothing.

* **Built (HR-NAG-VIEW-01 to 03 and 05):** the Monitor Navigator (left drawer) and the Status surface with the tactical overview (totals of hosts and services by state, unhandled, flapping, stale and soft counts), the problem, host and service lists with the Unhandled and Soft-states filters and a find box, host and service detail (state, how it is checked, recent results, state changes), the group view (host and service groups with their worst state) and outages (a host that is down with unreachable hosts behind it). Code: `health_reporter/status_views.py` and `routes.py` (`GET /cdeadmin/health/status`, `GET /cdeadmin/health/detail/<key>`, read-only), `static/js/cdeadmin_ui/modules/health_reporter/`. Tests: `tools/tests/test_health_status.py`, `regression/javascript/cdeadmin/HealthReporterStatus.spec.jsx`.
* **HR-D24 "unhandled":** computed as specified (a problem state, not acknowledged, not in downtime, and for a service its host is UP). Because acknowledgements and downtime are not built, nothing is ever handled yet; the answer carries `handling_built: false` and the screen says so.
* **Still shown disabled, with their reason:** Acknowledge, Downtime, Check now and Comment (HR-NAG-CTL, section 5.5), Photo and Document (HR-ATT, nothing calls the attachment store), Status map (HR-NAG-VIEW-04).
* **Not built from the visual specification:** every control marked [NEW] there (rack view, floor plan, stale and flapping filters as buttons, dashboards, wall display, escalate actions, auto-refresh and the rest of the Status area's proposals) stays a proposal until the owner accepts it.
* **Not changed:** importing a configuration and running the checks are still the `flask cde-health-*` commands. The Home no longer says the engine is planned; it says the engine runs from the command line and which parts are planned.
* **Verified by:** Jest and pytest only (the pytest rules and the Jest render of every view with a mocked client). Not yet seen in the running application, and no run against a real Nagios Core.

## Import and export screen built, 27 December 2026

Import and export of a Nagios configuration (HR-NAG-IMP-01 and IMP-03) is reachable from *Import and export* in the Monitor Navigator.

* **Import:** the person types the path of the main configuration file on this machine; *Preview* reads it and reports what was not taken, keeping nothing; *Import* keeps it and replaces the configuration Studio holds (enabled only after a preview). An import never switches command execution on (HR-D9). Routes: `POST /cdeadmin/health/import` (`apply` false is the preview). Code reads through the existing `read_configuration`, which now accepts `store=None` for a preview.
* **Export:** `GET /cdeadmin/health/export` returns the configuration kept as Nagios files in one zip. Resource macro values are not held, so are never written.
* **Permission:** both need `hr.config.import` (administrators hold it). The key is the proposal in `docs/PERMISSION_REGISTER.md`; **the owner has not approved the name**, so it may be renamed.
* **Still disabled, with reasons:** Map macros (HR-NAG-IMP-02), Export state (IMP-04). The command-line commands remain and do the same reading.
* **Not done:** upload from the browser (the path is on the machine that runs Studio, which is the same machine for the desktop application); the controls marked [NEW] there (Merge or replace, Icinga and Zabbix formats, Preview and Not exported for export).
* **Verified by:** `tools/tests/test_health_status.py` (permission refusal, preview keeps nothing, import, export zip, against a real temporary `health.fdb`) and `HealthReporterStatus.spec.jsx`. Not seen in the running application.

## Control built (first part), 27 December 2026

The Handle tab now works for the host or service chosen in a Status list (HR-NAG-CTL-01 to 04, in part).

* **Acknowledge (CTL-02):** plain (ends when the state changes) or sticky (ends when the object is well again), with a comment; removable. Only a problem can be acknowledged. No notification is sent because notifications are not built.
* **Comment (CTL-03):** add and delete comments on a host or service; they are kept in the state-event history too.
* **Downtime (CTL-01):** **fixed** downtime with a start and an end (at most one year, ending in the future), on a host or service, with child hosts if asked; cancellable. Flexible downtime and the Project Manager calendar link are not built.
* **Check now (CTL-04, in part):** the screen records the request in `health.fdb` (`health_force`); the running engine takes it on its next step and brings that check forward. It does nothing while the engine is not running. Enabling and disabling checks, notifications, flap detection and event handlers per object or globally, and the global control panel, are not built.
* **"Unhandled" (HR-D24) is now real:** a problem is handled when acknowledged or in downtime in force (its own, its host's, or an ancestor host's that includes children); the tactical overview counts handled problems and the lists show `acknowledged`, `in downtime` and the comment count. `handling_built` is true.
* **Permissions (keys are the proposals in `docs/PERMISSION_REGISTER.md`; the owner has not approved the names):** `hr.control.acknowledge` (acknowledge and comment; the register names no comment key yet), `hr.control.downtime`, `hr.control.check_now`. The host refuses without them and the screen shows the refusal.
* **Code:** `store.py` tables `health_ack`, `health_comment`, `health_downtime`, `health_force` (schema version 2; existing stores gain them on first open); `routes.py` `POST/DELETE /cdeadmin/health/control/{acknowledge,comment,downtime}` and `POST .../control/check`; `status_views.py`; `engine.py` takes forced checks; screen `HandlePanel.jsx`. Tests: `tools/tests/test_health_status.py` (against a real temporary `health.fdb`), `HealthReporterStatus.spec.jsx`.
* **Still not built:** notifications and escalations (CTL and NOT), event handlers, comments as persistent or with expiry, the external command interface, attachments (Photo, Document), and every [NEW] control. Not seen in the running application; no run against a real Nagios Core.

## Configure built (first part), 27 December 2026

The Configure screen (Monitor Navigator, "Configure") reads and changes the configuration the engine holds (HR-NAG-CFG-01 to 04, CFG-09, CFG-15, HR-NAG-VIEW-07, in part).

* **Reads (sign-in only):** counts by kind, the configuration check (every error and warning with its file and line), a list per kind (hosts, services, host and service groups, templates, contacts, contact groups, time periods, commands, dependencies, escalations), and for one object what is written on it, what it ends up with after templates, and which template each value came from.
* **Changes (permission `hr.config.edit`, a proposed key):** add, change, duplicate and delete. Attributes are edited as named rows, with the common ones pre-listed for hosts, services, groups and templates; any other attribute can be added. A change that would add an error the configuration did not have (an undefined command, group, host or template) is **refused with the reason and nothing is kept**; errors already present do not block unrelated changes.
* **Takes effect when the engine next starts**, and the screen says so. The change is kept in `health.fdb`; export (Import and export) writes it out as Nagios files.
* **Not built:** the typed per-kind forms (named fields per command, the parent dependency tree, pick-lists for membership), the calendar-style time period editor, macros and custom-variable editors, contacts and escalations as forms (they are editable as attribute rows only), bulk edit, disable, discovery, the configuration compare and version history, and the hierarchy levels (HR-ORG). Deleting needs a second click to confirm. Not seen in the running application.

## Notification decisions built; delivery is not, 27 December 2026

The engine now decides who would be told about a change and logs it, and the Notifications screen (Monitor Navigator) shows the log (HR-NAG-NOT-01, 02, 04, 05, in part). **Nothing is delivered**: the tray, e-mail and notification commands (HR-D9) are not built, so no outward effect is possible and every decided row says "not delivered".

* **Kinds:** problem (a hard problem), recovery (only if a problem was told), reminder (after `notification_interval`, none when 0), flapping start and stop. Soft changes never notify.
* **Rules (`notify.py`, written from the public description of Nagios Core; not compared with a running Nagios):** the object's `notification_options` and each contact's host or service options must both take the kind; the object's and the contact's notification periods must both be open; `first_notification_delay` holds back the first notice; a service problem is not told while its host is down; acknowledgement (plain until the state changes, or sticky), downtime in force (own, host's, or an ancestor's with children), flapping and `notifications_enabled 0` keep it quiet.
* **The log keeps the reason** a contact was not told, once per event (reminders log only decided notices, so silence is not repeated at every step). Rows: `health_notification` in `health.fdb` (schema version 3). The engine decides after recording each batch of results; a fault in deciding or logging never stops checking.
* **Contacts:** the model now holds contacts and contact groups (nested groups opened out), and each host and service holds its contacts, options, interval, first delay and period. The old "notifications not built" configuration warning is replaced by "escalations are kept but not applied".
* **Not built:** delivery of any kind, escalations (HR-NAG-CFG-12, NOT-03), per-contact notification commands, the notification report (needs Analytics), enable/disable switches per object or global, and the contact forms. Time period date exceptions are still not applied. Not seen in the running application.

## Tray delivery built, 27 December 2026

A decided notice now reaches the **tray** (HR-NAG-NOT-01, HR-D33, in part). E-mail and notification commands are still not built, so nothing leaves Studio.

* **Linking a contact to a person:** a contact with the custom variable `_ROBIN_USER` (the Studio user's id) is delivered to that user's attention feed (`docs/USER_DASHBOARD.md` section 6); the dashboard's Needs attention tile and the tray read it. The link is a Nagios-compatible custom variable, so it survives export; a form for it waits for the contact forms. A contact with no link is logged as "not delivered: the contact is not tied to a Studio user".
* **Behaviour:** a problem raises one open item per object (`health:<object>`), severity critical for DOWN and CRITICAL and warning for the rest; a reminder updates the item; a recovery clears it and the clearing stays in the feed; flapping is `info`. Each log row records what happened ("delivered to the tray of user N" or why not); a fault writing the feed never stops checking.
* **Where it runs:** the engine (`flask cde-health-run`) delivers; the screens only read. The engine writes the same shell store the dashboard reads, so the engine and the web application must use the same configuration.
* **Not built:** e-mail, notification commands (HR-D9), per-contact channels with their own options and periods (HR-D33 in full), acknowledging from the tray into Health Reporter, and any check that the tray shows the item in a real Electron window (the tray itself is unverified, `docs/USER_DASHBOARD.md`).

## Engine settings built (first part), 27 December 2026

The Engine settings screen (Monitor Navigator) lists all 140 main-configuration options of table 5.11 (data: `health_reporter/main_options.json`, copied from that table) with each option's fate (has a field, kept, not used, obsolete), the value set, the Nagios default and the reason (HR-NAG-CFG-14, in part). Options found in an imported file that the table does not know are listed as "Not in the table".

* **Changeable:** only the nine options the engine reads today: `interval_length`, `enable_flap_detection`, `max_service_check_spread`, `service_check_timeout`, `host_check_timeout` and the four flap thresholds. Values are checked (number in range, 0 or 1) and the change is kept in `health.fdb`; "Use default" removes it. It takes effect when the engine next starts. Needs `hr.config.edit`. Reading needs only the sign-in.
* **Everything else is shown and refused** with the reason, notably the outward effects (notices, event handlers, command running, the passive listener): nothing on this screen can switch them on, which also matches HR-D9, HR-D14 and HR-D18 being unbuilt.
* **Not built:** fields for the other mapped options (the engine does not read them yet), the grouped layout of screen 25 (the list is flat and searchable), the unmapped list and carried-settings view, the per-object switches and global control panel, and editing from a Nagios `nagios.cfg` import beyond what import already stores. The Nagios defaults in the table are still marked unverified in section 5.11. Not seen in the running application.

## Switches and the control panel built, 27 December 2026

Active checks, notifications and flap detection can be switched on or off for one host or service, or for everything (HR-NAG-CTL-04, HR-D30, HR-D21, in part).

* **Per object:** the Handle section of a chosen host or service has On, Off and As configured for each. **Everywhere:** the Control panel (Monitor Navigator) switches a feature off for all objects; an off-everywhere switch beats an object's own choice, and an object's choice beats its configuration.
* **Checks off** never reads as OK: the object shows UNKNOWN (hosts UNREACHABLE) with the note "checks off" and counts as unknown time (HR-D21), even when nothing can run. Switched back on, the check runs at its next step. **Notifications off** keeps the notice quiet and the log says so. **Flap detection off** stops the flapping calculation for that object.
* **State, not configuration (HR-D30):** kept in `health.fdb` (`health_switch`, schema version 4) over a restart, never exported, no switch-back time. "Differs from global" lists every object with a switch of its own. Each change is also written to the event log with who made it.
* **Permission:** `hr.control.switches` (a proposed key; the register says Administrator). The engine reads the switches on every step, so a change applies within a second or so without a restart.
* **Not built:** event handlers and passive-check switches (outward effects; their gates are not built), service-level switching of all services on a host in one action, switch-back times, and per-contact switches. Not seen in the running application.

## Engine surface built (first part), 27 December 2026

The Engine screen (Monitor Navigator) shows process and performance information, the scheduling queue, every comment and every downtime (HR-NAG-VIEW-06, in part).

* **Process:** whether the engine is **running** (it took in a result in the last two minutes; otherwise "Not seen running" with the time of the latest result), results taken in during the last five minutes and the rate a minute, counts of objects, never checked, switched off and overdue.
* **Scheduling queue:** the **expected** next check of each active object, worked out from its last check and its interval (the retry interval while a problem is soft). The engine's own queue is in its memory and is not kept, so this is an estimate; never-checked objects come first, overdue ones are flagged (which also shows an engine that is not running). The first 300 are listed, with the total.
* **Comments and downtime:** every comment (delete, subject to the acknowledge permission) and every downtime, in force or scheduled (cancel, subject to the downtime permission); each links to its object.
* **Not built:** the event log on this surface (HR-D23), check latency and execution time statistics, the engine start time and version, and an engine health alert. "Running" is inferred from results, not from a heartbeat. Not seen in the running application.

## Typed forms for Configure built (first part), 27 December 2026

The Configure editor now has named fields and pick-lists instead of attribute rows for hosts, services, host groups, service groups, contacts, contact groups, commands and templates (HR-NAG-CFG-01 to 06, 08, 09, in part).

* **Pick-lists draw on what is defined:** check, notification and period fields offer the defined commands and time periods; parents, groups, members, contacts and templates offer the defined hosts, groups, contacts and templates of the right kind (`GET /cdeadmin/health/config/names`). A value that is not defined is flagged beside the field, and the host still refuses a save that would add that error.
* **Check command** is a choice of command plus its arguments (`name!arg1!arg2`). Named fields per command need the macro reference and are not built.
* **Inherited values** show where they came from beside the field ("from generic: ping"). Templates use the fields of their kind with a template name.
* **Nothing is lost:** attributes a kind has no field for (weekday rows, `_` custom variables, unusual options) stay as editable rows under "Other attributes" and are saved with the rest. The contact form has the Studio user id (`_robin_user`) that ties a contact to a tray.
* **Not built:** the calendar-style time period editor (time periods, dependencies and escalations still use attribute rows), the parent dependency tree, a form per custom variable, macro pick-lists, and bulk edit. Not seen in the running application.

## Time period editor built (first part), 27 December 2026

Time periods in Configure now have an editor in place of attribute rows (HR-NAG-CFG-07, HR-D32, in part).

* **Weekly ranges:** each weekday has its own list of ranges (start and end, `HH:MM`, end after start, by 24:00), with Add range, Remove, All day, and shortcuts "Every day, all day" and "Weekdays 09:00 to 17:00".
* **Dates that differ:** a date written `YYYY-MM-DD` replaces the weekly ranges on that day; add and remove them by date. **Excludes** is a pick-list of the other periods.
* **Checked on both sides:** the screen flags a range that is not valid, and the host refuses to save one (so a bad range cannot be kept by another client). Rules the engine does not apply yet (`january 1`, `monday 3 may` and the like) stay as rows under "Other attributes", saved unchanged and still warned about when the configuration is checked.
* **Not built:** a calendar grid view, the time zone setting of HR-D32 (the engine reads times in the time zone of the machine it runs on), applying the named-date rules, and editing dependencies and escalations as forms. Not seen in the running application.

## Reports built (first part), 27 December 2026

The Reports screen (Monitor Navigator) has Availability, Alert history, Alert summary and Event log over the last 24 hours, 7 days or 30 days (HR-NAG-REP-01, 04, 06, in part). The charts, trends, histogram, performance graphs and notification report are **Analytics displays (HR-D12) and are not built**; this part produces the numbers and lists that the Analytics data source will need.

* **Availability** is worked out from **hard** state changes (a soft state is not an outage). Per object: time in each state, **scheduled downtime kept apart** (own, host's, or an ancestor's with children), **undetermined** time, and the percentage of determined, non-downtime time. **Time before anything is known is undetermined, never counted as up**; an object with no hard change in the period and no earlier one is "unknown". Switched-off checks and stale results are not yet separated from the state before them.
* **Alert history and summary:** hard changes and flapping, newest first (first 500 of the total), and counts by state and the top objects.
* **Event log:** everything the engine recorded (state changes, comments, switches, acknowledgements), newest first.
* **Routes:** `GET /cdeadmin/health/reports/availability|alerts|events?start&end` (period at most a year), read with the sign-in only. Code: `reports.py`.
* **Not built:** the Analytics data source over `health.fdb` and the displays on it, assumed initial and assumed program-downtime states (HR-D31 options), the trend and histogram, performance graphs over the rollups, saving or scheduling a report, and export. Notification history stays on the Notifications screen. Not seen in the running application.

## Escalations applied and dependency and escalation forms built, 27 December 2026

Escalations now change who is told and how often (HR-NAG-NOT-03, HR-NAG-CFG-12), and dependencies and escalations are edited with named fields (HR-NAG-CFG-11, 12), completing the Configure forms except for the dependency tree view.

* **Rule (`notify.escalated`, written from the public description of Nagios Core; not compared with a running Nagios):** an escalation applies to the Nth notice about a problem when N is from `first_notification` to `last_notification` (0 for no end), its `escalation_period` is open and its `escalation_options` take the kind of change. When one or more apply, **the contacts are those of the escalations that apply, not the object's own**, and the reminder interval is the shortest the escalations name (`notification_interval`; the object's own if none names one). Outside every range the object's own contacts and interval apply again.
* **Counting:** N counts the problem notices already decided for the object since it last recovered (`health_notification`), so a recovery restarts the count. Escalated notices go through the same suppression (acknowledgement, downtime, periods, options) as any other and are delivered to the tray the same way.
* **Host and service escalations** are expanded to the objects they name (host lists, groups, service descriptions). An escalation that names no existing contact is reported in the configuration check ("escalates to nobody") and not applied. The old "escalations are kept but not applied" warning is gone.
* **Forms:** host and service dependencies and escalations have named fields and pick-lists like the other kinds. Dependency criteria and escalation options are letters, with the letters explained beside the field.
* **Not built:** the dependency view (HR-NAG-CFG-11 "shown in the dependency view"), a notification-count column on the Notifications screen, escalation for event handlers, and checking the overlap rules against a real Nagios. Not seen in the running application.

## Attachments on monitored items built (first part), 27 December 2026

Hosts, services, host groups and service groups can carry photos, documents and links (HR-ATT-01, 02, 03, 06, in part), through the shared attachment capability (`docs/ATTACHMENTS.md` section 7). The Attachments panel is in the detail of a chosen host or service, and **Photo** and **Document** in Handle open the attach form. Photos show as thumbnails and open full size; they are stored in the local Studio store (`designs.fdb`), never in DDN or Git, and never leave Studio automatically (HR-ATT-06). A photo can be marked sensitive and is then hidden from anyone without the permission (HR-ATT-07, in part).

* **Not built:** attachments on the levels of the containment hierarchy (the hierarchy itself is not built), a photo added to a comment, acknowledgement or downtime (HR-ATT-04), use in a report or an incident (HR-ATT-05), thumbnails on group views and racks, and removal of location data from a photo. Whether the owner key names `attachment.*` stay is the owner's decision.

## Containment hierarchy built, 27 December 2026 (HR-ORG-01 to 04, 07; not 05, 06)

**Containment** is a new view in the navigator and the icon bar. The user names the levels (for example Site, Rack, Server) and builds places under places; each host is placed in one place and its services follow it. Every place shows the worst state of everything below it, how many of what is below are in a problem, and unknown or stale ones as their own count (HR-ORG-02). It opens to places with a problem; a filter shows them all (HR-ORG-03); a host opens its detail. A place can carry attachments (`hr.place`).

* **Separate from groups and parents (HR-ORG-04):** placing a host changes neither; a host stays in all its host groups, and the configuration file is not touched. The hierarchy is kept in the Health store (schema 5: `health_level`, `health_place`, `health_placement`), not in the Nagios configuration, so an import or export does not carry it.
* **Scoping (HR-ORG-07, in part):** the availability report accepts a place and then covers the hosts at or below it and their services. Alert and event reports and notifications are not yet scoped.
* **Rules:** a place needs a name, names are unique among siblings, a place cannot be moved into itself or below itself, a place with children cannot be removed (a removed place leaves its hosts unplaced), and only hosts are placed. Changing needs `hr.config.edit`.
* **Not built:** filling from the asset registry (HR-ORG-05, depends on the Project Manager asset registry), the landscape diagrams and the user dashboard's Machines tile (HR-ORG-06, depend on the shared DDN libraries and the dashboard), scoping alert reports and notifications, moving places by drag, and placing services separately from their host. Not seen in the running application.

## Passive results, flexible downtime, event handlers and place scoping built, 27 December 2026

* **Passive results (HR-NAG-CTL-04):** **Passive result** in Handle submits a state and output for a host or service (permission `hr.control.passive`, a proposed key). The engine takes it in at its next step as the answer to a check, with the soft/hard rules and the notification decisions applying as usual; **nothing is run**, so it works with command execution off. A host accepts UP, DOWN or UNREACHABLE, a service OK, WARNING, CRITICAL or UNKNOWN (0 to 3 also accepted). An object with its **Passive results** switch off drops them. Results for objects not in the configuration are dropped. The output is marked "passive, from <user>".
* **Flexible downtime (HR-NAG-CTL-01):** a window and a duration; it waits, and starts the first time the object is in a problem inside the window, then lasts its duration from that moment as ordinary downtime. It can be cancelled while waiting; it shows in the Engine screen's downtime list as flexible. The duration is at least a minute and no longer than the window. Fixed downtime is unchanged.
* **Event handlers (HR-NAG-CTL-04):** an object's `event_handler` command runs on a soft or hard state change or a recovery, with the same macros as a check, and its output is kept as an event. **It runs only when command execution is on (HR-D9)** and only for a defined command; the **Event handlers** switch and the object's `event_handler_enabled` can turn it off. A failing handler never stops checking.
* **Place scoping (HR-ORG-07):** the availability, alert and event reports accept a place and then cover only the hosts at or below it and their services; the Reports screen has a place list when a hierarchy exists. Scoping notifications to a place is not built.
* **Not built, and why:** e-mail and command delivery of notifications (HR-D9 leaves command execution to the owner; only the tray is delivered); an external listener that receives passive results from other programs (only the signed-in routes accept them); the calendar link from downtime. Everything else from the Health Reporter requirements that needs another module is listed in the earlier sections (status map and dependency view need the shared DDN libraries; landscape diagrams and the Machines tile need DDN and the dashboard; filling from the asset registry needs the Project Manager; reports as Analytics data sources need the Analytics module). Not seen in the running application.
