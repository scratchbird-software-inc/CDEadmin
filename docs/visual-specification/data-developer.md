# Data Developer: work areas, icon bars and dialogs

*Documentation last reviewed: 27 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Data Developer** (navigator: Streams). The written requirements are in `docs/DATA_DEVELOPER.md` and stay the contract: a control tagged `DD-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/DATA_DEVELOPER.md; benchmarks: Redgate, Liquibase, Flyway, dbt, DataGrip, Visual Studio SQL projects, Fivetran, Talend, Airbyte.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Source control](#data-developer-source-control) | The database structure as files, with Git. | 3 | 27 | 12 | 2 / 0 |
| [Compare](#data-developer-compare) | Comparing live databases and files, then planning the change. | 4 | 24 | 10 | 2 / 0 |
| [Deploy](#data-developer-deploy) | Applying a reviewed plan with safeguards. | 4 | 22 | 8 | 2 / 0 |
| [Migrations](#data-developer-migrations) | Ordered numbered scripts and the record of what ran. | 3 | 18 | 9 | 0 / 0 |
| [Move data](#data-developer-move-data) | Importing, exporting and transferring between targets. | 4 | 26 | 9 | 1 / 0 |
| [Test data](#data-developer-test-data) | Making realistic data and masked copies. | 3 | 19 | 9 | 1 / 0 |
| [Pipelines](#data-developer-pipelines) | ETL pipelines drawn as nodes. | 4 | 41 | 20 | 2 / 0 |
| [Streaming](#data-developer-streaming) | Change data capture and replication. | 5 | 52 | 8 | 4 / 0 |
| [Environments](#data-developer-environments) | Development, staging and production, and the path between them. | 1 | 8 | 3 | 0 / 0 |

## <a id="data-developer-source-control"></a>Source control

The database structure as files, with Git.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-source-control.html` of the visual specification.

### Tabbed icon bar

**Source**

* Commit: Commit `DD-GIT-06`, Stage all, Stage chosen **[NEW]**, Discard, Amend **[NEW]**
* Branch: Branch, Switch, Merge, Tag, Stash **[NEW]**
* Remote: Push `DD-GIT-07`, Pull, Fetch, Clone **[NEW]**
* Structure: Save structure `DD-GIT-01`, Compare to files `DD-GIT-02`, Seed data `DD-GIT-09`

**History**

* Log: History, Blame **[NEW]**, Compare commits **[NEW]**
* Fix: Revert **[NEW]**, Cherry-pick **[NEW]**, Resolve conflicts `DD-GIT-07`

**Review**

* Request: Review request **[NEW]**, Approve **[NEW]**
* Check (shared section *Check*): Lint structure **[NEW]**, Dependency graph **[NEW]**

### Proposed additions awaiting an owner decision (12)

* Stage chosen (Source / Commit)
* Amend (Source / Commit)
* Stash (Source / Branch)
* Clone (Source / Remote)
* Blame (History / Log)
* Compare commits (History / Log)
* Revert (History / Fix)
* Cherry-pick (History / Fix)
* Review request (Review / Request)
* Approve (Review / Request)
* Lint structure (Review / Check)
* Dependency graph (Review / Check)

### Dialogs opened from here

* **Commit** (Simple input; planned). Fields: Message; Files staged; Branch. Buttons: Cancel, Commit.
* **Push and pull** (Credentials; planned). Fields: Remote; Credentials from the encrypted store; Conflicts. Buttons: Cancel, Push.

## <a id="data-developer-compare"></a>Compare

Comparing live databases and files, then planning the change.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-compare.html` of the visual specification.

### Tabbed icon bar

**Compare**

* Compare (shared section *Compare*): Compare `DD-CMP-01`, Swap sides, To Git
* Sides: Live to live, Live to files, Files to files
* Options: Options `DD-CMP-02`, Filter kinds, Ignore rules **[NEW]**

**Plan**

* Plan: Make plan `DD-CMP-04`, Export SQL `DD-CMP-05`, Export migration
* Mapping: Review renames `DD-CMP-03`, Confirm moves
* Order: Dependency order, Edit plan **[NEW]**

**Data**

* Rows: Compare data **[NEW]**, Sync data **[NEW]**, Row differences **[NEW]**
* Keys: Choose keys **[NEW]**, Tolerances **[NEW]**

**Report**

* Report: Difference report **[NEW]**, Export **[NEW]**, Share **[NEW]**

### Proposed additions awaiting an owner decision (10)

* Ignore rules (Compare / Options)
* Edit plan (Plan / Order)
* Compare data (Data / Rows)
* Sync data (Data / Rows)
* Row differences (Data / Rows)
* Choose keys (Data / Keys)
* Tolerances (Data / Keys)
* Difference report (Report / Report)
* Export (Report / Report)
* Share (Report / Report)

### Dialogs opened from here

* **Mapping review** (Simple input; planned). Fields: Proposed renames and moves; Confirm each. Buttons: Cancel, Confirm. Reuses section: Compare.
* **Comparison options** (Simple input; planned). Fields: Whitespace; Comments; Grants; Identifier case; System objects. Buttons: Reset, Cancel, OK. Reuses section: Compare.

## <a id="data-developer-deploy"></a>Deploy

Applying a reviewed plan with safeguards.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-deploy.html` of the visual specification.

### Tabbed icon bar

**Deploy**

* Deploy: Deploy `DD-DEP-01`, Stop, Re-plan
* Plan: Change plan, Reverse plan `DD-DEP-06`, Export
* Record: Receipt `DD-DEP-05`, Differences

**Safeguards**

* Checks (shared section *Check*): Drift check `DD-DEP-02`, Snapshot `DD-DEP-03`, Window check `DD-DEP-04`
* Approval: Request approval **[NEW]**, Approve **[NEW]**, Four eyes **[NEW]**

**Promote**

* Path: Promote `DD-DEP-07`, Re-plan per target, Environments `DD-D4`
* Schedule (shared section *Schedule*): Schedule deploy **[NEW]**, Freeze period **[NEW]**

**CI**

* Pipeline: Export for CI **[NEW]**, Webhook **[NEW]**, Dry run **[NEW]**

### Proposed additions awaiting an owner decision (8)

* Request approval (Safeguards / Approval)
* Approve (Safeguards / Approval)
* Four eyes (Safeguards / Approval)
* Schedule deploy (Promote / Schedule)
* Freeze period (Promote / Schedule)
* Export for CI (CI / Pipeline)
* Webhook (CI / Pipeline)
* Dry run (CI / Pipeline)

### Dialogs opened from here

* **Deploy plan** (Wizard; planned). Fields: Target (selector); Drift check; Snapshot; Window check; Approvals. Buttons: Cancel, Deploy.
* **Deployment receipt** (Simple input; planned). Fields: Plan; Target; Outcome per step; Differences. Buttons: Export, Close.

## <a id="data-developer-migrations"></a>Migrations

Ordered numbered scripts and the record of what ran.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-migrations.html` of the visual specification.

### Tabbed icon bar

**Migration**

* Migration: New `DD-GIT-04`, Generate `DD-GIT-03`, Run pending
* Record: Applied record, Mirror check, Baseline **[NEW]**
* Remote: Push, Pull

**Edit**

* Script: Edit script **[NEW]**, Add rollback **[NEW]**, Reorder **[NEW]**
* Check (shared section *Check*): Validate **[NEW]**, Dry run **[NEW]**, Lock check **[NEW]**

**Drift**

* Drift: Drift check `DD-GIT-05`, Show drift, Accept drift **[NEW]**, Repair **[NEW]**

### Proposed additions awaiting an owner decision (9)

* Baseline (Migration / Record)
* Edit script (Edit / Script)
* Add rollback (Edit / Script)
* Reorder (Edit / Script)
* Validate (Edit / Check)
* Dry run (Edit / Check)
* Lock check (Edit / Check)
* Accept drift (Drift / Drift)
* Repair (Drift / Drift)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="data-developer-move-data"></a>Move data

Importing, exporting and transferring between targets.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-move-data.html` of the visual specification.

### Tabbed icon bar

**Move**

* Move: Import `DD-IO-01`, Export `DD-IO-02`, Transfer `DD-IO-03`
* Format: CSV, JSON, Excel, ODS, SQL, Parquet **[NEW]**, XML **[NEW]**
* Progress: Pause `DD-IO-04`, Resume, Cancel

**Mapping**

* Mapping: Auto-map, Conversions, Skipped rows
* Fix: Transform column **[NEW]**, Filter rows **[NEW]**, Lookup **[NEW]**

**Saved**

* Saved: Saved moves, Schedule
* Log: History **[NEW]**, Errors **[NEW]**

**Preview**

* Preview: What will change `DD-IO-05`, Sample rows **[NEW]**, Row counts **[NEW]**

### Proposed additions awaiting an owner decision (9)

* Parquet (Move / Format)
* XML (Move / Format)
* Transform column (Mapping / Fix)
* Filter rows (Mapping / Fix)
* Lookup (Mapping / Fix)
* History (Saved / Log)
* Errors (Saved / Log)
* Sample rows (Preview / Preview)
* Row counts (Preview / Preview)

### Dialogs opened from here

* **Transfer** (Wizard; planned). Fields: Source (selector); Target (selector); Objects; Mapping; Preview of changes. Buttons: Cancel, Back, Transfer. Reuses section: Import.

## <a id="data-developer-test-data"></a>Test data

Making realistic data and masked copies.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-test-data.html` of the visual specification.

### Tabbed icon bar

**Create**

* Create: Masked copy `DD-TD-03`, Generate `DD-TD-01`, Recipe `DD-TD-02`
* Size: Row counts, Seed, Subset **[NEW]**

**Rules**

* Rules: Suggest `DD-TD-04`, Edit rule, Preview
* Library: Rule library **[NEW]**, Dictionaries **[NEW]**, Formats **[NEW]**
* Keep: Keep relationships **[NEW]**, Keep distribution **[NEW]**

**Report**

* Report: Verification `DD-TD-05`, Export, Compare to source **[NEW]**
* Schedule (shared section *Schedule*): Refresh copy **[NEW]**, Schedule **[NEW]**

### Proposed additions awaiting an owner decision (9)

* Subset (Create / Size)
* Rule library (Rules / Library)
* Dictionaries (Rules / Library)
* Formats (Rules / Library)
* Keep relationships (Rules / Keep)
* Keep distribution (Rules / Keep)
* Compare to source (Report / Report)
* Refresh copy (Report / Schedule)
* Schedule (Report / Schedule)

### Dialogs opened from here

* **Masked copy** (Wizard; planned). Fields: Source; Target; Rules per column; Suggested rules; Verification. Buttons: Cancel, Run.

## <a id="data-developer-pipelines"></a>Pipelines

ETL pipelines drawn as nodes.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-pipelines.html` of the visual specification.

### Tabbed icon bar

**Pipeline**

* Pipeline: Run `DD-ETL`, Stop, Save **[NEW]**
* Run: Settle unknown run `DD-ETL`, Run history `DD-ETL`, Lineage `DD-ETL`
* Schedule (shared section *Schedule*): Schedule `DD-D7`, Authorise per server `DD-D7`, Pause, Resume, Run once now, Revoke, Remove `DD-D7`
* Nodes: Add node, Mapping, Preview
* Runs: Run monitor, Lineage

**Nodes**

* Sources: Database `DD-D7`, File `DD-D7`, API **[NEW]**, Queue **[NEW]**
* Steps: Filter **[NEW]**, Join **[NEW]**, Aggregate **[NEW]**, Script **[NEW]**, Lookup **[NEW]**
* Targets: Table **[NEW]**, File **[NEW]**, Stream **[NEW]**

**Quality**

* Checks (shared section *Check*): Add check **[NEW]**, Row count rule **[NEW]**, On failure **[NEW]**
* Test: Test run **[NEW]**, Sample data **[NEW]**

**Layout**

* Canvas: Tidy, Align, Zoom **[NEW]**, Mini-map **[NEW]**
* Share (shared section *Share*): Export **[NEW]**, Document **[NEW]**

### Proposed additions awaiting an owner decision (20)

* Save (Pipeline / Pipeline)
* API (Nodes / Sources)
* Queue (Nodes / Sources)
* Filter (Nodes / Steps)
* Join (Nodes / Steps)
* Aggregate (Nodes / Steps)
* Script (Nodes / Steps)
* Lookup (Nodes / Steps)
* Table (Nodes / Targets)
* File (Nodes / Targets)
* Stream (Nodes / Targets)
* Add check (Quality / Checks)
* Row count rule (Quality / Checks)
* On failure (Quality / Checks)
* Test run (Quality / Test)
* Sample data (Quality / Test)
* Zoom (Layout / Canvas)
* Mini-map (Layout / Canvas)
* Export (Layout / Share)
* Document (Layout / Share)

### Dialogs opened from here

* **Add pipeline node** (Simple input; planned). Fields: Kind; Settings; Check on failure. Buttons: Cancel, Add.
* **Settle unknown run** (Simple input; planned). Fields: Run; What the target holds; Settled by. Buttons: Cancel, Settle.

## <a id="data-developer-streaming"></a>Streaming

Change data capture and replication.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-streaming.html` of the visual specification.

### Tabbed icon bar

**CDC**

* Capture: New capture `DD-D2`, Capture now `DD-CDC`, Stop, Reposition **[NEW]**
* Method: Compare snapshots `DD-CDC`, Follow the server's log `DD-CDC`, Set the log up `DD-CDC`, Stop following the log `DD-CDC`
* Targets: Add target `DD-D24`, Mapping **[NEW]**, Settle unknown delivery `DD-D24`
* Schema: Add column `DD-D24`, Ignore `DD-D24`, Stop `DD-D24`
* Schedule (shared section *Schedule*): Schedule passes `DD-D7`, Authorise per server `DD-D7`, Pause, Resume, Run once now, Revoke, Remove

**Health**

* Health: Lag, Errors, Alerts `DD-D17`
* Alert rules: Log lag limit **[NEW]**, Stopped flow `DD-D17`, Unknown delivery `DD-D17`

**Replication**

* Manage: New replica `DD-D2`, Failover plan `DD-REP`, Promote **[NEW]**, Failover test **[NEW]**
* Check (shared section *Check*): Read it now `DD-REP`, Lag `DD-D2`, Conflicts `DD-D20`, Verify rows **[NEW]**, Resync **[NEW]**
* Limits: Engine limits `DD-D9`, Unsupported **[NEW]**

**History**

* Events: Link down, Lag high, Slots idle, Role changed `DD-REP`
* Lag limit: Lag limit in seconds, per server `DD-REP`, Lag limit for this schedule `DD-REP`

**Schedule**

* Observe: Schedule observations `DD-D7`, Authorise read-only `DD-D7`, Pause, Resume, Run once now, Revoke, Remove

### Proposed additions awaiting an owner decision (8)

* Reposition (CDC / Capture)
* Mapping (CDC / Targets)
* Log lag limit (Health / Alert rules)
* Promote (Replication / Manage)
* Failover test (Replication / Manage)
* Verify rows (Replication / Check)
* Resync (Replication / Check)
* Unsupported (Replication / Limits)

### Dialogs opened from here

* **New capture** (Wizard; planned). Fields: Source (selector); Tables; Target; Engine limits shown. Buttons: Cancel, Start.
* **Log method setup** (Simple input; planned). Fields: Method (compare or follow the log); Log position; Server identity; Engine limits shown. Buttons: Cancel, Set the log up.
* **Schedule authority** (Credentials; planned). Fields: Cron expression; Time zone; Days of authority; One authority per server; Target name typed; Effect acknowledged. Buttons: Cancel, Authorise and schedule.
* **Lag limit** (Simple input; planned). Fields: Lag limit in seconds (server); Lag limit for this schedule (empty uses the server's). Buttons: Cancel, Save the lag limit.

## <a id="data-developer-environments"></a>Environments

Development, staging and production, and the path between them.

Window: icon bar above; Streams on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-developer-environments.html` of the visual specification.

### Tabbed icon bar

**Environments**

* Path: Set path `DD-D4`, Tag connection, Order
* Rules: Safeguards `DD-D8`, Approvals **[NEW]**, Windows `DD-DEP-04`
* Check (shared section *Check*): Compare environments **[NEW]**, Drift summary **[NEW]**

### Proposed additions awaiting an owner decision (3)

* Approvals (Environments / Rules)
* Compare environments (Environments / Check)
* Drift summary (Environments / Check)

### Dialogs opened from here

No planned dialog recorded for this area.

## Requirement traceability

30 of 31 requirement ids in `docs/DATA_DEVELOPER.md` are attached to a control above.

Requirement ids with no control yet. Each needs a control or a note that no bar control applies:

* `DD-GIT-08` Branches and environments can be associated, so a branch is the desired state of an environment

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `DD-CDC` | Streaming / CDC / Capture now; Streaming / CDC / Compare snapshots; Streaming / CDC / Follow the server's log; Streaming / CDC / Set the log up; Streaming / CDC / Stop following the log |
| `DD-CMP-01` | Compare / Compare / Compare |
| `DD-CMP-02` | Compare / Compare / Options |
| `DD-CMP-03` | Compare / Plan / Review renames |
| `DD-CMP-04` | Compare / Plan / Make plan |
| `DD-CMP-05` | Compare / Plan / Export SQL |
| `DD-D2` | Streaming / CDC / New capture; Streaming / Replication / New replica; Streaming / Replication / Lag |
| `DD-D4` | Deploy / Promote / Environments; Environments / Environments / Set path |
| `DD-D7` | Pipelines / Pipeline / Schedule; Pipelines / Pipeline / Authorise per server; Pipelines / Pipeline / Remove; Pipelines / Nodes / Database; Pipelines / Nodes / File; Streaming / CDC / Schedule passes and 3 more |
| `DD-D8` | Environments / Environments / Safeguards |
| `DD-D9` | Streaming / Replication / Engine limits |
| `DD-D17` | Streaming / Health / Alerts; Streaming / Health / Stopped flow; Streaming / Health / Unknown delivery |
| `DD-D20` | Streaming / Replication / Conflicts |
| `DD-D24` | Streaming / CDC / Add target; Streaming / CDC / Settle unknown delivery; Streaming / CDC / Add column; Streaming / CDC / Ignore; Streaming / CDC / Stop |
| `DD-DEP-01` | Deploy / Deploy / Deploy |
| `DD-DEP-02` | Deploy / Safeguards / Drift check |
| `DD-DEP-03` | Deploy / Safeguards / Snapshot |
| `DD-DEP-04` | Deploy / Safeguards / Window check; Environments / Environments / Windows |
| `DD-DEP-05` | Deploy / Deploy / Receipt |
| `DD-DEP-06` | Deploy / Deploy / Reverse plan |
| `DD-DEP-07` | Deploy / Promote / Promote |
| `DD-ETL` | Pipelines / Pipeline / Run; Pipelines / Pipeline / Settle unknown run; Pipelines / Pipeline / Run history; Pipelines / Pipeline / Lineage |
| `DD-GIT-01` | Source control / Source / Save structure |
| `DD-GIT-02` | Source control / Source / Compare to files |
| `DD-GIT-03` | Migrations / Migration / Generate |
| `DD-GIT-04` | Migrations / Migration / New |
| `DD-GIT-05` | Migrations / Drift / Drift check |
| `DD-GIT-06` | Source control / Source / Commit |
| `DD-GIT-07` | Source control / Source / Push; Source control / History / Resolve conflicts |
| `DD-GIT-09` | Source control / Source / Seed data |
| `DD-IO-01` | Move data / Move / Import |
| `DD-IO-02` | Move data / Move / Export |
| `DD-IO-03` | Move data / Move / Transfer |
| `DD-IO-04` | Move data / Move / Pause |
| `DD-IO-05` | Move data / Preview / What will change |
| `DD-REP` | Streaming / Replication / Failover plan; Streaming / Replication / Read it now; Streaming / History / Role changed; Streaming / History / per server; Streaming / History / Lag limit for this schedule |
| `DD-TD-01` | Test data / Create / Generate |
| `DD-TD-02` | Test data / Create / Recipe |
| `DD-TD-03` | Test data / Create / Masked copy |
| `DD-TD-04` | Test data / Rules / Suggest |
| `DD-TD-05` | Test data / Report / Verification |
