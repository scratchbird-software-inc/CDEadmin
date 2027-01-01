# PostgreSQL in ScratchBird Studio Alpha 0.4

PostgreSQL is a widely used open-source database. ScratchBird Studio can register a PostgreSQL server, browse what is inside it, edit its objects with forms, and watch it with a dashboard. A lot of this is built and has automated tests. The everyday screens are still the older "inherited" ones, and several newer screens cannot be opened yet. This page separates what works from what does not.

**Versions.** Studio follows the PostgreSQL project's own support list: any version the project still supports is accepted, and end-of-life versions are not. The lowest version described in the product is 15. The versions named in the tests are 16, 17 and 18. The server in the pictures runs PostgreSQL 18.3, and most live checks were done on 18.3.

## At a glance (recounted 13 Dec 2026)

| Item | Count |
| --- | ---: |
| Object kinds the product knows (tables, roles, indexes and so on) | 52 |
| Kinds shown in the browsing tree | 56, in 10 groups |
| Editing forms marked complete | 42 |
| Maintenance, host and similar operations | 81 (76 complete, 5 blocked, 0 draft; recounted 19 Dec 2026) |
| Create, alter, drop and grant entries | 156 |
| Tool entries declared for menus (some cannot be opened yet, see below) | 47 (recounted 31 Dec 2026) |
| Automated test files with "postgresql" in the name | 108 (1,913 tests run on 19 Dec 2026) |

**Status legend.** Implemented = built and in the app, and automated tests exist. In progress = only partly there, dependent on an outside tool, or not yet proven. Planned = not yet built, intended. Not planned = deliberately out, with the reason.

"Implemented" does not mean that a person has tried it. So far only one part of Studio, the Data Developer module, has been tried from start to end in a browser. The rest of this page was checked by reading the code. Finding numbers on this page refer to the project's [list of findings](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md). The pictures on this page were taken on 31 December 2026.

**One thing to know first.** PostgreSQL still opens the older, inherited tree and menu by default. A newer tree, the one the other databases use, can be switched on for each server. Below, "newer tree only" means that you see the feature only after switching it on.

![The server dashboard for the demo PostgreSQL server, with the tree on the left.](images/52-postgresql-server-dashboard.png)

*Look at the server dashboard on the right: it shows version 18.7, uptime, connections and charts. The tree on the left lists the demo server's databases, roles and tablespaces.*

## What you can do today (Implemented)

Many of the live checks were recorded on an earlier run and were not repeated for this page.

### Connect and browse

- Register a PostgreSQL server, save the login securely, and verify the connection.
- Open a database from the tree; one server can hold several databases.
- Browse 56 kinds of object in 10 groups (schemas, tables and views, routines, text search, replication, security, foreign data, storage, jobs, activity). Newer tree only.
- Look at an object's properties, its SQL, what it depends on and what depends on it.
- Search a database's objects with the inherited search tool. This was checked in a browser on 24 December 2026.

### Design and edit objects

- Create, change and drop objects, with the older dialogs by default or with 42 typed forms on the newer tree. They cover tables, columns, constraints, indexes, views, sequences, routines, types, triggers, schemas, databases, extensions, roles, tablespaces, publications, subscriptions, foreign data and more.
- See the SQL on a tab of the form before you apply it.
- Edit tables with partitions, foreign tables and column details such as privileges and labels.

![The right-click menu on the work_orders table in the newer tree.](images/53-postgresql-table-menu.png)

*Look at the menu: Edit, Drop, Browse data, To Diagram, and submenus such as Backup, Restore, Maintenance and Generate SQL. This is the newer tree, which you switch on for a server with **Browse with the provider tree**. The older tree, still the default, has its own menu.*

![The Edit form for the work_orders table, with its sections in the bar along the top.](images/54-postgresql-table-properties.png)

*Look at the section buttons at the top (General is open) and the Preview SQL and Apply buttons at the bottom. This is the newer form; the older tree opens a Properties window instead.*

### Security and users

- Create and edit roles (login and group), their memberships and their settings. A password can be set only in the older Properties dialog.
- Grant and revoke privileges, set default privileges, and reassign or drop what a role owns.

### Maintenance

- Run vacuum, analyze, reindex, cluster, truncate, refresh of materialized views, and reload of configuration from the object's menu.
- Reset statistics and move objects between tablespaces.

### Backup and restore

- Back up and restore a database, a schema or a table from the menu. This has used Studio's own code since 15 December 2026, so `pg_dump` and `pg_restore` are not needed. The custom and plain formats are supported. Options that the code does not support are refused by name.

### SQL editor

- By default SQL opens in the older Query Tool. The newer SQL editor is for the newer tree only.
- In the newer editor: keyword suggestions, a syntax check in a separate dialog (it does not mark the place of the error), formatting, a visual query builder, and a query plan shown as a graph.
- Keep a query history. It is off until you turn it on.

### Monitoring

- Read a server status block (version, uptime, connections).
- Open a dashboard for a database, and choose to keep monitoring history (off unless switched on).
- Use six built-in alert rules on collected values. A rule can only test for more than a set value.

### Server administration and replication

- Change single server settings.
- Prepare a two-phase transaction and finish it later, in the newer SQL editor.
- List, edit and run scheduled jobs (pgAgent), and work with large objects.
- Manage publications and subscriptions.
- Step through a function or procedure with the debugger. The server needs the PostgreSQL debugger extension. This was checked in a browser on 24 December 2026.

### Import, export and design

- Import and export a table's data with the inherited dialog.
- Generate test rows from a recipe (newer tree only). Studio writes a script, which you save and run yourself.
- Export a database's structure to a design file, open it in the ERD designer, and send a table to the cube, screen-mesh or query tools.
- Export a bounded, read-only sample of a table's data as a design file.

## In progress

### Limits that apply to all six databases

These were found on 31 December 2026 by reading the code. None is repaired yet. For PostgreSQL, the notes on the data viewer and the SQL editor are about the newer tree. The default tree opens an older data grid and the older Query Tool.

- **Data viewer:** sorting and filtering work only on the rows already fetched, not on the whole table, even where the screen says the server did it (finding 156). Exports also hold only fetched rows. Redo does nothing (finding 159). An UPDATE statement copied or exported from a table without a known key can match the wrong rows, so read it before you run it (finding 157).
- **SQL editor:** a query that takes more than one minute is reported as failed, although the database may still be running it (finding 172).
- **Notebooks:** you can write and save a notebook of notes and SQL, but you cannot run its SQL yet. The screen with the Run button is not shown in the program (finding 176).
- **Monitoring:** collection has to be switched on again each time Studio restarts. Collected values are kept on disk only if you switch history on in the monitoring policy.
- **Command Line:** its console cannot run a statement on this database (finding 292). Use the SQL editor.

### Limits for this database

Each item below is built or partly built, but is held back for the reason given.

- **Moving PostgreSQL to the newer tree.** The new tree works per server, but the old tree is still the default. The final switch-over has not been done.
- **Sessions, locks and statement statistics.** The screens are written, but nothing in the program opens them: the menu entries are missing or always greyed out (findings 169, 170).
- **Other screens that cannot be opened.** Written, but no working menu entry leads to them: physical restore and switch-over, archive retention, standby and failover, configuration files, snapshot export with table copy, and import of a data archive (findings 169, 170).
- **Host programs and Studio's own diagnostics.** Control-file reading, timing tests, checksum checks, the benchmark and archive cleanup are built and passed their tests on 19 December 2026. The menu of the newer tree lists them, but every request is refused, so you cannot use them yet (finding 303).
- **Entries that disappear.** On the newer tree, physical backup, WAL capture and replication slots vanish from the server menu after the server is refreshed (finding 304).
- **Batches of changes.** The code to plan many changes at once exists, but no menu or button opens it.
- **Object details on the newer tree.** The Properties page lists columns only, without indexes, constraints or triggers, and shows no create statement.
- **Statistics for a whole server or database** say "completed" although nothing was computed (finding 155). A measured scan of one table works.
- **Proof of native backup.** Tested on version 18.3 only.
- **Native dump gaps.** Large objects, security labels and privileges granted by someone other than the owner are not yet carried. The tar and directory formats are not produced.
- **Physical (base) backup.** Built and tested for version 18 only. The screen cannot restore the backup. Combining incremental backups still needs the vendor tool.
- **Test restore** is not built for PostgreSQL; it exists for SQLite, DuckDB and Firebird.
- **Host utilities that need a real server install.** Initialize a server, upgrade a server, rewind a server, create a subscriber and reset the log are blocked: they need the vendor programs from your own install. The reset has a safe dry run built in but cannot write.
- **Schema comparison.** Uses the older Schema Diff tool for now.
- **Replication and failover workflows.** Large parts are built; production restore, promotion, failover and upgrade workflows are still open.
- **Live proof.** On 19 Dec 2026 the 108 PostgreSQL test files ran against a live PostgreSQL 18.3 server: 1,913 passed, none failed, none skipped. That run covers the tests that exist; it is not a browser click-through, and it does not cover the inherited tree and menu. It used 18.3 only; earlier operation checks on 16.15 were not repeated.
- **Monitoring history** is off unless switched on; ScratchBird history testing is deferred.

## Planned

- Make the newer tree the default, then retire the inherited one after one release.
- Replace the inherited import, grant and search tools with Studio's own.
- Add a PostgreSQL test restore.
- Give the unreachable screens listed above a working menu entry.
- Close the native dump gaps listed above.
- Finish the open replication, archive and failover work.
- Re-run every workflow on the exact current version, and check a server registered on the new tree.
- Ship PostgreSQL in a shared driver pack inside the planned small native executables.
- Windows and macOS checks by the platform teams.

## Not planned for Alpha 0.4

- **EDB Advanced Server and EDB Distributed features:** closed source, so after beta.
- **Other closed-source or enterprise-only PostgreSQL features:** after beta; they will not be imitated.
- **Bundling vendor command-line tools** (pg_dump, psql, pg_basebackup and so on): the aim is for Studio to do these jobs itself. It does so for some of them today; see above.
- **End-of-life PostgreSQL versions:** support follows the PostgreSQL project's list.
- **Custom benchmark scripts in the built-in benchmark:** refused; use the vendor tool.

## Known issues we have found

- PostgreSQL opens the older tree and menu by default (finding 97).
- Browse data and Query Tool did nothing from the menu on 13 December (finding 97). This was fixed on 15 December and checked in the running program.
- Backup asked for the outside `pg_dump` program (finding 98). This was fixed on 15 December.
- Search Objects once found nothing for a table that exists (finding 99). It worked when repeated in a browser on 24 December.
- In the Command Line, the PostgreSQL terminal button always answers that no object is selected (finding 296). The terminal does open from the menu of a database.
- The server dashboard is cut off on the right at 1280 pixels wide (finding 107).
- A PostgreSQL server registered the older way once showed "not connected" on its dashboard; a fix was made on 3 Dec and checked in the demo (findings 64, 72).
- A removed server can leave its tab on screen until the page is reloaded (finding 73).
- The data viewer once reused one server's view for another; this was fixed on 13 Dec (finding 96) and checked in the demo on the other databases.

Test results on this page are dated where they appear; the latest are from 19 December 2026. See also the [engine matrix](Engine-Status-Matrix).

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
