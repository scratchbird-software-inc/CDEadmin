# PostgreSQL in ScratchRobin Alpha 0.4

PostgreSQL is a widely used open-source database. ScratchRobin can register a PostgreSQL server, browse what is inside it, edit its objects with forms, and watch it with a dashboard. A lot of this is built and has automated tests. Some everyday screens are still the older "inherited" ones, and a few depend on outside tools, so this page separates what is finished from what is not.

**Versions.** ScratchRobin follows the PostgreSQL project's own support list: any version the project still supports is accepted, and end-of-life versions are not. The lowest version described in the product is 15. The versions named in the tests are 16, 17 and 18. The demo server shown here runs PostgreSQL 18.3, and most live checks were done on 18.3.

## At a glance (recounted 13 Dec 2026)

| Item | Count |
| --- | ---: |
| Object kinds the product knows (tables, roles, indexes and so on) | 52 |
| Kinds shown in the browsing tree | 56, in 10 groups |
| Editing forms marked complete | 42 |
| Maintenance, host and similar operations | 81 (76 complete, 5 blocked, 0 draft; recounted 19 Dec 2026) |
| Create, alter, drop and grant entries | 156 |
| Tool entries on menus | 43 |
| Automated test files with "postgresql" in the name | 108 (1,913 tests run on 19 Dec 2026) |

**Status legend.** Implemented = built, in the app, tests exist. In progress = built or partly built but depends on an outside tool or is not yet proven live. Planned = not yet built, intended. Not planned = deliberately out, with the reason.

**One thing to know first.** In the demo today, PostgreSQL still opens the older, inherited tree and menu. The newer ScratchRobin tree for PostgreSQL exists and works per server when switched on, but it is not the default yet.

![The server dashboard for the demo PostgreSQL server, with the tree on the left.](images/52-postgresql-server-dashboard.png)

*Look at the server dashboard on the right: it shows version 18.3, uptime, connections and charts. The tree on the left lists the demo server's databases, roles and tablespaces.*

## What you can do today (Implemented)

"Tests exist" below means automated tests are in the project. Many of the live checks were recorded on an earlier run and were not repeated for this page.

### Connect and browse

- Register a PostgreSQL server, save the login securely, and verify the connection.
- Open a database from the tree; one server can hold several databases.
- Browse 56 kinds of object in 10 groups (schemas, tables and views, routines, text search, replication, security, foreign data, storage, jobs, activity) on the newer tree when it is switched on for a server.
- Look at an object's properties, its SQL, what it depends on and what depends on it.
- Search a database's objects (this uses the inherited search tool).

### Design and edit objects

- Create, change and drop objects with 42 typed forms, covering tables, columns, constraints, indexes, views, sequences, routines, types, triggers, schemas, databases, extensions, roles, tablespaces, publications, subscriptions, foreign data and more.
- Every form has a SQL tab that shows exactly what will run before you apply it.
- Edit tables with partitions, foreign tables and column details such as privileges and labels.
- Plan and apply batches of changes, such as renames and type changes, with a review step first.

![The right-click menu on the work_orders table in the older inherited tree.](images/53-postgresql-table-menu.png)

*Look at the menu: Count Rows, Create, Drop, Backup, Restore, Maintenance, Scripts, Truncate, Browse data, Query Tool and Properties. This is the inherited menu the demo still shows.*

![The Properties form for the work_orders table, with tabs along the top.](images/54-postgresql-table-properties.png)

*Look at the tabs (General, Columns, Advanced, Constraints, Partitions, Parameters, Security, SQL) and the Save and Reset buttons at the bottom.*

### Security and users

- Create and edit roles (login and group), their memberships and their settings; passwords are never placed in a saved plan.
- Grant and revoke privileges, set default privileges, and reassign or drop what a role owns.

### Maintenance

- Run vacuum, analyze, reindex, cluster, truncate, refresh of materialized views, checkpoint and reload of configuration from the object's menu, each with a plan and a receipt.
- Reset statistics and move objects between tablespaces.
- Run diagnostics that ScratchRobin has rebuilt itself, with no outside program: control-file reading, timing and file-sync tests, checksum and structure checks, a benchmark with three built-in scenarios, and WAL archive cleanup. Tests exist and passed in the 19 Dec 2026 run; none were skipped.

### SQL editor

- Write SQL with PostgreSQL-aware suggestions and syntax checking.
- Keep a query history, and use notebooks whose cells run against a PostgreSQL connection.

### Monitoring

- See live sessions, locks and blocking chains, and cancel or end a session after a review and confirmation step.
- Read a server status block (version, uptime, connections).
- Set up the dashboard and keep monitoring history (history is off unless switched on).
- Use six built-in alert rules on collected values.

### Server administration and replication

- Read server configuration and access rules, and change server settings.
- Review and resolve prepared two-phase transactions.
- List, edit and run scheduled jobs (pgAgent), and work with large objects.
- Manage publications, subscriptions, replica nodes and replication slots, and view the standby layout.

### Import, export and design

- Import data, copy a snapshot, and generate test rows from a recipe.
- Export a database's structure to a design file, open it in the ERD designer, and send a table to the cube, screen-mesh or query tools.
- Export a bounded, read-only sample of a table's data as a design file.

## In progress

Each item below is built or partly built, but is held back for the reason given.

- **Moving PostgreSQL to the newer tree.** The new tree works per server, but the old tree is still the default. The final switch-over has not been done.
- **Backup and restore from the menu.** The Backup menu item still reports that an outside tool (pg_dump) is missing. ScratchRobin's own native dump and restore exists in the code, with many follow-up additions, but is not yet reachable from that menu (findings 97, 98). Tested on version 18.3 only.
- **Native dump gaps.** Large objects, security labels and privileges granted by someone other than the owner are not yet carried. The tar format is not produced.
- **Physical (base) backup.** Built and tested for version 18 only; combining incremental backups still needs the vendor tool.
- **Test restore** is not built for PostgreSQL; it exists for SQLite, DuckDB and Firebird.
- **Host utilities that need a real server install.** Initialize a server, upgrade a server, rewind a server, create a subscriber and reset the log are blocked: they need the vendor programs from your own install. The reset has a safe dry run built in but cannot write.
- **Browse data and Query Tool from the menu.** In the demo these two items did nothing (finding 97). The code and tests exist; the menu path is not working there.
- **Dashboard on the new tree.** The older dashboard is used; the object dashboard in the demo said "not currently connected" (finding 97).
- **Debugger.** The opener exists, but the demo has no debugger extension installed, so it was never run.
- **Schema comparison.** Uses the older Schema Diff tool for now.
- **Replication and failover workflows.** Large parts are built; production restore, promotion, failover and upgrade workflows are still open.
- **Live proof.** On 19 Dec 2026 the 108 PostgreSQL test files ran against a live PostgreSQL 18.3 server: 1,913 passed, none failed, none skipped. That run covers the tests that exist; it is not a browser click-through, and it does not cover the inherited tree and menu. It used 18.3 only; earlier operation checks on 16.15 were not repeated.
- **Monitoring history** is off unless switched on; ScratchBird history testing is deferred.

## Planned

- Make the newer tree the default, then retire the inherited one after one release.
- Replace the inherited backup, restore, import, grant and search tools with native ones.
- Reach native backup and restore from the menu, and add a PostgreSQL test restore.
- Close the native dump gaps listed above.
- Finish the open replication, archive and failover work.
- Re-run every workflow on the exact current version, and check a server registered on the new tree.
- Ship PostgreSQL in a shared driver pack inside the planned small native executables.
- Windows and macOS checks by the platform teams.

## Not planned for Alpha 0.4

- **EDB Advanced Server and EDB Distributed features:** closed source, so after beta.
- **Other closed-source or enterprise-only PostgreSQL features:** after beta; they will not be imitated.
- **Bundling vendor command-line tools** (pg_dump, psql, pg_basebackup and so on): the product provides these natively instead.
- **End-of-life PostgreSQL versions:** support follows the PostgreSQL project's list.
- **Custom benchmark scripts in the built-in benchmark:** refused; use the vendor tool.

## Known issues we have found

- The demo shows the older tree and menu, not the newer one (finding 97).
- Browse data and Query Tool did nothing from the menu in the demo (finding 97).
- Backup says the external pg_dump tool is missing (finding 98).
- Search Objects found nothing for a table that exists; it may need a type chosen first (finding 99).
- The server dashboard is cut off on the right at 1280 pixels wide (finding 107).
- A PostgreSQL server registered the older way once showed "not connected" on its dashboard; a fix was made on 3 Dec and checked in the demo (findings 64, 72).
- A removed server can leave its tab on screen until the page is reloaded (finding 73).
- The data viewer once reused one server's view for another; this was fixed on 13 Dec (finding 96) and checked on other engines in the demo, not on PostgreSQL, whose menu item still does not respond.

Documentation last reviewed: 13 December 2026, from the source code and the running demo; see the [engine matrix](Engine-Status-Matrix). Test results were updated on 19 December 2026; the rest was last reviewed on 13 December.
