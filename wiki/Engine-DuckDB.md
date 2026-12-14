# DuckDB in ScratchRobin Alpha 0.4

DuckDB is a small database that lives in a single file on your computer. It has no server to install and no user accounts. It is popular for analysing data, for example reading spreadsheets-style CSV files or Parquet files. ScratchRobin lets you register a DuckDB file, browse what is inside, edit tables and data, run SQL, and export or copy the data. Each DuckDB file is one connection.

**Versions.** ScratchRobin supports DuckDB 1.5 and 2.0. Version 2.0.1 is the reference version the app is designed against. Version 1.5.2 is also tested, and both must pass the tests. The DuckDB library that ships with this alpha is 1.5.2. Moving the shipped library to 2.0 is waiting on an owner decision. DuckDB 1.4 and older are not supported.

## At a glance

Counts recounted 13 Dec 2026 from the source code.

| Item | Count |
| --- | --- |
| Object kinds the app knows (tables, views, indexes, and so on) | 16 |
| Operations (reviewed actions such as create, alter, export) | 35 |
| Tools and menu openers declared for DuckDB | 29 |
| Test files with DuckDB in the name | 46 |

**Status legend.** Implemented = built, in the app, tests exist. In progress = built or partly built but depends on an outside tool or is not yet proven live. Planned = not yet built, intended. Not planned = deliberately out, with reason.

Note that we have not recorded a browser run of every DuckDB screen. "Implemented" here means the feature is built and tested against real DuckDB files, not that every screen has been clicked through by a person.

## What you can do today (Implemented)

### Connect and browse

- Register a DuckDB file as a connection and verify it. No password or server is needed.
- Browse a tree of your file: databases, attached databases, schemas, tables, columns, views, functions, indexes, constraints, sequences, types, macros, secrets and extensions.
- See which DuckDB version you are running and when its support ends, in the Versions and Backups tool.
- Search for objects by name, kind, comment, definition or column. (Built and declared; a live run is listed under In progress.)

![The database dashboard for a DuckDB file, with the object tree on the left and storage charts on the right. Look at the tree of schemas, tables and views on the left.](images/74-duckdb-server-dashboard.png)

### Browse and edit data

- Open a table's rows in the data viewer. Look at how the columns and values are shown in the grid.
- Edit rows, with the row's identity tracked so the right row is changed.
- See exact values for large numbers and nested types such as lists, structures, maps and unions.

![The data viewer showing three customer rows from a DuckDB table. Look at the column headers and the status line at the bottom with the row count and fetch time.](images/76-duckdb-browse-data.png)

### Design and change objects

- Create, change, rename, comment on and drop tables, views, indexes, sequences, types and macros through forms with a SQL tab.
- Add, rename, drop and comment on columns.
- Create and drop schemas and databases.
- Create and remove session secrets (stored passwords or keys for the current session) without showing their values.
- Inspect, install, load and update DuckDB extensions from reviewed sources.
- Attach and detach other DuckDB database files, and rename an attached database's alias.
- View and set DuckDB runtime settings for the session.
- List saved operation receipts (records of what was done).

![The right-click menu on a table named customers. Look at the entries Edit, Drop, Browse data, To Diagram, Generate SQL and Object operations.](images/75-duckdb-table-menu.png)

![The table editor for customers. Look at the Name and Schema fields and the Preview SQL and Apply buttons at the bottom right.](images/77-duckdb-table-editor.png)

### SQL editor

- Write SQL in the shared editor, with DuckDB-aware completion and a syntax check that uses DuckDB's own parser.
- Build queries visually, including common table expressions (named sub-queries), window functions and DuckDB's QUALIFY filter.
- Run DuckDB directive commands and SQL batches in a batch runner.
- Use SQL notebooks with DuckDB cells.

### Back up and restore

- Export a whole database to Parquet or CSV files in a new or empty folder, and import it back into the open file.
- Test a restore: the app restores an export into a throwaway database and compares objects and row counts.
- Take a physical snapshot of the file after a checkpoint (a checkpoint writes pending changes into the file), and restore it to a new location.
- Run a recovery drill on a copy of the file to check that its write-ahead log replays.
- Inspect and convert the file's storage version.
- Dump the whole database to a single SQL stream and reload it.

### Maintenance

- Run checkpoint, forced checkpoint, vacuum and analyze (statistics refresh) as reviewed actions. They are reached from the table and database menus (for example under Object operations) rather than a menu named Maintenance.

### Import and export

- Plan a reviewed COPY of CSV or Parquet data into or out of a table.
- Copy schema, data, or both between attached databases, with progress, cancel and receipts.
- Generate test data from recipes, limited to 32 tables and 5,000 rows.
- Use a DuckDB file as a data source in the Analytics module.

### Diagrams and schema design

- Capture a DuckDB file's structure as a diagram (the "Design from this database" shortcut and the To Diagram menu).
- Turn a diagram into a reviewed plan of native changes, and apply it for the changes the tool supports.

### Monitoring

- View display-only dashboards for the engine, the registered file and the database: file size, object counts, memory, extensions and attached files.
- Set how often the app samples these numbers and how long it keeps them.
- Set alert rules on three storage measures.
- Open the separate dashboard editor from a menu.

## In progress

- **Moving the shipped library to DuckDB 2.0.** Reason: the shipped library stays at 1.5.2 until the project decides. Support for the 1.5 line ends on 1 March 2027.
- **Evidence for the 1.5.2 build.** Reason: on the test machine two provenance tests failed because the installed DuckDB binary is not the exact build the evidence was recorded against. This is a record-keeping mismatch, not a found fault, but "every test passes on both versions" is not proven there.
- **Test results.** Reason: tests exist (46 files plus 15 browser-side test files). A partial run on 13 Dec had 56 passed and 1 failed in the first group, and a longer run stopped early at the same failure. The failures were the evidence mismatch above. A full pass count was not established, and the 2.0.1 results were not re-run.
- **Remaining diagram and schema changes.** Reason: some changes that need dependent objects to be rebuilt are not yet handled.
- **SQL editor depth.** Reason: smarter completion for computed arguments, function families and overloads is open. We also note the SQL formatter falls back to a PostgreSQL style rather than native DuckDB formatting.
- **Extensions and attachments.** Reason: remote database attachments, and copying from extension-backed foreign catalogs, remain open.
- **Saved monitoring history.** Reason: it is only used when a history store is configured. The history store is ScratchBird, and history testing is deliberately on hold.
- **Dashboard viewer routing, Search objects and Test restore live runs.** Reason: declared and tested in code, but not run live.
- **Recorded backups.** Reason: export, import and test restore write backup records. We have not confirmed that the physical snapshot and SQL dump paths are recorded the same way.
- **Saved test-data recipe revisions.** Reason: version history and conflict checks for saved recipes are not in place for DuckDB.
- **Browser check of every screen.** Reason: no browser run of all DuckDB screens is recorded. Windows and macOS are checked by separate platform teams.

## Planned

- Finish native diagram-to-schema transformations.
- Contextual completion for computed expressions, and native DuckDB SQL formatting.
- Reconcile installed extensions, file formats and storage settings with the declared list.
- Archive writers and history views, and a ScratchBird history round trip (testing on hold).
- A store for saved test-data recipe revisions.
- Change data capture for DuckDB, with stated limits. It is not yet decided whether it is in or out of this release.
- Remote attachments and broader storage transformations.
- Move the shipped library to DuckDB 2.0.
- A check that backup and restore are reachable from every intended menu.

## Not planned for Alpha 0.4

- **Users, roles and grants.** DuckDB is embedded and a file has no accounts.
- **Triggers and stored procedures.** DuckDB does not have them.
- **Server sessions, locks and server status.** There is no server process. The database dashboard shows file-level status instead.
- **Comments on schemas and databases.** DuckDB rejects them, so ScratchRobin does not offer them.
- **Re-keying encryption in place.** The pinned DuckDB has no such command. Re-keying is done by copying into a newly attached store.
- **Direct installing of extensions over HTTPS on the pinned build.** DuckDB itself refuses this.
- **The CYCLE and SEARCH options for recursive queries in the visual builder.** DuckDB 1.5.2 does not have them.
- **Outside vendor command-line tools.** ScratchRobin does not bundle them. It builds its own replacements.
- **Presenting a data export as a physical backup.** They are kept separate on purpose. Use the snapshot for a physical backup.
- **Showing secret values or storing key material.** This is a security rule.

## Known issues we have found

- The data viewer tab is titled with raw text such as `data: ["table","cdeadmin_demo",...` instead of the table name (finding 104). You can see this in the data viewer picture above.
- The database dashboard header shows two versions, "DuckDB 2.0.1 · Database · 1.5.2" (finding 106). We have not yet explained it. Do not treat either number as the version of your file until this is checked.
- The table menu has no entry named Maintenance, unlike some other engines (finding 101). Maintenance actions exist under Object operations. We are checking whether the layout is as intended.
- The ERD import from a live DuckDB file was tested with a real in-memory capture only. No file-based DuckDB connection was imported through the app (finding 55).
- The demo's saved Analytics job sample reported a DuckDB column problem when it was seeded (finding 6).
- Earlier, opening the data viewer for some engines including DuckDB failed with a "400" error because one server's view was reused for another. This was fixed on 13 Dec 2026 and checked in the running demo for DuckDB (finding 96).

Documentation last reviewed: 13 December 2026, from the source code and the running demo; see the [engine matrix](Engine-Status-Matrix).
