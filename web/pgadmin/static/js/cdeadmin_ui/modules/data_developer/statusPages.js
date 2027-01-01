/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Data Developer status pages, as docs/DATA_DEVELOPER.md states them (sections 5 to 9, 14; DD-D9 limits are first-class): each says what it does (the requirement ids) and its honest state (built, partly, not built),
// what exists today and what it waits on, so no surface opens to an empty area and nothing is offered as working that is not. ``member`` names an existing framework module that can be opened.
// ``connected`` marks one that reads connected databases (each does only what its rows say); the others have screens and no engine adapter.

export const STATUS_PAGES = Object.freeze([
  {
    id: 'source', label: 'Source control', summary: 'The structure of a database as files in Git, with history, branches and a remote; the files are the desired state.',
    waits: ['Nothing external for local commits; the push and pull credentials use the encrypted store'],
    rows: [
      ['DD-GIT-01', 'Export the live structure to files, one per object, in the engine\'s own SQL', 'partly', 'Built (above): one SQL file per object with a manifest of what could not be written. It uses the Schema Comparison capture for the six engines; a kind with no definition in the catalog is listed, not written. Not yet run against live databases of every engine.'],
      ['DD-GIT-06', 'Commit, branch, switch, diff, history and tag inside Studio', 'partly', 'Built (above): commit, branches, switch, tag, history, the differences and a file at a commit, local only, in Studio\'s own repositories (one folder per person). Not yet in the project\'s repository: that waits on the Project Manager.'],
      ['DD-GIT-07', 'Push and pull to a remote with credentials in the encrypted store; conflicts shown plainly (DD-D27)', 'partly', 'Built (27 December 2026): remote, pull, push and the conflict screen (Keep mine, Take theirs, Edit). Clone and an https remote are not exercised.'],
      ['DD-GIT-08', 'Associate branches with environments', 'not_built', 'Optional; waits on environments.'],
    ],
  },
  {
    id: 'compare', label: 'Compare', summary: 'Files against a live database, or two databases, with the differences, renames confirmed by a person, and a change plan.', member: 'schema-compare', connected: true,
    waits: ['Structure as files, for live-to-files and files-to-files', 'Deploy, to run a plan'],
    rows: [
      ['DD-CMP-01', 'Compare live to live, live to files and files to files', 'partly', 'Schema Comparison compares two connected databases of the six engines (live to live). Files do not exist yet. Firebird grants, collations and character sets are not compared.'],
      ['DD-CMP-02', 'Comparison options: whitespace, comments, grants, identifier case, system objects, kinds', 'partly', 'The options exist in Schema Comparison and are tested there; they have not been checked against each engine\'s captured facts.'],
      ['DD-CMP-03', 'Renames and moves proposed and confirmed by the person', 'partly', 'Built for the files plan (27 December 2026): rename and column-rename proposals with a mapping review. Not in live-to-live compare; pairing by hand is not offered.'],
      ['DD-CMP-04', 'A change plan in dependency order with destructive steps separate', 'partly', 'Schema Comparison writes create and drop statements; a change to an existing object is left as a comment, the order is not worked out from dependencies, and nothing is applied. Per-engine schema plan back ends run reviewed operations.'],
      ['DD-CMP-05', 'Export a plan as a migration file or SQL', 'partly', 'Migration scripts (plain SQL, Flyway, Liquibase, Atlas) are generated for an alter plan of a data model; nothing writes them to a repository.'],
    ],
  },
  {
    id: 'deploy', label: 'Deploy', summary: 'Run a reviewed plan against a target with the four safeguards, a receipt per step and an unknown outcome kept as unknown.',
    waits: ['Compare and change plans connected (above)', 'Environments (the promotion path is set in Data & Engine Manager)', 'The Project Manager calendar for the window check'],
    rows: [
      ['DD-DEP-01', 'Deploy a plan with the safeguards of DD-D8', 'partly', 'Built (27 December 2026) on the Source control surface: runs the files plan with the typed target name and each destructive step acknowledged. Not run against live PostgreSQL, MySQL, MariaDB or Firebird.'],
      ['DD-DEP-02', 'Drift check first: stop and show the difference if the target changed (a step, DD-D12)', 'partly', 'Built: step 3 of a deploy re-reads the database and stops if it is not what the plan was made against.'],
      ['DD-DEP-03', 'Pre-deploy snapshot: a structure snapshot of the touched objects, plus a file copy for SQLite, DuckDB and embedded Firebird (DD-D19)', 'partly', 'A structure snapshot is kept in the receipt (27 December 2026). A data snapshot is not offered and the limits table says why.'],
      ['DD-DEP-04', 'Window check against the Project Manager calendar; outside the window is a warning with a recorded reason (DD-D14)', 'not_built', 'Recorded as not checked with the person\'s reason; not yet read from the Project Manager calendar, which now exists.'],
      ['DD-DEP-05', 'Receipts per step, with unknown outcomes kept and never retried (DD-D17)', 'partly', 'A deploy keeps its own receipt per step in the repository (27 December 2026), unknown outcomes kept and never retried; it is not in the native-operation bus.'],
      ['DD-DEP-06', 'A reverse plan, offered only after steps were applied (DD-D16); never an undo', 'not_built', ''],
      ['DD-D4', 'Production needs the target\'s name typed, and each destructive step acknowledged', 'partly', 'Built for every deploy (27 December 2026): all targets are treated as production because the environment tag is not read yet.'],
    ],
  },
  {
    id: 'migrations', label: 'Migrations', summary: 'Numbered scripts generated from the difference between files and a target, run in order, with a record of what ran and drift flagged.',
    waits: ['Structure as files', 'The applied-migration record (a table in the target, mirrored in Studio\'s store)'],
    rows: [
      ['DD-GIT-03', 'Generate an ordered migration from files against a target, destructive steps flagged', 'partly', 'Built (27 December 2026): numbered scripts in dependency order by kind; a changed definition is a comment, never an ALTER.'],
      ['DD-GIT-04', 'Write and run numbered scripts and record which ran', 'partly', 'Built (27 December 2026): scripts run, the record kept in the target and mirrored in Studio. One target at a time.'],
      ['DD-GIT-05', 'Drift detection against files and against the recorded migrations (DD-D15: kept, not dropped)', 'partly', 'Built (27 December 2026): drift from the files and from the recorded migrations.'],
    ],
  },
  {
    id: 'move', label: 'Move data', summary: 'One wizard to import, export and transfer, with a mapping step, a preview of what will change and a report of rows not imported.', member: 'migration',
    waits: ['A common interface over the per-engine back ends'],
    rows: [
      ['DD-IO-01', 'Import CSV, TSV, JSON, XLSX, ODS and SQL with column mapping and a not-imported report', 'partly', 'The import wizard (27 December 2026) reads CSV, TSV, JSON, XLSX and ODS, maps columns, converts by type, previews and reports rejected rows, then writes in one transaction. SQL scripts are not imported by it. Per-engine imports remain in the engine dialogs.'],
      ['DD-IO-02', 'Export tables, results and structure to CSV, JSON, XLSX, ODS and SQL', 'partly', 'The Move data export (27 December 2026) writes chosen tables to CSV, TSV, JSON, XLSX, ODS or SQL (with definitions if asked). Query results are exported from the SQL editor; structure alone from Source control.'],
      ['DD-IO-03', 'Transfer structure and data between two targets, with a conversion table and the lossy items listed', 'partly', 'The transfer (27 December 2026) creates tables (columns and NOT NULL only) or adds to existing ones across the six engines through an editable conversion table, lists lossy conversions, and writes in chunks. Keys, constraints, indexes, defaults and routines are not carried; not resumable.'],
      ['DD-IO-04', 'Large transfers chunked and resumable, an unknown chunk never retried', 'partly', 'Built (27 December 2026): chunked, resumable, with progress; a chunk is settled by its count only.'],
      ['DD-IO-05', 'Show exactly what will change before it is applied', 'partly', 'Import shows the count to write, the count rejected and the first rows before it runs; transfer lists lossy conversions first.'],
    ],
  },
  {
    id: 'pipelines', label: 'Pipelines', summary: 'Read, transform and write nodes on a canvas, run inside Studio on a schedule, with lineage and an unknown outcome kept as unknown.', member: 'etl',
    waits: ['A pipeline runner with delegated credentials (the report scheduler pattern)', 'Files as endpoints'],
    rows: [
      ['DD-ETL', 'A pipeline designer with filter, project, map, join, lookup, aggregate, sort and union', 'partly', 'The Pipelines page (27 December 2026) builds a pipeline from typed controls over a table of a connected database (all eight steps), saves it, previews it (read only, up to 1,000 rows of each table) and runs it into a table, in one transaction, on the six engines. Files are not yet endpoints, a step takes one condition or output at a time (a map or filter chain does the rest), and the canvas of the framework screens is not used.'],
      ['DD-D25', 'Run states queued, running, done, failed and unknown; unknown never retried', 'partly', 'Runs are recorded as running, done, failed or unknown. A commit that is not confirmed, or a run whose process went away, is unknown; the same pipeline will not run again until a person has looked at the target and settled it. A run is started by a person and one runs at a time; nothing is queued. The maximum rows per run (100,000 from each table) is a starting figure, not a measured one.'],
      ['DD-ETL', 'Run while Studio is locked or minimised, with lineage and alerts', 'partly', 'Each run records its sources and target (lineage) and is journalled by outcome. Running on a schedule with delegated credentials (the report scheduler is the pattern), and alerts for a failed or stalled pipeline, are not built: a run uses the credentials of the person who starts it.'],
    ],
  },
  {
    id: 'capture', label: 'Change capture', summary: 'Capture changes from each engine with its own method and limits, a stated delivery guarantee and a saved position.', member: 'cdc', connected: true,
    waits: ['A log-based capture method', 'Running on a schedule'],
    rows: [
      ['DD-CDC', 'PostgreSQL logical decoding; MySQL and MariaDB binary log', 'partly', 'CDC Designer reads whether the server keeps a change log, whether the account may read it and the current position. Reading that log is not built; the capture on this page compares snapshots instead (next rows).'],
      ['DD-CDC', 'Capture of a table through a key on any of the six engines, a saved position, events to inspect, export and replay', 'partly', 'Change capture (27 December 2026) compares the table with the snapshot of the last pass and keeps inserts, updates (before and after) and deletes as events. It sees what changed between two passes, not every change made, needs nothing set up on the server, and is limited to 100,000 rows. It is the method the limits table states for DuckDB, used here for every engine; the log-based methods are not built.'],
      ['DD-CDC', 'SQLite session changesets; Firebird triggers or log', 'not_built', 'Not built; snapshot comparison covers these engines in the meantime.'],
      ['DD-D24', 'Sinks, and a schema change that stops the flow and asks (Add, Ignore, Stop)', 'partly', 'A sink is a table of a connected database, applied by key in one transaction; at-least-once, with an unknown delivery kept as unknown until a person settles it. A change to the columns stops the flow (the default) and offers Add or Ignore. Files are produced by export, not as a live sink, and a flow cannot yet feed a pipeline.'],
    ],
  },
  {
    id: 'replication', label: 'Replication', summary: 'Topology, lag, conflicts the engine reports, and a failover plan (a plan only, never executed by Studio).', member: 'replication', connected: true,
    waits: ['Background reading, so the history has no gaps', 'Reading several servers as one topology'],
    rows: [
      ['DD-REP', 'Topology, participants, links, lag history, events', 'partly', 'Replication Topology reads each connected PostgreSQL, MySQL, MariaDB and Firebird server: role, position, named peers and reported lag. The Replication history page (27 December 2026) keeps each reading, shows lag and link state over time and records events (role change, link down or up, lag over a limit you set, idle slot, new conflicts). Studio reads when asked; nothing watches in the background, and only one server at a time is read (the others it names are not connected to). Tried live on standalone PostgreSQL only.'],
      ['DD-REP', 'SQLite and DuckDB: not viable, with the reason', 'built', 'Stated in the limits table (an embedded file with no replication service).'],
      ['DD-D20', 'Conflicts the engine reports, read-only', 'partly', 'PostgreSQL standby query cancellations and subscription apply errors, and MySQL applier errors, are listed as the engine reports them. MariaDB shows its link errors only; Firebird reports none. Nothing is resolved by Studio. Tried live on standalone PostgreSQL (queries run, nothing to report); not on a replica.'],
      ['DD-REP', 'Failover as a plan only', 'partly', 'For a PostgreSQL, MySQL or MariaDB replica, a plan of checks (link, lag), risks (loss window, split brain) and steps with the statements and where each runs. It is never run and never run by Studio. Firebird is not planned. It knows only the one server it reads, not the rest of the topology.'],
    ],
  },
  {
    id: 'environments', label: 'Environments', summary: 'A connection is tagged with an environment (Development, Staging, Production); a promotion path orders them and production warns more loudly.',
    waits: ['The Environments page of Data & Engine Manager (DM-D18), where the path is set (built); Data Developer does not read the tag yet'],
    rows: [
      ['DD-ENV', 'Environment tags and a promotion path, shown read-only here (DD-D21)', 'not_built', ''],
      ['DD-DEP-07', 'Promote the same reviewed plan along the path, re-planned per target', 'not_built', ''],
    ],
  },
]);

export const statusPage = (id) => STATUS_PAGES.find((p) => p.id === id) || null;
