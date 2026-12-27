# Data & Engine Manager: work areas, icon bars and dialogs

*Documentation last reviewed: 27 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Data & Engine Manager** (navigator: Data Navigator). The written requirements are in `docs/DATA_ENGINE_MANAGER.md` and stay the contract: a control tagged `DM-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/DATA_ENGINE_MANAGER.md; benchmarks: DBeaver, DataGrip, Navicat, TablePlus, pgAdmin, SSMS, Toad, Redgate, Beekeeper.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Connections](#data-engine-manager-connections) | Registering, opening and organising database connections. Full support for six engines. | 3 | 26 | 13 | 8 / 6 |
| [Object editor](#data-engine-manager-object-editor) | Editing tables, views, routines and other objects; every operation shows its exact SQL. | 4 | 32 | 12 | 4 / 33 |
| [Data viewer](#data-engine-manager-data-viewer) | Browsing and editing table data and query results. | 5 | 53 | 15 | 6 / 5 |
| [SQL editor](#data-engine-manager-sql-editor) | Writing, running and explaining SQL, with completion for each engine. | 5 | 45 | 17 | 4 / 8 |
| [Server administration](#data-engine-manager-server-administration) | Sessions, locks, status and engine-specific administration. | 4 | 22 | 13 | 2 / 25 |
| [Backup and restore](#data-engine-manager-backup-and-restore) | Native backup and restore over each engine's own protocol. | 3 | 16 | 9 | 3 / 19 |
| [Dashboard](#data-engine-manager-dashboard) | Live and recent health of a server or database. | 3 | 20 | 7 | 2 / 15 |
| [Security](#data-engine-manager-security) | Principals, roles and grants, planned and reviewed before applying. | 3 | 16 | 4 | 2 / 5 |
| [Import and export](#data-engine-manager-import-and-export) | Moving data and structure per engine. | 2 | 11 | 1 | 2 / 19 |
| [Inspector and search](#data-engine-manager-inspector-and-search) | Right-drawer inspector and object search. | 2 | 14 | 1 | 1 / 2 |
| [Engine tools](#data-engine-manager-engine-tools) | Tools specific to one kind of object: BLOB editor, spatial viewer, key-value browser. | 4 | 23 | 14 | 0 / 0 |
| [Version currency](#data-engine-manager-version-currency) | Which engine versions are in use against the vendor support dates. | 2 | 12 | 10 | 1 / 0 |
| [Environments](#data-engine-manager-environments) | The development, staging and production path and its safeguards. | 1 | 8 | 4 | 1 / 0 |

## <a id="data-engine-manager-connections"></a>Connections

Registering, opening and organising database connections. Full support for six engines.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-connections.html` of the visual specification.

### Tabbed icon bar

**Connections**

* Connect: New connection `DM-CONN-01`, Open file, Duplicate, Connect, Disconnect **[NEW]**
* Selected: Verify `DM-CONN-03`, Edit, Remove
* Tag: Environment, Favourite `DM-CONN-08`, Colour **[NEW]**, Folder **[NEW]**

**Settings**

* Network: SSH tunnel **[NEW]**, SSL **[NEW]**, Proxy **[NEW]**
* Routes: Routes and failover `DM-CONN-05`, Test route **[NEW]**
* Credentials: Saved login `DM-CONN-04`, Connect as another user `DM-CONN-04`, Secrets vault **[NEW]**

**Exchange**

* Share (shared section *Share*): Export connections **[NEW]**, Import connections **[NEW]**, Import from DBeaver **[NEW]**, Import from Navicat **[NEW]**
* Recent: Recent `DM-CONN-08`, Clear **[NEW]**

### Proposed additions awaiting an owner decision (13)

* Disconnect (Connections / Connect)
* Colour (Connections / Tag)
* Folder (Connections / Tag)
* SSH tunnel (Settings / Network)
* SSL (Settings / Network)
* Proxy (Settings / Network)
* Test route (Settings / Routes)
* Secrets vault (Settings / Credentials)
* Export connections (Exchange / Share)
* Import connections (Exchange / Share)
* Import from DBeaver (Exchange / Share)
* Import from Navicat (Exchange / Share)
* Clear (Exchange / Recent)

### Dialogs opened from here

* **Register connection** (Wizard; changes `ConnectServerContent.jsx`). Fields: Engine icon; Name; Address or file; Port; Environment; Credentials (saved or prompted); Routes and failover. Buttons: Test, Cancel, Save. Reuses section: Check.
* **Authenticate to connection** (Credentials; changes `ConnectServerContent.jsx`). Fields: Connection name; Login; Password; Save in encrypted store. Buttons: Cancel, Connect.
* **Connect as another user** (Credentials; planned). Fields: Login; Password; This session only. Buttons: Cancel, Connect.
* **Connection routes and failover** (Simple input; planned). Fields: Ordered routes; Test route; Failover limit. Buttons: Cancel, Save.
* **Import connections** (Wizard; planned). Fields: Source (file, DBeaver, Navicat); Connections found; Conflicts. Buttons: Cancel, Back, Import.
* **Dropped connection** (Simple input; planned). Fields: Connection name and icon; Environment; Since; Actions taken. Buttons: Open connection, Close, Reconnect.
* **About** (About box; planned). Fields: Logo; Product; Version; Build; Company; Licence summary. Buttons: Copy diagnostics, Credits and licences, Close.
* **Preferences** (Simple input; changes `ScratchPreferencesDialog.jsx`). Fields: Colour mode; Scheme; Language; Defaults. Buttons: Reset, Cancel, OK.

Existing dialogs and panels found in the source for this area (6): Connect Server (`static/js/Dialogs/ConnectServerContent.jsx`); Registration (`static/js/Dialogs/FirebirdRegistration.jsx`); Rename Tab (`static/js/Dialogs/RenameTabContent.jsx`); Url Dialog (`static/js/Dialogs/UrlDialogContent.jsx`); Project Shell (`static/js/cdeadmin_ui/shell/ProjectShellDialogs.jsx`); Scratch Preferences (`static/js/cdeadmin_ui/shell/ScratchPreferencesDialog.jsx`).

## <a id="data-engine-manager-object-editor"></a>Object editor

Editing tables, views, routines and other objects; every operation shows its exact SQL.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-object-editor.html` of the visual specification.

### Tabbed icon bar

**Edit**

* Changes: Apply `DM-EDIT-01`, Revert, Review SQL
* Edit: Add column, Add constraint, Add index, Add trigger **[NEW]**, Add partition **[NEW]**
* Open: Browse data, Where used `DM-MENU-03`, Generate SQL

**Design**

* Columns (shared section *Columns*): Reorder **[NEW]**, Duplicate column **[NEW]**, Change type **[NEW]**
* Compare (shared section *Compare*): Native diff `DM-EDIT-03`, Compare to another **[NEW]**
* Bulk: Bulk plan `DM-EDIT-04`, Apply all `DM-EDIT-04`

**Create**

* Create: New table `DM-MENU-02`, New view, New routine, New sequence, New index
* Copy: Copy object **[NEW]**, Clone to another database **[NEW]**

**Document**

* Notes: Description **[NEW]**, Owner **[NEW]**, Tags **[NEW]**
* Show: Dependencies `DM-MENU-03`, Dependents, Diagram `DM-MENU-04`, ERD of this table **[NEW]**

### Proposed additions awaiting an owner decision (12)

* Add trigger (Edit / Edit)
* Add partition (Edit / Edit)
* Reorder (Design / Columns)
* Duplicate column (Design / Columns)
* Change type (Design / Columns)
* Compare to another (Design / Compare)
* Copy object (Create / Copy)
* Clone to another database (Create / Copy)
* Description (Document / Notes)
* Owner (Document / Notes)
* Tags (Document / Notes)
* ERD of this table (Document / Show)

### Dialogs opened from here

* **Review changes (SQL tab)** (Simple input; planned). Fields: Exact SQL plan; Warnings; Destructive items. Buttons: Copy, Cancel, Apply.
* **Drop object** (Destructive action; planned). Fields: Target identity; Environment; Consequence; Dependencies; Typed confirmation (production). Buttons: Cancel, Drop.
* **Operation plan and receipt** (Wizard; planned). Fields: Plan; Execution host; Confirm; Receipt; Output. Buttons: Cancel, Run.
* **Clone object to another database** (Simple input; planned). Fields: Target connection (selector); New name; Include data. Buttons: Cancel, Clone.

Existing dialogs and panels found in the source for this area (33): Confirm Save (`static/js/Dialogs/ConfirmSaveContent.jsx`); Duck DBAttachment (`static/js/Dialogs/DuckDBAttachment.jsx`); Duck DBCatalog (`static/js/Dialogs/DuckDBCatalog.jsx`); Duck DBOperation Receipts (`static/js/Dialogs/DuckDBOperationReceipts.jsx`); Duck DBServer Catalog (`static/js/Dialogs/DuckDBServerCatalog.jsx`); Catalog Designer (`static/js/Dialogs/FirebirdCatalogDesigner.jsx`); Design Storage (`static/js/Dialogs/FirebirdDesignStorage.jsx`); ERD (`static/js/Dialogs/FirebirdERD.jsx`); Form Layout (`static/js/Dialogs/FirebirdFormLayout.jsx`); History (`static/js/Dialogs/FirebirdHistoryView.jsx`); Result Stream (`static/js/Dialogs/FirebirdResultStream.jsx`); Server Catalog (`static/js/Dialogs/FirebirdServerCatalog.jsx`); Maria DBCatalog (`static/js/Dialogs/MariaDBCatalog.jsx`); Maria DBSchema Changes (`static/js/Dialogs/MariaDBSchemaChanges.jsx`); My SQLCatalog (`static/js/Dialogs/MySQLCatalog.jsx`); My SQLControlled Change (`static/js/Dialogs/MySQLControlledChange.jsx`); My SQLServer Catalog (`static/js/Dialogs/MySQLServerCatalog.jsx`); My SQLSource Logs (`static/js/Dialogs/MySQLSourceLogs.jsx`); Catalog (`static/js/Dialogs/PostgresqlCatalog.jsx`); Server Catalog (`static/js/Dialogs/PostgresqlServerCatalog.jsx`); Provider Administration Result (`static/js/Dialogs/ProviderAdministrationResult.jsx`); Provider Row Input (`static/js/Dialogs/ProviderRowInput.jsx`); Provider Workspace (`static/js/Dialogs/ProviderWorkspaceContent.jsx`); Alter Design (`static/js/Dialogs/SQLiteAlterDesign.jsx`); Catalog (`static/js/Dialogs/SQLiteCatalog.jsx`); Changeset Apply (`static/js/Dialogs/SQLiteChangesetApply.jsx`); Changeset Inspection (`static/js/Dialogs/SQLiteChangesetInspection.jsx`); Column Design (`static/js/Dialogs/SQLiteColumnDesign.jsx`); Native Diff (`static/js/Dialogs/SQLiteNativeDiff.jsx`); Native Transforms (`static/js/Dialogs/SQLiteNativeTransforms.jsx`); Preupdate (`static/js/Dialogs/SQLitePreupdate.jsx`); Retained Schema (`static/js/Dialogs/SQLiteRetainedSchema.jsx`); Operation (`static/js/cdeadmin_ui/objects/OperationDialog.jsx`).

## <a id="data-engine-manager-data-viewer"></a>Data viewer

Browsing and editing table data and query results.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-data-viewer.html` of the visual specification.

### Tabbed icon bar

**Data**

* Rows: Insert, Duplicate, Delete, Set NULL, Revert `DM-VIEW-02`
* Edit: Undo, Redo, Paste batch, Staged changes `DM-VIEW-02`
* Transaction: Auto-commit `DM-VIEW-04`, Commit, Rollback

**View**

* Mode: Grid `DM-VIEW-05`, Single form, Mini-forms, Hybrid
* Columns (shared section *Columns*): Column order, Freeze, Hide **[NEW]**, Width **[NEW]**, Formats **[NEW]**
* Detail: Value inspector **[NEW]**, BLOB editor `DM-VIEW-07`, Spatial view `DM-VIEW-07`, JSON tree **[NEW]**, Image preview **[NEW]**

**Find**

* Retrieve: Fetch limit `DM-VIEW-01`, Next page, Refresh, Count rows **[NEW]**
* Filter: Filter builder `DM-VIEW-01`, Quick filter, Multi-sort, Clear
* Search: Find in data **[NEW]**, Replace **[NEW]**

**Transfer**

* Export (shared section *Export*): Export CSV `DM-VIEW-06`, Export Excel, Export ODS, Export PDF, Export JSON, Export SQL
* Copy: Copy as CSV, Copy as INSERT, Copy as UPDATE, Copy as JSON
* Import (shared section *Import*): Import `DM-VIEW-06`, Import wizard **[NEW]**

**Analyse**

* Summarise: Column statistics **[NEW]**, Distinct values **[NEW]**, Histogram **[NEW]**
* Chart: Quick chart **[NEW]**, Send to Analytics **[NEW]**

### Proposed additions awaiting an owner decision (15)

* Hide (View / Columns)
* Width (View / Columns)
* Formats (View / Columns)
* Value inspector (View / Detail)
* JSON tree (View / Detail)
* Image preview (View / Detail)
* Count rows (Find / Retrieve)
* Find in data (Find / Search)
* Replace (Find / Search)
* Import wizard (Transfer / Import)
* Column statistics (Analyse / Summarise)
* Distinct values (Analyse / Summarise)
* Histogram (Analyse / Summarise)
* Quick chart (Analyse / Chart)
* Send to Analytics (Analyse / Chart)

### Dialogs opened from here

* **Column display settings** (Simple input; changes `ColumnDisplaySettingsDialog.jsx`). Fields: Column; Format; Width; Visible. Buttons: Reset, Cancel, OK. Reuses section: Columns.
* **Column order** (Simple input; changes `RecordColumnOrderDialog.jsx`). Fields: Column list with drag order; Freeze up to. Buttons: Reset, Cancel, OK. Reuses section: Columns.
* **Filter builder** (Simple input; planned). Fields: Column; Operator; Value; Add condition; Group. Buttons: Clear, Cancel, Apply. Reuses section: Find.
* **Export data** (Wizard; changes `SurfaceExportDialog.jsx`). Fields: Format; Destination; Columns; Options. Buttons: Cancel, Export. Reuses section: Export.
* **Save changes** (Unsaved changes; changes `UncommittedWorkDialog.jsx`). Fields: Staged changes summary. Buttons: Don’t save, Cancel, Save.
* **Paste batch** (Simple input; planned). Fields: Preview of pasted rows; Column mapping. Buttons: Cancel, Stage rows.

Existing dialogs and panels found in the source for this area (5): Uncommitted Work (`static/js/cdeadmin_ui/overlays/UncommittedWorkDialog.jsx`); Column Display Settings (`static/js/cdeadmin_ui/surfaces/ColumnDisplaySettingsDialog.jsx`); Field Type Defaults (`static/js/cdeadmin_ui/surfaces/FieldTypeDefaultsDialog.jsx`); Record Column Order (`static/js/cdeadmin_ui/surfaces/RecordColumnOrderDialog.jsx`); Surface Export (`static/js/cdeadmin_ui/surfaces/SurfaceExportDialog.jsx`).

## <a id="data-engine-manager-sql-editor"></a>SQL editor

Writing, running and explaining SQL, with completion for each engine.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-sql-editor.html` of the visual specification.

### Tabbed icon bar

**Run**

* Run: Run statement `DM-SQL-01`, Run script, Cancel, Run selection **[NEW]**
* Plan: Explain `DM-SQL-01`, Explain analyze, Plan view
* Transaction: Isolation `DM-SQL-02`, Auto-commit, Commit, Rollback, Prepared transactions

**Edit**

* Format: Format SQL `DM-SQL-01`, Comment **[NEW]**, Uppercase **[NEW]**, Indent **[NEW]**
* Assist: Completion `DM-SQL-07`, Check syntax, Parameters `DM-SQL-02`, Snippets `DM-SQL-04`
* Find (shared section *Find*): Find **[NEW]**, Replace **[NEW]**, Go to line **[NEW]**

**Results**

* Results: Result sets `DM-SQL-03`, Fields, Messages, Filter, Export
* Compare (shared section *Compare*): Compare results **[NEW]**, Pin results **[NEW]**

**Library**

* Library: History `DM-SQL-04`, Quick queries, Snippets, Open file, Save file
* Notebook: SQL notebook `DM-SQL-06`, Add cell **[NEW]**, Run all **[NEW]**
* Builder: Visual builder `DM-SQL-05`, Join builder **[NEW]**

**Tune**

* Profile: Query profile **[NEW]**, Index advice **[NEW]**, Slow queries **[NEW]**
* Share (shared section *Share*): Share query **[NEW]**, Format for report **[NEW]**

### Proposed additions awaiting an owner decision (17)

* Run selection (Run / Run)
* Comment (Edit / Format)
* Uppercase (Edit / Format)
* Indent (Edit / Format)
* Find (Edit / Find)
* Replace (Edit / Find)
* Go to line (Edit / Find)
* Compare results (Results / Compare)
* Pin results (Results / Compare)
* Add cell (Library / Notebook)
* Run all (Library / Notebook)
* Join builder (Library / Builder)
* Query profile (Tune / Profile)
* Index advice (Tune / Profile)
* Slow queries (Tune / Profile)
* Share query (Tune / Share)
* Format for report (Tune / Share)

### Dialogs opened from here

* **Visual SQL builder** (Wizard; changes `SqlBuilderDialog.jsx`). Fields: Tables; Joins; Columns; Filters; CTEs; Window functions. Buttons: Open as text, Cancel, Use query. Reuses section: Check.
* **Query parameters** (Simple input; planned). Fields: Parameter name; Type; Value. Buttons: Cancel, Run.
* **Save to snippets** (Simple input; planned). Fields: Name; Tags; Scope (me, shared). Buttons: Cancel, Save.
* **Explain plan** (Simple input; planned). Fields: Plan tree; Cost; Row estimates. Buttons: Copy, Close.

Existing dialogs and panels found in the source for this area (8): Isql (`static/js/Dialogs/FirebirdIsql.jsx`); Query Plan (`static/js/Dialogs/FirebirdQueryPlan.jsx`); Row Sql (`static/js/Dialogs/FirebirdRowSql.jsx`); Schema Plan (`static/js/Dialogs/FirebirdSchemaPlan.jsx`); Script (`static/js/Dialogs/FirebirdScript.jsx`); Templates (`static/js/Dialogs/FirebirdTemplates.jsx`); My SQLSpatial (`static/js/Dialogs/MySQLSpatial.jsx`); Sql Builder (`static/js/cdeadmin_ui/editors/SqlBuilderDialog.jsx`).

## <a id="data-engine-manager-server-administration"></a>Server administration

Sessions, locks, status and engine-specific administration.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-server-administration.html` of the visual specification.

### Tabbed icon bar

**Server**

* Session: End session `DM-ADM-02`, Cancel query, Refresh
* Show: Locks `DM-ADM-01`, Server status `DM-ADM-03`, Dashboard
* Find (shared section *Find*): Filter sessions **[NEW]**, Blocking tree **[NEW]**

**Maintain**

* Maintain: Analyze `DM-OPS-04`, Vacuum, Check, Rebuild **[NEW]**
* Schedule (shared section *Schedule*): Schedule maintenance **[NEW]**, History **[NEW]**

**Configure**

* Settings: Server settings **[NEW]**, Compare settings **[NEW]**, Restart pending **[NEW]**
* Logs: Server log **[NEW]**, Slow log **[NEW]**, Errors **[NEW]**

**Replication**

* Replicas: Replication status **[NEW]**, Lag **[NEW]**

### Proposed additions awaiting an owner decision (13)

* Filter sessions (Server / Find)
* Blocking tree (Server / Find)
* Rebuild (Maintain / Maintain)
* Schedule maintenance (Maintain / Schedule)
* History (Maintain / Schedule)
* Server settings (Configure / Settings)
* Compare settings (Configure / Settings)
* Restart pending (Configure / Settings)
* Server log (Configure / Logs)
* Slow log (Configure / Logs)
* Errors (Configure / Logs)
* Replication status (Replication / Replicas)
* Lag (Replication / Replicas)

### Dialogs opened from here

* **End session** (Destructive action; planned). Fields: Session; User; Current statement; Consequence. Buttons: Cancel, End session.
* **Cancel query** (Destructive action; planned). Fields: Session; Statement; Consequence. Buttons: Cancel, Cancel query.

Existing dialogs and panels found in the source for this area (25): Duck DBExtensions (`static/js/Dialogs/DuckDBExtensions.jsx`); Duck DBSession Secrets (`static/js/Dialogs/DuckDBSessionSecrets.jsx`); Docker (`static/js/Dialogs/FirebirdDocker.jsx`); EDSPool (`static/js/Dialogs/FirebirdEDSPool.jsx`); Events (`static/js/Dialogs/FirebirdEvents.jsx`); Limbo Observation (`static/js/Dialogs/FirebirdLimboObservation.jsx`); Parameters (`static/js/Dialogs/FirebirdParameters.jsx`); Service Observation (`static/js/Dialogs/FirebirdServiceObservation.jsx`); Session Traps (`static/js/Dialogs/FirebirdSessionTraps.jsx`); Statement Details (`static/js/Dialogs/FirebirdStatementDetails.jsx`); My SQLAlerts (`static/js/Dialogs/MySQLAlerts.jsx`); My SQLData Drift (`static/js/Dialogs/MySQLDataDrift.jsx`); My SQLHost (`static/js/Dialogs/MySQLHost.jsx`); My SQLInstance Acceptance (`static/js/Dialogs/MySQLInstanceAcceptance.jsx`); My SQLRouters (`static/js/Dialogs/MySQLRouters.jsx`); My SQLSandboxes (`static/js/Dialogs/MySQLSandboxes.jsx`); My SQLTopologies (`static/js/Dialogs/MySQLTopologies.jsx`); Continuity (`static/js/Dialogs/PostgresqlContinuity.jsx`); Logical Stream (`static/js/Dialogs/PostgresqlLogicalStream.jsx`); Replication Temporary Slots (`static/js/Dialogs/PostgresqlReplicationTemporarySlots.jsx`); Temporary Slots (`static/js/Dialogs/PostgresqlTemporarySlots.jsx`); Provider Transaction Observation (`static/js/Dialogs/ProviderTransactionObservation.jsx`); Extensions (`static/js/Dialogs/SQLiteExtensions.jsx`); Native Sessions (`static/js/Dialogs/SQLiteNativeSessions.jsx`); Session FTS (`static/js/Dialogs/SQLiteSessionFTS.jsx`).

## <a id="data-engine-manager-backup-and-restore"></a>Backup and restore

Native backup and restore over each engine's own protocol.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-backup-and-restore.html` of the visual specification.

### Tabbed icon bar

**Backup**

* Operation: Back up `DM-OPS-01`, Restore, Test restore
* History (shared section *Versions and history*): Receipts, Refresh
* Plan: Review plan **[NEW]**, Verify backup **[NEW]**

**Schedule**

* Timetable: Schedule backup **[NEW]**, Retention **[NEW]**, Encrypt **[NEW]**
* Targets: Folder **[NEW]**, Network share **[NEW]**, Cloud storage **[NEW]**

**Record**

* Proof: Record restore drill `DM-OPS-06`, Backup result `DM-OPS-06`, Send to Project Manager **[NEW]**

### Proposed additions awaiting an owner decision (9)

* Review plan (Backup / Plan)
* Verify backup (Backup / Plan)
* Schedule backup (Schedule / Timetable)
* Retention (Schedule / Timetable)
* Encrypt (Schedule / Timetable)
* Folder (Schedule / Targets)
* Network share (Schedule / Targets)
* Cloud storage (Schedule / Targets)
* Send to Project Manager (Record / Proof)

### Dialogs opened from here

* **Back up** (Wizard; planned). Fields: Database; Type; Destination; Encrypt; Retention; Review plan. Buttons: Cancel, Back, Run.
* **Restore** (Wizard; planned). Fields: Backup; Target; Options; Review plan; Consequence. Buttons: Cancel, Back, Restore.
* **Record restore drill** (Simple input; planned). Fields: Database; Date; By; Result; Notes. Buttons: Cancel, Record.

Existing dialogs and panels found in the source for this area (19): Continuous Binlog (`static/js/Dialogs/ContinuousBinlog.jsx`); Recovery Group (`static/js/Dialogs/FirebirdRecoveryGroup.jsx`); Maria DBBackup Stages (`static/js/Dialogs/MariaDBBackupStages.jsx`); My SQLArchive Retention (`static/js/Dialogs/MySQLArchiveRetention.jsx`); My SQLBackup Protection (`static/js/Dialogs/MySQLBackupProtection.jsx`); My SQLBinlog Archives (`static/js/Dialogs/MySQLBinlogArchives.jsx`); My SQLBinlog Replay (`static/js/Dialogs/MySQLBinlogReplay.jsx`); My SQLClone (`static/js/Dialogs/MySQLClone.jsx`); My SQLInstance Backups (`static/js/Dialogs/MySQLInstanceBackups.jsx`); My SQLInstance Restores (`static/js/Dialogs/MySQLInstanceRestores.jsx`); My SQLPhysical (`static/js/Dialogs/MySQLPhysical.jsx`); My SQLPhysical Backup Schedule (`static/js/Dialogs/MySQLPhysicalBackupSchedule.jsx`); My SQLPhysical Batch Retention (`static/js/Dialogs/MySQLPhysicalBatchRetention.jsx`); My SQLRecovery Chains (`static/js/Dialogs/MySQLRecoveryChains.jsx`); My SQLRecovery Cutover (`static/js/Dialogs/MySQLRecoveryCutover.jsx`); My SQLRetention Schedule (`static/js/Dialogs/MySQLRetentionSchedule.jsx`); Named Restore (`static/js/Dialogs/NamedRestoreContent.jsx`); Receiver File Cleanup (`static/js/Dialogs/ReceiverFileCleanup.jsx`); Recovery (`static/js/Dialogs/SQLiteRecovery.jsx`).

## <a id="data-engine-manager-dashboard"></a>Dashboard

Live and recent health of a server or database.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-dashboard.html` of the visual specification.

### Tabbed icon bar

**Dashboard**

* Window: Last hour `DM-MON-01`, 24 hours, 7 days, Custom **[NEW]**
* Refresh: Refresh now, Auto 15 s, Pause
* Open: Properties, SQL editor, Statistics `DM-MON-01`

**Metrics**

* Choose: Choose metrics `DM-MON-02`, Compare servers **[NEW]**, Baseline **[NEW]**
* Alert: Alert rule `DM-MON-06`, Dropped connection `DM-D16`, Notify **[NEW]**

**Share**

* Output (shared section *Output*): Export image **[NEW]**, Export CSV **[NEW]**, Add to report **[NEW]**
* Tile: User dashboard tile `DM-MON-07`

### Proposed additions awaiting an owner decision (7)

* Custom (Dashboard / Window)
* Compare servers (Metrics / Choose)
* Baseline (Metrics / Choose)
* Notify (Metrics / Alert)
* Export image (Share / Output)
* Export CSV (Share / Output)
* Add to report (Share / Output)

### Dialogs opened from here

* **Alert rule** (Simple input; planned). Fields: Metric; Condition; Duration; Notify who; Dropped-connection alert. Buttons: Cancel, Save.
* **Choose metrics** (Simple input; planned). Fields: Metric catalogue for this engine version; Pinned set. Buttons: Reset, Cancel, OK.

Existing dialogs and panels found in the source for this area (15): Duck DBTrend (`static/js/Dialogs/DuckDBTrendView.jsx`); Activity (`static/js/Dialogs/FirebirdActivityView.jsx`); Dashboard Editor (`static/js/Dialogs/FirebirdDashboardEditor.jsx`); Database Ranking (`static/js/Dialogs/FirebirdDatabaseRanking.jsx`); Engine Trends (`static/js/Dialogs/FirebirdEngineTrends.jsx`); Monitoring (`static/js/Dialogs/FirebirdMonitoring.jsx`); Monitoring Details (`static/js/Dialogs/FirebirdMonitoringDetails.jsx`); Profiler (`static/js/Dialogs/FirebirdProfiler.jsx`); Trend (`static/js/Dialogs/FirebirdTrendView.jsx`); My SQLMonitoring (`static/js/Dialogs/MySQLMonitoring.jsx`); My SQLTrend (`static/js/Dialogs/MySQLTrendView.jsx`); My SQLWorkload (`static/js/Dialogs/MySQLWorkload.jsx`); Monitoring (`static/js/Dialogs/PostgresqlMonitoring.jsx`); Trend (`static/js/Dialogs/PostgresqlTrendView.jsx`); Trend (`static/js/Dialogs/SQLiteTrendView.jsx`).

## <a id="data-engine-manager-security"></a>Security

Principals, roles and grants, planned and reviewed before applying.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-security.html` of the visual specification.

### Tabbed icon bar

**Security**

* Principals: New user `DM-SEC-01`, New role, Edit, Drop
* Grants: Grant, Revoke, Copy grants **[NEW]**
* Plan: Review plan, Apply

**Review**

* Report: Who has what `DM-SEC-01`, Effective permissions **[NEW]**, Compare principals **[NEW]**
* Access: Access review `PM-SYS-03`, Export **[NEW]**

**Engine**

* Engine: MariaDB descriptor `DM-SEC-02`, Embedded engines `DM-SEC-03`

### Proposed additions awaiting an owner decision (4)

* Copy grants (Security / Grants)
* Effective permissions (Review / Report)
* Compare principals (Review / Report)
* Export (Review / Access)

### Dialogs opened from here

* **New user or role** (Wizard; planned). Fields: Name; Authentication; Roles; Grants; Review plan. Buttons: Cancel, Create.
* **Grant or revoke** (Simple input; planned). Fields: Principal; Object; Privileges; With grant option. Buttons: Cancel, Add to plan.

Existing dialogs and panels found in the source for this area (5): Change Ownership (`static/js/Dialogs/ChangeOwnershipContent.jsx`); Change Password (`static/js/Dialogs/ChangePasswordContent.jsx`); Privilege Queue (`static/js/Dialogs/FirebirdPrivilegeQueue.jsx`); Master Password (`static/js/Dialogs/MasterPasswordContent.jsx`); Conflict Decisions (`static/js/Dialogs/SQLiteConflictDecisions.jsx`).

## <a id="data-engine-manager-import-and-export"></a>Import and export

Moving data and structure per engine.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-import-and-export.html` of the visual specification.

### Tabbed icon bar

**Transfer**

* Import (shared section *Import*): Import wizard `DM-OPS-02`, Map columns, Preview
* Export (shared section *Export*): Export wizard, Format, Destination
* Between: Transfer between targets `DM-OPS-02`, Through DDN

**Test data**

* Generate: Generate test data `DM-OPS-03`, Recipe, Masked copy **[NEW]**

### Proposed additions awaiting an owner decision (1)

* Masked copy (Test data / Generate)

### Dialogs opened from here

* **Import wizard** (Wizard; changes `NativeDataImport.jsx`). Fields: File; Format; Mapping; Preview; Options. Buttons: Cancel, Back, Next, Import. Reuses section: Import.
* **Generate test data** (Wizard; planned). Fields: Tables; Rules; Row counts; Seed; Preview. Buttons: Cancel, Generate.

Existing dialogs and panels found in the source for this area (19): Duck DBCopy (`static/js/Dialogs/DuckDBCopy.jsx`); Duck DBDatabase Copy (`static/js/Dialogs/DuckDBDatabaseCopy.jsx`); Duck DBTest Data (`static/js/Dialogs/DuckDBTestData.jsx`); Blob Chunk (`static/js/Dialogs/FirebirdBlobChunk.jsx`); Blob Editor (`static/js/Dialogs/FirebirdBlobEditor.jsx`); Data Import (`static/js/Dialogs/FirebirdDataImport.jsx`); Export (`static/js/Dialogs/FirebirdExport.jsx`); Test Data (`static/js/Dialogs/FirebirdTestData.jsx`); My SQLData Import (`static/js/Dialogs/MySQLDataImport.jsx`); My SQLTest Data (`static/js/Dialogs/MySQLTestData.jsx`); Native Data Import (`static/js/Dialogs/NativeDataImport.jsx`); Native Test Data Recipe (`static/js/Dialogs/NativeTestDataRecipeView.jsx`); Binary Chunk (`static/js/Dialogs/PostgresqlBinaryChunk.jsx`); Large Object Files (`static/js/Dialogs/PostgresqlLargeObjectFiles.jsx`); Test Data (`static/js/Dialogs/PostgresqlTestData.jsx`); Provider Array Input (`static/js/Dialogs/ProviderArrayInput.jsx`); Capture Exports (`static/js/Dialogs/SQLiteCaptureExports.jsx`); Native Arrays (`static/js/Dialogs/SQLiteNativeArrays.jsx`); Native Upload (`static/js/Dialogs/SQLiteNativeUpload.jsx`).

## <a id="data-engine-manager-inspector-and-search"></a>Inspector and search

Right-drawer inspector and object search.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-inspector-and-search.html` of the visual specification.

### Tabbed icon bar

**Inspect**

* Sections: Overview `DM-INSP-01`, Structure, Permissions, DDL, Dependencies, History
* Filter: Section filter, Find in inspector **[NEW]**

**Search**

* Search: Search objects `DM-TREE-04`, By kind, By name
* Tree: Tag filter `DM-TREE-03`, Refresh branch, Load more

### Proposed additions awaiting an owner decision (1)

* Find in inspector (Inspect / Filter)

### Dialogs opened from here

* **Search objects** (Simple input; changes `MetadataSearch.jsx`). Fields: Text; Kind; Connection; Results list. Buttons: Close. Reuses section: Find.

Existing dialogs and panels found in the source for this area (2): Metadata Search (`static/js/Dialogs/MetadataSearch.jsx`); My SQLContent Search (`static/js/Dialogs/MySQLContentSearch.jsx`).

## <a id="data-engine-manager-engine-tools"></a>Engine tools

Tools specific to one kind of object: BLOB editor, spatial viewer, key-value browser.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-engine-tools.html` of the visual specification.

### Tabbed icon bar

**Tool**

* Open: Open tool `DM-VIEW-07`, Open in new tab **[NEW]**, Detach **[NEW]**
* Edit: Apply, Revert, Undo **[NEW]**

**BLOB**

* Content: Load from file `DM-VIEW-07`, Save to file, Clear, Hex view **[NEW]**, Text view **[NEW]**, Image view **[NEW]**

**Spatial**

* Map: Zoom, Layers **[NEW]**, Measure **[NEW]**, Coordinate system **[NEW]**
* Data: Show on map `DM-VIEW-07`, Export geometry **[NEW]**

**Key-value**

* Browse: Keys, Filter keys **[NEW]**, Expire **[NEW]**
* Edit: Add key **[NEW]**, Delete key **[NEW]**

### Proposed additions awaiting an owner decision (14)

* Open in new tab (Tool / Open)
* Detach (Tool / Open)
* Undo (Tool / Edit)
* Hex view (BLOB / Content)
* Text view (BLOB / Content)
* Image view (BLOB / Content)
* Layers (Spatial / Map)
* Measure (Spatial / Map)
* Coordinate system (Spatial / Map)
* Export geometry (Spatial / Data)
* Filter keys (Key-value / Browse)
* Expire (Key-value / Browse)
* Add key (Key-value / Edit)
* Delete key (Key-value / Edit)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="data-engine-manager-version-currency"></a>Version currency

Which engine versions are in use against the vendor support dates.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-version-currency.html` of the visual specification.

### Tabbed icon bar

**Currency**

* Estate: Refresh `DM-VER-01`, Filter by engine **[NEW]**, Filter by environment **[NEW]**
* Dates: Set support dates `DM-VER-01`, Import vendor dates **[NEW]**
* Plan: Upgrade plan **[NEW]**, Send to Project Manager **[NEW]**

**Report**

* Export (shared section *Export*): Export PDF **[NEW]**, Export CSV **[NEW]**, Print **[NEW]**
* Schedule (shared section *Schedule*): Schedule **[NEW]**, Remind **[NEW]**

### Proposed additions awaiting an owner decision (10)

* Filter by engine (Currency / Estate)
* Filter by environment (Currency / Estate)
* Import vendor dates (Currency / Dates)
* Upgrade plan (Currency / Plan)
* Send to Project Manager (Currency / Plan)
* Export PDF (Report / Export)
* Export CSV (Report / Export)
* Print (Report / Export)
* Schedule (Report / Schedule)
* Remind (Report / Schedule)

### Dialogs opened from here

* **Set support dates** (Simple input; planned). Fields: Engine; Version; Vendor end of support. Buttons: Cancel, Save.

## <a id="data-engine-manager-environments"></a>Environments

The development, staging and production path and its safeguards.

Window: icon bar above; Data Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-data-engine-manager-environments.html` of the visual specification.

### Tabbed icon bar

**Environments**

* Path: Set path `DM-ENV-01`, Tag connection, Order
* Rules: Safeguards `DM-ENV-01`, Approvals **[NEW]**, Windows **[NEW]**
* Check (shared section *Check*): Compare environments **[NEW]**, Drift summary **[NEW]**

### Proposed additions awaiting an owner decision (4)

* Approvals (Environments / Rules)
* Windows (Environments / Rules)
* Compare environments (Environments / Check)
* Drift summary (Environments / Check)

### Dialogs opened from here

* **Environment safeguards** (Simple input; planned). Fields: Environment; Approvals required; Windows; Typed confirmation. Buttons: Cancel, Save.

## Requirement traceability

43 of 64 requirement ids in `docs/DATA_ENGINE_MANAGER.md` are attached to a control above.

Requirement ids with no control yet. Each needs a control or a note that no bar control applies:

* `DM-CONN-02` Several database targets per endpoint; attach, activate, update, disconnect, delete
* `DM-CONN-06` A connection is one engine instance as the engine itself defines it. Firebird: one per database. MySQL and MariaDB: one per host and port, r
* `DM-CONN-07` A dropped connection raises an attention item
* `DM-TREE-01` Connectors, servers, databases, schemas, object groups, lazy loading, retry of an empty branch
* `DM-TREE-02` Connector visibility per user
* `DM-TREE-05` Drawer named for the module
* `DM-MENU-01` Context menu built from the node's declared actions, in 15 fixed categories, with only whitelisted handlers
* `DM-MENU-05` PostgreSQL utilities (backup, restore, import/export, psql, grant wizard, search, maintenance, debugger, schema diff)
* `DM-MENU-06` Equivalent utilities for the other five engines
* `DM-EDIT-02` Tier 2 and 3 operation dialogs: plan, confirm, receipt, execution host, output
* `DM-EDIT-05` Every operation complete (not draft) for the six engines
* `DM-VIEW-03` Row identity rules (primary key, database key, editable view, insert-only, read-only)
* `DM-SQL-08` Choosing Run switches a single-panel layout to the results; a split layout stays split
* `DM-INSP-02` Status line with activity and state
* `DM-INSP-03` Tabbed icon bar for the module, installed and removed with focus
* `DM-MON-03` Collectors on their own connections, independent of viewers
* `DM-MON-04` Persistent history
* `DM-MON-05` A viewer for every engine's dashboard
* `DM-OPS-05` Native operation record: events, evidence, idempotency keys, provider audit
* `DM-SEC-04` Provider permissions per action, checked before dispatch
* `DM-ADM-04` The set of operations each engine offers is declared in its descriptor; an operation an engine cannot do is not offered

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `DM-ADM-01` | Server administration / Server / Locks |
| `DM-ADM-02` | Server administration / Server / End session |
| `DM-ADM-03` | Server administration / Server / Server status |
| `DM-CONN-01` | Connections / Connections / New connection |
| `DM-CONN-03` | Connections / Connections / Verify |
| `DM-CONN-04` | Connections / Settings / Saved login; Connections / Settings / Connect as another user |
| `DM-CONN-05` | Connections / Settings / Routes and failover |
| `DM-CONN-08` | Connections / Connections / Favourite; Connections / Exchange / Recent |
| `DM-D16` | Dashboard / Metrics / Dropped connection |
| `DM-EDIT-01` | Object editor / Edit / Apply |
| `DM-EDIT-03` | Object editor / Design / Native diff |
| `DM-EDIT-04` | Object editor / Design / Bulk plan; Object editor / Design / Apply all |
| `DM-ENV-01` | Environments / Environments / Set path; Environments / Environments / Safeguards |
| `DM-INSP-01` | Inspector and search / Inspect / Overview |
| `DM-MENU-02` | Object editor / Create / New table |
| `DM-MENU-03` | Object editor / Edit / Where used; Object editor / Document / Dependencies |
| `DM-MENU-04` | Object editor / Document / Diagram |
| `DM-MON-01` | Dashboard / Dashboard / Last hour; Dashboard / Dashboard / Statistics |
| `DM-MON-02` | Dashboard / Metrics / Choose metrics |
| `DM-MON-06` | Dashboard / Metrics / Alert rule |
| `DM-MON-07` | Dashboard / Share / User dashboard tile |
| `DM-OPS-01` | Backup and restore / Backup / Back up |
| `DM-OPS-02` | Import and export / Transfer / Import wizard; Import and export / Transfer / Transfer between targets |
| `DM-OPS-03` | Import and export / Test data / Generate test data |
| `DM-OPS-04` | Server administration / Maintain / Analyze |
| `DM-OPS-06` | Backup and restore / Record / Record restore drill; Backup and restore / Record / Backup result |
| `DM-SEC-01` | Security / Security / New user; Security / Review / Who has what |
| `DM-SEC-02` | Security / Engine / MariaDB descriptor |
| `DM-SEC-03` | Security / Engine / Embedded engines |
| `DM-SQL-01` | SQL editor / Run / Run statement; SQL editor / Run / Explain; SQL editor / Edit / Format SQL |
| `DM-SQL-02` | SQL editor / Run / Isolation; SQL editor / Edit / Parameters |
| `DM-SQL-03` | SQL editor / Results / Result sets |
| `DM-SQL-04` | SQL editor / Edit / Snippets; SQL editor / Library / History |
| `DM-SQL-05` | SQL editor / Library / Visual builder |
| `DM-SQL-06` | SQL editor / Library / SQL notebook |
| `DM-SQL-07` | SQL editor / Edit / Completion |
| `DM-TREE-03` | Inspector and search / Search / Tag filter |
| `DM-TREE-04` | Inspector and search / Search / Search objects |
| `DM-VER-01` | Version currency / Currency / Refresh; Version currency / Currency / Set support dates |
| `DM-VIEW-01` | Data viewer / Find / Fetch limit; Data viewer / Find / Filter builder |
| `DM-VIEW-02` | Data viewer / Data / Revert; Data viewer / Data / Staged changes |
| `DM-VIEW-04` | Data viewer / Data / Auto-commit |
| `DM-VIEW-05` | Data viewer / View / Grid |
| `DM-VIEW-06` | Data viewer / Transfer / Export CSV; Data viewer / Transfer / Import |
| `DM-VIEW-07` | Data viewer / View / BLOB editor; Data viewer / View / Spatial view; Engine tools / Tool / Open tool; Engine tools / BLOB / Load from file; Engine tools / Spatial / Show on map |
| `PM-SYS-03` | Security / Review / Access review |
