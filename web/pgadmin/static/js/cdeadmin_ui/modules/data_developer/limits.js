/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The limits table of the Data Developer (docs/DATA_DEVELOPER.md section 10, DD-LIM, DD-D9, DD-D19, DD-D20, DD-D23): for each feature and each engine, supported, limited (with the reason),
// not viable (with the reason) or still to establish. A cell is never blank and never claims more than the code does: "supported" for the back end means the back end exists, and the cell says
// when the connection to this module is not built. A new engine is added here with its states before it is called supported.

export const ENGINES = Object.freeze(['postgresql', 'mysql', 'mariadb', 'firebird', 'sqlite', 'duckdb']);
export const ENGINE_WORDS = Object.freeze({postgresql: 'PostgreSQL', mysql: 'MySQL', mariadb: 'MariaDB', firebird: 'Firebird', sqlite: 'SQLite', duckdb: 'DuckDB'});
export const STATE_WORDS = Object.freeze({supported: 'Supported', limited: 'Limited', not_viable: 'Not viable', unknown: 'To establish'});
// How a state shows (the shared status vocabulary: a glyph and a word, never colour alone).
export const STATE_MARK = Object.freeze({supported: 'ok', limited: 'warning', not_viable: 'idle', unknown: 'unknown'});

const all = (state, reason) => Object.fromEntries(ENGINES.map((e) => [e, {state, reason}]));
const DISCOVERY = 'Replication Topology reads the role, position, named peers and any reported lag. Failover and link control are not built.';
const SNAPSHOT_FILES = 'A structure snapshot of the objects the plan touches, plus a copy of the database file. A data snapshot is not offered.';
const SNAPSHOT_STRUCTURE = 'A structure snapshot of the objects the plan touches. A data snapshot is not offered, because the engine has no consistent way to take one without copying the whole database.';

export const FEATURES = Object.freeze([
  {id: 'structure_files', label: 'Structure as files (DD-GIT-01)', cells: all('unknown', 'Not built: no export of structure as files exists. The layout and per-engine limits are to be established.')},
  {id: 'compare_plan', label: 'Compare and change plan (DD-CMP)', cells: all('supported', 'Schema Comparison compares two connected databases and writes statements to review. Nothing is applied from it.')},
  {id: 'drift_check', label: 'Drift check before a deploy (DD-DEP-02)', cells: all('unknown', 'Not built; to be established per engine.')},
  {id: 'snapshot', label: 'Pre-deploy snapshot (DD-DEP-03, DD-D19)', cells: {
    postgresql: {state: 'limited', reason: SNAPSHOT_STRUCTURE}, mysql: {state: 'limited', reason: SNAPSHOT_STRUCTURE}, mariadb: {state: 'limited', reason: SNAPSHOT_STRUCTURE},
    firebird: {state: 'limited', reason: `${SNAPSHOT_STRUCTURE} An embedded database also gets a file copy.`}, sqlite: {state: 'limited', reason: SNAPSHOT_FILES}, duckdb: {state: 'limited', reason: SNAPSHOT_FILES}}},
  {id: 'import_export', label: 'Import and export (DD-IO)', cells: all('supported', 'Per-engine import and export exist in the engine dialogs; one interface over them is not built.')},
  {id: 'test_data', label: 'Test data (DD-TD-01)', cells: {...all('supported', 'Opens the engine\'s own test-data dialog from the Test data tab.'),
    firebird: {state: 'supported', reason: 'Through the engine\'s data actions.'}}},
  {id: 'masked_copy', label: 'Masked copy (DD-TD-03)', cells: all('supported', 'Built: seven rules, deterministic so joins still match, with a report. Rows are copied through the engine\'s own driver.')},
  {id: 'replication', label: 'Replication management (DD-REP)', cells: {
    postgresql: {state: 'supported', reason: DISCOVERY}, mysql: {state: 'supported', reason: DISCOVERY}, mariadb: {state: 'supported', reason: DISCOVERY},
    firebird: {state: 'limited', reason: 'Replication Topology reads the replica mode and publication. Firebird does not tell a client its peers or lag.'},
    sqlite: {state: 'not_viable', reason: 'An embedded file with no replication service.'}, duckdb: {state: 'not_viable', reason: 'An embedded file with no replication service.'}}},
  {id: 'replication_conflicts', label: 'Replication conflicts (DD-D20)', cells: {
    ...all('unknown', 'Studio shows the conflicts the engine itself reports, read-only, with the engine\'s own message and resolves none. What each engine can report is to be established.'),
    sqlite: {state: 'not_viable', reason: 'No replication.'}, duckdb: {state: 'not_viable', reason: 'No replication.'}}},
  {id: 'migration_record', label: 'Applied-migration record (DD-D23)', cells: all('unknown', 'A small table in the target database mirrored in Studio\'s store, which adds a table to the target and says so in the plan. Not built.')},
  {id: 'etl_endpoint', label: 'Pipeline (ETL) endpoint (DD-ETL)', cells: all('unknown', 'No pipeline runner exists; to be established.')},
  {id: 'cdc', label: 'Change capture (DD-CDC)', cells: {
    postgresql: {state: 'supported', reason: 'Logical decoding with a slot; needs wal_level = logical, and an unconsumed slot holds back the log. CDC Designer reads this; it does not capture.'},
    mysql: {state: 'supported', reason: 'Binary-log reception; needs row-based logging and a replication user. CDC Designer reads this; it does not capture.'},
    mariadb: {state: 'supported', reason: 'Binary-log reception; needs row-based logging and a replication user. CDC Designer reads this; it does not capture.'},
    firebird: {state: 'limited', reason: 'Capture through triggers into a change table (adds write cost and misses DDL) or the replication log if replication is configured. Not built.'},
    sqlite: {state: 'limited', reason: 'Session-extension changesets: only changes made through a connection with the session attached are seen. Back-end modules exist; not connected.'},
    duckdb: {state: 'limited', reason: 'Snapshot comparison on a polling interval: not real time, and no row history between polls. Not built.'}}},
]);

// The rows for one engine, in table order, each {id, label, state, reason}. An engine the table does not know is not guessed: every cell says to establish it.
export function limitsFor(engine) {
  const known = ENGINES.includes(engine);
  return FEATURES.map((f) => {
    const cell = known ? f.cells[engine] : {state: 'unknown', reason: 'This engine is not in the limits table yet; it is added with its states before it is called supported.'};
    return {id: f.id, label: f.label, ...cell};
  });
}

export function summaryFor(engine) {
  const counts = {supported: 0, limited: 0, not_viable: 0, unknown: 0};
  limitsFor(engine).forEach((r) => { counts[r.state] += 1; });
  return counts;
}

// The engine id of a connection entry: the six the table knows by name, otherwise the entry's own text (so an unknown engine says it is unknown).
export function engineOf(entry) {
  const raw = String(entry?.engine || '').toLowerCase();
  return ENGINES.find((e) => raw === e || raw.startsWith(e)) || raw;
}
