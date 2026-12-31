## <a id="data-engine-manager-command-line"></a>Command line

Typing statements at a prompt, and the shells that belong to one engine.

List from: the accepted bar for this screen (Command Line / Native Shells), the program's own commands and the written description of the psql terminal (docs/en_US/psql_tool.rst).

### Tabbed icon bar

**Terminal**

* Connection: Choose the connection
* Run: Execute a statement, Execute a script, Cancel, Explain plan, Clear the console
* Transaction: Commit, Rollback, Commit automatically
* File: Open a script, Save the output, Earlier statements
* Edit: Copy the output

**Native shells**

* Open: PostgreSQL terminal from the database menu, PostgreSQL terminal from the Command Line, PostgreSQL terminal for a server that is not saved, Firebird ISQL, SQLite shell commands, DuckDB commands and scripts
* PostgreSQL terminal: Run statements and transactions, Describe tables and other objects, Choose the layout of results, Read and write files, Copy and paste

## <a id="data-engine-manager-data-quality"></a>Data quality

Rules that check whether data is complete and correct, their runs, and the evidence they leave.

List from: the written specification of the Data Quality screens and their command list.

### Tabbed icon bar

**Rules**

* Rules: Add rule, Edit rule, Remove rule, Search rules, Test rule
* Scope: Choose data to check, Limit to a partition or filter, Set sampling
* Rule set: Save to project, Link data contract, Import Great Expectations suite, Export Great Expectations suite

**Runs**

* Run: Run rule set, Cancel run, Run on a schedule, Act on failures
* Results: Quality overview, Rule results, Failed rows, Export results, Export failed rows
* History: Run history, Trend charts, Capture baseline, Compare with baseline
* Profile: Run profile, Accept suggested rules

## <a id="data-engine-manager-debugger"></a>Debugger

Running a stored function or procedure one step at a time, to see what it does.

List from: the written description of the debugger (docs/en_US/debugger.rst).

### Tabbed icon bar

**Debugger**

* Start: Debug a function or procedure, Wait for another session to call it
* Run: Continue or start again, Step into, Step over, Stop
* Breakpoints: Set or remove a breakpoint, Clear all breakpoints
* Values: See and change the parameters, See and change the local variables
* Results: Messages, Result, Call stack
* Keys: Run the debugger from the keyboard

### Dialogs opened from here

* **Debug with parameters** (Input form; existing; -.). Fields: Name and type of each parameter; Value; Set to NULL; Value is an expression; Use the default value; Values of the last run are filled in. Buttons: Cancel, Clear all, Debug.

## <a id="data-engine-manager-discovery"></a>Discovery

Finding data by name or meaning, and keeping the business terms, products and trust marks that describe it.

List from: the written specification of the Discovery module, its screens, forms and command list.

### Tabbed icon bar

**Discover**

* Search: Search data, Advanced search, Save search, Give search feedback, Explain ranking
* Results: Related data, Safe preview, Open in SQL Editor, Open in Analytics, Ask AI

**Knowledge**

* Detail: Data 360 page, Field 360 page, Profile statistics
* Business terms: Create or edit term, Map term to data, Manage domains
* Metrics: Create or edit metric, Certify metric
* Data products: Browse marketplace, Create or edit product, Change product members

**Trust**

* Certification: Request certification, Review certification, Revoke certification
* Access: Review access requests, Provision or revoke access
* Curation: Curation queue, Review duplicates, Review suggested metadata, Test visibility

**Administration**

* Index: Refresh source, Reconcile and publish index, Index health
* Ranking: Test ranking change, Publish ranking profile
* Usage: Search analytics, Usage and popularity, Zero-result searches, Export analytics

### Dialogs opened from here

* **Request data access** (Simple input; planned; -.). Fields: Target; Requested access; Business reason; Duration. Buttons: Cancel, Submit request.
* **Collection** (Simple input; planned; -.). Fields: Name and scope; Items. Buttons: Cancel, Save.
* **Owner and steward** (Simple input; planned; -.). Fields: Owners; Stewards. Buttons: Cancel, Save.
* **Index source** (Settings; planned; -.). Fields: Source and scope; Schedule. Buttons: Cancel, Test, Save.
* **External catalog source** (Wizard; planned; -.). Fields: Connection; What to import; Mapping. Buttons: Cancel, Test, Create source.
* **Index backend** (Settings; planned; -.). Fields: Backend and connection; Search features. Buttons: Cancel, Test, Save.
* **Semantic index** (Settings; planned; -.). Fields: Embedding model; Content to include; Maximum classification. Buttons: Cancel, Test, Save.
* **Ranking profile** (Settings; planned; -.). Fields: Weights; Boosts and penalties. Buttons: Cancel, Save draft.
* **Synonyms** (Settings; planned; -.). Fields: Synonym sets; Language. Buttons: Cancel, Save.
* **Certification criteria** (Settings; planned; -.). Fields: Required checks; Default period. Buttons: Cancel, Save.
* **Discovery policies** (Settings; planned; -.). Fields: Preview and profiling; Usage and popularity privacy; Recommendations. Buttons: Cancel, Save.

## <a id="data-engine-manager-ml-and-vector"></a>ML and vector

Vector data, vector search, embeddings and the models that produce them.

List from: the written specification of the ML and Vector screens and their command list.

### Tabbed icon bar

**Vector**

* Explore: Browse collections and vector fields
* Index: Create index plan, Validate index plan, Build index
* Search: Run vector search, Filter and limit results, Explain search
* Embedding: Create embedding pipeline, Run embedding

**Models**

* Registry: Register model, Import model, Tag version, Set alias, Show lineage
* Evaluation: Run evaluation, Compare benchmarks
* Deployment: Endpoints and status
* Project: Save to project

## <a id="data-engine-manager-engine-panels"></a>Engine panels

The screens that serve one database engine's own features, such as its physical backups, replication, host administration and diagnostics.

List from: the program's own panels for the six engines and the tools their menus declare, leaving out jobs that another work area already covers.

### Tabbed icon bar

**PostgreSQL**

* Backup and recovery: Physical backup and verification, WAL archive capture, Restore and cutover, Archive holds and retention
* Replication: Replication slots, Temporary slots, Logical change capture, Standby and failover, Snapshot export and table copy
* Data tools: Large object files, Notifications
* Runtime and host: Configuration files, Server control operations, Host utilities
* Diagnostics: Statement statistics, Server catalog
* Storage: Database catalog and schema changes

**MySQL**

* Backup and recovery: Physical backups, Physical backup schedule and retention, Recovery cutover, Binary log archives, Continuous binary log collection, Archive retention and protection, Recovery chains, Binary log replay, Instance backups, Instance restores, Local and remote clone
* Replication: Replica sets and clusters, Routers
* Data tools: Content search, Data comparison, Controlled table change
* Runtime and host: Database host, Test instances, Host utilities
* Diagnostics: Workload analysis, Removal of server binary logs, Server catalog and change plan, Query attributes
* Storage: Database catalog and schema changes

**MariaDB**

* Backup and recovery: Physical backups and recovery, Backup stages, Archive retention and holds
* Replication: Galera cluster
* Runtime and host: Host configuration and service, Server upgrade, Host utilities, Session variables and flags
* Storage: Database catalog and schema changes

**SQLite**

* Backup and recovery: File recovery, SQL script dump and import
* Data tools: Resumable bulk update and vacuum, Change capture and changesets, Row change observation, Native arrays, Session full-text search
* Diagnostics: Incremental integrity check, Index advisor, Command shell inspection
* Runtime and host: Connection tuning, Load extensions
* Storage: Session schema changes, Database catalog and schema changes

**DuckDB**

* Backup and recovery: Snapshots and recovery drill, SQL script dump and reload
* Storage: Storage format and migration, Session schema changes, Database catalog and schema changes, Catalog of all registered files
* Data tools: Attach databases, Copy a database, File copy
* Runtime and host: Extensions, Secrets, Runtime settings
* Diagnostics: Command runner, Operation receipts

**Firebird**

* Diagnostics: Trace, Lock table report, Event monitor, Statement profiler, Catalog of registered databases
* Monitoring: Collection settings, Dashboard layout
* Runtime and host: Host configuration files, Plug-ins and external modules, Runtime and version migration, Docker deployment, External ISQL, External connection pool, Copy or move a registration, Decimal error traps
* Replication: Database replication
* Storage: Database encryption, Database catalog and schema changes
* Backup and recovery: Recovery of transactions across databases
* Data tools: Object code templates, Queue of privilege changes, Reader for large results
