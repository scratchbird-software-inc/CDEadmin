# DuckDB in ScratchBird Studio Alpha 0.4

DuckDB is a small database that lives in a single file on your computer. It has no server to install and no user accounts. It is popular for analysing data, for example reading spreadsheets-style CSV files or Parquet files. ScratchBird Studio lets you register a DuckDB file, browse what is inside, edit tables and data, run SQL, and export or copy the data. Each DuckDB file is one connection.

**Before you start.** No Studio package brings the DuckDB client library yet, because the list of parts that the installers use does not name it (finding 354). Today only the developer set-up installs it. A person who installs a package cannot open a DuckDB connection.

**Versions.** Studio supports DuckDB 1.5 and 2.0. Version 2.0.1 is the reference version the app is designed against. Version 1.5.2 is also tested, and both must pass the tests. The developer set-up uses 1.5.2. Whether to move it to 2.0 is not decided yet. DuckDB 1.4 and older are not supported.

## At a glance

Counts recounted 13 Dec 2026 from the source code.

| Item | Count |
| --- | --- |
| Object kinds the app knows (tables, views, indexes, and so on) | 16 |
| Operations (reviewed actions such as create, alter, export) | 35 |
| Tools and menu openers declared for DuckDB | 29 |
| Test files with DuckDB in the name | 46 |

**Status legend.** Implemented = built and in the app, and automated tests exist. In progress = only partly there, dependent on an outside tool, or not yet proven. Planned = not yet built, intended. Not planned = deliberately out, with the reason.

"Implemented" does not mean that a person has tried it. So far only one part of Studio, the Data Developer module, has been tried from start to end in a browser. The rest of this page was checked by reading the code. Finding numbers on this page refer to the project's [list of findings](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md). The pictures on this page were taken on 31 December 2026.

## What you can do today (Implemented)

### Connect and browse

- Register a DuckDB file as a connection and verify it. No password or server is needed.
- Browse a tree of your file: databases, attached databases, schemas, tables, columns, views, functions, indexes, constraints, sequences, types, macros, secrets and extensions.
- See which DuckDB version you are running and when its support ends, in the Versions and Backups tool.
- Search for objects by name, kind, comment, definition or column. The kind has to be typed exactly. (Built and declared; a live run is listed under In progress.)

![The database dashboard for a DuckDB file, with the object tree on the left and storage charts on the right. Look at the tree of schemas, tables and views on the left.](images/74-duckdb-server-dashboard.png)

### Browse and edit data

- Open a table's rows in the data viewer. Look at how the columns and values are shown in the grid.
- Edit rows, with the row's identity tracked so the right row is changed.
- See exact values for large numbers and nested types such as lists, structures, maps and unions.

![The data viewer showing three customer rows from a DuckDB table. Look at the column headers and the status line at the bottom with the row count and fetch time.](images/76-duckdb-browse-data.png)

### Design and change objects

- Create, rename, comment on and drop tables, views, indexes, sequences, types and macros through forms, and see the SQL first.
- Add, rename, drop and comment on columns.
- Create and drop schemas and databases.
- Save persistent secrets (stored passwords or keys) without showing their values.
- Inspect, install, load and update DuckDB extensions. A loaded extension stays loaded only while the database is open in Studio.
- View DuckDB's runtime settings. A setting changed for one session applies only to that screen, not to an open SQL editor.
- List saved operation receipts (records of what was done).

![The right-click menu on a table named customers. Look at the entries Edit, Drop, Browse data, To Diagram, Generate SQL and Object operations.](images/75-duckdb-table-menu.png)

![The table editor for customers. Look at the Name and Schema fields and the Preview SQL and Apply buttons at the bottom right.](images/77-duckdb-table-editor.png)

### SQL editor

- Write SQL in the shared editor, with suggestions for keywords and for the names of loaded objects. A syntax check is in a separate dialog and does not mark the place of the error.
- Format SQL. The result is checked before it replaces your text.
- Build queries visually, including common table expressions (named sub-queries), window functions and DuckDB's QUALIFY filter.

### Back up and restore

- Export a whole database to Parquet or CSV files in a new or empty folder, and import it back into the open file.
- Test a restore: the app restores an export into a throwaway database and compares objects and row counts.
- Take a physical snapshot of the file after a checkpoint (a checkpoint writes pending changes into the file), and restore it to a new location.
- Run a recovery drill on a copy of the file to check that its write-ahead log replays.
- Inspect and convert the file's storage version.
- Dump the whole database to a single SQL file and reload it. The file stays on the computer where Studio runs.

### Maintenance

- Run checkpoint, forced checkpoint, vacuum and analyze (statistics refresh) as reviewed actions. They are reached from the table and database menus (for example under Object operations) rather than a menu named Maintenance.

### Import and export

- Import and export CSV, JSON and spreadsheet files in the Data Developer module.
- Write the COPY statement that moves CSV or Parquet data into or out of a table. Studio writes the statement but does not run it.
- Generate test data from recipes, limited to 32 tables and 5,000 rows. Studio writes a script, which you save and run yourself.
- Use a DuckDB file as a data source in the Analytics module.

### Diagrams and schema design

- Capture a DuckDB file's structure as a diagram (the "Design from this database" shortcut and the To Diagram menu).
- Turn a diagram into a reviewed plan of native changes, and apply it for the changes the tool supports.

### Monitoring

- View display-only dashboards for the engine, the registered file and the database: file size, object counts, memory, extensions and attached files.
- Set how often the app samples these numbers.
- Set alert rules on three storage measures.
- Open the separate dashboard editor from a menu.

## In progress

### Limits that apply to all six databases

These were found on 31 December 2026 by reading the code. None is repaired yet.

- **Data viewer:** sorting and filtering work only on the rows already fetched, not on the whole table, even where the screen says the server did it (finding 156). Exports also hold only fetched rows. Redo does nothing (finding 159). An UPDATE statement copied or exported from a table without a known key can match the wrong rows, so read it before you run it (finding 157).
- **SQL editor:** a query that takes more than one minute is reported as failed, although the database may still be running it (finding 172).
- **Notebooks:** you can write and save a notebook of notes and SQL, but you cannot run its SQL yet. The screen with the Run button is not shown in the program (finding 176).
- **Monitoring:** collection has to be switched on again each time Studio restarts. Collected values are kept on disk only if you switch history on in the monitoring policy.
- **Command Line:** its console cannot run a statement on this database (finding 292). Use the SQL editor.

### Limits for this database

- **Query plan.** Do not use the plan dialog yet. It runs your statement instead of explaining or measuring it, even if the statement changes data (finding 171). The Explain Plan button is always refused (finding 174).
- **Copying a database, and schema changes in a session.** Reason: these two screens do the work but have no way to save it, so the result is lost (finding 305). Temporary secrets have the same limit.
- **Attached databases.** Reason: an attached database lasts only while the database is open in Studio, and the screen has no button to commit.
- **Batch runner for DuckDB commands.** Reason: the screen opens, but every run is refused, because the screen and the program behind it do not agree on what is sent (finding 298).
- **Changing an existing column or constraint.** Reason: the table form lets you edit it and then refuses to apply the change. A constraint can be given only while the table is being created. Adding, dropping and renaming columns work (finding 167).
- **Describe in the session dialog.** Reason: it answers with an error (finding 175).
- **Statistics for a whole database.** Reason: they say "completed" although nothing was computed (finding 155). A measured scan of one table works.
- **Automatic commit.** Reason: if the commit after a statement fails, the screen still shows success (finding 173).
- **Dependencies.** Reason: Studio shows only the table that a foreign key points to.
- **Moving to DuckDB 2.0.** Reason: the developer set-up stays at 1.5.2 until the project decides. Support for the 1.5 line ends on 1 March 2027.
- **Evidence for the 1.5.2 build.** On 19 Dec 2026 the 46 DuckDB test files passed on 1.5.2 with no failures, including the provenance tests that failed on 13 December, so that mismatch no longer shows on the test machine.
- **Test results.** On 19 Dec 2026 the 46 DuckDB test files ran on both versions: 1.5.2 had 1,065 passed; 2.0.1 had 1,064 passed and 1 skipped; none failed. The 15 browser-side test files were not part of this run.
- **Remaining diagram and schema changes.** Reason: some changes that need dependent objects to be rebuilt are not yet handled.
- **SQL editor depth.** Reason: smarter completion for computed arguments, function families and overloads is open.
- **Extensions and attachments.** Reason: remote database attachments, and copying from extension-backed foreign catalogs, remain open.
- **Saved monitoring history.** Reason: a local history file can be switched on. Keeping history in ScratchBird is wired in, but its testing is on hold.
- **Dashboard viewer routing, Search objects and Test restore live runs.** Reason: declared and tested in code, but not run live.
- **Recorded backups.** Reason: export, import and test restore write backup records. We have not confirmed that the physical snapshot and SQL dump paths are recorded the same way.
- **Saved test-data recipe revisions.** Reason: version history and conflict checks for saved recipes are not in place for DuckDB.
- **Browser check of every screen.** Reason: no browser run of all DuckDB screens is recorded. Windows and macOS are checked by separate platform teams.

## Planned

- Finish native diagram-to-schema transformations.
- Contextual completion for computed expressions.
- Reconcile installed extensions, file formats and storage settings with the declared list.
- Archive writers and history views, and a ScratchBird history round trip (testing on hold).
- A store for saved test-data recipe revisions.
- Change data capture for DuckDB, with stated limits. It is not yet decided whether it is in or out of this release.
- Remote attachments and broader storage transformations.
- A driver pack that brings the DuckDB library, and a move to DuckDB 2.0.
- A check that backup and restore are reachable from every intended menu.

## Not planned for Alpha 0.4

- **Users, roles and grants.** DuckDB is embedded and a file has no accounts.
- **Triggers and stored procedures.** DuckDB does not have them.
- **Server sessions, locks and server status.** There is no server process. The database dashboard shows file-level status instead.
- **Comments on schemas and databases.** DuckDB rejects them, so Studio does not offer them.
- **Re-keying encryption in place.** The pinned DuckDB has no such command. Re-keying is done by copying into a newly attached store.
- **Direct installing of extensions over HTTPS on the pinned build.** DuckDB itself refuses this.
- **The CYCLE and SEARCH options for recursive queries in the visual builder.** DuckDB 1.5.2 does not have them.
- **Outside vendor command-line tools.** Studio does not include them. The aim is for it to do these jobs itself.
- **Presenting a data export as a physical backup.** They are kept separate on purpose. Use the snapshot for a physical backup.
- **Showing secret values or storing key material.** This is a security rule.

## Known issues we have found

- The data viewer tab is titled with raw text such as `data: ["table","cdeadmin_demo",...` instead of the table name (finding 104). You can see this in the data viewer picture above.
- The database dashboard header shows two versions, "DuckDB 2.0.1 · Database · 1.5.2" (finding 106). We have not yet explained it. Do not treat either number as the version of your file until this is checked.
- The table menu has no entry named Maintenance, unlike some other engines (finding 101). Maintenance actions exist under Object operations. We are checking whether the layout is as intended.
- The ERD import from a live DuckDB file was tested with a real in-memory capture only. No file-based DuckDB connection was imported through the app (finding 55).
- The demo's saved Analytics job sample reported a DuckDB column problem when it was seeded (finding 6).
- Earlier, opening the data viewer for some engines including DuckDB failed with a "400" error because one server's view was reused for another. This was fixed on 13 Dec 2026 and checked in the running demo for DuckDB (finding 96).

Test results on this page are dated where they appear; the latest are from 19 December 2026. See also the [engine matrix](Engine-Status-Matrix).

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
