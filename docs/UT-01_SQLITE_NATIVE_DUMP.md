# UT-01: SQLite SQL dump as a library function

Status: specification and verification suite written 12 December 2026, before the implementation. Owner decisions: audit decision 5 (replace the matched `sqlite3` CLI), deadline Alpha .4. Package id UT-01 in `DATA_ENGINE_UTILITY_AUDIT.md`.

## 1. Purpose

`export_sql_dump` (operation `sqlite_sql_dump_exchange`) produced its script by running `sqlite3 .dump` from a provenance-matched CLI. It now produces the script in process, with the SQLite library the application already uses, and no external executable.

The SQLite shell is in the public domain, so its `.dump` logic (statement order, which objects are dumped, how virtual tables and `sqlite_sequence` are restored) is followed directly. Sources used: SQLite 3.53.0 `shell.c` (`.dump`, `dump_callback`, `tableColumnList`, `printSchemaLine`) and its observed output.

## 2. Fixed goals

The work is finished when all of these hold. Each has a test in `tools/tests/test_sqlite_native_dump.py`.

| Goal | Statement | Test |
|---|---|---|
| G1 | **Replay fidelity.** Replaying the dump into an empty database gives the same user schema (`sqlite_schema.sql` text per object) and the same rows in every user table, comparing storage class and exact value | `test_replay_fidelity` |
| G2 | **Exact numbers.** INTEGER values over the full 64-bit range, REAL values (including `0.1`, `1e300`, `5e-324`, `-0.0`, and infinities) round-trip bit for bit | `test_numbers_exact` |
| G3 | **Exact text.** TEXT with newlines, carriage returns, tabs, other control characters, backslash sequences such as a literal `\n`, quotes, non-ASCII, embedded NUL and invalid UTF-8 round-trips byte for byte | `test_text_exact` |
| G4 | **Exact blobs.** BLOB values, including empty and zero-filled, round-trip | in G1 fixture |
| G5 | **CLI structure.** For the same database and the same SQLite version, the non-data statements match the CLI's, in the same order, and each table has the same number of `INSERT` statements | `test_structure_matches_cli` (skipped, reported, when no CLI of the library's version exists) |
| G6 | **Option behaviour.** `data_only` omits the transaction wrapper and all schema; `exclude_system` omits `sqlite_sequence` and `sqlite_stat*`; `tables` restricts output to named tables and the shadow tables of named virtual tables | `test_options` |
| G7 | **Special objects.** AUTOINCREMENT sequences, `WITHOUT ROWID` tables, virtual tables with shadow tables (FTS5), views, triggers, indexes, `ANALYZE` data, reserved-word and quoted identifiers | `test_special_objects` |
| G8 | **Read only.** The source file is never modified (bytes identical) and a read-only file can be dumped | `test_source_unchanged` |
| G9 | **Consistent.** The dump reads one snapshot; a write committed during the dump does not appear in it | `test_single_snapshot` |
| G10 | **Bounded.** Output over `max_bytes` fails with the existing budget error, before the whole dump is held in memory | `test_budget` |
| G11 | **No external process.** The dump runs with process creation disabled | `test_no_external_process` |
| G12 | **Existing contract kept.** `export_sql_dump` returns the same keys as before (`format`, `byte_length`, `sha256`, `fidelity`, `warnings`, `script_preview`, `artifact_saved`, `process_receipt` is replaced by `engine`), writes the private artifact the same way, and `apply_sql_script_import` accepts the output | `test_export_contract` |

## 3. Output specification

The script is UTF-8 text. Statements end with `;` and a line feed.

1. Unless `data_only`: `PRAGMA foreign_keys=OFF;` then `BEGIN TRANSACTION;`.
2. **Tables**, in the order of `sqlite_schema` rowid, with `sqlite_sequence` last, for every `type='table'` row that has SQL and matches the table filter:
   - `sqlite_sequence`: unless `exclude_system`, and only when it has rows: `PRAGMA writable_schema=ON;` (once), `CREATE TABLE IF NOT EXISTS sqlite_sequence(name,seq);`, `DELETE FROM sqlite_sequence;`, then its rows as `INSERT`.
   - `sqlite_stat1`, `sqlite_stat4` (any `sqlite_stat?`): unless `exclude_system`: `ANALYZE sqlite_schema;` (omitted with `data_only`), then rows.
   - any other `sqlite_*` table: skipped.
   - with `data_only`: no schema statement.
   - a virtual table (`CREATE VIRTUAL TABLE ...`): `PRAGMA writable_schema=ON;` (once) and `INSERT INTO sqlite_schema(type,name,tbl_name,rootpage,sql)VALUES('table',<name>,<name>,0,<sql>);` with single quotes doubled; no rows (its shadow tables carry the data).
   - other tables: the stored `CREATE TABLE` text, rewritten to `CREATE TABLE IF NOT EXISTS` when it begins `CREATE TABLE` followed by a quote character, as the shell does. A stored statement containing `--` or `/*` is terminated so that the `;` is not swallowed by a comment.
   - then, for a real table, one `INSERT INTO "<table>" VALUES(...);` per row. Columns come from `PRAGMA table_info` (hidden and generated columns are not inserted), selected in table order without `ORDER BY`. Rowids are not preserved.
3. **Other objects**, unless `data_only`: stored SQL of every `index`, `trigger` and `view`, ordered by type descending (views, triggers, indexes) then rowid, each followed by `;`.
4. `PRAGMA writable_schema=OFF;` if it was turned on.
5. Unless `data_only`: `COMMIT;`.

There is no `/* WARNING ... */` header; the importer ignores comments either way.

Identifiers in `INSERT` are always double-quoted with `"` doubled inside.

### Value literals

| Stored value | Literal | Note |
|---|---|---|
| NULL | `NULL` | |
| INTEGER | decimal | |
| REAL | shortest decimal that round-trips (`repr`) | `inf` → `9.0e+999`, `-inf` → `-9.0e+999`; `-0.0` stays `-0.0` |
| TEXT, valid UTF-8, no control characters other than TAB | `'...'` with `'` doubled | backslash is literal |
| TEXT with control characters 0x01-0x1F other than TAB | segments joined with `||`, each control character as `char(n)` | no `replace()` placeholder, so a literal `\n` is safe, and it works on SQLite 3.35 and up (no `unistr`) |
| TEXT with NUL, or not valid UTF-8 | `CAST(X'<hex>' AS TEXT)` | exact bytes |
| BLOB | `X'<hex>'` (lower case hex) | |

### Divergence from the CLI (owner informed)

The 3.53.0 CLI writes REAL with 15 significant digits (losing precision and the sign of `-0.0`), and older CLIs substitute `\n` placeholders that corrupt text containing a literal `\n`. The native dump does not copy those losses; G1 to G3 take priority over byte equality with the CLI. Statement structure (G5) is kept.

The `tables` filter matches exact table names, case-insensitively, not LIKE patterns as the CLI does. Indexes, triggers and views are included when they belong to a selected table (the CLI includes only those whose own name matches the pattern, which drops a table's triggers).

With `data_only`, `sqlite_sequence` and `sqlite_stat*` are left out entirely, because a data-only script is loaded into an existing schema and the CLI's `CREATE TABLE IF NOT EXISTS sqlite_sequence` and `DELETE` would alter it.

Index, trigger and view statements follow the 3.53 shell order (views, triggers, indexes). A 3.45 shell writes them in schema order, and does not write `CREATE TABLE IF NOT EXISTS sqlite_sequence(name,seq);`; G5 compares those statements as a set and ignores that one.

`preserve_newlines` is still accepted. Newlines are always exact now, so it changes nothing.

## 4. Version behaviour

Runs on the SQLite library already loaded (floor 3.35.0). No feature is used that is newer than 3.35. `sqlite_schema` is read by that name (3.33+). The result reports `engine: 'native'`, the library version and `sqlite_source_id()`. The CLI-version match is no longer required for a dump. A comparison with a CLI is a test only.

## 5. Not covered

- `--preserve-rowids` is not offered.
- Corruption handling that the shell does (`/****** CORRUPTION ERROR *******/` and reverse-order rescans) is not reproduced: a corrupt database fails the dump with an error instead of producing a partial script. The `.recover` operation remains the route for damaged files.
- The interactive SQLite shell tool (`shell_tool.py`) is a separate, optional tool and is not changed by this package.

## 6. Result (12 December 2026)

`tools/tests/test_sqlite_native_dump.py`: 27 passed on SQLite library 3.45.1 (host). G5 ran against the host `sqlite3` 3.45.1 CLI. **Not run:** G5 against a 3.53.0 CLI, and any run on a Python linked to 3.53.0 or to 3.35.0: no such Python exists on this host. The 3.53.0 CLI is at `Sandbox/pgadmin4_work_area/build/sqlite-3.53.0-full/sqlite3` for when one is available. The related hub and descriptor tests (49) pass.
