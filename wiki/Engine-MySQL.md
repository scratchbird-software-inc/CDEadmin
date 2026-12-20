# MySQL in ScratchRobin Alpha 0.4

MySQL is one of the most widely used databases in the world. ScratchRobin lets you browse a MySQL server, look at and edit its tables, design and change objects, run SQL, watch the server, and manage users. It does this in the same screens it uses for the other databases.

**Versions supported:** MySQL 8.4 LTS and 9.7 LTS. Version 9.7 is the reference version the screens and SQL help are built for. MySQL 8.0 and 9.0 to 9.6 are refused, because the MySQL project no longer supports them.

## At a glance (recounted 13 Dec 2026)

| Item | Count |
| --- | --- |
| Kinds of object shown in the tree (tables, views, users and so on) | 37 |
| Groups in the tree | 16 |
| Operations (things you can do to an object) listed for MySQL | 123 |
| Editing forms | 29 |
| Tools (menu entries that open a larger screen) | 41 |

Two cautions on these numbers. First, the 123 operations include two column-masking operations that are not usable (see "In progress"), so treat 123 as slightly high. Second, these are counts of what is built, not of what has been proven against a live server.

**Status legend:** Implemented = built, in the app, tests exist. In progress = built or partly built but depends on an outside tool or is not yet proven live. Planned = not yet built, intended. Not planned = deliberately out, with reason.

## What you can do today (Implemented)

"Implemented" means the feature is built and has tests. It does not mean every test passed on every run. See "Known issues" for the test results from 19 December.

### Connect and browse

- Register a MySQL server, check that it connects, and keep separate sessions on separate databases.
- Use saved or prompted passwords, including accounts with no password.
- Browse a tree of 37 kinds of object, including databases, tables with their columns, indexes, constraints and partitions, views, routines, triggers, events, users, roles, replication and storage.
- Look at character sets, collations and storage engines as read-only lists.
- Search for objects by name, kind, comment or definition.

![The server dashboard for a MySQL server with the object tree on the left](images/55-mysql-server-dashboard.png)

*The server dashboard: look at the tiles for version, tables, uptime and connections, and at the tree of MySQL objects on the left.*

![The right-click menu for a table](images/56-mysql-table-menu.png)

*The right-click menu for a table: it offers Edit, Drop, Browse data, To Diagram, Maintenance, Security and more.*

### Browse and edit data

- Open a table's rows in the data viewer, page through them, edit them and export them.
- See exact values, large text and binary values, and geometry (map-style data) as stored.
- Import data and export it as SQL.
- Inspect map and location data, with a bounded map view.
- Search for a value across the tables of a database.
- Compare the full contents of a table on two servers to find differences.

![The data viewer showing three rows of a customers table](images/57-mysql-browse-data.png)

*The data viewer: look at the grid of customer rows and the status bar showing that the table is editable.*

### Design and change objects

- Create, change and drop databases, tables, indexes, views, triggers, routines and scheduled events.
- Use one editing form per kind of object, with a "Preview SQL" button that shows the exact change before you apply it.
- Change table options, constraints and partitions with typed controls rather than free text.
- Run partition operations such as add, coalesce, reorganise, exchange and truncate.
- Manage MySQL document collections (a feature that stores JSON-like documents).
- Manage the MyISAM key cache and list, commit or roll back prepared XA (two-phase) transactions.

![The table editor showing the General tab of a table called customers](images/59-mysql-table-editor.png)

*The table editor: look at the General tab and the "Preview SQL" and "Apply" buttons at the bottom right.*

### SQL editor

- Get completion suggestions and a syntax check written for MySQL 9.7, with warnings.
- Use the visual SQL builder. It offers only what MySQL supports (for example common table expressions, window functions and ROLLUP) and says why something is missing.
- Keep a saved history of queries and use notebooks with SQL cells.

### Maintenance

- Analyse, check, optimise, repair and checksum tables, flush, purge or reset logs, and run online schema changes.
- Run these from the Maintenance sub-menu on a table or database, with a review step.
- Use server-level operations such as page tracking, rewrite rules, key rotation and certificate reload.

![The Maintenance sub-menu of a table](images/58-mysql-maintenance-menu.png)

*The Maintenance sub-menu: look at the list of table actions such as Add partitions, Change partitioning and Flush table.*

### Backup and restore

- Back up one database to a plain SQL script with checksums, verify the backup, and restore it.
- Archive the server's binary logs (its change journal), receive them continuously, and replay them to a target.
- Make a local physical copy of a server using MySQL's built-in CLONE feature.

### Security and users

- See all accounts in one list, create roles, and grant or revoke privileges at server, database, table, column and routine level.
- Grant and revoke roles and set default roles.
- Check the type and length of a user's encryption key. The key itself is never shown or exported, by design.

### Monitoring

- Open a display-only dashboard for a server or database.
- Choose what to collect in the background, independent of any open window.
- Set alert rules (11 built-in rules) with silences and email delivery.
- Analyse the slowest and busiest queries, and see which session is blocking another.
- See the server status, list sessions, and cancel a query or end a connection after review.

### Server and replication

- Set, persist and reset server variables, and shut down or restart the server.
- Manage replication channels, filters and failover sources.
- Manage Group Replication (a way to run several servers as one group) and view or manage cluster layouts.
- Install, set up and upgrade a MySQL service on a Linux machine, and manage local test sandboxes.

### Design tools

- Capture a database's structure into a diagram, and start an ERD (entity-relationship diagram), cube or screen design from a table.
- Round-trip structure through the diagram format.

## In progress

- **Instance (whole server) backup and restore.** It works through MySQL Shell, an outside vendor tool. It stays in progress until ScratchRobin replaces it with its own code. A native replacement is only proposed, not scheduled.
- **Binary-log replay through MySQL Shell.** Also depends on that outside tool.
- **Physical backups.** They use Percona XtraBackup, an outside tool that must be installed on the machine doing the backup. The built-in CLONE feature is the native route.
- **Online table copy.** It uses the outside Percona Toolkit, so it is in progress.
- **Column masking (hiding column values).** Two operations exist, but MySQL's masking component is in the closed-source Enterprise edition, so nothing usable exists yet. Work continues here; see "Not planned" for the Enterprise part.
- **Library objects (JavaScript).** You can create, comment and drop the declaration. Running the JavaScript is not available.
- **Materialized views.** They appear in the tree with their definitions. MySQL's community edition does not create them itself.
- **Binary-log reader limits.** Tagged GTIDs, some statement-format loads, incidents, XA and compressed events are refused.
- **Backup against a live server.** The provider flow is tested with a simulated connection. Several live cases have not been run, such as password-protected accounts and unusual character sets.
- **Test restore (practice restore).** Built for other databases, not yet for MySQL.
- **SQL formatter and grammar checking.** The completion and syntax check are built. We are unsure whether the formatter and some grammar gaps are fully fixed.
- **Monitoring proof.** Dashboards are tested for wiring, not run live. Saving history to ScratchBird is deferred.
- **Remaining checks.** The final list of MySQL workflows has not all been reconciled and closed. Windows and macOS testing, and sign-off of the screen layouts, belong to other teams and are not recorded.
- **Server-lifecycle, topology, and Router features** were qualified on Linux only, from the project's documents. We did not re-run them.

## Planned

- Native whole-server dumps (all schemas and accounts) to replace MySQL Shell.
- Native decoding of row values in binary logs, for a row viewer.
- Tagged-GTID support in the binary-log reader, once MySQL publishes the layout.
- Practice restore for MySQL.
- Windows and macOS testing (owned by the platform teams).
- Saved-history testing against ScratchBird, when that work resumes.

## Not planned for Alpha 0.4

- **Dynamic data-masking policies:** needs the closed-source MySQL Enterprise component. Post-beta.
- **JavaScript stored programs (MLE) running and checking:** closed-source Enterprise component. Post-beta.
- **Table and index attributes for closed storage engines:** no open-source engine supports them. Post-beta.
- **Raw encryption-key export:** deliberately limited to type and length for safety.
- **Sequences and user-defined types:** MySQL does not have them.
- **SQL builder options MySQL lacks** (FULL JOIN, CUBE, GROUPING SETS, ILIKE and others): MySQL 9.7 does not support them. The builder refuses them with a reason.
- **MySQL 8.0 and 9.0 to 9.6:** no longer supported by the MySQL project.
- **Replacing the host tools** (XtraBackup, MySQL Shell, Percona Toolkit, the server and Router programs themselves): out of scope for the native-replacement work, except where noted under "Planned".
- **Other Enterprise-only features:** closed source, so post-beta.

## Known issues we have found

- **Test run on 19 December 2026.** All 176 MySQL test files ran against a live MySQL 9.7.0 server: 2,842 passed, none failed. The dump deadlock and the binary-log failures seen on 13 December did not recur; the cause of those was never diagnosed, so they may have come from shared test servers.
- **Three tests were skipped:** MySQL clone needs a second reachable server (`ut08-recipient`), so clone was not exercised; one binary-log test is skipped because the test source accepts an empty password; and the sequence test applies only to MariaDB.
- **The data viewer failed for MySQL until 13 December** ("Request failed with status code 400"). This was fixed the same day and checked in the running demo (finding 96).
- **Databases are not listed under a registered MySQL server.** You add each one with "Register existing database" first (finding 61).
- **The first cell in the data grid is left-aligned** while the others are right-aligned. Cosmetic (finding 105).
- **Defaults are written differently** from other databases in diagrams: MySQL shows the bare value, MariaDB shows it quoted (finding 60).
- **The counts in the main design document differ** from our recount (for example forms and tools). We use our recount.

Documentation last reviewed: 13 December 2026, from the source code and the running demo; see the [engine matrix](Engine-Status-Matrix). Test results were updated on 19 December 2026; the rest was last reviewed on 13 December.
