# SQLite in ScratchRobin Alpha 0.4

SQLite is a small database that lives in a single file on your computer. Many apps use it behind the scenes. ScratchRobin lets you register such a file, browse what is inside, edit its tables, look at its data, run SQL, back it up and check its health.

SQLite has no server and no user accounts, so some features other databases have do not apply here. Those are listed under "Not planned".

**Versions supported:** SQLite 3.35.0 and newer. The reference version is 3.53.0. Features that need a newer SQLite are shown as unavailable, with the version they need, when you connect to an older one.

## At a glance (recounted 13 Dec 2026)

| Item | Count |
| --- | --- |
| Kinds of object shown in the tree | 16 (tables, virtual tables, full-text search tables, views, indexes, triggers, columns, constraints, attached databases, pragmas, extensions, built-in functions, collations, compile options, the file itself, the connection) |
| Operations defined (things you can do to an object) | 214: 204 complete, 10 blocked (see In progress) |
| Editing forms | 13 |
| Tools and openers in menus | 27 |
| Automated tests with "sqlite" in the name | 1,418 tests in 97 files (19 Dec 2026 run) |

**Status legend:** Implemented = built, in the app, tests exist. In progress = built or partly built but depends on an outside tool or is not yet proven live. Planned = not yet built, intended. Not planned = deliberately out, with reason.

## What you can do today (Implemented)

### Connect and browse

- Register a SQLite file as a connection, check it, and connect.
- Set how a connection behaves: waiting time when the file is busy, journal mode, read-only, limits and other per-connection settings.
- Browse the file as a tree of tables, views, indexes, triggers, columns, constraints, attached databases and more.
- Search for objects by name, comment, definition or column.
- Look at built-in functions, collations, extensions and compile options (read-only).

![The SQLite database dashboard with the object tree beside it](images/69-sqlite-dashboard.png)

*Look at the left: the tree of the sample SQLite file. On the right: the dashboard showing table count, file size and storage charts.*

### Design and edit objects

- Create, change, rename and drop tables, with a SQL tab that shows exactly what will run before you apply it.
- Create and drop views, indexes and triggers, and replace a view together with the things that depend on it.
- Add, rename and drop columns. Where SQLite cannot do this directly, ScratchRobin rebuilds the table, checks the row count and keeps the data.
- Create full-text search and other special virtual tables (such as map-index tables) with guided forms.

![Right-click menu on a table](images/70-sqlite-table-menu.png)

*Look at the right-click menu on the table: Edit, Drop, Browse data, To Diagram, Maintenance and more.*

![The table editor](images/73-sqlite-table-editor.png)

*Look at the "Edit table" form: name and database fields, with Preview SQL and Apply buttons at the bottom.*

### Browse and edit data

- Open a table's rows, page through them, sort and filter.
- Edit rows when the table has a reliable key, so changes land on the right row.
- Work with large binary values (BLOBs) in pieces.

![Browsing table data](images/71-sqlite-browse-data.png)

*Look at the grid of rows, and the status line below it saying the data is editable and which row you are on.*

### SQL editor

- Run SQL statements and scripts, cancel them, see the plan, and keep a history.
- Get suggestions and syntax checks that follow SQLite's own rules, without running your statement.
- Build queries visually, including common table expressions and window functions. Options SQLite lacks are shown as unavailable with the reason.
- Use SQL notebooks with SQLite.

### Back up and restore

- Back up a database to a file using SQLite's own online backup, restore it, and test-restore into a throwaway copy to compare objects and row counts.
- Write the whole database out as a SQL script and read one back in, inside ScratchRobin and without the `sqlite3` program.
- Recover data from a damaged file into a new file (needs SQLite 3.45.1 or newer).

### Maintenance and health

- Run integrity check, quick check, foreign-key check, VACUUM, OPTIMIZE, ANALYZE, REINDEX and checkpoint, each with a plan and confirmation.
- Maintain full-text search tables: optimize, rebuild, merge and check.
- Use tools for resumable bulk updates and for suggesting indexes (3.45.1 or newer).

![Maintenance sub-menu on a table](images/72-sqlite-maintenance-menu.png)

*Look at the Maintenance entry in the right-click menu, which opens a list with "Rebuild table" and the large-BLOB transfer.*

### Monitoring

- Open a dashboard for the file showing table count, file size, journal mode and history charts.
- Set which numbers are collected and keep alert rules on three storage values.

### Import and export

- Export one table as a SQL script of INSERT statements.
- Generate test data as INSERT statements that you review and run.
- Capture and apply "changesets" (a recorded set of changes) with SQLite's session feature.

### Design diagrams and compare

- Read a file's structure into a diagram, edit it, compare desired and live structure, and apply the reviewed changes in one transaction.
- Start an entity-relationship diagram from a registered SQLite file with "Design from this database" (checked in the running demo).
- Start a cube, screen sketch or query source from a table.

### Versions

- Connect to any SQLite from 3.35.0 up; each feature is switched on or off by the version found.

## In progress

- **Renaming things that other objects depend on** (views, triggers, full-text content views): built, with about 120 tests, but it calls the outside `sqlite3` command-line program and refuses unless it matches the loaded SQLite exactly. Until ScratchRobin does this natively, it is not counted as done.
- **Shell inspection (read-only `.schema`, `.tables` and similar):** also relies on the outside `sqlite3` program; a native replacement is intended.
- **Ten blocked operations:** these need special SQLite builds or platforms that were not available for proof. Two are directory settings (need a helper that is not built on the test machine; one exists only on Windows). Seven are debug-only settings (need a debug build of SQLite). One is a macOS-only locking setting. Refusals are tested; real effects are not.
- **Reference-version proof:** on 19 Dec 2026 the 97 SQLite test files ran on SQLite 3.53.0 (the reference version): 1,370 passed, 48 skipped and none failed. The skips depend on the runtime (features it lacks or a missing outside program) and were not itemised. The 13 December failures all came from running on an older SQLite (3.45.1). Version 3.35.0, the minimum, was not run.
- **Recovery, resumable bulk update, index advisor and session helpers:** built, but their helper libraries were not usable on the test machine, so they are not proven here.
- **Password question on file databases:** a plain file has no password, but the connect dialog can still ask for one after a restart (findings 46 and 71, partly fixed).
- **Backup records:** SQLite SQL-script backups are not yet written into the backup history.
- **Dashboard viewers:** declared and routed, not yet run live. Whether the collector writes long-term history for SQLite was not checked.
- **Rebuild and rename edge cases:** a larger set of reviewed rebuilds, full-text content changes and attached-database cases is still open.
- **About 90 session-level operations:** the back end is complete, but each one's own screen was not individually checked.

## Planned

- Finish the remaining rebuild, rename, attached-database and custom function or module cases.
- Better completion for aliases and common table expressions, clearer error positions and a SQLite formatter (the editor currently falls back to a general one).
- A built-in replacement for the outside `sqlite3` shell tool.
- Build and run the special test setups (debug build, helper library, Windows, macOS locking).
- Windows and macOS qualification.
- Run the whole test suite on SQLite 3.35.0, 3.45.1 and 3.53.0.
- Saved recipes with safe concurrent edits.

## Not planned for Alpha 0.4

- **Users, roles and grants:** a SQLite file has no accounts.
- **Sequences, custom types, roles and stored procedures:** SQLite does not have them.
- **Server status and sessions screens:** there is no server process; the file dashboard covers status.
- **CPU, session or network metrics:** these are not things SQLite reports.
- **SQL builder options SQLite lacks:** ROLLUP, CUBE, GROUPING SETS, DISTINCT ON, LATERAL, ILIKE and similar.
- **Dumping a corrupt database in one pass or keeping row ids on dump:** out of scope; use the recovery tool.
- **SQLite versions below 3.35.0:** below the supported floor and refused.
- **Closed-source or Enterprise features:** none were found for SQLite.

## Known issues we have found

- The data tab title is shown as raw text such as `data: ["table","main","bi_sales"]` instead of a readable name (finding 11).
- A cube made from a SQLite table once showed "Engine: postgresql" (finding 70); a later note says it was fixed.
- A registered file may need to be connected from its menu after each restart (finding 46).
- Some database-wide steps fall back on an outside `sqlite3` program (see In progress).
- A SQLite connection test on a new file once failed with "not persisted"; this was fixed on a hand check, and an automated test for it is still owed (finding 39).
- The entity-relationship diagram import was checked through the app on SQLite (finding 55), but the diagram designer still gets surface fixes only until other modules are finished.

Documentation last reviewed: 13 December 2026, from the source code and the running demo; see the [engine matrix](Engine-Status-Matrix). Test results were updated on 19 December 2026; the rest was last reviewed on 13 December.
