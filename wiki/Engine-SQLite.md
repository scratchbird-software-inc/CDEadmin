# SQLite in ScratchBird Studio Alpha 0.4

SQLite is a small database that lives in a single file on your computer. Many apps use it behind the scenes. ScratchBird Studio lets you register such a file, browse what is inside, edit its tables, look at its data, run SQL, back it up and check its health.

SQLite has no server and no user accounts, so some features other databases have do not apply here. Those are listed under "Not planned".

**Versions supported:** SQLite 3.35.0 and newer. The reference version is 3.53.0. Features that need a newer SQLite are shown as unavailable, with the version they need, when you connect to an older one.

## At a glance (recounted 13 Dec 2026)

| Item | Count |
| --- | --- |
| Kinds of object shown in the tree | 16 (tables, virtual tables, full-text search tables, views, indexes, triggers, columns, constraints, attached databases, pragmas, extensions, built-in functions, collations, compile options, the file itself, the connection) |
| Operations defined (things you can do to an object) | 214: 204 complete, 10 blocked (see In progress) |
| Editing forms | 13 |
| Tools and openers in menus | 29 (recounted 31 Dec 2026) |
| Automated tests with "sqlite" in the name | 1,418 tests in 97 files (19 Dec 2026 run) |

**Status legend.** Implemented = built and in the app, and automated tests exist. In progress = only partly there, dependent on an outside tool, or not yet proven. Planned = not yet built, intended. Not planned = deliberately out, with the reason.

"Implemented" does not mean that a person has tried it. So far only one part of Studio, the Data Developer module, has been tried from start to end in a browser. The rest of this page was checked by reading the code. Finding numbers on this page refer to the project's [list of findings](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md). The pictures on this page were taken on 31 December 2026.

## What you can do today (Implemented)

### Connect and browse

- Register a SQLite file as a connection, check it, and connect.
- Set how a connection behaves: waiting time when the file is busy, journal mode, read-only, limits and other per-connection settings.
- Browse the file as a tree of tables, views, indexes, triggers, columns, constraints, attached databases and more.
- Search for objects by name, comment, definition or column. A kind of object has to be typed exactly.
- Look at built-in functions, collations, extensions and compile options (read-only).

![The SQLite database dashboard with the object tree beside it](images/69-sqlite-dashboard.png)

*Look at the left: the tree of the sample SQLite file. On the right: the dashboard showing table count, file size and storage charts.*

### Design and edit objects

- Create, rename and drop tables, and see the SQL before you apply it.
- Create and drop views, indexes and triggers, and replace a view together with the things that depend on it.
- Add, rename and drop columns. Where SQLite cannot do this directly, Studio rebuilds the table, checks the row count and keeps the data.
- Create full-text search and other special virtual tables (such as map-index tables) with guided forms.

![Right-click menu on a table](images/70-sqlite-table-menu.png)

*Look at the right-click menu on the table: Edit, Drop, Browse data, To Diagram, Maintenance and more.*

![The table editor](images/73-sqlite-table-editor.png)

*Look at the "Edit table" form: name and database fields, with Preview SQL and Apply buttons at the bottom.*

### Browse and edit data

- Open a table's rows and page through them. Sorting and filtering work on the rows already fetched.
- Edit rows when the table has a reliable key, so changes land on the right row.
- Look at the bytes of large binary values (BLOBs), and write them in pieces. There is no full editor for them.

![Browsing table data](images/71-sqlite-browse-data.png)

*Look at the grid of rows, and the status line below it saying the data is editable and which row you are on.*

### SQL editor

- Run SQL statements and scripts, cancel them, and keep a history (off until you turn it on).
- Get suggestions for keywords. The names of your own tables are not suggested.
- Check syntax in a separate dialog. It does not mark the place of the error.
- Format SQL. The result is checked before it replaces your text.
- Build queries visually, including common table expressions and window functions. Options SQLite lacks are shown as unavailable with the reason.

### Back up and restore

- Back up a database to a file using SQLite's own online backup, restore it, and test-restore into a throwaway copy to compare objects and row counts.
- Read a SQL script into a database, and write the whole database out as one, without the `sqlite3` program. The written file stays on the computer where Studio runs: the screen shows only its beginning and cannot download it.
- Recover data from a damaged file into a new file (needs SQLite 3.45.1 or newer).

### Maintenance and health

- Run integrity check, quick check, foreign-key check, VACUUM, OPTIMIZE, ANALYZE, REINDEX and checkpoint, each with a plan and confirmation.
- Maintain full-text search tables: optimize, rebuild, merge and check.
- Get suggestions for indexes (3.45.1 or newer). This gives advice only and creates no index.

![Maintenance sub-menu on a table](images/72-sqlite-maintenance-menu.png)

*Look at the Maintenance entry in the right-click menu, which opens a list with "Rebuild table" and the large-BLOB transfer.*

### Monitoring

- Open a dashboard for the file showing table count, file size, journal mode and history charts.
- Set which numbers are collected and keep alert rules on three storage values.

### Import and export

- Export one table as a SQL script of INSERT statements.
- Import and export CSV, JSON and spreadsheet files in the Data Developer module.

### Design diagrams and compare

- Read a file's structure into a diagram, edit it, compare desired and live structure, and apply the reviewed changes in one transaction.
- Start an entity-relationship diagram from a registered SQLite file with "Design from this database" (checked in the running demo).
- Start a cube, screen sketch or query source from a table.

### Versions

- Connect to any SQLite from 3.35.0 up; each feature is switched on or off by the version found.

## In progress

### Limits that apply to all six databases

These were found on 31 December 2026 by reading the code. None is repaired yet.

- **Data viewer:** sorting and filtering work only on the rows already fetched, not on the whole table, even where the screen says the server did it (finding 156). Exports also hold only fetched rows. Redo does nothing (finding 159). An UPDATE statement copied or exported from a table without a known key can match the wrong rows, so read it before you run it (finding 157).
- **SQL editor:** a query that takes more than one minute is reported as failed, although the database may still be running it (finding 172).
- **Notebooks:** you can write and save a notebook of notes and SQL, but you cannot run its SQL yet. The screen with the Run button is not shown in the program (finding 176).
- **Monitoring:** collection has to be switched on again each time Studio restarts. Collected values are kept on disk only if you switch history on in the monitoring policy.
- **Command Line:** its console cannot run a statement on this database (finding 292). Use the SQL editor.

### Limits for this database

- **Query plan.** Do not use the plan dialog yet. It runs your statement instead of explaining it, even if the statement changes data (finding 171). The Explain Plan button is always refused (finding 174).
- **Changing an existing column or constraint.** The table form lets you edit it and then refuses to apply the change. A constraint can be given only while the table is being created. Adding, dropping and renaming columns work (finding 167).
- **Six screens that can no longer be opened.** They belong to an older SQL screen that Studio has replaced (finding 306). They are: change capture and changesets, watching row changes, native arrays, full-text search for a session, loading extensions, and schema changes for a session.
- **Test data.** The tool shows its settings as raw text. Unless you edit that text by hand, every row holds only default values (finding 142). Studio writes a script, which you save and run yourself.
- **Resumable bulk update.** The row changes must be typed by hand as structured text.
- **Dependencies.** Studio shows only the table that a foreign key points to.
- **Automatic commit.** If the commit after a statement fails, the screen still shows success (finding 173).
- **Renaming things that other objects depend on** (views, triggers, full-text content views): built, with about 120 tests, but it calls the outside `sqlite3` command-line program and refuses unless it matches the loaded SQLite exactly. Until Studio does this natively, it is not counted as done.
- **Shell inspection (read-only `.schema`, `.tables` and similar):** also relies on the outside `sqlite3` program, in exactly the same version, and needs administrator rights; a native replacement is intended.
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
- Give the six unreachable screens a place in the newer SQL editor.
- Better completion for object names, aliases and common table expressions, and clearer error positions.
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
- A cube made from a SQLite table once showed "Engine: postgresql" (finding 70); it was fixed in December 2026 (finding 90).
- A registered file may need to be connected from its menu after each restart (finding 46).
- Some database-wide steps fall back on an outside `sqlite3` program (see In progress).
- A SQLite connection test on a new file once failed with "not persisted"; this was fixed on a hand check, and an automated test for it is still owed (finding 39).
- The entity-relationship diagram import was checked through the app on SQLite (finding 55), but the diagram designer still gets surface fixes only until other modules are finished.

Test results on this page are dated where they appear; the latest are from 19 December 2026. See also the [engine matrix](Engine-Status-Matrix).

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
