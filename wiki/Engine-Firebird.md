# Firebird in ScratchBird Studio Alpha 0.4

Firebird is a free, long-established database. Many small businesses and desktop programs use it, either as a server or as a single file.

ScratchBird Studio can work with both kinds: a Firebird server on the network, and a Firebird database file opened directly on your own computer ("embedded"). You can browse and edit data, design tables, run maintenance, back up, watch the server's health and manage users. The tested version is Firebird 5.0.4. Versions 3.0 and 4.0 are accepted, but they have been tested much less (see "In progress").

## At a glance

Counts were recounted from the source files on 13 Dec 2026.

| Item | Count |
| --- | --- |
| Kinds of database object the app understands | 30 (plus a "metric" kind used for monitoring) |
| Ready-made actions (backup, maintenance, security and so on) | 44 |
| Edit forms | 26 |
| Menu and tool entries | 49 |
| Test files with "firebird" in the name | about 300 |
| Supported versions | 5.0.4 tested; 3.0 and 4.0 accepted; 2.5 and older refused |

**Status legend.** Implemented = built and in the app, and automated tests exist. In progress = only partly there, dependent on an outside tool, or not yet proven. Planned = not yet built, intended. Not planned = deliberately out, with the reason.

"Implemented" does not mean that a person has tried it. So far only one part of Studio, the Data Developer module, has been tried from start to end in a browser. The rest of this page was checked by reading the code. Finding numbers on this page refer to the project's [list of findings](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md). The pictures on this page were taken on 31 December 2026.

## What you can do today (Implemented)

### Connect and set up

- Register a Firebird database you already have, or create a new one through a Firebird server.
- Open a Firebird database file directly on your computer, with no server (the "embedded" route).
- Copy or move a saved connection to another place without touching the database itself.
- Turn on wire encryption and compression for a connection.
- Start a Firebird server in a Docker container. This works only in the desktop app, and has been checked on Linux only.
- Recreate a database as an empty one, with two separate confirmations so nothing is lost by accident.

### Browse your database

- See your database as a tree: tables, views, columns, indexes, triggers, procedures, functions, packages, sequences, domains, users, roles and more.
- Search names, comments and code across your registered databases.
- Start a new cube, a query data source or a screen mock-up straight from a table.

![The Firebird database dashboard with the object tree on the left](images/64-firebird-server-dashboard.png)

*Look at the tree on the left, which lists the groups inside a Firebird database (Monitoring, Programming, Security, System), and at the live figures on the right.*

![Right-click menu on the CUSTOMERS table](images/65-firebird-table-menu.png)

*Look at the right-click menu on the table: Edit, Drop, Browse data, To Diagram, Maintenance, Security and authorization, and more.*

### Browse and edit data

- Open a table's rows in a grid and page through the fetched rows.
- View and edit long text and binary values (BLOBs), including the difference between "empty" and "no value". A value can be loaded from or saved to a file up to 1 MiB.
- Generate the SQL for chosen rows (insert, update, update-or-insert) so you can review it before using it.
- Generate test data with rules you choose, such as random or sequential values and how often to leave a value empty.

![Table rows in the data grid](images/66-firebird-browse-data.png)

*Look at the three customer rows in the grid and, along the bottom, the connection name and the "Editable (PK)" marker.*

### Design and change objects

- Create, change and drop views, indexes, procedures, functions, packages, triggers, sequences, domains, exceptions and more, using forms.
- Create and drop tables, and add, drop and rename their columns. Changing an existing column or constraint in the table form is refused (see "In progress").
- Preview the SQL before you apply it.
- Reorder the columns of a table with a preview.
- Rebuild a table with its data after a reviewed change.
- Edit object comments and set who may use an object (grant and revoke).
- Insert ready-made SQL templates for common statements.
- Set the next value of a sequence.

![Edit form for the CUSTOMERS table](images/68-firebird-table-editor.png)

*Look at the edit form: a name, a table kind and a comment, with Preview SQL and Apply buttons at the bottom.*

### SQL editor

- Run SQL and Firebird's procedure language: the selected text, the current statement, or from the cursor onward.
- Open and save script files.
- Get suggestions for keywords and for the names of loaded objects, and format SQL.
- Search and reuse your past statements, kept per user and per database. History is off until you turn it on.
- Show, as text, how Firebird plans to run a query, and measure it with Firebird's profiler.
- Set session options such as transaction behaviour and timeouts.
- Listen for Firebird events and see how often they fire.
- Manage the pool of external connections that Firebird keeps.

### Backup and restore

- Back up a database to a file on the server, split into volumes if you wish, with filters, compression and encryption keys.
- Restore a backup, with options for where the files go.
- Take a "level" backup in the physical style and restore it, and switch backup mode on and off.
- Run a test restore: restore a backup into a scratch database, compare objects and row counts, then remove it.
- Keep a record of each backup or restore and whether it passed or failed.

These use Firebird's own service interface built into Studio. They do not run the separate `gbak` or `nbackup` programs, even though some menu titles still use those names.

### Maintenance

- Sweep, validate and repair a database.
- Shut a database down and bring it back online.
- Change page cache size, sweep interval, space reservation, write mode, access mode and SQL dialect.
- Create and remove shadows (live copies) and add database files.
- Look at database statistics.
- List stuck "two-phase commit" transactions and commit or roll them back.
- Refresh the statistics of an index, one index at a time.
- Read the database's lock table and show it in readable form, without the Firebird tool that normally does this. See the limits under "In progress".
- Move an older database file to a newer on-disk format.
- Edit Firebird's server configuration files and add plug-ins. See the limits under "In progress".

![The Maintenance submenu on the table menu](images/67-firebird-maintenance-menu.png)

*Look at the Maintenance submenu opened from the table's right-click menu, which offers "Reorder columns".*

### Security and users

- List, create, change and drop server users.
- Manage roles, who belongs to them, and who may do what.
- Manage authentication mappings, including the Windows administrator mapping.
- Encrypt or decrypt a database at rest. Firebird's own plug-ins do the encryption, and the server must have one installed.

### Monitoring

- Open a server dashboard and a database dashboard. They only display; changes are made in a separate dashboard editor.
- Set up a dedicated monitoring account so figures are collected when nobody has the dashboard open.
- See the server status block: version, connections, running statements, page size and counters.
- List current connections, and cancel a statement or end a connection, each with a typed confirmation.
- Keep a local history of the figures (off unless switched on) and set alerts on six Firebird measurements.

### Import, export and design

- Export the structure of a database, its data, or both, as a script.
- Import a data archive with checks before anything is stored.
- Turn a database into a diagram ("Design from this database"), compare what you designed with what is live, and generate the matching Firebird statements.

## In progress

### Limits that apply to all six databases

These were found on 31 December 2026 by reading the code. None is repaired yet.

- **Data viewer:** sorting and filtering work only on the rows already fetched, not on the whole table, even where the screen says the server did it (finding 156). Exports also hold only fetched rows. Redo does nothing (finding 159). An UPDATE statement copied or exported from a table without a known key can match the wrong rows, so read it before you run it (finding 157).
- **SQL editor:** a query that takes more than one minute is reported as failed, although the database may still be running it (finding 172).
- **Notebooks:** you can write and save a notebook of notes and SQL, but you cannot run its SQL yet. The screen with the Run button is not shown in the program (finding 176).
- **Monitoring:** collection has to be switched on again each time Studio restarts. Collected values are kept on disk only if you switch history on in the monitoring policy.
- **Command Line:** Firebird is the only database whose statements run in this console (finding 292). It shows at most 50 rows. Your changes are not saved until you type COMMIT, and closing the tab does not end the session (finding 295).

### Limits for this database

- **Changing an existing column or constraint.** The table form lets you edit it and then refuses to apply the change (finding 167).
- **Work on the server machine.** The lock table report, configuration files, plug-ins, version migration and replication work only on Linux, with Firebird 5.0.4, on the same computer as the server. For a server reached over the network, a permission file must first be written by hand.
- **Large values in the SQL editor.** You can page through rows, but a large value or an array cannot be opened there (finding 307). The data viewer has its own editor for large values.
- **Syntax check.** There is none for Firebird in the SQL editor.
- **Automatic commit.** If the commit after a statement fails, the screen still shows success (finding 173).
- **Create statement of a table.** The Properties page does not show it. A create script from the menu does.
- **Replication set-up.** The workflow still calls Firebird's `nbackup` and `gfix` programs. It stays in progress until Studio does this itself.
- **Opening Firebird's `isql` terminal.** This starts your own copy of `isql`, from the desktop app on Linux only. It cannot be started for an embedded database (finding 299).
- **Maintenance over a network link.** Many of these actions are proven through the local route. A test notes that Firebird 5.0.3 refuses several of them over a network connection, and network proof for each is not recorded.
- **Older-format upgrade over a network.** The embedded upgrade is verified. The network version has only been tried when no upgrade was needed.
- **Drop of lingering connections.** The action exists, but Firebird gives no way to read the result back, so the app shows it as "acknowledged", not "observed".
- **Managed trace.** There is a screen for it, but the trace is kept in memory only and is lost when Studio stops. Server-wide capture and audit configuration are outstanding.
- **ScratchBird as the long-term history store for dashboards.** The local history file works. The ScratchBird history target is not tested yet.
- **Firebird 3.0 and 4.0.** Connecting and listing objects were run live. Each action was not.
- **Test restore depth.** It compares objects and row counts only, not indexes, generator values or grants.
- **Windows and macOS.** Docker start-up, `isql` launch and local maintenance are qualified on Linux only. Windows and macOS belong to the platform teams.
- **Embedded files.** Connection lists and server-wide user management are not offered for an embedded file, and local user management was not confirmed.
- **Whole-suite run in one process.** This used to crash with a segmentation fault inside the Firebird driver. The cause was a test, not the product: a migration test generated a script that never closed its database engine, so a pooled connection was cleaned up late and the driver failed. The test now closes it. On 19 Dec 2026 all 300 Firebird test files ran together in one process against a live Firebird 5.0.4 server: 11,656 passed, none failed, none skipped, no crash, in 39 minutes.
- **Per-action live proof.** Our record says each of the 44 actions was run against a live Firebird. Our run on 13 Dec did not repeat it, because it needs a setting that was not supplied.
- **Reconciliation of the full catalog.** Matching every capability against current source is still open for network and embedded separately.

## Planned

- Finish the remaining trace capture, and keep traces on disk.
- Qualify the network older-format upgrade.
- Test Firebird 3.0 and 4.0 beyond connecting and listing.
- Record backup and restore history for every route.
- Windows and macOS qualification of the desktop tools.
- Replace the remaining `nbackup` and `gfix` calls in replication with built-in code.
- Acceptance of ScratchBird as the dashboard history store.
- Change capture for Firebird, with its stated limits.
- Ship Firebird support as a signed, separate driver pack.

## Not planned for Alpha 0.4

- **Bundling Firebird's command-line tools** (`gbak`, `nbackup`, `gfix`, `isql`, `gstat`). Reason: Studio aims to do these jobs with its own code, and does so for most of them. People who want them install them from Firebird.
- **Firebird 2.5 and older.** Reason: the Firebird project no longer supports them.
- **Firebird 6.0.** Reason: still in development, not admitted yet.
- **Newer-version syntax from other tools** (external CSV tables, newer EXPLAIN). Reason: not valid in 5.0.4.
- **Clearing a single database from the external connection pool.** Reason: Firebird 5.0.4 rejects it, and we do not fake it.
- **Our own encryption.** Reason: Firebird's plug-ins do it.
- **Made-up replication numbers as monitoring data.** Reason: they would be false.
- **Editing controls inside the dashboard viewer.** Reason: the viewer is display-only by design.
- **Server uptime.** Reason: Firebird does not report it, and the form says so.
- **Which connection holds a lock.** Reason: Firebird does not report it, so the screen says so.
- **A separate "sessions and locks" screen.** Reason: sessions are tree objects by design.
- **Closed-source Firebird extensions.** Reason: Alpha covers the open-source engine; we found none specific to Firebird.

## Known issues we have found

- The data viewer once showed an error ("request failed") for Firebird because it reused the wrong server's data (finding 96). This was fixed on 13 Dec 2026 and verified in the running demo for Firebird.
- The demo Firebird database contains a leftover test table named `test`, which appears in the screenshots on this page (finding 100).
- The registration form needs a typed password even for a test account that has none (finding 59).
- Test runs on 19 Dec 2026 against a live Firebird 5.0.4 server. First pass, 300 files run one at a time: 11,649 passed, none skipped and 7 failed in 3 files. All 7 were fixed the same day: five were test drift (the form tests had not been updated for Test restore and the attachment cancel and end actions) and two were stale evidence (the embedded-attachment proof recorded the hash of a source file that had since changed, so it was regenerated from a fresh run of the embedded qualification). The lock-table timing failure of 13 December did not recur. Final pass after the fixes, all 300 files in one process: 11,656 passed, none failed. The live qualification matrix and the scripts that start their own servers were not run.
- A fuller run of the whole test suite has not been repeated since the latest changes. The last recorded whole run (28 Nov 2026) is out of date.
- Importing a Firebird database into a diagram was verified live on Firebird 5.0.4 (finding 55).

Test results on this page are dated where they appear; the latest are from 19 December 2026. See also the [engine matrix](Engine-Status-Matrix).

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
