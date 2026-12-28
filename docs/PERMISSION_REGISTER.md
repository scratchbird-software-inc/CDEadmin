# Permission register (foundation F11)

**Status: working register, 3 December 2026. Existing keys are quoted from the specifications and code; every key marked *proposed* is a Claude proposal that the owner has not approved.**

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day from the specifications named in each row.*

**What this is.** One list of every permission the specifications name or imply, so the "one permission review" in the work order (F11) has something to review. A permission here guards one action. The *default holder* column is a proposal for the standard roles; Robin 0.4 is single-user (PM-D6), so the one user holds every permission and the defaults matter when shared use arrives, and in the master.

**Naming rule (proposed).** Keep every existing key unchanged (`bi.*`, `report.*`, `administer`, `secret_read`). New keys follow `<module>.<object>.<action>`, lower case, for example `hr.command.define`. Never rename an existing key to fit the rule.

## Roles used in the defaults

*Owner* (the person who owns the item), *Editor*, *Viewer*, *Administrator* (turns on outward effects; the key `administer`), *Approver* (named on a sign-off). These follow the Analytics levels view < edit < manage (AN-SHR-01) and the asset roles owner, viewer, editor (PM-AST-12).

## Register

| Key | State | Guards | Default holder (proposed) | Source |
| --- | --- | --- | --- | --- |
| `administer` | Existing (code) | Administrative actions and outward-effect switches | Administrator | `security/` code; F13 |
| `secret_read` | Existing (code) | Reading a stored secret | Nobody by default; only a named service | `security/models.py` |
| `bi.view` | Existing | Open Analytics items | Viewer | AN-SHR-08 |
| `bi.question.create` | Existing | Create displays and queries | Editor | AN-SHR-08 |
| `bi.question.native` | Existing | Write native SQL in a query | Editor | AN-SHR-08 |
| `bi.dashboard.design` | Existing | Design dashboards | Editor | AN-SHR-08 |
| `bi.model.edit` | Existing | Edit models | Editor | AN-SHR-08 |
| `bi.item.accept` | Existing | Approve a job (APPROVED) | Approver | AN-SHR-08 |
| `bi.deliver.manage` | Existing | Manage alerts and subscriptions | Administrator | AN-SHR-08 |
| `bi.publish.manage` | Existing | Manage embeds and publication | Administrator | AN-SHR-08 |
| `bi.admin` | Existing | Analytics administration | Administrator | AN-SHR-08 |
| `design.cube.accept` | **Enforced (7 December 2026)** | Accept a cube version (in addition to the project manager role and the review of its database changes) | Administrator | DP-D26; in the permission catalogue and checked by `design_store/routes.py` `version_accept`; the one user holds it in desktop mode |
| `report.template.edit` | **Enforced (6 December 2026)** | Design or change a report template | Editor | RP-D8; in the permission catalogue and checked by `report_templates/routes.py` |
| `report.send` | **Enforced (6 December 2026)** | Send a report, confirm a send, manage recipient groups and schedules | Owner of the report, when delivery is on | RP-D8; in the permission catalogue and checked by `report_templates/report_routes.py` |
| `report.signoff` | **Enforced (6 December 2026)** | Approve a report when named | Approver | RP-D8; in the permission catalogue and checked by the report routes and `reports.py` |
| `report.template.approve` | **Enforced (6 December 2026)** | Approve a template (PENDING to APPROVED), and not the person who last changed it | Approver | In the permission catalogue and checked by `report_templates/routes.py` and the store |
| `report.recipients.approve` | **Enforced (6 December 2026)** | Approve a recipient domain or address for report sending | Administrator | RP-D7, RP-D12; in the permission catalogue and checked by `report_templates/report_routes.py` |
| `hr.command.define` | Named, key proposed | Define or change a monitoring command | Administrator | HR-D9 ("a specific permission to define commands") |
| `hr.command.approve` | Proposed | Approve a changed command version for event handlers | Administrator | HR-D18 |
| `hr.command.run_once` | Proposed | "Run once" on a command | Administrator | HR-D17 |
| `hr.execution.enable` | Proposed | Turn command execution on (OE-01) | Administrator | HR-D9 |
| `hr.control.acknowledge` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Acknowledge a problem | Editor | HR gap: control permissions not specified |
| `hr.control.downtime` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Schedule or cancel downtime | Editor | same |
| `hr.control.check_now` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Force a check | Editor | same |
| `hr.control.switches` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Global and per-object enable or disable | Administrator | HR-NAG-CTL-04 |
| `hr.control.passive` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Submit a passive result for a host or service | Operator | HR-NAG-CTL-04 |
| `hr.config.edit` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Edit hosts, services, groups, contacts, time periods | Editor | HR Configure |
| `hr.passive.administer` | Proposed | Turn the passive listener on; create and rotate sender tokens | Administrator | HR-D14 |
| `hr.config.import` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Import or export a Nagios configuration | Administrator | HR-NAG-IMP |
| `pm.asset.view`, `pm.asset.edit` | Proposed, per asset type | See or change assets of a type | Viewer, Owner | PM-AST-12 |
| `pm.item.edit` | Proposed | Change work items and milestones | Editor | PM-WI |
| `pm.incident.edit` | Proposed | Start, change and close incidents | Editor | PM-INC |
| `pm.tracker.connect` | Proposed | Hold a tracker credential and connect | Administrator | F11 "tracker credentials" |
| `pm.journal.view` | Proposed | View the activity journal | Owner (own entries); Administrator (all) | F11 "view journal"; PM section 8 |
| `pm.accessreview.signoff` | Proposed | Sign off an access review | Approver | PM-D18 |
| `dm.session.view` | Proposed | See sessions and blocking chains | Editor | DM-ADM-01 |
| `dm.session.end` | Proposed | End a session or cancel a query | Administrator | DM-ADM-02 |
| `dm.dashboard.edit` | Proposed | Open the dashboard editor from the context menu | Editor | DEM decision 14 |
| `dm.backup.run`, `dm.restore.run` | Proposed | Backup and restore operations | Administrator | DM-OPS-01 |
| Per-action provider permissions | Existing (code) | Each native action is checked before dispatch; the names live in the engine descriptors and must not be renamed | by role | DM-SEC-04 |
| `dd.source.write` | **Enforced (27 December 2026); the key is still a proposal the owner has not approved** | Export structure files, commit, branch, switch and tag (local Git) | Editor | DD-GIT-01, 06 |
| `dd.git.remote` | **Enforced (27 December 2026) for structure repositories; the key is still a proposal the owner has not approved** | Hold a Git remote credential; push and pull | Administrator | DD-GIT-07 |
| `dd.cdc.run` | **Enforced (27 December 2026) for a baseline, a capture pass, a delivery, a replay and settling; the key is a proposal the owner has not approved** | Capture changes of a table and deliver them to a sink (saving a flow and reading events need only the sign-in) |
| `dd.etl.run` | **Enforced (27 December 2026) for running a pipeline and settling an unknown run; the key is a proposal the owner has not approved** | Run a saved pipeline against a target database (saving and previewing need only the sign-in) |
| `dd.etl.schedule` | **Enforced (27 December 2026) for authorising, pausing, resuming, revoking and removing a pipeline's schedule; key approved by the owner (28 December 2026)** | Let a saved pipeline run unattended on delegated credentials (running one occurrence now needs `dd.etl.run`) |
| `dd.cdc.schedule` | **Enforced (28 December 2026) for authorising, pausing, resuming, revoking and removing a capture flow's schedule; the key is a proposal the owner has not approved** | Let a capture flow run its passes unattended on delegated credentials (running one pass now needs `dd.cdc.run`) |
| `dd.repl.schedule` | **Enforced (28 December 2026) for scheduling a server's replication observation and running one now; the key is a proposal the owner has not approved** | Let Robin read a server's replication state unattended on read-only delegated credentials and keep the history |
| `dd.move.transfer` | **Enforced (27 December 2026) for running a transfer between two databases; the key is a proposal the owner has not approved** | Create tables in, and write rows to, a target database from a source (planning needs only the sign-in) |
| `dd.move.export` | **Enforced (27 December 2026) for exporting table rows to a file; the key is a proposal the owner has not approved** | Read table data out into CSV, TSV, JSON, XLSX, ODS or SQL |
| `dd.move.write` | **Enforced (27 December 2026) for running a file import; the key is a proposal the owner has not approved** | Write the rows of an imported file into a table (previewing needs only the sign-in) |
| `dd.deploy.production` | **Enforced (27 December 2026) for every deploy, because environments are not built and no target can be known not to be production; the key is still a proposal the owner has not approved** | Deploy to a production target | Administrator | DD-D13 |
| `dd.pipeline.run` | Proposed | Schedule or run ETL, CDC and replication | Editor | DD-ETL, DD-CDC |
| `cube.edit` | Proposed | Design a cube | Editor | CUBES |
| `cube.accept` | Proposed | Accept a cube (becomes the active cube) | "Flexible, follows the security setup" | CUBES section 2 (not defined) |
| `cube.endpoint.administer` | Proposed | Turn on and configure the query endpoint (OE-15) | Administrator | CB-END |
| `attachment.attach`, `attachment.remove` | **Enforced (27 December 2026) by the shared attachment routes; the keys are still proposals the owner has not approved** | Attach to, or remove from, an item | Follows the item's permission | AT-11 |
| `attachment.sensitive.view` | **Enforced (27 December 2026); still a proposal** | See sensitive attachments | Owner; Administrator | AT-10 |
| `ud.tile.<tile>` | Not defined as keys; the mechanism is built | See a dashboard tile (a tile the user may not see is absent) | Each tile names its own | UD tile contract |
| `tools_schema_diff` (tile `change_in_flight`) | Existing (code) | See the Change in flight tile (it reads Schema Comparison) | Administrator | `user_dashboard/tiles.py` |
| `ud.master.register` | Proposed | Register this Robin with a master | Administrator | UD section 7 |
| `outward.enable.<id>` | Proposed | Switch on an outward effect from the register | Administrator | `docs/OUTWARD_EFFECT_REGISTER.md` |

## Gaps found while compiling

1. **Control permissions for Health Reporter** (acknowledge, downtime, forced check, global switches) are not specified; only *define commands* is named (HR-D9).
2. **No permission to approve a report template**; only `report.signoff` for reports exists.
3. **Who may accept a cube** is "flexible" in the specification; a key and a default are needed.
4. **Dashboard tiles name few permissions** (UD gap): the mechanism is built (6 December 2026) and `change_in_flight` names the existing `tools_schema_diff`; the other tiles read modules that have no view permission in code yet, so they name none until the keys of this register are approved.
5. **Two systems today:** Analytics has object levels and `bi.*` keys; the project library has project roles; the engine side checks per-action provider permissions. The work order calls for one permission review; the Analytics decision AD-3 already says one model for Analytics.
6. **Single-user release:** every key is held by the one user; the register defaults describe shared use and the master, which is later (PM-D6).
7. **Outward switches need a key** so that a user without it cannot turn one on (`outward.enable.<id>`, proposed); today they are said to need an administrator.
