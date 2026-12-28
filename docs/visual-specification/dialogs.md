# Dialogs

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

All dialogs: 124 planned (or planned changes to an existing one) and 160 found in the source. The six standard dialog types are in `web/pgadmin/static/js/cdeadmin_ui/foundations/specification/standard-dialogs.json`; a destructive action always uses the standard destructive dialog.


## Planned dialogs (124)


### Project Manager


**Work items**

* **New work item** (Simple input; partly built; Inline form: title, assignee, due only; no Type/Priority/Labels.). Fields: Title; Type; Priority; Owner; Due date; Labels. Buttons: Cancel, Create.
* **Link ticket** (Simple input; partly built; Inline form with pasted URL; no ticket search or preview.). Fields: Tracker; Ticket search; Preview. Buttons: Cancel, Link.
* **Connect tracker** (Wizard; planned; Trackers read by URL on declared hosts; no connect wizard, credentials or test.). Fields: Tracker kind; Address; Credentials; Projects; Refresh interval. Buttons: Test, Cancel, Connect.
* **Delete work item** (Destructive action; planned; Route exists; no client method or control.). Fields: Item; Linked tickets; Consequence. Buttons: Cancel, Delete.

**Plan**

* **New window or milestone** (Simple input; partly built; Inline form; no Repeat or Applies to.). Fields: Kind; Title; Start; End; Repeat; Applies to. Buttons: Cancel, Create.
* **On-call rotation** (Simple input; partly built; Inline forms for rotation, override and swap; tiers via tier field. Not a dialog.). Fields: People in order; Length; Overrides; Tiers. Buttons: Cancel, Save.

**Assets**

* **New asset** (Simple input; partly built; Name box only; fields edited in the grid; no type chooser dialog.). Fields: Type; Name; Fields of the type. Buttons: Cancel, Create.
* **Edit asset types** (Wizard; planned; Gated routes exist; no client method or UI (Edit types is a disabled control).). Fields: Types; Fields; Starter types; Permissions. Buttons: Cancel, Save.
* **Bulk change** (Simple input; built; Inline preview then Apply to all; not a dialog.). Fields: Rows chosen; Field; New value; Preview. Buttons: Cancel, Apply.
* **Delete asset** (Destructive action; partly built; Delete selected works (reversible server side); no confirmation dialog with relationships, no restore UI.). Fields: Asset; Relationships; Restorable for. Buttons: Cancel, Delete.
* **Fill from connections** (Wizard; planned; No code found for filling assets from connections.). Fields: Connections (selector); Differences found; Accept. Buttons: Cancel, Accept.

**Import assets**

* **Rows not imported** (Simple input; partly built; Preview lists rows; Export report and Fix are disabled placeholders.). Fields: Row; Reason; Fix. Buttons: Export report, Close.

**Incident**

* **Start incident** (Simple input; built; Inline form (title, severity, start, alert, asset); lead not offered.). Fields: Title; Severity; Linked alert or ticket; Lead. Buttons: Cancel, Start.
* **Resolve incident** (Simple input; partly built; Mark resolved plus Cause select; no impact/resolution fields.). Fields: Impact; Cause; Resolution. Buttons: Cancel, Resolve.

**Systems checks**

* **Access review sign-off** (Simple input; planned; No code.). Fields: Accounts: keep, query, not decided; Note. Buttons: Cancel, Sign off.
* **Record backup** (Simple input; planned; No code.). Fields: Database; Date; Result; Restore test. Buttons: Cancel, Record.

**Handover log**

* **Handover** (Simple input; built; Inline form: author, what happened, still open, next person.). Fields: To; Open incidents; Notes. Buttons: Cancel, Hand over.

### Reporting


**Template designer**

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

**Report editor**

* **Generate report** (Wizard; partly built; Inline form; no Data as of option.). Fields: Template; Parameters; Data as of. Buttons: Cancel, Generate.
* **Sign-off** (Simple input; partly built; No digital signature; panel not dialog; no Jest spec names SignOffPanel.). Fields: Approvers in order; Note; Digital signature. Buttons: Cancel, Sign off. Reuses section: Status.
* **Export** (Wizard; partly built; Download links only; no PDF options (PDF/A, tagged, password) and no destination choice.). Fields: Format; PDF options (PDF/A, tagged, password); Destination. Buttons: Cancel, Export. Reuses section: Export.

**Send**

* **Review and send** (Wizard; built; A panel on the report, not a wizard dialog.). Fields: Recipients; Subject; Message; What is sent; Sensitive items. Buttons: Cancel, Send. Reuses section: Send.

**Schedules**

* **New schedule** (Wizard; partly built; No Burst; parameters by rule not offered; Destination via Send by/Folder.). Fields: Report; Trigger (time or event); Parameters; Burst; Destination. Buttons: Cancel, Back, Save. Reuses section: Schedule.

**Library**

* **Import template** (Wizard; partly built; Only the native JSON template file; no Crystal Reports, SSRS, JasperReports or Word, and no conversion report.). Fields: Source (file, Crystal Reports, SSRS, JasperReports, Word); Report of what could not be converted. Buttons: Cancel, Import. Reuses section: Import.

### Health Reporter


**Status**

* **Acknowledge problem** (Simple input; partly built; Inline form: comment, sticky; no Notify or Photo field in the form (photo is a separate attachment panel).). Fields: Item; Comment; Sticky; Notify; Photo. Buttons: Cancel, Acknowledge.

**Control**

* **Schedule downtime** (Simple input; partly built; Start, End, child hosts, flexible with duration; no host group/rack selector, no photo.). Fields: Hosts or groups; Start; End; Fixed or flexible; Propagate to children; Comment; Photo. Buttons: Cancel, Schedule.

**Configure**

* **Host** (Wizard; built; Typed form, not a wizard; no Test a check.). Fields: Name; Address; Parents; Check command; Intervals; Contacts; Template. Buttons: Test a check, Cancel, Save.
* **Service** (Wizard; built; Same.). Fields: Host; Description; Check command and arguments; Intervals; Contacts. Buttons: Test a check, Cancel, Save.
* **Contact** (Simple input; built; Notification periods and options as typed fields.). Fields: Name; Addresses; Notification periods and options. Buttons: Cancel, Save.
* **Time period** (Simple input; built; Weekly ranges and dates; unsupported rules kept as rows.). Fields: Name; Weekly ranges; Exceptions; Exclusions. Buttons: Cancel, Save.
* **Command** (Simple input; built; Name and command line; macros-in-use list not shown.). Fields: Name; Command line; Macros in use. Buttons: Cancel, Save.
* **Escalation** (Simple input; built; Host and service escalation kinds.). Fields: Applies to; From notification; To notification; Contacts; Interval. Buttons: Cancel, Save.
* **Enable command execution** (Destructive action; planned; Only an environment setting; no dialog, no UI.). Fields: Who may run commands; Plugin folders; What this exposes. Buttons: Cancel, Enable.

**Import and export**

* **Import Nagios configuration** (Wizard; partly built; Inline panel, not a wizard; no macros or merge option.). Fields: Files; Macros; Merge or replace; Preflight result. Buttons: Cancel, Import. Reuses section: Import.

**Containment hierarchy**

* **Hierarchy levels** (Simple input; partly built; Comma-separated level names; no fill from asset registry.). Fields: Level names; Order; Fill from asset registry. Buttons: Cancel, Save.

### Data Developer


**Source control**

* **Commit** (Simple input; partly built; Message and Commit inline; no staged-files list.). Fields: Message; Files staged; Branch. Buttons: Cancel, Commit.
* **Push and pull** (Credentials; partly built; Remote, Pull, Push and conflict screen; credentials from the encrypted store not seen in the panel.). Fields: Remote; Credentials from the encrypted store; Conflicts. Buttons: Cancel, Push.

**Compare**

* **Mapping review** (Simple input; built; Possible renames with checkbox per pair, feeds migration/deploy.). Fields: Proposed renames and moves; Confirm each. Buttons: Cancel, Confirm. Reuses section: Compare.
* **Comparison options** (Simple input; partly built; Options live in the Schema Comparison application, not in a Data Developer dialog.). Fields: Whitespace; Comments; Grants; Identifier case; System objects. Buttons: Reset, Cancel, OK. Reuses section: Compare.

**Deploy**

* **Deploy plan** (Wizard; partly built; Inline section; window check not performed, no approvals.). Fields: Target (selector); Drift check; Snapshot; Window check; Approvals. Buttons: Cancel, Deploy.
* **Deployment receipt** (Simple input; built; Receipt per step and safeguards; history through deploys route; no differences/export control seen.). Fields: Plan; Target; Outcome per step; Differences. Buttons: Export, Close.

**Move data**

* **Transfer** (Wizard; partly built; Plan, conversion table, typed confirm; no preview of exactly what changes (DD-IO-05).). Fields: Source (selector); Target (selector); Objects; Mapping; Preview of changes. Buttons: Cancel, Back, Transfer. Reuses section: Import.

**Test data**

* **Masked copy** (Wizard; built; Source, target, rules, suggestions, verification; tested by MaskedCopy.spec.jsx and test_masked_copy*.py.). Fields: Source; Target; Rules per column; Suggested rules; Verification. Buttons: Cancel, Run.

**Pipelines**

* **Add pipeline node** (Simple input; partly built; Step added by typed controls, not a node dialog on a canvas.). Fields: Kind; Settings; Check on failure. Buttons: Cancel, Add.

**Streaming**

* **New capture** (Wizard; built). Fields: Source (selector); Tables; Target; Engine limits shown. Buttons: Cancel, Start.
* **Log method setup** (Simple input; built; Log setup and teardown buttons call log/setup and log/teardown.). Fields: Method (compare or follow the log); Log position; Server identity; Engine limits shown. Buttons: Cancel, Set the log up.
* **Schedule authority** (Credentials; built; Shared by pipelines, capture, replication (kinds).). Fields: Cron expression; Time zone; Days of authority; One authority per server; Target name typed; Effect acknowledged. Buttons: Cancel, Authorise and schedule.
* **Lag limit** (Simple input; built; Per-schedule limit in UnattendedSchedule; per-server limit assumed in ReplicationPanel (not opened).). Fields: Lag limit in seconds (server); Lag limit for this schedule (empty uses the server's). Buttons: Cancel, Save the lag limit.

**Pipelines**

* **Settle unknown run** (Simple input; built; Button "I have checked the target".). Fields: Run; What the target holds; Settled by. Buttons: Cancel, Settle.

### Design & Planning


**Model designer**

* **New model** (Wizard; partly built; Two dialogs (New Data Model with Starter template; Import SQL DDL, DBML or Live Catalog), not one wizard.). Fields: Template or catalogue or DDL or DBML; Engine; Levels. Buttons: Cancel, Create.
* **Naming standards waiver** (Simple input; built; "ERD Naming Standards & Waiver Inspector"; route erd/standards exists.). Fields: Rule; Element; Reason. Buttons: Cancel, Waive.
* **Data type map** (Simple input; partly built; Convert ERD Engine dialog has Custom Engine Type Overrides and Loss Choices; no stand-alone saved map.). Fields: From engine; To engine; Mappings; Lossy items. Buttons: Cancel, Save.

**Compare and change plan**

* **Change plan** (Simple input; partly built; Preview ERD alter plan; no Send to Data Developer, no Save file.). Fields: Statements in order; Destructive warning. Buttons: Save file, Cancel, Send to Data Developer. Reuses section: Check.

**Diagram**

* **Save diagram** (Unsaved changes; partly built; Save/saved state labels exist; not the standard unsaved-changes dialog (not verified).). Fields: Diagram name. Buttons: Don’t save, Cancel, Save.
* **Bind to data** (Simple input; planned; No diagram data-binding dialog found (Diagram surface).). Fields: Connection (selector); Object; Field to colour by. Buttons: Cancel, Bind.

**Landscape**

* **Drift overlay choice** (Simple input; partly built; Exists for ERD deployment diagrams (Ignore/Keep style review); not for a Landscape, which does not exist.). Fields: Difference; Ignore; Keep; Add to drawing. Buttons: Cancel, Apply.

**Mind map**

* **Link branch** (Simple input; planned; Mind map not built.). Fields: Work item, ticket, asset, table or diagram element. Buttons: Cancel, Link.

**Document**

* **Publish** (Wizard; partly built; Format buttons per document, no wizard, no destination/preview step, no Reporting template.). Fields: Documents; Format; Destination; Preview. Buttons: Cancel, Publish. Reuses section: Export.

**Screen mesh designer**

* **Redact regions** (Destructive action; built; "Redact Sensitive Regions..." calls redactScreenMeshScreenshot. Whether the dialog uses the standard destructive type not verified.). Fields: Regions; The stored screenshot is replaced and cannot be restored. Buttons: Cancel, Redact.
* **Bind control to data** (Simple input; built; "+ Add Binding..." and Confirm Binding.). Fields: Connection (selector); Table or query; Column. Buttons: Cancel, Bind.

**Cube designer**

* **Accept cube version** (Simple input; built; Shows database changes for review with acknowledgement; approval permission message; route version_accept requires permission.). Fields: Changes against active version; Database changes for review; Approver. Buttons: Cancel, Accept. Reuses section: Status.

### Data & Engine Manager


**Connections**

* **Register connection** (Wizard; built; replaces `ConnectServerContent.jsx`; Spec names ConnectServerContent.jsx as change file; registration form is descriptor driven. Wizard shape not confirmed.). Fields: Engine icon; Name; Address or file; Port; Environment; Credentials (saved or prompted); Routes and failover. Buttons: Test, Cancel, Save. Reuses section: Check.
* **Authenticate to connection** (Credentials; built; replaces `ConnectServerContent.jsx`; Legacy Dialogs directory file.). Fields: Connection name; Login; Password; Save in encrypted store. Buttons: Cancel, Connect.
* **Connect as another user** (Credentials; partly built; Field inside the authenticate dialog; no separate dialog; 'this session only' toggle not found.). Fields: Login; Password; This session only. Buttons: Cancel, Connect.
* **Connection routes and failover** (Simple input; partly built; Back end routing built; route list edited in registration form; no separate dialog or Test route.). Fields: Ordered routes; Test route; Failover limit. Buttons: Cancel, Save.
* **Import connections** (Wizard; planned; No code.). Fields: Source (file, DBeaver, Navicat); Connections found; Conflicts. Buttons: Cancel, Back, Import.
* **Dropped connection** (Simple input; planned; Attention band shows count; no dialog.). Fields: Connection name and icon; Environment; Since; Actions taken. Buttons: Open connection, Close, Reconnect.

**Object editor**

* **Review changes (SQL tab)** (Simple input; built; SQL tab shows the plan; one-click apply.). Fields: Exact SQL plan; Warnings; Destructive items. Buttons: Copy, Cancel, Apply.
* **Drop object** (Destructive action; partly built; Drop goes through operation dialog with typed name; environment-driven typed confirmation and a dedicated destructive dialog not found.). Fields: Target identity; Environment; Consequence; Dependencies; Typed confirmation (production). Buttons: Cancel, Drop.
* **Operation plan and receipt** (Wizard; built; Plan, confirm, receipt; execution host not traced.). Fields: Plan; Execution host; Confirm; Receipt; Output. Buttons: Cancel, Run.
* **Clone object to another database** (Simple input; planned; No generic clone.). Fields: Target connection (selector); New name; Include data. Buttons: Cancel, Clone.

**Data viewer**

* **Column display settings** (Simple input; built; replaces `ColumnDisplaySettingsDialog.jsx`). Fields: Column; Format; Width; Visible. Buttons: Reset, Cancel, OK. Reuses section: Columns.
* **Column order** (Simple input; built; replaces `RecordColumnOrderDialog.jsx`; No dedicated Jest spec found by name.). Fields: Column list with drag order; Freeze up to. Buttons: Reset, Cancel, OK. Reuses section: Columns.
* **Filter builder** (Simple input; built; Inline in DataEditSurface, not a separate dialog file.). Fields: Column; Operator; Value; Add condition; Group. Buttons: Clear, Cancel, Apply. Reuses section: Find.
* **Export data** (Wizard; built; replaces `SurfaceExportDialog.jsx`). Fields: Format; Destination; Columns; Options. Buttons: Cancel, Export. Reuses section: Export.
* **Save changes** (Unsaved changes; built; replaces `UncommittedWorkDialog.jsx`). Fields: Staged changes summary. Buttons: Don’t save, Cancel, Save.
* **Paste batch** (Simple input; partly built; Import rows into staged batch exists; preview and column mapping not confirmed.). Fields: Preview of pasted rows; Column mapping. Buttons: Cancel, Stage rows.

**SQL editor**

* **Visual SQL builder** (Wizard; built; replaces `SqlBuilderDialog.jsx`; CTE/window coverage is Analytics-owned; not verified.). Fields: Tables; Joins; Columns; Filters; CTEs; Window functions. Buttons: Open as text, Cancel, Use query. Reuses section: Check.
* **Query parameters** (Simple input; built; Inline in SqlEditorSurface.). Fields: Parameter name; Type; Value. Buttons: Cancel, Run.
* **Save to snippets** (Simple input; built; Scope (me/shared) not confirmed.). Fields: Name; Tags; Scope (me, shared). Buttons: Cancel, Save.
* **Explain plan** (Simple input; built; Panel rather than a dialog.). Fields: Plan tree; Cost; Row estimates. Buttons: Copy, Close.

**Server administration**

* **End session** (Destructive action; partly built; PostgreSQL review then confirm; MySQL/MariaDB/Firebird as operations; no shared dialog.). Fields: Session; User; Current statement; Consequence. Buttons: Cancel, End session.
* **Cancel query** (Destructive action; partly built; As End session.). Fields: Session; Statement; Consequence. Buttons: Cancel, Cancel query.

**Backup and restore**

* **Back up** (Wizard; partly built; Per-engine dialogs; PostgreSQL inherited dialog.). Fields: Database; Type; Destination; Encrypt; Retention; Review plan. Buttons: Cancel, Back, Run.
* **Restore** (Wizard; partly built; Per-engine.). Fields: Backup; Target; Options; Review plan; Consequence. Buttons: Cancel, Back, Restore.
* **Record restore drill** (Simple input; partly built; Form 'Record a backup made outside Robin' has date/result/note; 'By' field absent.). Fields: Database; Date; By; Result; Notes. Buttons: Cancel, Record.

**Dashboard**

* **Alert rule** (Simple input; partly built; MySQL-named file serving all engines; notify-who not confirmed.). Fields: Metric; Condition; Duration; Notify who; Dropped-connection alert. Buttons: Cancel, Save.
* **Choose metrics** (Simple input; partly built; Section toggles only; no metric catalogue picker.). Fields: Metric catalogue for this engine version; Pinned set. Buttons: Reset, Cancel, OK.

**Security**

* **New user or role** (Wizard; built; Contains engine branches (see defects).). Fields: Name; Authentication; Roles; Grants; Review plan. Buttons: Cancel, Create.
* **Grant or revoke** (Simple input; built). Fields: Principal; Object; Privileges; With grant option. Buttons: Cancel, Add to plan.

**Import and export**

* **Import wizard** (Wizard; built; replaces `NativeDataImport.jsx`; No Jest spec by name.). Fields: File; Format; Mapping; Preview; Options. Buttons: Cancel, Back, Next, Import. Reuses section: Import.
* **Generate test data** (Wizard; built; Owned by Data Developer; live not run.). Fields: Tables; Rules; Row counts; Seed; Preview. Buttons: Cancel, Generate.

**Inspector and search**

* **Search objects** (Simple input; built; replaces `MetadataSearch.jsx`; PostgreSQL uses inherited search.). Fields: Text; Kind; Connection; Results list. Buttons: Close. Reuses section: Find.

**Version currency**

* **Set support dates** (Simple input; planned; Read-only table.). Fields: Engine; Version; Vendor end of support. Buttons: Cancel, Save.

**Environments**

* **Environment safeguards** (Simple input; planned; No safeguards, approvals or windows.). Fields: Environment; Approvals required; Windows; Typed confirmation. Buttons: Cancel, Save.

**Connections**

* **About** (About box; built; Copy diagnostics / credits not checked.). Fields: Logo; Product; Version; Build; Company; Licence summary. Buttons: Copy diagnostics, Credits and licences, Close.
* **Preferences** (Simple input; built; replaces `ScratchPreferencesDialog.jsx`). Fields: Colour mode; Scheme; Language; Defaults. Buttons: Reset, Cancel, OK.

### Analytics


**Library**

* **New job** (Simple input; partly built; Inline dialog with Name and Description only. Spec fields Type and Collection are absent (text says 'a new job is private and local').). Fields: Name; Type (private local, common, shared, public); Collection. Buttons: Cancel, Create.
* **Move to collection** (Simple input; partly built; replaces `LibraryDialogs.jsx`; Move exists (client.moveJob); 'New collection' is a separate dialog, not inside this one. Whether the collection picker is a tree was not checked.). Fields: Collection tree; New collection. Buttons: Cancel, Move.

**Job workspace**

* **Choose connections** (Simple input; built; replaces `ConnectionsDialog.jsx`; No Jest spec names it.). Fields: Open connections (icon and name); Add or remove. Buttons: Cancel, OK.
* **New datasource** (Wizard; built; replaces `DatasourceDialog.jsx`; Cache options, Back button and query builder present.). Fields: Table, view or procedure; Live, cached or local; Cache options. Buttons: Cancel, Back, Add.
* **Join** (Simple input; built; replaces `JoinDialog.jsx`; Fan-out is a declared cardinality warning; no Jest spec names JoinDialog.). Fields: Left; Right; Type; Keys; Fan-out warning. Buttons: Cancel, OK.
* **Job status** (Simple input; partly built; replaces `JobStatusDialog.jsx`; No Reviewer field.). Fields: Status; Reviewer; Note. Buttons: Cancel, Apply. Reuses section: Status.
* **Export job** (Wizard; built; replaces `ExportDialog.jsx`). Fields: Format (native, Metabase, Superset); Loss report. Buttons: Cancel, Export. Reuses section: Export.
* **Import** (Wizard; built; replaces `ImportDialog.jsx`; Real Metabase/Superset load is a 'verify' item in the spec (AN-IMP-03); not run.). Fields: File; Source product; Loss report. Buttons: Cancel, Import. Reuses section: Import.
* **Share** (Simple input; partly built; replaces `ShareDialog.jsx`; No 'Public link' in this dialog; public access is the separate Embeds and Dashboard server dialogs.). Fields: People or groups; Access; Public link. Buttons: Cancel, Share. Reuses section: Share.
* **Delivery** (Wizard; partly built; replaces `DeliveryDialog.jsx`; A list-plus-form dialog, not the Back/Save wizard the row names.). Fields: Alert or subscription; Recipients; Schedule; Test send. Buttons: Cancel, Save. Reuses section: Schedule.
* **Embed and publish** (Simple input; built; replaces `PublicationDialog.jsx`; Two dialogs (EmbedDialog and PublicationDialog) cover the one planned row.). Fields: Embed options; Publishing identity; Device tokens. Buttons: Cancel, Publish.

**Display editor**

* **Display options** (Simple input; built; replaces `DisplayDialog.jsx`; Type, Series, Axis, Format, Conditional formatting all present.). Fields: Type; Series; Axis; Format; Conditional formatting. Buttons: Reset, Cancel, OK.

**Dashboard designer**

* **Dashboard settings** (Simple input; partly built; replaces `DashboardDialog.jsx`; Title, Filters and interaction defaults present; no Theme.). Fields: Title; Filters; Interaction defaults; Theme. Buttons: Cancel, OK.

**Dashboard viewer**

* **Drill through** (Simple input; partly built; replaces `DrillDialog.jsx`; No Export button on the dialog (spec lists Export).). Fields: Rows behind the value; Filter context. Buttons: Export, Close.

**Query builder**

* **AI draft** (Simple input; built; replaces `AiDraftDialog.jsx`; Hidden unless a provider is configured; the key is not stored. No live model call was made.). Fields: Request; Existing questions found; Draft for review. Buttons: Cancel, Use draft.

### User Dashboard


**Customise**

* **Tile settings** (Simple input; partly built; Per-row Show and While locked only; no Source/Scope/Colour/Size/Click target.). Fields: Source; Scope; Colour; Size; Click target. Buttons: Cancel, OK.

**Dashboard**

* **Snooze attention item** (Simple input; planned; No snooze method, route or control; only acknowledge.). Fields: Item; Until. Buttons: Cancel, Snooze.

## Existing dialogs and panels (160)

| Name | Module / area | Engine | Source file | Lines | Follows the standard |
| --- | --- | --- | --- | --- | --- |
| Dashboard | Analytics / Dashboard designer |  | `static/js/cdeadmin_ui/modules/bi_jobs/DashboardDialog.jsx` | 282 | yes |
| Drill | Analytics / Dashboard viewer |  | `static/js/cdeadmin_ui/modules/bi_jobs/DrillDialog.jsx` | 58 | yes |
| Display | Analytics / Display editor |  | `static/js/cdeadmin_ui/modules/bi_jobs/DisplayDialog.jsx` | 183 | yes |
| Connections | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/ConnectionsDialog.jsx` | 148 | yes |
| Convert | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/ConvertDialog.jsx` | 78 | yes |
| Datasource | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/DatasourceDialog.jsx` | 410 | yes |
| Delivery | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/DeliveryDialog.jsx` | 322 | yes |
| Dialogs | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi/Dialogs.jsx` | 122 | yes |
| Embed | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/EmbedDialog.jsx` | 160 | yes |
| Export | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/ExportDialog.jsx` | 71 | yes |
| Git | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/GitDialogs.jsx` | 210 | yes |
| Import | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/ImportDialog.jsx` | 85 | yes |
| Inspect | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/InspectDialogs.jsx` | 76 | yes |
| Job Status | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/JobStatusDialog.jsx` | 130 | yes |
| Join | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/JoinDialog.jsx` | 117 | yes |
| Project | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/ProjectDialog.jsx` | 52 | yes |
| Publication | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/PublicationDialog.jsx` | 166 | yes |
| Settings | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/SettingsDialog.jsx` | 66 | yes |
| Share | Analytics / Job workspace |  | `static/js/cdeadmin_ui/modules/bi_jobs/ShareDialog.jsx` | 190 | yes |
| Library | Analytics / Library |  | `static/js/cdeadmin_ui/modules/bi_jobs/LibraryDialogs.jsx` | 191 | yes |
| Monitor | Analytics / Monitor |  | `static/js/cdeadmin_ui/modules/bi_jobs/MonitorDialog.jsx` | 159 | yes |
| Ai Draft | Analytics / Query builder |  | `static/js/cdeadmin_ui/modules/bi_jobs/AiDraftDialog.jsx` | 159 | yes |
| Continuous Binlog | Data & Engine Manager / Backup and restore |  | `static/js/Dialogs/ContinuousBinlog.jsx` | 181 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Maria DBBackup Stages | Data & Engine Manager / Backup and restore | MariaDB | `static/js/Dialogs/MariaDBBackupStages.jsx` | 117 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLArchive Retention | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLArchiveRetention.jsx` | 122 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLBackup Protection | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLBackupProtection.jsx` | 82 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLBinlog Archives | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLBinlogArchives.jsx` | 190 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLBinlog Replay | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLBinlogReplay.jsx` | 222 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLClone | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLClone.jsx` | 127 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLInstance Backups | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLInstanceBackups.jsx` | 230 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLInstance Restores | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLInstanceRestores.jsx` | 237 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLPhysical | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLPhysical.jsx` | 264 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLPhysical Backup Schedule | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLPhysicalBackupSchedule.jsx` | 85 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLPhysical Batch Retention | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLPhysicalBatchRetention.jsx` | 109 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLRecovery Chains | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLRecoveryChains.jsx` | 176 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLRecovery Cutover | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLRecoveryCutover.jsx` | 52 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLRetention Schedule | Data & Engine Manager / Backup and restore | MySQL | `static/js/Dialogs/MySQLRetentionSchedule.jsx` | 94 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Named Restore | Data & Engine Manager / Backup and restore |  | `static/js/Dialogs/NamedRestoreContent.jsx` | 93 | panel in Dialogs/ (rule 6) |
| Receiver File Cleanup | Data & Engine Manager / Backup and restore |  | `static/js/Dialogs/ReceiverFileCleanup.jsx` | 90 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Recovery | Data & Engine Manager / Backup and restore | SQLite | `static/js/Dialogs/SQLiteRecovery.jsx` | 131 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Recovery Group | Data & Engine Manager / Backup and restore | Firebird | `static/js/Dialogs/FirebirdRecoveryGroup.jsx` | 120 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Connect Server | Data & Engine Manager / Connections |  | `static/js/Dialogs/ConnectServerContent.jsx` | 279 | panel in Dialogs/ (rule 6) |
| Project Shell | Data & Engine Manager / Connections |  | `static/js/cdeadmin_ui/shell/ProjectShellDialogs.jsx` | 466 | yes |
| Registration | Data & Engine Manager / Connections | Firebird | `static/js/Dialogs/FirebirdRegistration.jsx` | 72 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Rename Tab | Data & Engine Manager / Connections |  | `static/js/Dialogs/RenameTabContent.jsx` | 97 | panel in Dialogs/ (rule 6) |
| Scratch Preferences | Data & Engine Manager / Connections |  | `static/js/cdeadmin_ui/shell/ScratchPreferencesDialog.jsx` | 1552 | yes |
| Url Dialog | Data & Engine Manager / Connections |  | `static/js/Dialogs/UrlDialogContent.jsx` | 66 | panel in Dialogs/ (rule 6) |
| Activity | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdActivityView.jsx` | 64 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Dashboard Editor | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdDashboardEditor.jsx` | 163 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Database Ranking | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdDatabaseRanking.jsx` | 25 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBTrend | Data & Engine Manager / Dashboard | DuckDB | `static/js/Dialogs/DuckDBTrendView.jsx` | 26 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Engine Trends | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdEngineTrends.jsx` | 48 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Monitoring | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdMonitoring.jsx` | 204 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Monitoring | Data & Engine Manager / Dashboard | PostgreSQL | `static/js/Dialogs/PostgresqlMonitoring.jsx` | 200 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Monitoring Details | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdMonitoringDetails.jsx` | 58 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLMonitoring | Data & Engine Manager / Dashboard | MySQL | `static/js/Dialogs/MySQLMonitoring.jsx` | 175 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLTrend | Data & Engine Manager / Dashboard | MySQL | `static/js/Dialogs/MySQLTrendView.jsx` | 29 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLWorkload | Data & Engine Manager / Dashboard | MySQL | `static/js/Dialogs/MySQLWorkload.jsx` | 179 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Profiler | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdProfiler.jsx` | 80 | panel in Dialogs/ (rule 6) |
| Trend | Data & Engine Manager / Dashboard | Firebird | `static/js/Dialogs/FirebirdTrendView.jsx` | 32 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Trend | Data & Engine Manager / Dashboard | PostgreSQL | `static/js/Dialogs/PostgresqlTrendView.jsx` | 38 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Trend | Data & Engine Manager / Dashboard | SQLite | `static/js/Dialogs/SQLiteTrendView.jsx` | 26 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Column Display Settings | Data & Engine Manager / Data viewer |  | `static/js/cdeadmin_ui/surfaces/ColumnDisplaySettingsDialog.jsx` | 747 | yes |
| Field Type Defaults | Data & Engine Manager / Data viewer |  | `static/js/cdeadmin_ui/surfaces/FieldTypeDefaultsDialog.jsx` | 67 | yes |
| Record Column Order | Data & Engine Manager / Data viewer |  | `static/js/cdeadmin_ui/surfaces/RecordColumnOrderDialog.jsx` | 151 | yes |
| Surface Export | Data & Engine Manager / Data viewer |  | `static/js/cdeadmin_ui/surfaces/SurfaceExportDialog.jsx` | 584 | yes |
| Uncommitted Work | Data & Engine Manager / Data viewer |  | `static/js/cdeadmin_ui/overlays/UncommittedWorkDialog.jsx` | 164 | yes |
| Binary Chunk | Data & Engine Manager / Import and export | PostgreSQL | `static/js/Dialogs/PostgresqlBinaryChunk.jsx` | 80 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Blob Chunk | Data & Engine Manager / Import and export | Firebird | `static/js/Dialogs/FirebirdBlobChunk.jsx` | 33 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Blob Editor | Data & Engine Manager / Import and export | Firebird | `static/js/Dialogs/FirebirdBlobEditor.jsx` | 203 | panel in Dialogs/ (rule 6) |
| Capture Exports | Data & Engine Manager / Import and export | SQLite | `static/js/Dialogs/SQLiteCaptureExports.jsx` | 108 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Data Import | Data & Engine Manager / Import and export | Firebird | `static/js/Dialogs/FirebirdDataImport.jsx` | 132 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBCopy | Data & Engine Manager / Import and export | DuckDB | `static/js/Dialogs/DuckDBCopy.jsx` | 264 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBDatabase Copy | Data & Engine Manager / Import and export | DuckDB | `static/js/Dialogs/DuckDBDatabaseCopy.jsx` | 137 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBTest Data | Data & Engine Manager / Import and export | DuckDB | `static/js/Dialogs/DuckDBTestData.jsx` | 23 | panel in Dialogs/ (rule 6) |
| Export | Data & Engine Manager / Import and export | Firebird | `static/js/Dialogs/FirebirdExport.jsx` | 234 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Large Object Files | Data & Engine Manager / Import and export | PostgreSQL | `static/js/Dialogs/PostgresqlLargeObjectFiles.jsx` | 160 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLData Import | Data & Engine Manager / Import and export | MySQL | `static/js/Dialogs/MySQLDataImport.jsx` | 83 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLTest Data | Data & Engine Manager / Import and export | MySQL | `static/js/Dialogs/MySQLTestData.jsx` | 23 | panel in Dialogs/ (rule 6) |
| Native Arrays | Data & Engine Manager / Import and export | SQLite | `static/js/Dialogs/SQLiteNativeArrays.jsx` | 88 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Native Data Import | Data & Engine Manager / Import and export |  | `static/js/Dialogs/NativeDataImport.jsx` | 88 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Native Test Data Recipe | Data & Engine Manager / Import and export |  | `static/js/Dialogs/NativeTestDataRecipeView.jsx` | 518 | panel in Dialogs/ (rule 6) |
| Native Upload | Data & Engine Manager / Import and export | SQLite | `static/js/Dialogs/SQLiteNativeUpload.jsx` | 125 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Provider Array Input | Data & Engine Manager / Import and export |  | `static/js/Dialogs/ProviderArrayInput.jsx` | 149 | panel in Dialogs/ (rule 6) |
| Test Data | Data & Engine Manager / Import and export | Firebird | `static/js/Dialogs/FirebirdTestData.jsx` | 215 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Test Data | Data & Engine Manager / Import and export | PostgreSQL | `static/js/Dialogs/PostgresqlTestData.jsx` | 22 | panel in Dialogs/ (rule 6) |
| Metadata Search | Data & Engine Manager / Inspector and search |  | `static/js/Dialogs/MetadataSearch.jsx` | 87 | panel in Dialogs/ (rule 6); imports @mui x2 (rule 9) |
| My SQLContent Search | Data & Engine Manager / Inspector and search | MySQL | `static/js/Dialogs/MySQLContentSearch.jsx` | 217 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Alter Design | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteAlterDesign.jsx` | 47 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Catalog | Data & Engine Manager / Object editor | PostgreSQL | `static/js/Dialogs/PostgresqlCatalog.jsx` | 294 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Catalog | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteCatalog.jsx` | 448 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Catalog Designer | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdCatalogDesigner.jsx` | 102 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Changeset Apply | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteChangesetApply.jsx` | 144 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Changeset Inspection | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteChangesetInspection.jsx` | 182 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Column Design | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteColumnDesign.jsx` | 78 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Confirm Save | Data & Engine Manager / Object editor |  | `static/js/Dialogs/ConfirmSaveContent.jsx` | 68 | panel in Dialogs/ (rule 6) |
| Design Storage | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdDesignStorage.jsx` | 48 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBAttachment | Data & Engine Manager / Object editor | DuckDB | `static/js/Dialogs/DuckDBAttachment.jsx` | 247 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBCatalog | Data & Engine Manager / Object editor | DuckDB | `static/js/Dialogs/DuckDBCatalog.jsx` | 314 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBOperation Receipts | Data & Engine Manager / Object editor | DuckDB | `static/js/Dialogs/DuckDBOperationReceipts.jsx` | 75 | panel in Dialogs/ (rule 6) |
| Duck DBServer Catalog | Data & Engine Manager / Object editor | DuckDB | `static/js/Dialogs/DuckDBServerCatalog.jsx` | 127 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| ERD | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdERD.jsx` | 150 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Form Layout | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdFormLayout.jsx` | 104 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| History | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdHistoryView.jsx` | 70 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Maria DBCatalog | Data & Engine Manager / Object editor | MariaDB | `static/js/Dialogs/MariaDBCatalog.jsx` | 167 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Maria DBSchema Changes | Data & Engine Manager / Object editor | MariaDB | `static/js/Dialogs/MariaDBSchemaChanges.jsx` | 62 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLCatalog | Data & Engine Manager / Object editor | MySQL | `static/js/Dialogs/MySQLCatalog.jsx` | 262 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLControlled Change | Data & Engine Manager / Object editor | MySQL | `static/js/Dialogs/MySQLControlledChange.jsx` | 129 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLServer Catalog | Data & Engine Manager / Object editor | MySQL | `static/js/Dialogs/MySQLServerCatalog.jsx` | 147 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLSource Logs | Data & Engine Manager / Object editor | MySQL | `static/js/Dialogs/MySQLSourceLogs.jsx` | 120 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Native Diff | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteNativeDiff.jsx` | 104 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Native Transforms | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteNativeTransforms.jsx` | 142 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Operation | Data & Engine Manager / Object editor |  | `static/js/cdeadmin_ui/objects/OperationDialog.jsx` | 304 | yes |
| Preupdate | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLitePreupdate.jsx` | 102 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Provider Administration Result | Data & Engine Manager / Object editor |  | `static/js/Dialogs/ProviderAdministrationResult.jsx` | 336 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Provider Row Input | Data & Engine Manager / Object editor |  | `static/js/Dialogs/ProviderRowInput.jsx` | 115 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Provider Workspace | Data & Engine Manager / Object editor |  | `static/js/Dialogs/ProviderWorkspaceContent.jsx` | 7322 | panel in Dialogs/ (rule 6); imports @mui x8 (rule 9) |
| Result Stream | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdResultStream.jsx` | 378 | panel in Dialogs/ (rule 6) |
| Retained Schema | Data & Engine Manager / Object editor | SQLite | `static/js/Dialogs/SQLiteRetainedSchema.jsx` | 164 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Server Catalog | Data & Engine Manager / Object editor | Firebird | `static/js/Dialogs/FirebirdServerCatalog.jsx` | 103 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Server Catalog | Data & Engine Manager / Object editor | PostgreSQL | `static/js/Dialogs/PostgresqlServerCatalog.jsx` | 194 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Change Ownership | Data & Engine Manager / Security |  | `static/js/Dialogs/ChangeOwnershipContent.jsx` | 125 | panel in Dialogs/ (rule 6) |
| Change Password | Data & Engine Manager / Security |  | `static/js/Dialogs/ChangePasswordContent.jsx` | 173 | panel in Dialogs/ (rule 6) |
| Conflict Decisions | Data & Engine Manager / Security | SQLite | `static/js/Dialogs/SQLiteConflictDecisions.jsx` | 82 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Master Password | Data & Engine Manager / Security |  | `static/js/Dialogs/MasterPasswordContent.jsx` | 162 | panel in Dialogs/ (rule 6) |
| Privilege Queue | Data & Engine Manager / Security | Firebird | `static/js/Dialogs/FirebirdPrivilegeQueue.jsx` | 128 | panel in Dialogs/ (rule 6); imports @mui x2 (rule 9) |
| Continuity | Data & Engine Manager / Server administration | PostgreSQL | `static/js/Dialogs/PostgresqlContinuity.jsx` | 457 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Docker | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdDocker.jsx` | 88 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBExtensions | Data & Engine Manager / Server administration | DuckDB | `static/js/Dialogs/DuckDBExtensions.jsx` | 118 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Duck DBSession Secrets | Data & Engine Manager / Server administration | DuckDB | `static/js/Dialogs/DuckDBSessionSecrets.jsx` | 94 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| EDSPool | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdEDSPool.jsx` | 113 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Events | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdEvents.jsx` | 109 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Extensions | Data & Engine Manager / Server administration | SQLite | `static/js/Dialogs/SQLiteExtensions.jsx` | 73 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Limbo Observation | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdLimboObservation.jsx` | 61 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Logical Stream | Data & Engine Manager / Server administration | PostgreSQL | `static/js/Dialogs/PostgresqlLogicalStream.jsx` | 116 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLAlerts | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLAlerts.jsx` | 84 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLData Drift | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLDataDrift.jsx` | 191 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLHost | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLHost.jsx` | 266 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLInstance Acceptance | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLInstanceAcceptance.jsx` | 128 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLRouters | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLRouters.jsx` | 149 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLSandboxes | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLSandboxes.jsx` | 195 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLTopologies | Data & Engine Manager / Server administration | MySQL | `static/js/Dialogs/MySQLTopologies.jsx` | 364 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Native Sessions | Data & Engine Manager / Server administration | SQLite | `static/js/Dialogs/SQLiteNativeSessions.jsx` | 116 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Parameters | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdParameters.jsx` | 93 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Provider Transaction Observation | Data & Engine Manager / Server administration |  | `static/js/Dialogs/ProviderTransactionObservation.jsx` | 87 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Replication Temporary Slots | Data & Engine Manager / Server administration | PostgreSQL | `static/js/Dialogs/PostgresqlReplicationTemporarySlots.jsx` | 224 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Service Observation | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdServiceObservation.jsx` | 159 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Session FTS | Data & Engine Manager / Server administration | SQLite | `static/js/Dialogs/SQLiteSessionFTS.jsx` | 109 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Session Traps | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdSessionTraps.jsx` | 45 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Statement Details | Data & Engine Manager / Server administration | Firebird | `static/js/Dialogs/FirebirdStatementDetails.jsx` | 72 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Temporary Slots | Data & Engine Manager / Server administration | PostgreSQL | `static/js/Dialogs/PostgresqlTemporarySlots.jsx` | 164 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Isql | Data & Engine Manager / SQL editor | Firebird | `static/js/Dialogs/FirebirdIsql.jsx` | 55 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| My SQLSpatial | Data & Engine Manager / SQL editor | MySQL | `static/js/Dialogs/MySQLSpatial.jsx` | 123 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Query Plan | Data & Engine Manager / SQL editor | Firebird | `static/js/Dialogs/FirebirdQueryPlan.jsx` | 23 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Row Sql | Data & Engine Manager / SQL editor | Firebird | `static/js/Dialogs/FirebirdRowSql.jsx` | 49 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Schema Plan | Data & Engine Manager / SQL editor | Firebird | `static/js/Dialogs/FirebirdSchemaPlan.jsx` | 181 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Script | Data & Engine Manager / SQL editor | Firebird | `static/js/Dialogs/FirebirdScript.jsx` | 124 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Sql Builder | Data & Engine Manager / SQL editor |  | `static/js/cdeadmin_ui/editors/SqlBuilderDialog.jsx` | 784 | yes |
| Templates | Data & Engine Manager / SQL editor | Firebird | `static/js/Dialogs/FirebirdTemplates.jsx` | 72 | panel in Dialogs/ (rule 6); imports @mui x1 (rule 9) |
| Cube Advanced | Design & Planning / Cube designer |  | `static/js/cdeadmin_ui/integrations/ddn/CubeAdvancedDialogs.jsx` | 268 | yes |
