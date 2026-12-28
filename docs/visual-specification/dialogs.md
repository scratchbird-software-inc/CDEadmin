# Dialogs

*Documentation last reviewed: 27 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

All dialogs: 124 planned (or planned changes to an existing one) and 160 found in the source. The six standard dialog types are in `web/pgadmin/static/js/cdeadmin_ui/foundations/specification/standard-dialogs.json`; a destructive action always uses the standard destructive dialog.


## Planned dialogs (124)


### Project Manager


**Work items**

* **New work item** (Simple input; planned). Fields: Title; Type; Priority; Owner; Due date; Labels. Buttons: Cancel, Create.
* **Link ticket** (Simple input; planned). Fields: Tracker; Ticket search; Preview. Buttons: Cancel, Link.
* **Connect tracker** (Wizard; planned). Fields: Tracker kind; Address; Credentials; Projects; Refresh interval. Buttons: Test, Cancel, Connect.
* **Delete work item** (Destructive action; planned). Fields: Item; Linked tickets; Consequence. Buttons: Cancel, Delete.

**Plan**

* **New window or milestone** (Simple input; planned). Fields: Kind; Title; Start; End; Repeat; Applies to. Buttons: Cancel, Create.
* **On-call rotation** (Simple input; planned). Fields: People in order; Length; Overrides; Tiers. Buttons: Cancel, Save.

**Assets**

* **New asset** (Simple input; planned). Fields: Type; Name; Fields of the type. Buttons: Cancel, Create.
* **Edit asset types** (Wizard; planned). Fields: Types; Fields; Starter types; Permissions. Buttons: Cancel, Save.
* **Bulk change** (Simple input; planned). Fields: Rows chosen; Field; New value; Preview. Buttons: Cancel, Apply.
* **Delete asset** (Destructive action; planned). Fields: Asset; Relationships; Restorable for. Buttons: Cancel, Delete.
* **Fill from connections** (Wizard; planned). Fields: Connections (selector); Differences found; Accept. Buttons: Cancel, Accept.

**Import assets**

* **Rows not imported** (Simple input; planned). Fields: Row; Reason; Fix. Buttons: Export report, Close.

**Incident**

* **Start incident** (Simple input; planned). Fields: Title; Severity; Linked alert or ticket; Lead. Buttons: Cancel, Start.
* **Resolve incident** (Simple input; planned). Fields: Impact; Cause; Resolution. Buttons: Cancel, Resolve.

**Systems checks**

* **Access review sign-off** (Simple input; planned). Fields: Accounts: keep, query, not decided; Note. Buttons: Cancel, Sign off.
* **Record backup** (Simple input; planned). Fields: Database; Date; Result; Restore test. Buttons: Cancel, Record.

**Handover log**

* **Handover** (Simple input; planned). Fields: To; Open incidents; Notes. Buttons: Cancel, Hand over.

### Reporting


**Template designer**

* **Page setup** (Simple input; planned). Fields: Page size; Orientation; Margins; Columns; Bleed and marks. Buttons: Reset, Cancel, OK.
* **Header and footer** (Simple input; planned). Fields: Report header; Page header; Page footer; Report footer; First page different; Odd and even. Buttons: Cancel, OK.
* **Section properties** (Simple input; planned). Fields: Type (once, detail, group, repeating, summary, sub-report); Page break rules; Suppress if empty; Columns. Buttons: Cancel, OK.
* **Data sources** (Wizard; planned). Fields: Source (Analytics, Project Manager, Health Reporter, query); Connection (selector); Fields; Joins. Buttons: Cancel, Back, Add.
* **Parameters** (Simple input; planned). Fields: Name; Type; Prompt; Default; Cascades from. Buttons: Cancel, OK.
* **Expression builder** (Simple input; planned). Fields: Expression; Fields; Functions; Test value. Buttons: Cancel, OK.
* **Chart or diagram block** (Wizard; planned). Fields: Source (Analytics display, diagram); Size; Caption; Page behaviour. Buttons: Cancel, Insert.
* **Table block** (Simple input; planned). Fields: Columns; Sort; Group; Totals; Number formats. Buttons: Cancel, OK. Reuses section: Columns.
* **Prompted field** (Simple input; planned). Fields: Label; Guidance; Required. Buttons: Cancel, OK.
* **Save template** (Unsaved changes; planned). Fields: Template name. Buttons: Don’t save, Cancel, Save.
* **Send for approval** (Simple input; planned). Fields: Approver; Note. Buttons: Cancel, Send. Reuses section: Status.

**Report editor**

* **Generate report** (Wizard; planned). Fields: Template; Parameters; Data as of. Buttons: Cancel, Generate.
* **Sign-off** (Simple input; planned). Fields: Approvers in order; Note; Digital signature. Buttons: Cancel, Sign off. Reuses section: Status.
* **Export** (Wizard; planned). Fields: Format; PDF options (PDF/A, tagged, password); Destination. Buttons: Cancel, Export. Reuses section: Export.

**Send**

* **Review and send** (Wizard; planned). Fields: Recipients; Subject; Message; What is sent; Sensitive items. Buttons: Cancel, Send. Reuses section: Send.

**Schedules**

* **New schedule** (Wizard; planned). Fields: Report; Trigger (time or event); Parameters; Burst; Destination. Buttons: Cancel, Back, Save. Reuses section: Schedule.

**Library**

* **Import template** (Wizard; planned). Fields: Source (file, Crystal Reports, SSRS, JasperReports, Word); Report of what could not be converted. Buttons: Cancel, Import. Reuses section: Import.

### Health Reporter


**Status**

* **Acknowledge problem** (Simple input; planned). Fields: Item; Comment; Sticky; Notify; Photo. Buttons: Cancel, Acknowledge.

**Control**

* **Schedule downtime** (Simple input; planned). Fields: Hosts or groups; Start; End; Fixed or flexible; Propagate to children; Comment; Photo. Buttons: Cancel, Schedule.

**Configure**

* **Host** (Wizard; planned). Fields: Name; Address; Parents; Check command; Intervals; Contacts; Template. Buttons: Test a check, Cancel, Save.
* **Service** (Wizard; planned). Fields: Host; Description; Check command and arguments; Intervals; Contacts. Buttons: Test a check, Cancel, Save.
* **Contact** (Simple input; planned). Fields: Name; Addresses; Notification periods and options. Buttons: Cancel, Save.
* **Time period** (Simple input; planned). Fields: Name; Weekly ranges; Exceptions; Exclusions. Buttons: Cancel, Save.
* **Command** (Simple input; planned). Fields: Name; Command line; Macros in use. Buttons: Cancel, Save.
* **Escalation** (Simple input; planned). Fields: Applies to; From notification; To notification; Contacts; Interval. Buttons: Cancel, Save.
* **Enable command execution** (Destructive action; planned). Fields: Who may run commands; Plugin folders; What this exposes. Buttons: Cancel, Enable.

**Import and export**

* **Import Nagios configuration** (Wizard; planned). Fields: Files; Macros; Merge or replace; Preflight result. Buttons: Cancel, Import. Reuses section: Import.

**Containment hierarchy**

* **Hierarchy levels** (Simple input; planned). Fields: Level names; Order; Fill from asset registry. Buttons: Cancel, Save.

### Data Developer


**Source control**

* **Commit** (Simple input; planned). Fields: Message; Files staged; Branch. Buttons: Cancel, Commit.
* **Push and pull** (Credentials; planned). Fields: Remote; Credentials from the encrypted store; Conflicts. Buttons: Cancel, Push.

**Compare**

* **Mapping review** (Simple input; planned). Fields: Proposed renames and moves; Confirm each. Buttons: Cancel, Confirm. Reuses section: Compare.
* **Comparison options** (Simple input; planned). Fields: Whitespace; Comments; Grants; Identifier case; System objects. Buttons: Reset, Cancel, OK. Reuses section: Compare.

**Deploy**

* **Deploy plan** (Wizard; planned). Fields: Target (selector); Drift check; Snapshot; Window check; Approvals. Buttons: Cancel, Deploy.
* **Deployment receipt** (Simple input; planned). Fields: Plan; Target; Outcome per step; Differences. Buttons: Export, Close.

**Move data**

* **Transfer** (Wizard; planned). Fields: Source (selector); Target (selector); Objects; Mapping; Preview of changes. Buttons: Cancel, Back, Transfer. Reuses section: Import.

**Test data**

* **Masked copy** (Wizard; planned). Fields: Source; Target; Rules per column; Suggested rules; Verification. Buttons: Cancel, Run.

**Pipelines**

* **Add pipeline node** (Simple input; planned). Fields: Kind; Settings; Check on failure. Buttons: Cancel, Add.

**Streaming**

* **New capture** (Wizard; planned). Fields: Source (selector); Tables; Target; Engine limits shown. Buttons: Cancel, Start.
* **Log method setup** (Simple input; planned). Fields: Method (compare or follow the log); Log position; Server identity; Engine limits shown. Buttons: Cancel, Set the log up.
* **Schedule authority** (Credentials; planned). Fields: Cron expression; Time zone; Days of authority; One authority per server; Target name typed; Effect acknowledged. Buttons: Cancel, Authorise and schedule.
* **Lag limit** (Simple input; planned). Fields: Lag limit in seconds (server); Lag limit for this schedule (empty uses the server's). Buttons: Cancel, Save the lag limit.

**Pipelines**

* **Settle unknown run** (Simple input; planned). Fields: Run; What the target holds; Settled by. Buttons: Cancel, Settle.

### Design & Planning


**Model designer**

* **New model** (Wizard; planned). Fields: Template or catalogue or DDL or DBML; Engine; Levels. Buttons: Cancel, Create.
* **Naming standards waiver** (Simple input; planned). Fields: Rule; Element; Reason. Buttons: Cancel, Waive.
* **Data type map** (Simple input; planned). Fields: From engine; To engine; Mappings; Lossy items. Buttons: Cancel, Save.

**Compare and change plan**

* **Change plan** (Simple input; planned). Fields: Statements in order; Destructive warning. Buttons: Save file, Cancel, Send to Data Developer. Reuses section: Check.

**Diagram**

* **Save diagram** (Unsaved changes; planned). Fields: Diagram name. Buttons: Don’t save, Cancel, Save.
* **Bind to data** (Simple input; planned). Fields: Connection (selector); Object; Field to colour by. Buttons: Cancel, Bind.

**Landscape**

* **Drift overlay choice** (Simple input; planned). Fields: Difference; Ignore; Keep; Add to drawing. Buttons: Cancel, Apply.

**Mind map**

* **Link branch** (Simple input; planned). Fields: Work item, ticket, asset, table or diagram element. Buttons: Cancel, Link.

**Document**

* **Publish** (Wizard; planned). Fields: Documents; Format; Destination; Preview. Buttons: Cancel, Publish. Reuses section: Export.

**Screen mesh designer**

* **Redact regions** (Destructive action; planned). Fields: Regions; The stored screenshot is replaced and cannot be restored. Buttons: Cancel, Redact.
* **Bind control to data** (Simple input; planned). Fields: Connection (selector); Table or query; Column. Buttons: Cancel, Bind.

**Cube designer**

* **Accept cube version** (Simple input; planned). Fields: Changes against active version; Database changes for review; Approver. Buttons: Cancel, Accept. Reuses section: Status.

### Data & Engine Manager


**Connections**

* **Register connection** (Wizard; changes `ConnectServerContent.jsx`). Fields: Engine icon; Name; Address or file; Port; Environment; Credentials (saved or prompted); Routes and failover. Buttons: Test, Cancel, Save. Reuses section: Check.
* **Authenticate to connection** (Credentials; changes `ConnectServerContent.jsx`). Fields: Connection name; Login; Password; Save in encrypted store. Buttons: Cancel, Connect.
* **Connect as another user** (Credentials; planned). Fields: Login; Password; This session only. Buttons: Cancel, Connect.
* **Connection routes and failover** (Simple input; planned). Fields: Ordered routes; Test route; Failover limit. Buttons: Cancel, Save.
* **Import connections** (Wizard; planned). Fields: Source (file, DBeaver, Navicat); Connections found; Conflicts. Buttons: Cancel, Back, Import.
* **Dropped connection** (Simple input; planned). Fields: Connection name and icon; Environment; Since; Actions taken. Buttons: Open connection, Close, Reconnect.

**Object editor**

* **Review changes (SQL tab)** (Simple input; planned). Fields: Exact SQL plan; Warnings; Destructive items. Buttons: Copy, Cancel, Apply.
* **Drop object** (Destructive action; planned). Fields: Target identity; Environment; Consequence; Dependencies; Typed confirmation (production). Buttons: Cancel, Drop.
* **Operation plan and receipt** (Wizard; planned). Fields: Plan; Execution host; Confirm; Receipt; Output. Buttons: Cancel, Run.
* **Clone object to another database** (Simple input; planned). Fields: Target connection (selector); New name; Include data. Buttons: Cancel, Clone.

**Data viewer**

* **Column display settings** (Simple input; changes `ColumnDisplaySettingsDialog.jsx`). Fields: Column; Format; Width; Visible. Buttons: Reset, Cancel, OK. Reuses section: Columns.
* **Column order** (Simple input; changes `RecordColumnOrderDialog.jsx`). Fields: Column list with drag order; Freeze up to. Buttons: Reset, Cancel, OK. Reuses section: Columns.
* **Filter builder** (Simple input; planned). Fields: Column; Operator; Value; Add condition; Group. Buttons: Clear, Cancel, Apply. Reuses section: Find.
* **Export data** (Wizard; changes `SurfaceExportDialog.jsx`). Fields: Format; Destination; Columns; Options. Buttons: Cancel, Export. Reuses section: Export.
* **Save changes** (Unsaved changes; changes `UncommittedWorkDialog.jsx`). Fields: Staged changes summary. Buttons: Don’t save, Cancel, Save.
* **Paste batch** (Simple input; planned). Fields: Preview of pasted rows; Column mapping. Buttons: Cancel, Stage rows.

**SQL editor**

* **Visual SQL builder** (Wizard; changes `SqlBuilderDialog.jsx`). Fields: Tables; Joins; Columns; Filters; CTEs; Window functions. Buttons: Open as text, Cancel, Use query. Reuses section: Check.
* **Query parameters** (Simple input; planned). Fields: Parameter name; Type; Value. Buttons: Cancel, Run.
* **Save to snippets** (Simple input; planned). Fields: Name; Tags; Scope (me, shared). Buttons: Cancel, Save.
* **Explain plan** (Simple input; planned). Fields: Plan tree; Cost; Row estimates. Buttons: Copy, Close.

**Server administration**

* **End session** (Destructive action; planned). Fields: Session; User; Current statement; Consequence. Buttons: Cancel, End session.
* **Cancel query** (Destructive action; planned). Fields: Session; Statement; Consequence. Buttons: Cancel, Cancel query.

**Backup and restore**

* **Back up** (Wizard; planned). Fields: Database; Type; Destination; Encrypt; Retention; Review plan. Buttons: Cancel, Back, Run.
* **Restore** (Wizard; planned). Fields: Backup; Target; Options; Review plan; Consequence. Buttons: Cancel, Back, Restore.
* **Record restore drill** (Simple input; planned). Fields: Database; Date; By; Result; Notes. Buttons: Cancel, Record.

**Dashboard**

* **Alert rule** (Simple input; planned). Fields: Metric; Condition; Duration; Notify who; Dropped-connection alert. Buttons: Cancel, Save.
* **Choose metrics** (Simple input; planned). Fields: Metric catalogue for this engine version; Pinned set. Buttons: Reset, Cancel, OK.

**Security**

* **New user or role** (Wizard; planned). Fields: Name; Authentication; Roles; Grants; Review plan. Buttons: Cancel, Create.
* **Grant or revoke** (Simple input; planned). Fields: Principal; Object; Privileges; With grant option. Buttons: Cancel, Add to plan.

**Import and export**

* **Import wizard** (Wizard; changes `NativeDataImport.jsx`). Fields: File; Format; Mapping; Preview; Options. Buttons: Cancel, Back, Next, Import. Reuses section: Import.
* **Generate test data** (Wizard; planned). Fields: Tables; Rules; Row counts; Seed; Preview. Buttons: Cancel, Generate.

**Inspector and search**

* **Search objects** (Simple input; changes `MetadataSearch.jsx`). Fields: Text; Kind; Connection; Results list. Buttons: Close. Reuses section: Find.

**Version currency**

* **Set support dates** (Simple input; planned). Fields: Engine; Version; Vendor end of support. Buttons: Cancel, Save.

**Environments**

* **Environment safeguards** (Simple input; planned). Fields: Environment; Approvals required; Windows; Typed confirmation. Buttons: Cancel, Save.

**Connections**

* **About** (About box; planned). Fields: Logo; Product; Version; Build; Company; Licence summary. Buttons: Copy diagnostics, Credits and licences, Close.
* **Preferences** (Simple input; changes `ScratchPreferencesDialog.jsx`). Fields: Colour mode; Scheme; Language; Defaults. Buttons: Reset, Cancel, OK.

### Analytics


**Library**

* **New job** (Simple input; planned). Fields: Name; Type (private local, common, shared, public); Collection. Buttons: Cancel, Create.
* **Move to collection** (Simple input; changes `LibraryDialogs.jsx`). Fields: Collection tree; New collection. Buttons: Cancel, Move.

**Job workspace**

* **Choose connections** (Simple input; changes `ConnectionsDialog.jsx`). Fields: Open connections (icon and name); Add or remove. Buttons: Cancel, OK.
* **New datasource** (Wizard; changes `DatasourceDialog.jsx`). Fields: Table, view or procedure; Live, cached or local; Cache options. Buttons: Cancel, Back, Add.
* **Join** (Simple input; changes `JoinDialog.jsx`). Fields: Left; Right; Type; Keys; Fan-out warning. Buttons: Cancel, OK.
* **Job status** (Simple input; changes `JobStatusDialog.jsx`). Fields: Status; Reviewer; Note. Buttons: Cancel, Apply. Reuses section: Status.
* **Export job** (Wizard; changes `ExportDialog.jsx`). Fields: Format (native, Metabase, Superset); Loss report. Buttons: Cancel, Export. Reuses section: Export.
* **Import** (Wizard; changes `ImportDialog.jsx`). Fields: File; Source product; Loss report. Buttons: Cancel, Import. Reuses section: Import.
* **Share** (Simple input; changes `ShareDialog.jsx`). Fields: People or groups; Access; Public link. Buttons: Cancel, Share. Reuses section: Share.
* **Delivery** (Wizard; changes `DeliveryDialog.jsx`). Fields: Alert or subscription; Recipients; Schedule; Test send. Buttons: Cancel, Save. Reuses section: Schedule.
* **Embed and publish** (Simple input; changes `PublicationDialog.jsx`). Fields: Embed options; Publishing identity; Device tokens. Buttons: Cancel, Publish.

**Display editor**

* **Display options** (Simple input; changes `DisplayDialog.jsx`). Fields: Type; Series; Axis; Format; Conditional formatting. Buttons: Reset, Cancel, OK.

**Dashboard designer**

* **Dashboard settings** (Simple input; changes `DashboardDialog.jsx`). Fields: Title; Filters; Interaction defaults; Theme. Buttons: Cancel, OK.

**Dashboard viewer**

* **Drill through** (Simple input; changes `DrillDialog.jsx`). Fields: Rows behind the value; Filter context. Buttons: Export, Close.

**Query builder**

* **AI draft** (Simple input; changes `AiDraftDialog.jsx`). Fields: Request; Existing questions found; Draft for review. Buttons: Cancel, Use draft.

### User Dashboard


**Customise**

* **Tile settings** (Simple input; planned). Fields: Source; Scope; Colour; Size; Click target. Buttons: Cancel, OK.

**Dashboard**

* **Snooze attention item** (Simple input; planned). Fields: Item; Until. Buttons: Cancel, Snooze.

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
