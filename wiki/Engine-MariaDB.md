# MariaDB in ScratchRobin Alpha 0.4

MariaDB is a popular free database, often used for websites and business applications. ScratchRobin lets you connect to a MariaDB server, browse what is inside it, edit data and structures, watch its health and manage its users. Many of the screens and the checks behind them are built and have automated tests. Some tasks still lean on an outside vendor tool, and a number of the live checks have not been repeated recently, so those are listed under "In progress" rather than claimed as working.

**Versions:** MariaDB 12.2.2 is the reference version, and the one most testing used. The oldest version ScratchRobin accepts is 10.11. Versions 11.4, 11.8, 12.3 and 13.x are also accepted. For 10.11, 11.4, 11.8 and 12.3 only identifying the server and listing its objects was tried live. Versions 12.0 to 12.2 are accepted under an owner exception until 28 May 2027. Version 10.6 and older are refused because the MariaDB project no longer supports them.

## At a glance (recounted 13 Dec 2026)

| Item | Count |
| --- | --- |
| Kinds of object shown in the browser tree (tables, users, logs and so on) | 37, sorted into 12 groups |
| Operations the app declares for MariaDB (create, change, back up and so on) | 94 |
| Editor forms | 32 |
| Tool entries in menus | 29 |
| MariaDB test files | 56 (about 390 individual tests) |

A count of 94 operations means they are built and described in the app. It does not mean each one was run against a live server this month (see "In progress").

**Status legend:** Implemented = built, in the app, tests exist. In progress = built or partly built but depends on an outside tool or is not yet proven live. Planned = not yet built, intended. Not planned = deliberately out, with reason.

## What you can do today (Implemented)

### Connect and browse

- Register a MariaDB server, check that it connects, and attach several databases to one connection.
- Choose stored or prompted passwords, and list backup addresses to try in order.
- See which connections are open, mark favourites, and get a notice when a connection drops.
- Browse the server as a tree: databases, tables, views, sequences, routines, packages, events, users, roles, plugins, logs, locks, sessions and settings.
- Look at a read-only server status block with version, uptime, thread counts, connection limits and character set.
- See who is connected, which sessions are blocking others, and which locks are held.
- Read the binary logs, slow query log and general log without changing anything.

![The right-click menu on the "customers" table in the object tree, with Edit, Drop, Browse data, To Diagram and several submenus, beside the table's dashboard.](images/60-mariadb-table-menu.png)

*Look at the menu: every action for a table is grouped under a few headings such as Maintenance and Security and authorization.*

### Browse and edit data

- Open a table's rows in a grid, with sorting, filtering and paging.
- Edit rows, with a clear count of staged changes and a visible "autocommit off" status.
- Export rows in several formats, and see values exactly as the database holds them.

![The data grid for the "customers" table showing three rows, with a toolbar for records, transactions, clipboard and sorting.](images/61-mariadb-browse-data.png)

*Look at the grid and the status line at the bottom: it shows the server, the table, that rows are editable, and "Row 1/3".*

### Design and change objects

- Create, change and drop tables, columns, constraints, indexes, views, sequences, triggers, procedures, functions, events, databases, users, roles, plugins and replication channels.
- Preview the exact SQL before applying any change, using the "Preview SQL" button.
- Replace a view, procedure, function or trigger with a new definition, after confirming its name.
- Hide an index from the query planner, or rename it.
- Manage MariaDB packages (a way to group routines), keeping the declaration and body separate.
- Split a table into partitions, add or merge partitions, and run checks and repairs on one partition.
- Use MariaDB's built-in history keeping for tables (system versioning) and time-period columns.
- Create and change sequences, with a confirmation step before a restart.

![The "Edit table - customers" form with the table name, database and comment, plus Cancel, Preview SQL and Apply buttons.](images/63-mariadb-table-editor.png)

*Look at the buttons at the bottom right: you can preview the SQL before you apply anything.*

### Maintenance

- Analyze, check, optimize, repair and checksum tables from the table or database menu.
- Flush tables or the server, and reset the query cache.
- Manage named index caches, and look at engine diagnostics.
- Resolve unfinished two-step (XA) transactions: inspect, commit or roll back.
- End a running query or a connection, with a confirmation step.
- Change a global server setting, but only those MariaDB allows to be changed.

![The table menu with the Maintenance submenu open, listing Add Partitions, Coalesce Partitions, Convert From Table, Partition By, Remove Partitioning, Flush table, Delete system-versioning history and rotate history.](images/62-mariadb-maintenance-menu.png)

*Look at the Maintenance submenu: it lists the table-level maintenance actions this version of MariaDB supports.*

### Back up and restore

- Back up one database to a file and restore it, using ScratchRobin's own code rather than the vendor dump program.
- Read, copy and replay MariaDB's binary logs (the running record of changes) using ScratchRobin's own reader.
- Run the "backup stage" and table backup lock steps, and purge, rotate or reset binary logs, all as reviewed operations.

### Security and users

- List accounts and roles separately, and see role membership.
- Grant and revoke privileges and roles at server, database, table, function and procedure level.
- Open the tools from the server menu ("Manage Users & Roles"), the database menu and a table's Security tab.

### Monitoring

- See server and database dashboards with 43 tracked measurements for 12.2.2.
- Collect measurements on separate connections, so collection does not depend on a screen being open.
- Keep a history of collected samples in a local file, and set alerts on seven MariaDB values.
- Set a monitoring policy and open the dashboard designer.

### SQL editor

- Write SQL with suggestions for tables, columns, data types, functions and server settings.
- Check SQL for mistakes using the server itself, without running it.
- Run and cancel queries, see the plan of a running query, and set session options.
- Keep a history of what you ran, use notebooks, and build queries visually, including recursive and window queries.
- The visual builder greys out choices MariaDB cannot do, and says why.

### Import, export and schema comparison

- Import data from delimited or SQL files, and export definitions as SQL.
- Generate test data from recipes.
- Capture a database's structure to a diagram file, compare three versions, and apply the chosen differences with a receipt.
- Start a design, a cube, a screen mock-up or an Analytics data source from a table's right-click menu.
- Import a live MariaDB database into the entity-relationship (ERD) designer. This was checked by running the reader directly against MariaDB 12.2, not through the app screens.

### Replication

- Create, change, start, stop and reset replication channels, and start or stop all of them.

## In progress

- **Backup of the whole server files (physical backup), preparing and recovering from it:** built and unit tested, but it uses the vendor program `mariadb-backup`, and no full real-world run (backup, recover, switch over) has been found.
- **Server upgrade and host service control:** built, but it uses the vendor `mariadb-upgrade` step and no live run has been found.
- **Galera cluster tools (membership, safe start, joining):** built and tested against a stand-in only. There is no real Galera cluster in the test setup.
- **Offline repair tools (aria_chk, myisamchk and similar):** these run vendor programs on the server machine. No live run was found.
- **Converting a table to or from a partition, and exchanging partitions:** the plan is checked, but applying it failed on the 10.11 test server because it needs newer MariaDB syntax. It needs a 12.x test run.
- **Pre-upgrade table check:** the test needs the exact 12.2.2 tool, and the test machine has 10.11 tools, so the test skips.
- **Live proof for the 94 operations:** on 19 December 2026 the 56 MariaDB test files ran against a live MariaDB 12.2.2 server: 565 passed, 1 failed and 1 was skipped (the failure is fixed, see below). The earlier 13 December skips (the special connection component was not built on the test machine) no longer occurred. The one failure was a proof-record check: the dialect contract and the metrics contract pinned different checksums for the same receipt file, because the metrics pin was missed when the receipts were regenerated on 18 December. It is fixed: the metrics contract now pins the current receipt, the five current receipts are kept beside the contracts, and the proof test passes. Nothing was run on 10.11 in this pass.
- **Tests that need a dedicated test server:** the shutdown test is still skipped because it needs a disposable server whose exit can be observed independently. The 19 December run did not skip the index-cache, XA, sequence, session-blocking or diagnostics tests.
- **Users and roles:** a click-through in a browser was done on 11 December 2026, but the live automated tests did not run on 13 December. Column-level and package-level grants and a Membership tab are not built yet.
- **Dashboards:** the dashboard menu entries and routing are in place, but the dashboard viewer was not run live for MariaDB.
- **Search objects:** declared for MariaDB, not run live.
- **Transfer between databases through a diagram file:** the back end is built, but a MariaDB live run is not recorded.
- **Backup records:** the record keeping is built, but only a SQLite backup has been shown end to end, not MariaDB.
- **Logical backup, one follow-up:** `test_threads_and_fallback` passed in the 19 December run. The backup with a stored password was not run separately.
- **History in ScratchBird:** the connection is wired, but its testing is deliberately on hold. The local file history is the default.
- **MariaDB 13.0 and 13.1:** accepted, but their end-of-support dates rest on one reading of the vendor page. 13.0 ends on 31 December 2026.
- **Windows and macOS:** not checked here. Those teams provide their own evidence.

## Planned

- Full backup chains: physical, incremental and point-in-time recovery, with independent checking of restored data and a production switch-over.
- Scheduled cleanup of binary-log archives that is aware of recovery chains.
- Failover, repair and upgrade of servers in a group.
- Wider support for procedure and Oracle-style package features, plugins and installed engines.
- "Test restore" for MariaDB: restore into a scratch database and compare.
- Column and package level grants, and a Membership tab on the account form.
- A "support ending" notice on the home screen for database versions.
- A read-only pre-upgrade check and post-upgrade verification.
- A dedicated MariaDB driver pack and small native executables.
- A backup run with a password-bearing account and the rebuilt connection component.

## Not planned for Alpha 0.4

- **MariaDB Enterprise (closed-source) features:** after beta. They are not imitated inside ScratchRobin. No specific Enterprise item has been identified yet.
- **MySQL-only features (MySQL components, JavaScript libraries, MySQL Shell, resource groups):** MariaDB does not have them, so they are not shown.
- **User-defined types and domains:** MariaDB has no such object.
- **Replacing `mariadb-backup` and `mariadb-upgrade` natively:** these ship with each MariaDB release and cannot be rebuilt from public documents.
- **Bundling vendor command-line tools:** ScratchRobin does not ship them. Users who need them install them from the vendor.
- **Dumping system-versioned history or "as of" data:** refused rather than silently ignored.
- **Several databases in one backup file:** one database per file by design.
- **Whole-server backup with accounts:** not part of the current goal.
- **Replaying a few rare log events** (statement-style data loads, incidents, XA prepare, compressed events): the reader stops and reports the position.
- **Binary log sign-in using the ed25519 plugin:** refused at connect.
- **MariaDB 10.6 and older:** no longer supported by the MariaDB project.
- **SQL MariaDB lacks** (FULL OUTER JOIN, CUBE, GROUPING SETS, LATERAL and others): shown as unavailable in the visual builder.
- **Row and column security in Analytics:** waits for ScratchBird's SQL.
- **Several people editing a design at the same time:** not provided.

## Known issues we have found

- The demo MariaDB database still holds leftover test tables (`sr_t_*`) and users (`sr_user_*`), which appear in the screenshots (finding 100).
- MariaDB databases are not listed under a registered server. Each has to be added with "Register existing database" first (finding 61).
- The registration form insists on a typed password, even for a test account that has none (finding 59).
- In the data grid, the first selected cell is left-aligned while the others are right-aligned. Cosmetic (finding 105).
- Older documents give different counts of declared tasks (88, 90 and 94). The app's own files say 94 operations, 37 kinds and 29 tools.
- A data viewer fault, where a table could open another server's data, was fixed on 13 December 2026. Opening data was then confirmed in the running demo for MariaDB (finding 96).

---

Documentation last reviewed: 13 December 2026, from the source code and the running demo; see the [engine matrix](Engine-Status-Matrix). Test results were updated on 19 December 2026; the rest was last reviewed on 13 December.
