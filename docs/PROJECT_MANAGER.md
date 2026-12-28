# Project Manager module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date; its open items were answered the same day (section 13). Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 6 December 2026, for Alpha 0.4 (in preparation, not yet released); the open items are listed under "Could not decide" below. Written 3 December 2026.*

## Refresh, 6 December 2026

Checked against the code on 6 December 2026. Evidence is a file or test that was read; `tools/tests/test_work_store_assets.py` was re-run (84 passed).

**Changed**

* Section 8.2a, "Not built yet: the producers": the **connection state producer is built** (old: no producer wrote to the journal). Evidence: `connection_state/service.py` `journal_listener`, subscribed once per process in `user_dashboard/routes.py` (lines 133 to 140), test `tools/tests/test_connection_state.py::test_connection_changes_reach_the_users_journal`; `connection_state/recents.py` reads `connection.opened` back. Still not built: no caller of `query_run`, `operation_applied`, `job_run` or `record` exists outside `activity_journal.py`; `attachment_event` has no reader or writer outside `design_store/attachments.py`; no caller of `purge` or `set_retention` (no scheduled purge, no retention setting).
* Section 8.2 table, "Connection-state events ... to be built" -> built (same evidence).
* Section 15, Not built, "grid screen, Work Navigator Assets node and module shell": "Phase 1: the module shell" -> the shell and a Home page exist (`static/js/cdeadmin_ui/shell/ModuleHome.jsx`, `moduleCatalog.js`: `project-manager` is in `MODULES_WITH_HOME` and lists only `project-explorer`), but **no code under `web/pgadmin/static/js` calls `/cdeadmin/work/`** and there is no Work Navigator, Assets node or grid. Still unsurfaced.
* Section 15, Not built, "Attachments (PM-AST-10) and the field kind file": the shared capability now **exists as a back end** (`design_store/attachments.py`, `docs/ATTACHMENTS.md` section 6) but `work_store/` does not use it (`work_store/asset_fields.py` states the file kind is not offered). Still not available to assets.
* Section 15, Not built, dashboard line: confirmed still true, and stated more exactly: the tiles `on_call` and `incidents` are `hidden` with source "Project Manager (not built)" (`user_dashboard/tiles.py` lines 107 to 108); `user_dashboard` does not read `due_assets`. Reminders reach the attention feed only when `post_reminders` is called (`POST /cdeadmin/work/assets/reminders/refresh`); nothing schedules it.

**Checked and confirmed, unchanged**

* Section 15 "What is built" (store, types, history, status from dates, listing and bulk change, CSV export and import, API): routes in `work_store/routes.py` match the list (asset_types, assets, due, reminders, history, restore, purge, restore_version, bulk preview and apply, export.csv, import preview and apply, import_batches, undo); registered by `workspace/service.py` line 5874; test count 84 confirmed by running the file.
* Not built: Excel (PM-AST-04, 05), database assets from connections (PM-AST-07), permissions per type (PM-AST-12), local list of people (PM-D17), connection link check, scheduler: no code found for any of them under `work_store/`.
* Everything else in sections 5 to 9 (work items, trackers, incidents and report, support and systems capabilities, planning): no code found. `work_store/` holds only assets; there is no incident, work item, milestone, release, window, rotation, tracker or report module in `web/pgadmin/cdeadmin/`. All remain not built; the sentence "Nothing in this document is implemented by it" in the status line is true of this document and not a claim about the asset back end of section 15.

**Second pass, 6 December 2026 (Git, journal sources, mock-ups)**

* Section 4, "The extent of Git support is **verify**" -> settled for what exists, and the foundation sentence corrected. Evidence: the Project Explorer and the project asset code have **no Git code**: no word-boundary "git" in `workspace/assets.py`, `workspace/project_navigator.py`, `projects/ProjectExplorer.jsx` or `ProjectAssetClient.js`; the notebooks and other project assets are not committed anywhere. Git exists only in two other places, neither a project-repository feature: (1) Analytics jobs, `bi_jobs/git_store.py` (commit a job's DDN file, history, read at a commit, local-only allow-list, clone/pull/fast-forward and push on request, per-user credential, managed default repository per project reference, settings at application, project and job scope), routes `/git/settings`, `/git/projects/<project_ref>`, `/git/credentials`, `/git/clone`, `/<job_id>/git/pull`, `/<job_id>/git/push` in `bi_jobs/routes.py`, service `commit_to_git` and `restore_from_git`, reachable from the interface (`modules/bi_jobs/jobsTib.js` Git group, `jobsClient.js`), tests `tools/tests/test_bi_git_store.py`, `test_bi_git_remote.py`, `test_bi_job_service.py`; (2) design-store designs, `design_store/service.py` (link, save to the worktree with `git add` and `git commit`, load into a draft, drift check), route `POST /cdeadmin/api/projects/<project_id>/designs/<design_id>/git` (`design_store/routes.py`), client `integrations/ddn/sharedDesignLibrary.js`, test `test_design_store.py::test_asset_blob_cap_git_sync_dependencies_deployments_and_fts`. So: "project assets (including notebooks) and their Git handling already exist" is **not true**; the project store, tree and assets exist, Git for them does not. The owner direction of one repository per project is met only in part: the job settings are kept per project reference, not as a repository holding all components. Not covered by a test or a route: runbooks, report templates and notebooks in Git (sections 8.4, 10).
* Section 8.2 table "Source today (to verify)": what the stores are, read in the code (none is verified as a journal producer; see 8.2a).
  * Analytics alerts: table `BIAlertEvent` (`model/__init__.py`; alert, trigger, outcome, fired, suppressed, value, deliveries, time) written through `bi/alert_store.py` `add_event`; user notifications in `BINotification`. Exists; it holds the firing and its value. The attention feed (`user_dashboard/attention.py`) is a listener-fed feed, not an alert history.
  * Native operation store: `operations/store.py`, `MemoryOperationStore` or, only when `CDEADMIN_OPERATION_STORE_PATH` is configured, `JsonOperationStore` (operations, events, evidence, idempotency, provider audit in one JSON file). Exists; **without that setting it is held in memory and lost on restart**, so it is not yet a dependable timeline source.
  * SQL history: `workspace/query_history.py` (the doc named it correctly), table `query_history` in the configuration database; host request records, not transaction outcome; no parameter values or results; statement text only when the policy `capture_source` is on (default off), kept 30 days, 500 records by default. Exists; its outcome is the request state, not a native outcome.
  * Job runs: there is **no general job-run record**. What exists is `BI_REFRESH_LOG` (cache refresh: start, finish, trigger, outcome, rows, message; `bi_jobs/local_store.py`) and `BIJobDeliveryEvent` (delivery trigger, outcome, error; `model/__init__.py`). ETL, CDC and quality runs: not looked for beyond this; undecided.
  * Metrics snapshots: collectors and `operations/monitoring_history.py` exist; not read in depth.
* Mock-ups against PM-D22 to PM-D36: the eleven files in `docs/en_US/design_assets/project_manager/` are titled Home, Work, Plan, Assets, Import assets, Incident, Incident report, Runbook, Backup and restore proof, Access review, Handover log, all with 3 December 2026 file times. A phrase search shows the incident numbers (INC-), Blocked, rotation, on call, handover and shift (D22, D29, D31, D35) and Not decided (D34) in them; it finds **no** "key column", "Undo import" (D23), "in window" (D28), "no items" (D27), "not tracked" (D24), the cause list (D32) or "waits for history" (D36). There is no mock-up of a milestone, release or maintenance window page apart from the Plan page. Whether they reflect the answers is therefore **partly no by phrase search**; a reading of each page against each decision is not done.

**Could not decide (unverified 2026-12-06)**

* Whether ETL, CDC and quality runs leave any record the timeline could read (not looked at beyond `bi_jobs`).
* The mock-up question above beyond the phrase search.

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"scheduling, sprint management, tasks, asset management, project charting."*
Refined in the planning session of 2026-12-03: an **IT development manager, IT support manager and IT systems manager** tool, with hooks into Jira and its equivalents.

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| PM-D1 | **Hybrid system of record.** Local work items work on their own. When an external tracker is connected, the tracker stays the source of truth for the items it owns and Robin links to them. |
| PM-D2 | **Development manager first.** Tracker priority follows that persona (section 6). Support and systems managers follow. |
| PM-D3 | **Read and link only** for external trackers in Alpha 0.4. Robin never creates or changes a ticket in a tracker. |
| PM-D4 | **Assets: anything the user wants to track.** The biggest problem to solve is people being forced to keep assets in spreadsheets. |
| PM-D5 | **Automated incident reports are a core feature.** When something breaks at 3 a.m. and four hours go into fixing it, the report is mostly filled in from what Robin saw, then edited and sent by the responder. |
| PM-D6 | **Local store first for assets and incidents. Sharing across a team is built in the local store (owner direction 2026-12-28), not through the master:** see *Permissions and sharing* below. The master stays the later route to sharing across installations. |
| PM-D7 | **Starter asset types and spreadsheet import are in Alpha 0.4.** |
| PM-D8 | **Incident start and report formats confirmed:** an acknowledged alert starts an incident automatically; a person can also start one by hand and add earlier activity afterwards. Reports go out as e-mail, PDF, Word or Markdown from a standard layout the organisation can change. |
| PM-D9 | **Change management is out of Alpha 0.4.** |
| PM-D10 | **Local work items are a simple list in 0.4** (owner, due date, status, links). Boards and sprints come from the linked tracker. |
| PM-D11 | **Scheduling in 0.4:** the window calendar, on-call rotations and the roadmap chart. Renewal and expiry dates come with the asset registry. |
| PM-D12 | **Activity journal always on, for the user's own activity,** kept 90 days (changeable), visible only to that user and to incident reports they start. |
| PM-D13 | **Single-user in 0.4.** Each user has a local store; export and import hand data over until the master supports sharing. |
| PM-D15 | **Support manager, Alpha 0.4:** runbook on the alert, on-call handover log, recurring causes, follow-up actions (section 8.4). Ticket queues and SLAs from ServiceNow, Jira Service Management and Zendesk come after 0.4. |
| PM-D16 | **Systems manager, Alpha 0.4:** version currency, backup and restore proof, access review, capacity and growth (section 8.5). |
| PM-D14 | **Storage:** a separate local Firebird store; Git holds project documents and templates only; asset and incident data is exported, never committed by default. |

## 2. Principles

1. **Not a Jira competitor.** Backlogs and sprint boards are commodity; Robin's advantage is that it knows the databases, designs, jobs and alerts. A work item, asset or incident links to the real thing.
2. **Works alone.** Nothing here needs a tracker or a master. Connecting one adds, it never gates.
3. **Link, cache, never copy as truth.** A linked ticket shows its status with an "as of" time and says so when its source is unreachable. Its content stays in the tracker.
4. **Credentials** for a tracker live in the encrypted store, never in project files, Git or reports.
5. **Nothing leaves by itself.** Sending a report is a separate, reviewed act; outward delivery stays switched off until a person with the right access turns it on (existing rule).
6. **Honest provenance.** In a generated report, every filled-in line says where it came from (alert, receipt, history, person). Nothing is invented; a gap is shown as a gap.
7. **Descriptor-driven, design-system-only, no raw JSON controls, plain language** (existing UI rules).

## 3. Who it is for

* **Development manager (first):** tasks, sprints and milestones linked to the team's tracker; releases and deployments; which database changes belong to which ticket; the team's open work.
* **Support manager:** incidents, response times, recurring causes, runbooks, the on-call handover log, the incident report (section 8.4).
* **Systems manager:** the estate (assets), renewals and expiries, version currency, backup proof, access review, capacity, maintenance windows, on-call (section 8.5).

## 4. Structure of the module

* **Left drawer: the Work Navigator.** Projects, then the project's work items, assets, incidents, releases and runbooks. It is named for the module, as the other modules' drawers are.
* **Surfaces** (each a TiB sub-tab of one module, not a separate application):
  1. **Work:** items, boards and sprints (local and linked).
  2. **Plan:** milestones, a roadmap chart, calendar of windows and on-call.
  3. **Assets:** the asset registry and its grid.
  4. **Incidents:** the incident list, an incident's timeline and its report.
  5. **Runbooks:** notebooks and documents linked to assets and incidents.
* **Right drawer:** properties of the selected item, links, and history.
* **Existing foundation:** the project store, project tree and project assets (including notebooks) already exist in the Project Explorer (`ProjectExplorer.jsx`, `workspace/assets.py`); the owner direction is one repository per project holding all its components (`AGENTS.md`). **Checked 6 December 2026: the Project Explorer has no Git handling.** Git exists only for Analytics jobs (`bi_jobs/git_store.py`, settings per project reference) and for design-store designs (`design_store/service.py`), not for project assets, notebooks, runbooks or templates.

## 5. Work items, planning and scheduling (PM-WI, PM-PLAN, PM-SCH)

| ID | Capability | Note |
| --- | --- | --- |
| PM-WI-01 | Local work items as a simple list: title, description, type, status, owner, due date, labels, links | Statuses the user configures. **No local boards or sprints in 0.4** (PM-D10) |
| PM-WI-02 | **Links** from an item to a database object, connection, design, job, alert, incident, asset, ticket or release | Link, not copy; the target's name and status show with "as of" |
| PM-WI-03 | List and calendar views of items; saved filters. Linked tickets can be shown on a board **as the tracker defines it** (read only) | Reuse the grid |
| PM-WI-04 | Milestones for local items; sprint membership of linked tickets is read from the tracker | No local sprints in 0.4 |
| PM-WI-05 | Roadmap chart of milestones, releases and windows | **Alpha 0.4.** Rendered by the shared diagram libraries |
| PM-SCH-01 | Calendar of maintenance windows, release dates and renewals | **Alpha 0.4.** Feeds the attention feed and the user dashboard. Change windows arrive with change management |
| PM-SCH-02 | On-call rotations: who is on call when; shown on the dashboard and used to address attention items | **Alpha 0.4.** Rotation data is local; paging out is not in 0.4 |
| PM-WI-06 | Team views: workload and due dates per person | Needs sharing; not in 0.4 (PM-D13) |

## 6. Tracker integration: read and link (PM-LINK)

* **A tracker provider model** matching the database provider model: one declaration per tracker (manifest, descriptor for its connection form, field map, permissions), so adding a tracker does not change shared code.
* **Capabilities in 0.4:** connect (token or OAuth, stored encrypted), list projects and boards, search and read issues, read status, assignee, sprint and links, link an issue to a Robin object by its key, refresh on demand and on an interval. **No create, edit, transition or comment.**
* **Order, following the development manager first:** Jira (Cloud and Data Center), GitHub Issues and Projects, GitLab Issues, Azure DevOps Boards. **Later:** ServiceNow, Jira Service Management, Zendesk, PagerDuty or Opsgenie for the support and systems managers.
* A linked issue is stored as a **reference with a cached snapshot** (key, title, status, assignee, updated time, URL). The snapshot is for display and reports; it is never edited in Robin.
* The tracker is also an **Analytics data source** (read-only), so ticket-age, throughput and SLA dashboards are ordinary Analytics jobs.
* A tracker that is slow or down never blocks the module: items show their last snapshot, marked stale.

## 7. Assets (PM-AST): replacing the spreadsheet

The aim is that nobody needs a spreadsheet for assets. A spreadsheet is fast, free-form and shareable, so Robin must match that before it adds control.

| ID | Capability | Note |
| --- | --- | --- |
| PM-AST-01 | **User-defined asset types:** a name and typed fields (text, number, date, choice, person, link to another asset, link to a connection or object, URL, file) | Changing a type later keeps existing data |
| PM-AST-02 | **Starter types** the user may change or delete: server, database, certificate, licence, contract, domain, laptop | Alpha 0.4 |
| PM-AST-03 | **Spreadsheet-style grid:** paste, fill down, multi-row edit, sort, filter, group, frozen columns, saved views | Reuses the Data Viewer grid and forms |
| PM-AST-04 | **Import CSV and Excel** with a column-mapping step, preview, and a report of rows not imported | **Alpha 0.4 must-have** (PM-D7) |
| PM-AST-05 | **Export CSV and Excel**, so leaving is never a risk | Alpha 0.4 |
| PM-AST-06 | **Relationships:** an asset points to other assets, a connection, a project, a ticket or an incident | |
| PM-AST-07 | **Database assets filled from the connections Robin knows** (engine, version, host, last seen), refreshed on request | Never overwrites a person's edit without showing the difference |
| PM-AST-08 | **Dates that matter:** a date field can be marked as renewal or expiry; reminders go to the attention feed and the dashboard | |
| PM-AST-09 | **History:** who changed which value and when; an asset can be restored to an earlier state | |
| PM-AST-10 | **Attachments:** photos, documents of any kind and links kept with the asset, by the shared capability in `docs/ATTACHMENTS.md` (owner, 2026-12-03); the same applies to incidents, work items, runbooks and releases | Shared capability |
| PM-AST-11 | Bulk change with a preview of what will change | |
| PM-AST-12 | Permissions per asset type; owner, viewer, editor | Defining types is gated by `pm.assets.types`; per-type viewer/editor is not built (assets have no owner) |

## 8. Incidents and the automated report (PM-INC, PM-REP)

### 8.1 The incident record (PM-INC)

An **incident** ties together an alert, a timeline, the people who worked it, and the report.

* **Start.** An alert that a person acknowledges starts an incident automatically (assumed, section 13). A person can also start one by hand, and can add earlier activity afterwards ("I started before I pressed the button").
* **Working it.** The responder marks states: *acknowledged, investigating, mitigated, resolved*, adds notes and links. The state changes are part of the timeline.
* **Close.** Resolving ends the incident window and offers the draft report.

### 8.2 What Robin records into the timeline (PM-INC-02)

From the start of the incident window, Robin gathers entries from the stores that already exist, each with a time, an actor and a source:

| Entry | Source today (read 6 December 2026; see the refresh section) |
| --- | --- |
| The alert that fired, its severity and value | Analytics alerts; the attention feed of `docs/USER_DASHBOARD.md` |
| Who acknowledged and when; who resolved | The incident record itself |
| Connections that dropped or recovered | Connection-state events (`docs/DATA_ENGINE_MANAGER.md` DM-CONN-07); built 2026-12-06: `connection_state/` writes them to the journal (`journal_listener`) |
| Reviewed changes applied to a database, with their receipts and outcomes (including *outcome unknown*) | Native operation store, `cdeadmin/operations/` |
| Queries and scripts run: the fact, engine, database, duration and outcome | SQL history `workspace/query_history.py` |
| Jobs and refreshes that ran or failed | Analytics job runs; ETL, CDC and quality runs |
| Metrics around the event (chart snapshots over the window) | Collectors and dashboards |
| Notes and links the responder adds | The incident record |

**Privacy.** SQL text, parameter values and credentials are **not** recorded in the timeline by default. The responder may include a specific statement, and doing so is itself recorded. Row data is never recorded. This follows the existing rule that history archives exclude SQL text and credentials.

**New requirement:** an **activity journal** that records the above per user, with times, so that the timeline can be built. Today the pieces are separate stores. The journal must not expose one user's activity to another without permission.

### 8.2a The activity journal (PM-D12; built 3 December 2026)

`web/pgadmin/cdeadmin/design_store/activity_journal.py` (foundation F4), its own Firebird file `activity_journal.fdb` beside the design store. Tests: `tools/tests/test_activity_journal.py`.

* **Always on, for the user's own activity.** No switch turns it off; an entry can only be written for a signed-in user's own activity; a read takes the user's id and returns that user's entries only. There is no "clear".
* **An entry** has a time (UTC, fixed width so text order is time order), a kind (`query.run`, `operation.applied`, `connection.dropped`, `job.refresh`, and so on), the module that wrote it, what it concerns (subject kind and id), engine and database, duration, an **outcome** (`ok`, `failed`, `cancelled`, `info` or `unknown`; unknown is never turned into ok or failed), a short summary, a reference to a receipt or run, and up to ten short details.
* **No SQL text, parameter values, credentials or row data** (8.2). The summary and details are refused if they read as a statement or carry a credential (the SQL history's own credential patterns); detail names that could hold a secret (password, key, token, and similar) are refused. A bare category such as `SELECT` is allowed.
* **A chosen statement.** The user may keep the text of one specific entry (up to 64 KiB, refused if it carries a credential); keeping it is itself an entry. Only the owner can read it back.
* **Kept 90 days, changeable** per user from 1 to 365 days. `purge` deletes older entries and their statements, **except** entries inside a window shared with an incident, which are kept until the share is withdrawn.
* **Visible only to that user and to incident reports they start.** The owner **shares a time window** with a named incident; the report reads the shared entries through that share, **without any statement text**. Sharing is itself an entry, and sharing again replaces the window.

**Producers (6 December 2026):** eight are built besides the connection state service (F2, `journal_listener`), in `workspace/activity_hooks.py` and wired in `workspace/service.py`, with tests in `tools/tests/test_activity_hooks.py`. (1) **A statement handed to the native workspace** (`query.run`, all six engines): the category word only (`SELECT`, `UPDATE` and so on), never the text; an accepted request is recorded with the outcome `unknown` (attribute `phase: requested`) because the statement finishes later, and a refused or raising request as `failed`. **The end (6 December 2026):** when the workspace is polled for that occurrence and its result is complete, a second entry (`phase: finished`, the same `reference` = occurrence id) is written once, with the outcome the provider's result states: a `cancelled` flag gives `cancelled`; an `execution_state` word (Firebird) gives `ok`, `failed` or `cancelled`; an `error` field (PostgreSQL, MySQL, MariaDB, SQLite, DuckDB) gives `failed` when it holds an error and `ok` when it is present and empty; a result that states nothing is `unknown`, never `ok`. The duration is the time from the request to the poll that saw the end. Read against a live PostgreSQL 56001 (`select 1` ok, a missing table failed); the other five engines' result shapes were read from their source, not run. A statement nobody polls again has no end entry, and the duration is the host's observation, not the server's timing. (2) **A reviewed change that reached a database** (`operation.applied`): written once per operation when a stage ends it, with `ok` or `failed` from the provider's own `accepted` answer and `unknown` when it gave none or the outcome is unknown. (3) **A cached datasource refresh** (`job.refresh`, `ok` or `failed`). (4) **A report send** (`report.send`, `ok`, `failed` or `unknown`) written by the delivery service for each new attempt (a replay of the same request key is not a second send); the recipients and file name are not kept. (5) **Attachment events** (`attachment.added`, `replaced`, `removed`, `marked_sensitive`, `unmarked_sensitive`, `link_checked`) written after the change commits, with the owner kind and attachment kind and never the title, note, file name or address. (6) **ETL and CDC runs** (`job.etl`, `job.cdc`): these engines run in the page, so `platform/activityReporter.js` reports each ETL run end and each CDC failure or stop to `POST /cdeadmin/activity/runs`, which accepts only those two kinds and a fixed outcome list and writes the signed-in user's own journal. A page can only claim runs for its own user; the entry says what the page reported, not what a server confirmed. (7) **The purge** runs at most once a day per process, on the first journal write after a day, and removes entries older than each user's retention except those inside a shared incident window. (8) **The retention setting** is `GET/PUT /cdeadmin/activity/retention` (1 to 365 days) and a row in Customise dashboard ("Keep my activity journal for"). Tests: `test_activity_producers.py` (9) and `test_activity_hooks.py` (11); Jest `ActivityReporter.spec.js` and `UserDashboardLayout.spec.jsx`. **Still not built:** Analytics job runs other than the cache refresh, ETL and CDC run durations (the page events carry none), and a statement end for a statement nobody polls again. The incident timeline and the access review evidence pack are the first readers.

### 8.3 The report (PM-REP)

* **Template.** A standard layout the organisation can change in the report designer (Reporting module): summary, impact, timeline, detection, response, cause, root cause, resolution, what went well and badly, follow-ups, links to tickets and assets, appendices (charts, receipts).
* **Draft.** The fields Robin can fill are filled and marked with their source; the fields only a person can answer (impact, cause, root cause, follow-ups) are prompted. Durations (time to acknowledge, to mitigate, to resolve) are calculated.
* **Edit.** The responder edits the draft in an editor; Robin keeps the generated text and the edits separate so a regenerate does not lose edits.
* **Review and send.** Sending is a separate step that shows the recipients, the content and the format. Formats: e-mail body, PDF, Word, Markdown. Delivery uses the existing report delivery engine (`docs/en_US/report_delivery.rst`: authenticated SMTP or S3, idempotency key, no automatic retry, *outcome unknown* recorded when a result cannot be confirmed). Outward delivery stays switched off until enabled.
* **Keep.** The final report is stored with the incident and can be linked from a ticket by its URL or key (linking, not writing to the tracker).
* The same mechanism serves other automated reports the user defines (for example a weekly summary of incidents by cause).

### 8.4 Support manager capabilities (PM-SUP, PM-D15)

| ID | Capability | Note |
| --- | --- | --- |
| PM-SUP-01 | **Runbook on the alert.** An alert type, a connection or an asset can be linked to one or more runbooks (notebooks or documents). When the alert fires or the incident starts, the runbook opens beside it | Runbooks are project assets and can be kept in Git. Several runbooks per alert type, with a default |
| PM-SUP-02 | **On-call handover log.** A shift log: what happened, what is still open, what the next person must know. Shown to the incoming on-call person, with open incidents and their state | Uses the on-call rotation (PM-SCH-02). Local in 0.4; shared later |
| PM-SUP-03 | **Recurring causes.** Incident reports grouped by cause, database, asset and period, with counts and durations; a cause that recurs can be raised as a problem record | Needs the cause field of the report to be a choice with free text, so reports can be counted. Built as an Analytics job over the incident store |
| PM-SUP-04 | **Follow-up actions.** Actions from an incident report become local work items linked to the incident, with owner and due date, and are tracked until done | Appear on the dashboard and in reminders |
| PM-SUP-05 | Response-time figures (time to acknowledge, mitigate, resolve) per incident and over a period | Calculated from the timeline; used by PM-SUP-03 |

### 8.5 Systems manager capabilities (PM-SYS, PM-D16)

| ID | Capability | Needs | Note |
| --- | --- | --- | --- |
| PM-SYS-01 | **Version currency.** Each registered database's engine version against the project's support end date: a report, and a reminder before support ends | Engine version (known); support end dates (PostgreSQL's policy is already followed by owner decision; the others need a maintained table, **verify** source) | Shown on the database asset and on the dashboard |
| PM-SYS-02 | **Backup and restore proof.** When each database was last backed up and when a restore was last tested, with who and the result | Recording of backup results and restore-drill results as asset history (Data & Engine Manager, DM-OPS-01, to be added); the recovery drills for several engines exist | A database with no recorded backup is shown as *unknown*, never as fine |
| PM-SYS-03 | **Access review.** A periodic who-has-what report from the Security Manager (principals, roles, object grants) for sign-off, kept as a dated record | The Security Manager (DM-SEC-01) | **Not available for SQLite and DuckDB** (no principals); the report says so |
| PM-SYS-04 | **Capacity and growth.** Size trends and a projected full date | Persistent metric history (DM-MON-04), **on hold** with the ScratchBird history work | Until then it shows only the history since Robin started and says so; no projection is shown from too little data |

## 9. Change management (out of Alpha 0.4, PM-D9)

Change records, approvals and a change calendar are natural here: a reviewed native change already has a plan, a receipt and an approver. They are **not** in Alpha 0.4.
When they are added they should reuse the statuses WIP, DRAFT, PENDING, APPROVED, with approval following the user's security setup as for cubes and jobs, and the
reviewed-change records of `docs/DATA_ENGINE_MANAGER.md`. Change windows then join the calendar.

## 10. Storage

* A local store following the 2026-11-29 amendment (local application files are Firebird databases): `work.fdb` in the data directory (PM-D14), holding items, assets and their history, incidents, timelines and reports. Attachments content-addressed with a size cap, as in the design store.
* **Git:** project-owned documents (runbooks, report templates, notebooks) are project assets and can be committed with the project. Asset and incident data is not committed by default (it is operational data); an export is available.
* No credentials in the store except in the encrypted credential store.

## 11. Edges with other modules

| Module | Edge |
| --- | --- |
| Health Reporter | Its alerts start incidents; process failures on monitored machines become timeline entries |
| Data & Engine Manager | Connection events, receipts and history feed the timeline; database assets are filled from connections |
| Design & Planning | Designs link to items and releases |
| Data Developer | Schema comparison and migration plans link to items; a deployment is a release entry |
| Analytics | The tracker and the asset registry are data sources; incident and ticket dashboards |
| Reporting | Owns the report designer, templates and delivery used by 8.3 |
| User dashboard | My items, due dates, on-call, open incidents, expiring assets |
| Master | Later: shared assets, shared incidents, portfolio view, central tracker tokens |

## 12. Acceptance (proposed, Alpha 0.4)

1. A user with only a spreadsheet of assets imports it, maps its columns, and works in the grid without returning to the spreadsheet; exporting gives back an equivalent file.
2. A Jira issue (and one from each other first-priority tracker) can be linked to a database object, shows its status with "as of", and survives the tracker being unreachable.
3. An alert that is acknowledged starts an incident; after the responder works and resolves it, a draft report is produced in which every filled line names its source, and the responder can edit and send it.
4. The incident timeline contains no SQL text or credentials unless a statement was deliberately included.
5. Nothing is written to an external tracker; nothing is sent without a reviewed send step.
6. A linked runbook opens when its alert fires; an incoming on-call person sees the handover log and open incidents; incident reports can be counted by cause; follow-up actions appear as tracked items.
7. Version currency, backup and restore proof and access review show, for each registered database, a dated figure or *unknown*; capacity shows only what history exists and says so.
8. Every label is plain language; the interface is installed on entry and removed on exit; the fifteen locales switch without a restart.

## 13. Open decisions: answered 2026-12-03

All seven items listed in the first draft are answered (PM-D8 to PM-D14). Nothing is open in this specification except the items marked **verify** (the stores named in 8.2, now read but not verified as journal producers; the extent of Git support for projects is settled on 6 December 2026: none for project assets), which phase 1 settles, and the tracker list beyond the first four, which follows after Alpha 0.4.

## 13b. Decisions from the screen review, 3 December 2026

Owner answers on the working screens (`docs/UI_PROJECT_MANAGER_SCREENS.md`):

* **PM-D15 Surfaces.** The five surfaces of section 4 stay. **Backup and restore proof, access review and the other systems checks sit under Assets** ("Systems checks"); **the handover log sits under Incidents.**
* **PM-D16 Incident and report are one surface** with inner tabs (Timeline, Report draft, Notes and links).
* **PM-D17 People in the single-user release** are a **local list of names**, typed or picked; "who acknowledged" means the name the user chose. The directory now holds real people, and a person can be tied to a Robin user, which is how a team grant reaches them.
* **PM-D18 Access review:** each principal is marked Keep, Query or Not decided, with a private note; sign-off is allowed when all are decided; the result is kept as a dated record.
* **PM-D19 Work Navigator:** under a project the nodes are Work, Milestones, Releases, Assets (with Systems checks), Incidents (with Handover log) and Runbooks.
* **PM-D20 The roadmap shows local milestones, releases and windows only;** a linked ticket never appears as a roadmap bar in 0.4 (PM-WI-05).
* **PM-D21 Two user-dashboard tiles** come from this module: "On call and due soon" and "Open incidents" (`docs/USER_DASHBOARD.md` section 5).

## 13c. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

* **PM-D22 On-call rotation** (PM-SCH; GAP-PM-04). A rotation has a name, an **ordered list of people** from the local list (PM-D17), a **shift length** (default one week), a **handover time of day**, **one tier**, and **dated overrides** for swaps. An attention item is addressed to whoever is on call when it is raised.
* **PM-D23 Asset import** (PM-AST-04; GAP-PM-07). The import reads **one sheet** the person chooses. The person picks a **key column** to match existing rows: matched rows **update after a difference preview**, the rest are **added**. Duplicates inside the file are **reported and skipped**. Each import is **one batch with "Undo import"**. The **date format is detected and confirmed** in the preview.
* **PM-D24 Asset status for types other than databases** (GAP-PM-08). Status comes from the **renewal or expiry date** (ok, due soon, expired); version currency shows **"not tracked"**. A cell is never blank.
* **PM-D25 Incident from an acknowledgement** (with HR-D28 in `docs/HEALTH_REPORTER.md`). The incident is created with the title "<object>: <state>", severity from the state, the current on-call name as assignee, the object's runbook link if one exists, and the acknowledge time as its start.

## 13d. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **PM-D26 Release** (GAP-PM-01). A release has a name, version label, planned date, status (planned, released, cancelled), project and notes; the user creates it locally, and it may link by reference to a Data Developer deployment, which supplies the actual date.
* **PM-D27 Milestone** (GAP-PM-02). A milestone has a name, due date, project and the local work items assigned to it; progress is items done out of items, and a milestone with no items shows "no items", not 0 of 0.
* **PM-D28 Maintenance window** (GAP-PM-03). A maintenance window has a target (asset, connection or project), start, end, an optional weekly or monthly repeat and a note; alerts that fall inside it are marked "in window" on the attention feed and in Health Reporter downtime, never hidden or deleted.
* **PM-D29 Work item statuses and saved filters** (GAP-PM-05). Starter statuses are To do, In progress, Blocked and Done, editable by the user; saved filters are stored in `work.fdb` for the user and are not shared in 0.4 (PM-D13).
* **PM-D30 Linked ticket snapshot** (GAP-PM-06). The snapshot shows key, title, status, assignee, priority, last updated and "as of"; it is marked stale after twice its refresh interval; refresh is on demand and every 15 minutes by default (configurable), read only (PM-D3).
* **PM-D31 Incident numbers, severity and people** (GAP-PM-10). Numbers run INC-1, INC-2 and so on within the local store; the person chooses the severity, defaulting from the alert state; the four states stay as in 8.1; "a second person" is a name added from the local list (PM-D17), not a second login.
* **PM-D32 Incident report causes and provenance** (GAP-PM-11). Cause list starts with Software defect, Configuration change, Capacity, Hardware, Network, Dependency failure, Human error and Unknown, and the user can add more; provenance is stored per block part (paragraph, row or field) as a source reference and a generated-at time; regenerate follows RP-D10.
* **PM-D33 Runbook steps** (GAP-PM-12). In 0.4 a runbook step is text with reference codes only and never runs anything; a linked notebook opens only when the person clicks it; "beside the alert" is the right drawer of the Health Reporter alert and the Analytics alert.
* **PM-D34 Access review** (GAP-PM-14). The review period is chosen when the review starts (suggested every 90 days); scope is one connection or all, picked by the person; the dated record holds scope, reviewer name, each principal with its mark and private note, and the counts; removal is a prepared native operation from the principals marked Query, never run from the review.
* **PM-D35 Handover log** (GAP-PM-15). An entry has a time, author name, free text and links to open items; a shift boundary is the rotation handover time (GAP-PM-04); in single-user use "acknowledged" means the person picks the incoming name from the local list and the time is recorded.
* **PM-D36 Capacity** (GAP-PM-16). Version currency stays a column of the asset grid; the Capacity tab shows "planned, waits for history" until the history store (F3) holds enough data.

## 14. Implementation plan (proposed)

Each phase is reviewed by the owner before the next.

1. **Foundations and verification:** the store `work.fdb`, project links, the Work Navigator drawer and the module shell; live check of every **verify** row.
2. **Assets:** types, the grid, CSV and Excel import and export, history, dates and reminders. This is the first user-visible value.
3. **Links and trackers:** the provider model; Jira first, then GitHub, GitLab and Azure DevOps; link and snapshot, read only.
4. **Incidents:** the record, the activity journal, the timeline, the draft report, editing and sending through Reporting.
5. **Support and systems capabilities:** runbook links, handover log, recurring causes, follow-up actions; version currency, backup and restore proof, access review, capacity (the last two after their dependencies).
6. **Planning:** the local work list, milestones, the roadmap chart, the window calendar and on-call rotations.
7. **After Alpha 0.4:** change management, team sharing through the master, ticket queues and SLAs from ServiceNow, Jira Service Management and Zendesk, and the remaining trackers.

## 15. What is built (4 December 2026)

**The asset registry's store and API** (work queue item 18; phase 2 of section 14, without its screens). Owner scope, 4 December 2026: backend and API first, CSV now and Excel later; the grid screen waits for the module shell. Code: `web/pgadmin/cdeadmin/work_store/` (`store.py`, `asset_fields.py`, `assets.py`, `asset_csv.py`, `routes.py`). Tests: `tools/tests/test_work_store_assets.py` (84, against a real embedded Firebird file and a real Flask app).

* **The store** is `work.fdb` beside the design store (PM-D14; `CDEADMIN_WORK_STORE_PATH` overrides). It holds no credentials; a text value that carries one (a URI with a password) is refused.
* **Types (PM-AST-01, 02).** A type is a name and typed fields: text, number, date, choice, person, link to another asset, link to a connection, and web address. A date field may be marked renewal or expiry. The seven starter types (Server, Database, Certificate, Licence, Contract, Domain, Laptop) are created the first time the store is used; a starter type the user deletes does not come back. **Changing a type keeps the data:** a dropped field's values stay (reported as kept) and return if the field does. A type with assets, deleted ones included, cannot be deleted.
* **Assets and history (PM-AST-09).** Every change is a history row: who, when, each field's old and new value, and the full state after it. An asset can be **restored to any earlier version**, which is itself a new version. Deleting is reversible; purging a deleted asset (and its history) is a separate act that a link from another asset blocks. A write may carry the version the caller read and is refused with the current version if the asset has moved on, so a change by someone else is never overwritten silently. A change that changes nothing makes no new version.
* **Status from dates (PM-AST-08, PM-D24).** Ok, due soon (within 30 days, settable) or expired, from the dates marked renewal or expiry, the worst deciding; an asset with no marked date shows "not tracked", never blank. **Reminders:** `post_reminders` puts expired and due-soon assets into the user's attention feed (one open item per asset, so running it again changes nothing) and clears the items of assets that are no longer due. It runs when asked (`POST /cdeadmin/work/assets/reminders/refresh`) or from a schedule (*Scheduler*, 28 December 2026).
* **Listing and bulk change (PM-AST-03 in part, PM-AST-11).** Search, filters, status filter, sort by any field (empty values last), paging; a **bulk change with a preview** of every asset's difference, applied all or nothing, and refused if any asset moved since it was read.
* **CSV export (PM-AST-05).** The asset id first, then the name, each field by its label, and the status. Text that a spreadsheet would run as a formula (starting with = + - @) is written with a leading apostrophe and read back whole.
* **CSV import (PM-AST-04, PM-D23).** One sheet with a header row, the delimiter detected. The person maps each column to the name or a field and picks a **key column**: matched rows **update**, the rest are **added**, a blank cell never clears a value, and duplicate keys inside the file are **reported and skipped**. A **preview** shows each row's outcome with what changes; **apply** is refused unless it is exactly what was previewed (a digest of the plan), so a file or asset that moved since is caught. The **date format is detected and must be confirmed** when more than one fits (01/02/2027). Each import is **one batch**, written all or nothing; rows not imported are reported with the reason. **Undo import** removes what the batch added and restores what it changed, and is **refused while any asset it touched has changed since** (or something now points to an added asset), naming them. Limits: 5 MB, 20,000 rows, 100 columns.
* **API** (`/cdeadmin/work/...`, signed-in users only, each change recorded against the user): types, assets, history, restore, bulk preview and apply, due assets, reminders, CSV export (a download with a byte order mark so a spreadsheet reads it as UTF-8), import preview and apply, batches and undo. A refusal answers 400 (with the reason), 404 or 409 (the asset changed), never a bare error.

**Not built, and what each waits on**

| Item | Waits on |
| --- | --- |
| **The Assets grid, the Import screen, history, relationships and the Work Navigator are built (6 December 2026)** (PM-AST-03, 04, 06, 09; PM-D19; `docs/UI_PROJECT_MANAGER_SCREENS.md`) | Built: `modules/project_manager/` (`workClient.js`, `AssetGrid.jsx`, `AssetImport.jsx`, `AssetDetails.jsx`, `WorkNavigator.jsx`, `workSelection.js`, `ProjectManagerSurface.jsx`), opened by the Project Manager module with the Work Navigator as its left drawer. **Grid:** type chips, search, status filter, sort through the server, group by, a frozen name column, edit in the cell (sends the version it read; a refusal is shown as the server wrote it), paste a column down, fill down with a previewed all-or-nothing bulk change, add, delete (restorable), CSV export, saved views (per viewer, in the browser), paging. **Import tab:** choose a CSV file, the host's suggested column mapping (changeable; every change previews again), the key column that matches existing assets, the date format when more than one fits (the import is not offered until it is chosen), a preview of each row's outcome and changes, import of exactly what was previewed (digest), the rows not imported with the reason, and earlier imports with Undo (the host's refusal shown when an asset changed since). **Details beside the grid:** the asset's history (who, when, what) with Bring back for an earlier version (a new version, sent with the version read) and its relationships (`GET /cdeadmin/work/assets/<id>/relationships`: what it points to and what points to it through `link_asset` fields, deleted assets left out). **Work Navigator:** Assets with each type and its count, following changes; choosing a type shows it in the grid and the Import tab. Work, Milestones, Releases, Incidents and Runbooks are not drawn because their screens do not exist. Tests: Jest `AssetGrid.spec.jsx` (11) and `AssetImportDetails.spec.jsx` (10) against fake clients; `test_work_store_assets.py` (86) for the routes and relationships. **Not done:** attachments panel; the other Navigator nodes; a browser check, which waits for the bundle rebuild. |
| **Excel import and export** (PM-AST-04, 05): **built 28 December 2026** | Owner decision 2026-12-28: openpyxl (MIT, with et_xmlfile) is a dependency (`requirements.txt`). `work_store/asset_xlsx.py` writes typed cells (dates as dates, numbers as numbers, text never a formula), a bold frozen header with a filter, drop-downs for choice fields, and colours the status of expired and due-soon assets; route `GET /cdeadmin/work/asset_types/<id>/export.xlsx`, an *Export Excel* control on the icon bar and the grid. Import still reads XLSX and ODS with the module's own reader (`pgadmin.cdeadmin.spreadsheet`); exporting then importing the same file changes nothing (tested). |
| **Attachments** (PM-AST-10): **wired 28 December 2026** | Owner kinds `pm.asset`, `pm.incident` and `pm.work_item` are registered with the shared attachments routes (`work_store/routes.py`); an incident or work item is found only by its own person. The shared panel is on the asset details and the incident screen. Not done: the field kind **file** (a value of a field), a panel on work items, and the shared capability's own open items (`docs/ATTACHMENTS.md` section 7). |
| **Database assets filled from connections** (PM-AST-07) | Reading the connection state service into the Database type, with the difference shown before it overwrites a person's edit. |
| **Permissions per type** (PM-AST-12) | Defining types is gated by `pm.assets.types`; every signed-in user can use every type. |
| **The local list of people** (PM-D17): **built 28 December 2026** | See *People directory* below. Person fields on assets still hold typed text; they do not yet offer the directory's names. |
| **A link to a connection** is stored as text | It is not checked against the connections Robin knows. |
| **Scheduled reminders**, and the dashboard's "expiring assets" line | A scheduler; the **On call and due soon** tile (`docs/USER_DASHBOARD.md`) does not read `due_assets` yet (`on_call` and `incidents` tiles are hidden, `user_dashboard/tiles.py`, checked 2026-12-06). |

**Acceptance (section 12, item 1) is not yet met:** the import, mapping, grid work and export-equivalence are in place and tested (exporting and re-importing the same file changes nothing), but "works in the grid" needs the grid screen.

## Icon bar and menus, 27 December 2026

The module now has its tabbed icon bar and menus (Home, then Assets or Import for the screen open, then View), per `docs/UI_PROJECT_MANAGER_SCREENS.md` for the screens that are built. A control is enabled only while the open screen registers its command (`modules/project_manager/pmCommands.jsx`, on the shared bus in `modules/shared/`): New asset, Delete, Export and Bulk change on Assets; Choose file, Back and Next on Import. Controls for steps not built are shown disabled with the reason: Edit types, Paste, Fill down, History, the three Checks (backup proof, access review, currency), and Import's Auto-match, Clear, Save mapping, Rows not imported and Export report. Work, Plan, Incidents and Runbooks have no screens, so they have no controls. The right drawer (selected asset) and the Work Navigator's match to the mockup are the next phase. Seen working in the running app (add and delete an asset from the bar).

## Incident record, 28 December 2026 (PM-INC, PM-SUP-03, PM-SUP-05, in part)

Built so Reporting has a real incident source. Code: `work_store/incidents.py` (tables `incident` and `incident_event` in `work.fdb`, schema version 3), routes under `/cdeadmin/work/incidents` (list, start, one with its timeline, state, notes, cause), front end `modules/project_manager/IncidentsPanel.jsx` (an Incidents tab and the Home tile "Start an incident"). Tests: `tools/tests/test_report_pm_sources.py`, `test_report_routes.py` (resolving over the routes), Jest `IncidentsPanel.spec.jsx`.

* **The record is the person's own until shared** (PM-D6; sharing in *Permissions and sharing*): another user's incident is not found. A person starts one by hand (the start time may be earlier than now) or from an alert they acknowledged (state *acknowledged* from the start).
* **States** *acknowledged, investigating, mitigated, resolved*; each state change and note is an entry of the timeline, written with the state changed to and the time. A resolved incident is closed (a recurrence is a new incident). The state change takes the version the person read, so a stale screen is refused.
* **Figures** (PM-SUP-05): seconds to acknowledge, to mitigate and to resolve, worked out from the incident's own times and empty where the step has not happened. The **cause** is a choice (change, capacity, hardware, software, network, security, human, third party, unknown) so incidents can be counted by it (PM-SUP-03).
* **No SQL text and no credential** in a title, note or link (8.2): the host refuses one that reads as either, with the journal's own patterns.
* **Resolving** calls the Reporting `incident_resolved` trigger; a failing trigger never undoes the resolution and is reported next to it.
* **Closed 28 December 2026 (the incident gaps):**
  * **An acknowledged alert starts an incident (PM-D8).** The Health Reporter's acknowledge route calls `incident_alert_acknowledged` (`work_store/routes.py`) with the alert `health:host:<key>` or `health:service:<key>`; the incident starts *acknowledged*, critical for DOWN, UNREACHABLE and CRITICAL, medium otherwise, and the answer names it (`incident: {incident_id, created}`). An incident still open for the same alert is returned instead of a second; a resolved one is closed, so a recurrence is new. A failure to start one never undoes the acknowledgement. Any other alert source calls the same function or `POST /cdeadmin/work/incidents/from-alert`; the Analytics alerts and the attention feed do not call it yet.
  * **Your own activity joins the timeline (8.2).** Starting, noting and moving an incident shares the owner's activity-journal window, from the start to now (to the resolution once resolved), with the incident; the screen lists those entries (kind, outcome, summary; never a statement's text) under *What you did meanwhile*. *Add earlier activity* moves the start earlier, never later, and brings the earlier entries in. A journal that cannot be read leaves the incident's own entries standing.
  * **Draft report.** `POST /cdeadmin/work/incidents/<id>/report` generates Reporting's *Incident report* for that incident as a draft: it reuses the template of that name, or copies the standard one once, which needs the report-template edit permission (403 otherwise). Nothing is sent.
  * **Follow-up actions and work items (PM-SUP-04, PM-WI-01, 02, minimal).** Table `work_item` (title, description, kind task, follow_up or change, status open, in progress or done, assignee as a name, due date, labels, one link to an incident, asset, connection, design, job, alert or release); `work_store/work_items.py`; routes `/cdeadmin/work/items` and `/incidents/<id>/follow-ups`. A follow-up is a work item linked to its incident, ticked off from the incident screen or the Support tab; overdue and due-within-three-days are counted for the dashboard. Not built: boards, calendar and Gantt views, dependencies, attachments and the tracker links (PM-WI-03 to 05, PM-LINK).
  * **Runbooks on the alert (PM-SUP-01).** Table `runbook_link`: a project document or notebook is linked, never copied, to an alert type (the alert reference without its last part), a connection or an asset; the first is the target's default and one can be made the default. The incident screen lists the runbooks for its alert type, connection and asset, defaults first; *Open* takes the person to Design & Planning. Not built: writing a runbook from here, practice runs and review of a runbook.
  * **On call and the handover log (PM-SCH-02, PM-SUP-02).** Tables `oncall_shift` and `handover_entry`; `work_store/support.py`; the Support tab. Shifts name a person (any name, not only a Robin user) and may not overlap, so "who is on call now" has one answer, and *Nobody is on call now* is said when nobody is. The handover entry holds what happened, what is still open and what the next person must know; the incoming person sees the latest entries with the open incidents and their state. Nobody is paged (PM-D6). Not built: overrides, swaps, tiers, escalation, voice notes.
  * **Tiles.** The User Dashboard's *Incidents* and *On call* tiles are connected (`dashboard_summary`): open incidents worst first, overdue and due-soon follow-ups, and who is on call. The locked-screen view shows the count and the worst severity, and only whether someone is on call, never a title or a name. With no rota the tile says so. The Data & Engine Manager has no incident tile of its own; it reads the same record when it is built.
  * **Icon bar.** The Incidents and Support tabs have their own tabs on the icon bar (start, note, earlier activity, follow-up, draft report, shift, handover, link runbook, work item, refresh), enabled only while their command is registered, and a Project Manager menu *Incidents*; the Home offers *Write a handover*, *Link a runbook* and *New work item*.
* **Cannot be built yet:** sharing an incident, the log or the rota with a team. PM-D6 keeps the record local until a master is registered, so nothing here pretends to share; there is no paging, no responder list and no assignment to another Robin user. Not tested: a real acknowledgement in the running application, a real Word or ODT copy of the draft report, and the Design & Planning side of *Open* (it opens the module; it does not select the document).

## System checks, runbook authoring and tracker links, 28 December 2026 (PM-SYS-01, PM-SUP-01, PM-D33, PM-LINK, PM-D30; owner direction 2026-12-28)

Schema version 11. Routes `/cdeadmin/work/systems/version-currency`, `/runbook-docs*`, `/trackers*`; tabs **Systems** (`SystemsPanel.jsx`) and, under **Support**, the Runbooks and Linked issues panels.

* **Version currency (PM-SYS-01)**, `work_store/system_checks.py`. Each database asset's engine and version against its support end date. **PostgreSQL** uses the project's versioning policy already carried for admission (`providers/postgresql/support_policy.py`, read 17 December 2026); **no other engine has a table in Robin and none is guessed**: a date entered as "Support ends" on the asset is used (and shown as entered), otherwise the asset reads *not tracked*; no engine, no version, or a PostgreSQL major the table does not know reads *unknown*. States worst first: unsupported, ending soon (within 180 days), supported, unknown, not tracked. A reminder in the attention feed for the first two (one open item per database, cleared when it no longer applies), also as the scheduled job `version_reminders`. The version is what the asset holds as of its last update; Robin does not connect to read it. **Not built:** a maintained support table for the other engines (PM-SYS-01 says *verify* the source), taking the version from a live connection, the backup and restore proof (PM-SYS-02), the access review (PM-SYS-03) and capacity (PM-SYS-04, waits for history).
* **Runbook authoring (PM-D33)**, `work_store/runbook_docs.py`. A runbook is a title, a summary and ordered steps (text, and what to expect). A step never runs anything. `[[kind:name]]` in a step is listed as a reference. Draft, published, retired; only a published runbook is linked, and the link is the existing alert-type, connection or asset link with the project `local`. Saved with the version read; shared as the *runbook* kind; written out as Markdown. **Not built:** opening a locally written runbook from the incident view (the Support tab still opens project documents and notebooks; a link with the project `local` is listed but opens nothing yet), step reordering by dragging, attachments to a step, version history of a runbook.
* **Tracker links (PM-LINK)**, `work_store/trackers.py`. A provider declaration per tracker (GitHub Issues, GitLab Issues, Jira Cloud, Azure DevOps): the hosts it may be read from, the address pattern, the API request and the field map. A person pastes an issue's web address; Robin reads the issue once and keeps key, title, status, assignee, priority, updated time and address, with "as of"; a snapshot older than twice the refresh interval (15 minutes) is stale; refresh is on demand and as the scheduled job `tracker_refresh`. A link to an issue that cannot be read is kept with the reason. Only GET is made (PM-D3). Safety: https only, only the declared hosts (an operator adds self-hosted ones in `CDEADMIN_TRACKER_HOSTS`), no redirect followed, 1 MiB cap, 10 s timeout, and the body of an error is never shown. **Not built:** **credentials** (a private issue reads *not readable*; the token store for trackers is a design decision still to be taken, and tokens must not go in `work.fdb`), OAuth, Jira Data Center and Server, listing projects and boards, searching issues, sprint and links, the tracker as an Analytics data source, ServiceNow, Jira Service Management, Zendesk and PagerDuty. **Not run against a real tracker:** the tests use a fake and a stubbed opener; no request was made to GitHub, GitLab, Atlassian or Azure.

## Planning, 28 December 2026 (PM-WI-04, PM-WI-05, PM-SCH-01, PM-D26; owner direction 2026-12-28)

Code: `work_store/planning.py` (tables `plan_item`, `plan_dependency`; schema version 9), `work_store/plan_ddn.py`, routes `/cdeadmin/work/plan`, `/plan/dependencies`, `/plan/calendar` and `/plan/ddn`, and the **Plan** tab (`PlanPanel.jsx`: the four views in the shared viewer, the items, an add form and the dependencies).

* **Items.** A **task** (start and end day, progress 0 to 100, an optional parent, so groups nest, an assignee and hours a week), a **milestone** (one day), a **release** (one day, a version label, planned, released or cancelled) and a **window** (a maintenance span). Days are real calendar days; the end is on or after the start; a task cannot sit inside itself and only a task holds others. Updates carry the version read. Items belong to their owner and are shared as the *work_item* kind.
* **Dependencies.** One item finishes before another starts; never to itself, twice, or closing a loop (the refusal names the two items). Deleting an item removes its dependencies; an item with others inside cannot be deleted.
* **Calendar.** The person's plan items (a multi-day item on every day it covers), their open work items with a due date, and the renewal and expiry dates of assets, by day, up to 400 days.
* **Four DDN views**, written as text by `plan_ddn.py` and drawn by the shared viewer: `gantt` (`timeline.gantt@1`), `roadmap` (`timeline.basic@1`), `calendar` (`chart.basic@1` with the calendar mark: a number per day) and `resources` (`resource.load@1`, the hours a week of tasks against the capacity in the people directory). **Checked:** all four verify with no error in the vendored DDN verifier (a wrong file and an over-booked person are flagged, so a clean answer means something), and the vendored viewer draws them with the plan's names (`PlanViews.spec.js`, jsdom with mocked text measurement: **not seen on a screen**). The fixtures are kept equal to the generator's output by `test_work_planning.py`.
* **What DDN does not give us, reported to the owner** (`/home/dcalford/ddn-change-requests/PLANNING_DDN_FINDINGS.md`; nothing was changed in DDN): a calendar that names what falls on a day (the only calendar is a one-number-per-day heatmap), lanes in the roadmap, a window drawn as a window, a critical path on the Gantt, and load that follows working days and part-buckets. Robin does not work round these.
* **Not built:** editing an item in place (the screen adds and deletes; the host can update), a calendar day picker, a burndown (no local sprints, PM-D10), a release linked to a Data Developer deployment (PM-D26), assignee names tied to the directory by identity (they match by name), and moving dates in the viewer.

## On-call rotations, overrides, swaps, tiers and escalation, 28 December 2026 (PM-D22, owner direction 2026-12-28)

Code: `work_store/rotations.py` (tables `oncall_rotation`, `oncall_override`, `escalation_policy`, `escalation_event`; schema version 8), routes `/cdeadmin/work/rotations`, `/overrides`, `/escalation/...`, `/incidents/<id>/escalation` and `/escalate`; `RotationsPanel.jsx` (under Support) and `EscalationPanel.jsx` (under an open incident).

* **Rotation.** A name, an ordered list of people, a **tier** (1 first line, to 5), a shift length in hours (default 168) and an anchor, the moment the first shift starts and so the handover time of day. Shift *k* goes to person *k* modulo the number of people; before the anchor nobody is on. **Times are UTC and a shift is a fixed number of hours: a rotation does not follow daylight saving time.**
* **Override and swap.** An override puts a named person on for a period (the one made last wins on overlap; removing it restores the rotation). A **swap** exchanges two shifts as two overrides made together or not at all; a half swap cannot be removed, swap the same shifts again to undo it.
* **Tiers.** *On now, by tier* shows who is on at each tier; a manual shift (the existing rota) counts as tier 1 and wins over a tier 1 rotation for its period. The rota answer (`/on-call`) now carries `tiers`, and its `person` is the tier 1 rotation person when no manual shift covers the moment, so the dashboard's *covered* is true when a rotation covers it.
* **Escalation.** A policy is steps of *tier* and *minutes after the incident started*. For an unresolved incident the panel lists the tiers due and who is on at each now (or *nobody is on at this tier*, never a guess); *Record escalation* records each tier once and writes it on the incident's timeline. **Nothing is sent: Robin has no pager (PM-SCH-02);** the record says who to tell. Nothing triggers it by itself yet (a schedule job for it is not built), and acknowledgement does not stop it.
* **Permissions.** Changing rotations, overrides, swaps and policies needs `pm.oncall.edit`; they are shared as the *rota* kind (*Permissions and sharing*).
* **Not built:** a calendar view, following local time and daylight saving time, paging out, an escalation that runs on a schedule, and a rotation of people from the directory's teams (people are names typed in order; the directory's names are not yet offered).

## Scheduler, 28 December 2026 (PM-SCH-03, owner direction 2026-12-28)

Code: `work_store/scheduler.py` (table `pm_schedule`, schema version 7), routes `/cdeadmin/work/schedules`, the **Schedules** tab (`SchedulePanel.jsx`).

* **Chores.** A schedule runs one job every 15 minutes to 31 days, as the person who set it up and with their access: `asset_reminders` (expired and due-soon assets into the attention feed, and clear those no longer due), `asset_checks` (check the connection of every linked asset, or one) and `people_sync` (read a people source and apply it to the directory). One schedule per job and target; a person may keep 100.
* **Missed and failed.** A schedule missed while the application was closed runs once, marked *late*, and counts the next time from now. A failing job keeps the kind of failure (`The job failed: RuntimeError`, never its detail or a credential) and is tried again at its next time; it is not switched off, and it never stops the others. Switching a schedule on counts from now. A schedule already running is not started twice.
* **The loop is off unless asked.** `CDEADMIN_WORK_SCHEDULER` starts it in the host (a daemon thread, once a minute); without it, schedules run with *Run now* or when a test calls `run_due`. **Not verified in a running application:** the loop, and the two jobs that need a connection while nobody is signed in (`asset_checks`, `people_sync`) are tested only with stand-ins for the connection; they work only for a connection that opens without the person (it saves its credentials), and say so when they cannot.
* **Asset expiry.** Status from the renewal or expiry dates, due-soon lead time (30 days), and the reminders in the attention feed were built earlier; the scheduler is what posts them without a click. **Not built:** a per-schedule lead time, an expiring-assets line on the user dashboard (it needs a new tile), and reminders by email.

## Database assets and their state, 28 December 2026 (PM-AST-13, owner direction 2026-12-28)

Code: `work_store/asset_state.py` (table `asset_connection`, schema version 6), routes `/cdeadmin/work/asset-state`, `/assets/<id>/state`, `/connection`, `/check`, the **Connection** block in the asset details (`AssetStatePanel.jsx`).

* **A link.** An asset (usually a Database or Server) is tied to one of the person's own Robin connections (one each; linking another replaces it). Only the link and the result of the last check are kept.
* **State.** Shown from the Data Manager's connection state service (`connected`, `not_connected`, `dropped`, `failed`, `needs_verification`, or `unknown` when the connection is gone), so it always follows the connection. A dropped, failed or unverified linked asset is an attention item (`dashboard_items`; it is not yet a dashboard tile).
* **Check and start several.** *Check now* asks the Data Manager to bring the connection up (its trial session, opened and closed; only for a connection that saves its credentials or is a file database) and keeps when, whether it was up and why not. A module that needs several databases at once asks `start_many` (up to 50): each answers on its own and one failing never stops the others.
* **Not built:** *stopping* (closing a person's session is theirs to do in the Data Manager; the state follows), starting or stopping a database server process (not Robin's job), a Start-several control in the asset list, a dashboard tile for linked assets that are down, and a periodic check (the scheduler item).
* **Needs the broker.** Without the Data Manager's session broker installed, Check says it cannot start the connection (the state still shows).

## Permissions and sharing, 28 December 2026 (owner direction 2026-12-28; supersedes the waiting in PM-D6)

Code: `work_store/access.py`, table `share_grant` (schema version 5), routes under `/cdeadmin/work/access`, the **Shared with** block under an incident (`SharePanel.jsx`). Two layers, both in the local store:

* **Capabilities** (Robin permissions a role holds; an Administrator holds all; a user the host cannot read holds none): `pm.people.edit` (the directory and its sources), `pm.assets.types` (define or change asset types), `pm.oncall.edit` (the rota), `pm.share` (share with everyone). Reading needs none. Refusals are 403 with the permission named. They are listed in the roles screen under *Project Manager*.
* **Grants** share a record, or all of an owner's records of one kind, with a Robin user, a team of the directory (a grant to a department reaches the teams inside it) or everyone, at a level: **view**, **edit** (read and change) or **manage** (also share onward and delete). The owner always has *manage*. The highest level any grant gives wins. A record shared with nobody you are reads as *not found*; a level too low says what you may do. Kinds: incident, work item, runbook link, on-call rota, handover log. Lists include what others share with the person; a shift, runbook or handover entry is written into a shared owner's record with `owner_id` when the person has *edit*.
* **Not built:** per-asset or per-type restriction (assets and types are shared by the whole installation; PM-AST-12), sharing across installations (the master), and notifying the person a record was shared with.

## People directory, 28 December 2026 (PM-D17, owner direction 2026-12-28)

A person is a project resource, so the module has a full directory of people, teams and groups, and the management tree. Code: `work_store/people.py` (tables `person`, `team`, `team_member`, `people_source`, schema version 4), routes under `/cdeadmin/work/people`, `/teams` and `/people/sources`, the **People** tab (`PeoplePanel.jsx`).

* **People.** Name, email, title, phone, kind (person, contractor, service), status (active or inactive), hours a week, time zone, an optional Robin user (one person per user) and one manager. A name is free text (a person may be called Select). Updates carry the version read; a stale one is refused.
* **Management tree.** One manager each, never a loop (a manager's own chain may not lead back to the person; refused with the loop named). The tree, a chain of command (nearest first), direct and all reports, and each person's span are read from it. Inactive people are left out of the tree unless asked for.
* **Teams and groups.** Kind team, group or department; they nest under a parent team (no loops, a name is unique within its parent), have a lead and members with a role (member, deputy, lead; a new lead replaces the old). A team with teams inside it cannot be deleted; members of a team can include those of the teams inside it.
* **Resources.** Each active person with the hours they give a week and the open and overdue work items assigned to them. Items are tied to people by the name written in the item, so a name that does not match a person is not counted.
* **Sources: a database, a file or an HR system.** A source names where rows come from and a column mapping (identifier, name, email, title, manager's identifier, team names separated by `;`, active flag, hours, kind, time zone). A **database** source is read through a connection the person already has open by the host action `pm_people_read` (a read-only SELECT of the named table or view in windows, the same reader the BI jobs use; no credential reaches the directory; at most 50,000 rows). A source is **planned before anything changes** (add, update, unchanged, error and, for a full sync, who is no longer listed), and only applying changes the directory; the plan is made again on the host from the rows read. A person no longer listed becomes **inactive**, never deleted; a hand-kept person is never overwritten by a source that did not create them; a manager loop in the source keeps one link and drops the other. Removing a source keeps its people. A commercial or open-source HR system fits the same way: point the source at its table or export and map the columns.
* **Not built:** a connection picker on the source form (the connection is its id for now; item "connections properly checked" brings the picker), person fields that offer the directory's names (assets, shifts, assignees), writing back to an HR system (never planned: the directory reads), and permissions on who may edit the directory (the permissions work below).

## Visual specification (27 December 2026)

Every work area of Project Manager, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/project-manager.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `project-manager.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.
