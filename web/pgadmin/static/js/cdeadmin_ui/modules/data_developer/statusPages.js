/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Data Developer surfaces that are not built, as docs/DATA_DEVELOPER.md states them (sections 5 to 9, 14; DD-D9 limits are first-class): each says what it will do (the requirement ids), what
// exists today and what it waits on, so no surface opens to an empty area and nothing is offered as working that is not. ``member`` names an existing framework module that can be opened to
// look at, labelled as not connected: those frameworks have screens and no engine adapters (verified 6 December 2026), so they are not presented as the feature.

export const STATUS_PAGES = Object.freeze([
  {
    id: 'source', label: 'Source control', summary: 'The structure of a database as files in Git, with history, branches and a remote; the files are the desired state.',
    waits: ['Nothing external for local commits; the push and pull credentials use the encrypted store'],
    rows: [
      ['DD-GIT-01', 'Export the live structure to files, one per object, in the engine\'s own SQL', 'not_built', 'No structure-as-files export exists. Design DDN text can be written to a linked Git worktree from the ERD designer (Git Sync), which is the design, not the database.'],
      ['DD-GIT-06', 'Commit, branch, switch, diff, history and tag inside Robin', 'partly', 'A local Git store with commit, history and read-back exists for Analytics jobs (bi_jobs/git_store.py); it is not used for database structure.'],
      ['DD-GIT-07', 'Push and pull to a remote with credentials in the encrypted store; conflicts shown plainly (DD-D27)', 'partly', 'Clone, pull (fast-forward only) and push exist for Analytics jobs; no conflict screen.'],
      ['DD-GIT-08', 'Associate branches with environments', 'not_built', 'Optional; waits on environments.'],
    ],
  },
  {
    id: 'compare', label: 'Compare', summary: 'Files against a live database, or two databases, with the differences, renames confirmed by a person, and a change plan.', member: 'schema-compare',
    waits: ['An engine adapter for the Schema Compare framework (none is registered)', 'Structure as files, for live-to-files and files-to-files'],
    rows: [
      ['DD-CMP-01', 'Compare live to live, live to files and files to files', 'partly', 'Back-end catalogue comparison exists for the six engines (reached through each engine\'s own dialogs). The Schema Compare framework has screens and no adapter; files do not exist yet.'],
      ['DD-CMP-02', 'Comparison options: whitespace, comments, grants, identifier case, system objects, kinds', 'partly', 'The options exist in the framework and are tested; not connected to an engine.'],
      ['DD-CMP-03', 'Renames and moves proposed and confirmed by the person', 'not_built', 'The Mapping Review screen exists in the framework only.'],
      ['DD-CMP-04', 'A change plan in dependency order with destructive steps separate', 'partly', 'Per-engine schema plan back ends exist for all six; reviewed operations run them.'],
      ['DD-CMP-05', 'Export a plan as a migration file or SQL', 'partly', 'Migration scripts (plain SQL, Flyway, Liquibase, Atlas) are generated for an alter plan of a data model; nothing writes them to a repository.'],
    ],
  },
  {
    id: 'deploy', label: 'Deploy', summary: 'Run a reviewed plan against a target with the four safeguards, a receipt per step and an unknown outcome kept as unknown.',
    waits: ['Compare and change plans connected (above)', 'Environments (the promotion path is set in Data & Engine Manager)', 'The Project Manager calendar for the window check'],
    rows: [
      ['DD-DEP-01', 'Deploy a plan with the safeguards of DD-D8', 'not_built', ''],
      ['DD-DEP-02', 'Drift check first: stop and show the difference if the target changed (a step, DD-D12)', 'not_built', ''],
      ['DD-DEP-03', 'Pre-deploy snapshot: a structure snapshot of the touched objects, plus a file copy for SQLite, DuckDB and embedded Firebird (DD-D19)', 'not_built', 'A data snapshot is not offered and the limits table says why.'],
      ['DD-DEP-04', 'Window check against the Project Manager calendar; outside the window is a warning with a recorded reason (DD-D14)', 'not_built', 'Waits on the calendar, which is not built.'],
      ['DD-DEP-05', 'Receipts per step, with unknown outcomes kept and never retried (DD-D17)', 'partly', 'The native-operation review keeps receipts for the operations it runs; there is no deploy receipt.'],
      ['DD-DEP-06', 'A reverse plan, offered only after steps were applied (DD-D16); never an undo', 'not_built', ''],
      ['DD-D4', 'Production needs the target\'s name typed, and each destructive step acknowledged', 'not_built', ''],
    ],
  },
  {
    id: 'migrations', label: 'Migrations', summary: 'Numbered scripts generated from the difference between files and a target, run in order, with a record of what ran and drift flagged.',
    waits: ['Structure as files', 'The applied-migration record (a table in the target, mirrored in Robin\'s store)'],
    rows: [
      ['DD-GIT-03', 'Generate an ordered migration from files against a target, destructive steps flagged', 'not_built', ''],
      ['DD-GIT-04', 'Write and run numbered scripts and record which ran', 'not_built', 'Where the record lives was decided (DD-13.1): the target, mirrored in Robin.'],
      ['DD-GIT-05', 'Drift detection against files and against the recorded migrations (DD-D15: kept, not dropped)', 'not_built', ''],
    ],
  },
  {
    id: 'move', label: 'Move data', summary: 'One wizard to import, export and transfer, with a mapping step, a preview of what will change and a report of rows not imported.', member: 'migration',
    waits: ['A common interface over the per-engine back ends'],
    rows: [
      ['DD-IO-01', 'Import CSV, TSV, JSON, XLSX, ODS and SQL with column mapping and a not-imported report', 'partly', 'Per-engine import exists in the engine dialogs. XLSX and ODS files can now be read (spreadsheet/, 7 December 2026) and are used by the Project Manager asset import; no data-import wizard uses them.'],
      ['DD-IO-02', 'Export tables, results and structure to CSV, JSON, XLSX, ODS and SQL', 'partly', 'The shared result-export service and the SQL editor export CSV, JSON, XLSX, ODS and more; structure export is per-engine.'],
      ['DD-IO-03', 'Transfer structure and data between two targets, with a conversion table and the lossy items listed', 'not_built', 'No cross-engine transfer service was found.'],
      ['DD-IO-04', 'Large transfers chunked and resumable, an unknown chunk never retried', 'not_built', ''],
      ['DD-IO-05', 'Show exactly what will change before it is applied', 'not_built', ''],
    ],
  },
  {
    id: 'pipelines', label: 'Pipelines', summary: 'Read, transform and write nodes on a canvas, run inside Robin on a schedule, with lineage and an unknown outcome kept as unknown.', member: 'etl',
    waits: ['A pipeline runner with delegated credentials (the report scheduler pattern)', 'Engine adapters for the ETL framework'],
    rows: [
      ['DD-ETL', 'A pipeline designer with filter, project, map, join, lookup, aggregate, sort and union', 'partly', 'The designer, mapping editor, preview, schedule and run monitor screens exist in the framework and are tested; there is no runner and no adapter.'],
      ['DD-D25', 'Run states queued, running, done, failed and unknown; unknown never retried', 'not_built', ''],
      ['DD-ETL', 'Run while Robin is locked or minimised, with lineage and alerts', 'not_built', 'The report scheduler (report_scheduler/) is the pattern to reuse.'],
    ],
  },
  {
    id: 'capture', label: 'Change capture', summary: 'Capture changes from each engine with its own method and limits, a stated delivery guarantee and a saved position.', member: 'cdc',
    waits: ['An adapter connecting the CDC framework to the existing capture back ends'],
    rows: [
      ['DD-CDC', 'PostgreSQL logical decoding; MySQL and MariaDB binary log', 'partly', 'Back ends exist (postgresql_logical_stream.py, continuous_binlog_service.py); not connected to the CDC framework.'],
      ['DD-CDC', 'SQLite session changesets', 'partly', 'Back-end modules exist; not connected.'],
      ['DD-CDC', 'Firebird (triggers or log) and DuckDB (polling)', 'not_built', 'No capture code was found; the limits table states each method.'],
      ['DD-D24', 'Sinks, and a schema change that stops the flow and asks (Add, Ignore, Stop)', 'not_built', ''],
    ],
  },
  {
    id: 'replication', label: 'Replication', summary: 'Topology, lag, conflicts the engine reports, and a failover plan (a plan only, never executed by Robin).', member: 'replication',
    waits: ['An adapter connecting the Replication framework to the existing back ends'],
    rows: [
      ['DD-REP', 'Topology, participants, links, lag history, events', 'partly', 'Back ends exist for PostgreSQL, MySQL and Firebird and are reached through each engine\'s tools menu; the framework has no adapter. A MariaDB replication back end was not found.'],
      ['DD-REP', 'SQLite and DuckDB: not viable, with the reason', 'built', 'Stated in the limits table (an embedded file with no replication service).'],
      ['DD-D20', 'Conflicts the engine reports, read-only', 'not_built', ''],
      ['DD-REP', 'Failover as a plan only', 'not_built', ''],
    ],
  },
  {
    id: 'environments', label: 'Environments', summary: 'A connection is tagged with an environment (Development, Staging, Production); a promotion path orders them and production warns more loudly.',
    waits: ['The Environments page of Data & Engine Manager (DM-D18), where the path is set; it is not built'],
    rows: [
      ['DD-ENV', 'Environment tags and a promotion path, shown read-only here (DD-D21)', 'not_built', ''],
      ['DD-DEP-07', 'Promote the same reviewed plan along the path, re-planned per target', 'not_built', ''],
    ],
  },
]);

export const statusPage = (id) => STATUS_PAGES.find((p) => p.id === id) || null;
