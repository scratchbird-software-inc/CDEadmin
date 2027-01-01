# UT-06: MySQL and MariaDB logical dump and load, native and clean-room

Status: specification and verification tests written first (owner decision 1, 12 Dec 2026). Implementation follows and is judged only against the goals in section 3.
Parent: `docs/DATA_ENGINE_UTILITY_AUDIT.md` section 7.

## 1. Purpose and clean-room rule

Replace the external `mariadb-dump` and `mariadb` client restore (and, for the schema-level route, `mysqldump`-style use of `mysqlsh`) with an in-process library over the DB-API driver.

**Clean-room rule.** `mysqldump`, `mariadb-dump`, `mysqlsh` and `mysql` client source is GPL and is not read, copied or paraphrased. The only inputs are:
- the public MySQL 9.7 and MariaDB 12.2 reference manuals (SQL syntax, `SHOW CREATE`, `information_schema`, literal syntax, conditional comments, `START TRANSACTION WITH CONSISTENT SNAPSHOT`);
- observed behaviour of the live servers (`sr-live-mysql` 9.7.0, `sr-live-mariadb` 12.2.2);
- observed output of the vendor tools, used only as a test oracle (never imported, never called by product code).

## 2. Scope and format

The product writes and reads a **SQL script** (UTF-8), one database per artifact, with the existing ScratchBird Studio metadata file (`cdeadmin.mariadb-logical-backup.v1` for MariaDB; the same shape under `cdeadmin.mysql-logical-backup.v1`). The script is plain SQL that any MySQL-compatible client can also run.

Module: `web/pgadmin/cdeadmin/providers/mysql_family/native_dump.py`, driver-independent (takes a DB-API connection and an `engine` of `mysql` or `mariadb`).

Not in scope here:
- MySQL instance dumps (all schemas and accounts) and the MySQL Shell dump directory format: they stay on MySQL Shell. Schema-level MySQL backup, restore and verify use the native script (owner decision, 12 Dec 2026, section 8, item 1);
- binlog reading (UT-07), CLONE and upgrade (UT-08), physical backup (host utilities, owner ruling).

## 3. Goals (pass/fail)

| ID | Goal | Evidence |
|---|---|---|
| G1 | Round trip: dump a database holding every column type in section 4, load it into a new database; every table has identical rows (ordered comparison through the driver, binary-safe) and identical `SHOW CREATE TABLE` text | Live, both engines |
| G2 | Value exactness for every literal class in section 4: no rounding of floats, no loss of fractional seconds, binary and invalid-UTF-8 bytes preserved, NUL, quotes, backslashes, control characters, supplementary-plane characters, NULL versus empty string | Live, both engines |
| G3 | Objects: views (dependency order), triggers, stored procedures and functions, events, and their `SHOW CREATE` output reproduce on load; definer and SQL SECURITY preserved; a view over a view loads | Live |
| G4 | Consistent snapshot: with `single_transaction`, rows committed by another connection after the dump started are absent, and the recorded position (binlog file and offset, GTID where available) is taken at the snapshot | Live, concurrent writer |
| G5 | Bounded memory and statement size: rows are streamed (unbuffered cursor); no `INSERT` exceeds `max_statement_bytes` (default 1 MiB); a table of 200 000 rows dumps with bounded peak memory (measured) | Live |
| G6 | Loader: handles `DELIMITER`, `--` and `#` and `/* */` comments, strings containing `;` and `--`, conditional comments (`/*!50003 ... */`, `/*M!100100 ... */`, which only MariaDB runs) applied or skipped by engine and version as the server would, multi-line routines; on the first error it stops and reports the statement number and text start, leaving later statements unexecuted | Unit and live |
| G7 | Cross-compatibility with the vendor tools (oracle only): the vendor dump of the same database loads through our loader and reproduces the same rows; our dump loads through the vendor `mariadb`/`mysql` client and reproduces the same rows | Live, in the server container |
| G8 | No external process in the product path: starting any subprocess during dump, load or verify fails the test | Test guard |
| G9 | Character sets: `utf8mb4`, `latin1`, `utf8mb3`, `binary` columns and per-column collations round trip; the script sets its connection character set explicitly and does not depend on the server default | Live |
| G10 | Artifact metadata and checksum: SHA-256 and size of the script and a source inventory are written; restore refuses a modified script, a wrong database or a wrong engine before executing anything; restore verifies the object inventory afterwards | Live and unit |
| G11 | Options map to behaviour: `include_schema`, `include_data`, `add_drop_database`, `add_drop_table`, `routines`, `events`, `triggers`, `hex_blob`, `order_by_primary`, `extended_insert`, `complete_insert`, `comments`, `dump_date`, `tz_utc`, include and exclude table lists; each has a test that shows its presence and its absence | Live |
| G12 | Threading: when `threads` > 1 and the user may take a brief global read lock, tables are read by real threads on their own connections inside one consistent snapshot, and the script is assembled in table order; without the privilege it falls back to one thread and reports it. State shared between threads is guarded by explicit locks | Live, and a source guard test |
| G13 | Safe identifiers: database, table, column, routine and trigger names containing backticks, spaces, keywords and non-ASCII are quoted correctly; names that are not valid are refused, never interpolated unquoted | Unit and live |

## 4. Column and value classes covered by G1/G2

TINYINT to BIGINT (signed and unsigned, boundary values), BIT(n), BOOLEAN, DECIMAL(65,30) boundary, FLOAT, DOUBLE (including very small and very large and negative zero), YEAR, DATE (including `0000-00-00` where the mode allows), TIME (negative, over 24 h, fractional), DATETIME(6), TIMESTAMP(6), CHAR, VARCHAR, TEXT family, BINARY, VARBINARY, BLOB family, ENUM, SET, JSON (MySQL) and JSON-as-LONGTEXT with check (MariaDB), geometry types (internal format round trip), generated columns (stored and virtual: not written in data), invisible columns, auto-increment (next value preserved), default expressions, column comments, CHECK constraints, foreign keys (loaded with checks off, verified after), indexes of every kind the server reports (prefix, descending, functional, fulltext, spatial, invisible), partitioned tables, `ROW_FORMAT` and engine options, table comments, sequences (MariaDB).

## 5. Behaviour definitions

### 5.1 Dump
1. Open one connection; set the session character set to `utf8mb4` and the time zone to `+00:00` when `tz_utc`; record server version and engine.
2. With `single_transaction`: `START TRANSACTION WITH CONSISTENT SNAPSHOT` (read only where supported); record the binary log position from `SHOW BINARY LOG STATUS` (MySQL 8.4 and later) or `SHOW MASTER STATUS` (older); MariaDB 12.2 `SHOW BINLOG STATUS`, with the GTID from `@@gtid_binlog_pos` taken immediately after; otherwise optional `LOCK TABLES ... READ`.
3. Header: conditional-comment session settings the script needs on load (`SET NAMES`, `FOREIGN_KEY_CHECKS=0`, `UNIQUE_CHECKS=0`, `SQL_MODE='NO_AUTO_VALUE_ON_ZERO'`, time zone), restored at the end.
4. Per table in name order: optional `DROP TABLE IF EXISTS`; the `SHOW CREATE TABLE` text; data as `INSERT` statements in primary-key order when requested, chunked by `max_statement_bytes`. Values are written by the literal rules in 5.3.
5. Views: placeholder-free; created after all tables, in dependency order (from `information_schema.VIEW_TABLE_USAGE` where present, else repeated attempts bounded by the view count).
6. Triggers, routines, events from `SHOW CREATE` output, each wrapped in `DELIMITER`.
7. Footer restores the session settings. Statement count, table count, row count and byte count are returned.

### 5.2 Load
Statement splitter (a state machine, not a regular expression): tracks single, double and backtick quotes with doubled-quote and backslash escapes (honouring `NO_BACKSLASH_ESCAPES` when the script sets it), the three comment forms, conditional comments, and `DELIMITER` changes. A conditional comment `/*!NNNNN ... */` is executed when the server version number is at least NNNNN; `/*M!NNNNN ... */` only on MariaDB. Each statement runs on one connection in order. Multi-result statements are drained.

### 5.3 Literals (exact)
- Integers, decimals: decimal text from the server; `BIT`: `b'...'`; `FLOAT` and `DOUBLE`: shortest repr that round trips to the same binary value, selected with `-0` kept and `inf` and `nan` refused (the server does not store them).
- `DATE`, `TIME`, `DATETIME`, `TIMESTAMP`: server text with microseconds as stored; `0000-00-00` written as is.
- Character data: single-quoted with `\\`, `\'`, `\0`, `\n`, `\r`, `\Z` (0x1A) escaped; other control characters through `_utf8mb4 0x...` hex, never raw. Invalid byte sequences for the column's character set are written as `_binary 0x...` converted back with `CONVERT(... USING cs)` only if lossless, otherwise the column is written through hex with an explicit introducer.
- Binary: `0x` hex (`hex_blob`), empty as `''`. JSON: as text. Geometry: hex of the internal value.
- NULL: `NULL`.

## 6. Refusals
A request that includes a name the quoting rules cannot represent, a column type the server reports but section 4 does not cover and the dumper cannot prove lossless (it names the type and refuses), a script that exceeds the size cap, or a restore whose metadata does not match, is refused before any statement runs. Refusals are errors with a stable message; they are never an empty success.

## 7. Divergences from the vendor tools (intentional)
- One database per artifact, one script (no multi-database `--databases` form; the existing contract already scopes to one database).
- Not byte-identical to vendor output. Equivalence is defined by G1, G2 and G7 (same rows, same `SHOW CREATE`), not by text.
- The binary log position is recorded in the metadata file. The dialog's `replication_position` (`COMMENTED` or `EXECUTABLE`) and `gtid` options also write the `CHANGE MASTER TO` / `CHANGE REPLICATION SOURCE TO` statement into the script; `gtid` is MariaDB only. Without a global read lock the position is read right after the snapshot starts, so it is exact only when the dump holds `FLUSH TABLES WITH READ LOCK` for that instant (the threaded path does).
- `dump_history` (system-versioned history) and `as_of` are refused, not ignored.
- A MariaDB sequence is restored with `SETVAL` to the server's `NEXT_NOT_CACHED_VALUE`: values the server had cached are skipped, none is repeated.
- Authentication plugins, TLS and compression are the driver's business; the library only takes a connection.

## 8. Open decisions for the owner
1. **Decided 12 Dec 2026 (owner):** the native SQL script and its `.cdeadmin.json` metadata are the MySQL schema-level artifact. This changes the artifact contract and retires the Shell checksum verification (`@.checksums.json`) for schema dumps. Instance dumps are unchanged (Shell).
2. MySQL instance dumps (all schemas and accounts) need an account/privilege writer; proposed as a follow-on goal set, not part of G1 to G13.

## 9. Result
`tools/tests/test_mysql_native_dump.py`: **27 passed, 1 skipped** (the skip is the MariaDB-only sequence test on MySQL) against the live `sr-live-mysql` 9.7.0 and `sr-live-mariadb` 12.2.2 containers; each live goal ran on both engines. G7 passed in both directions with the vendor `mysqldump` and `mariadb-dump` as oracles (rows and, for our dump into the vendor client, `SHOW CREATE TABLE` equal). G12 ran with four real threads on their own connections in one snapshot and with the fallback for an account without the global read lock. The 200 000 row table (G5) dumped to about 22 MB with the statement size bound held.

Provider: the MariaDB `backup_logical` and `restore_logical` operations now use this module. The `mariadb-dump` and `mariadb` client executables are no longer run for them. `test_cdeadmin_relational_providers.py` (50 passed) was rewritten for the native path, and the live UI operation test and the UI gate no longer require the tools or a process return code. The module also loads and dumps through the `mariadb` connector (smoke run on 12.2.2).

Findings
1. MySQL 9.7 and MariaDB 12.2 disagree on binary log status statements (`SHOW BINARY LOG STATUS` only on MySQL, `SHOW BINLOG STATUS` only on MariaDB); both forms are tried in order.
2. MariaDB 12.2 deprecates `@@sql_notes`; the `SQL_NOTES` lines are written for MySQL only.
3. A vendor `mysqldump` of a GTID server includes `SET @@GLOBAL.GTID_PURGED`, server wide state that the loader runs faithfully and a server with executed GTIDs refuses; the oracle test uses `--set-gtid-purged=OFF`.
4. `test_six_relational_profiles_are_present_and_distinct` still expected DuckDB 1.5.2 after DM-D23 made 2.0.1 the reference; corrected.

Not run
- The provider operation through the project's patched MariaDB connector with a stored credential: the live test needs a password-bearing account and creating one on the shared server was not permitted in this session. Run `CDEADMIN_ROUNDTRIP_MARIADB=... pytest tools/tests/test_ui_descriptor_operations_mariadb.py -k logical_backup` with such an account.
- The MySQL provider operations against a live password-bearing account (same reason as MariaDB); the library and the provider flow (`native_logical.py`, mocked connections) are tested.
- The MySQL archive-protection registration with a live `mysql-native` application session (`events.completed` is tested against native metadata only).
- MySQL accounts, instance dumps, partitioned-table edge cases beyond hash partitioning, `NO_BACKSLASH_ESCAPES` round trip against a live server (unit tested only), non-UTF-8 multibyte character sets (written through hex introducers, covered only for latin1).
- Free-threaded Python: the threaded dump ran on the GIL builds available here; the module holds no module-level mutable state (source guard) and workers share only a thread-safe queue.

### 9.1 MySQL wiring (12 Dec 2026)
- `native_logical.py` is the one provider-side flow for both engines: path resolution inside the tool workspace, dedicated connections (workers for threaded dumps), `backup_logical` / `restore_logical` / `verify_logical`, dry runs. No external process runs.
- The artifact metadata now carries per-table row counts and order-independent content checksums (`table_checksums`), the source version and server UUID, and whether the binary log position is exact (taken under `FLUSH TABLES WITH READ LOCK`). `verify_artifact` checks the file against its metadata and, optionally, re-reads every table and compares; `restore_artifact(checksum=True)` does the same after a load. New option `exact_position`; `CountingSink` serves dry runs.
- MySQL `backup_logical` / `restore_logical` / `verify_logical` descriptors and `_validate_native_logical_operation` replace the Shell option sets for schema dumps; MariaDB's CLI-only fields (`default_character_set`, `compress_connection`, `max_allowed_packet`, `binary_mode`, `dump_history`, `as_of`) and its stale "exact tool release" notes are gone. Options the native dumper does not implement are refused, never dropped.
- MySQL backup protection: `mysql_backup_events.completed` builds the registry's completion documents from the native metadata; the backup is forced to an exact position while protection is active, and an inexact position is recorded as a snapshot inconsistency.
- Retired for schema dumps: Shell `util.dumpSchemas` / `util.loadDump` calls, `mysql_dump_verification.verify`, Shell option mapping and filter records (`where`, `partitions`). Instance dumps and `mysql_dump_verification.document/inventory` helpers remain.
