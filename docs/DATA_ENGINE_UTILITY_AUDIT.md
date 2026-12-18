# Data & Engine Manager: utility-reach audit (DM-MENU-05 / DM-MENU-06)

Status: **first pass, 12 December 2026.** Read from `ui_descriptors/<engine>/operations.json` and `tools.json`, and from the code that runs each operation. Nothing here was run live for this audit. "Test" means a test file mentions the tool; it does not mean the tool ran in it.

Question asked by the owner: can each external utility be reused (licence permitting) or rewritten as a library inside the native host, so the product no longer calls external tools? Owner direction of 13 November 2026 already says no vendor CLI is bundled and the capability is provided natively.

## 1. Licence position (general knowledge, not legal review; owner or counsel to confirm)

| Engine | Tool source | Licence | Reuse code? | Rewrite |
|---|---|---|---|---|
| PostgreSQL | `pg_dump`, `pg_restore`, `pg_basebackup`, `pg_upgrade`, `psql` ... | PostgreSQL licence (same as ours) | **Yes**, with notice | Allowed; also allowed to port |
| Firebird | `gbak`, `nbackup`, `gfix`, `gstat`, `isql`, `fb_lock_print` | IDPL (file-level copyleft) | Yes, per-file obligations | Mostly unnecessary: the server runs these through the Services API |
| SQLite | `sqlite3` shell | Public domain | **Yes** | Library API covers backup |
| DuckDB | CLI | MIT | Yes | SQL (`EXPORT/IMPORT DATABASE`) covers it |
| MySQL | `mysqlsh`, `mysqldump`, `mysqlbinlog`, `xtrabackup` | GPLv2 (Percona XtraBackup GPLv2) | **No** (would make our code GPL) | Clean-room only, from documented protocol and formats |
| MariaDB | `mariadb-dump`, `mariadb-backup`, `mariadb-binlog`, `mariadb-upgrade` | GPLv2 | **No** | Clean-room only |

A clean-room rewrite means the behaviour and wire/file format are specified first and the implementation is written from that specification, not from the GPL source. Whoever reads the GPL source should not write the replacement. This is an owner/process decision.

## 2. What runs today, per engine

Legend for "Runs through": **native** = our process over the driver or an engine API; **external** = launches a vendor executable; **mixed** = both.

### PostgreSQL

| Utility | Runs through | Evidence | Reuse / rewrite |
|---|---|---|---|
| Backup, restore (`pg_dump`, `pg_restore`) | external (inherited pgAdmin tools, via `open_inherited_tool`) | `ui_descriptors/postgresql/tools.json`; `pgadmin/tools/backup`, `restore` | Reuse allowed (same licence). Port dump logic to a library |
| Import/export, grant wizard, search, maintenance, schema diff, debugger | inherited pgAdmin code | `tools.json` | Not a vendor-tool question; DM-MENU-05 inherited-code dependency |
| `psql` tool | external | `tools.json` (`psql` opener) | Replace with the SQL editor script runner (already ours) |
| `pg_basebackup`, `pg_verifybackup` (continuity) | external, found by `shutil.which` or `/usr/lib/postgresql/<n>/bin` | `workspace/postgresql_operations_hub.py:185`, `providers/postgresql/continuity.py` | Replication protocol is speakable by the driver; tar and manifest verify are specified. Reuse allowed |
| `pg_upgrade`, `pg_amcheck`, `pg_archivecleanup`, `pg_checksums`, `pg_resetwal`, `pg_rewind`, `pg_createsubscriber`, `pg_controldata` (host operations) | external | `providers/postgresql/host_utilities.py` | These work on a data directory on the server host. A library does not remove the need to run on that host; keep as "host tool" with explicit execution host, or port `pg_controldata` / `pg_archivecleanup` (small) |
| `pg_ctl` | external | `providers/postgresql/continuity.py`, `ha_topology.py` | Service control; keep external or use the OS service manager |

### MySQL

| Utility | Runs through | Evidence | Reuse / rewrite |
|---|---|---|---|
| Logical backup, restore, verify | external `mysqlsh` (option names map to Shell dump/load options) | `providers/mysql_family/provider.py:1263` and `:1342` | GPL. Clean-room dump/load writer over the driver |
| Instance dumps and restores | external `mysqlsh` | `mysql_instance_dumps.py`, `mysql_instance_restores.py` | Same |
| Physical backup | external `xtrabackup` | `mysql_physical_worker.py:545` | GPL, needs file and redo-log access. `CLONE` is plain SQL and is the native route |
| Binary logs, raw archives, replay | external `mysqlbinlog` | `mysql_raw_binlog_*.py`, `provider.py:1344` | Binlog event format and `COM_BINLOG_DUMP` are documented. Clean-room reader |
| Local clone | native SQL (`CLONE`) | tool `local_clone` | Already native, not run live here |
| Table check / repair / checksum | native SQL | `operations.json` | Already native |
| `innochecksum` | external | `operations.json` `run_innochecksum` | Offline page tool; host tool |
| Install, initialise, upgrade, service control, `mysqld`, `mysqlrouter` | external host processes | `mysql_host_*.py`, `mysql_router_*.py` | Server lifecycle. Not a library candidate; keep as host operations |

### MariaDB

| Utility | Runs through | Evidence | Reuse / rewrite |
|---|---|---|---|
| Logical backup (`mariadb-dump`) | external | `provider.py:1057` | GPL. Clean-room dump writer |
| Logical restore | native replay of the dump file is not confirmed | `provider.py` | Not read |
| Physical backup, prepare, recover (`mariadb-backup`) | external | `mariadb_physical.py:667,763,937` | GPL, file access. Hard |
| Binary logs and replay (`mariadb-binlog`) | external | `mariadb_binlog_*.py`, `continuous_binlog.py` | Clean-room reader as for MySQL |
| `mariadb-upgrade` | external | `mariadb_host_upgrade.py`, `mariadb_physical.py` | Host-lifecycle step (owner ruling 12 Dec 2026): system-table migration ships with the server release and cannot be reproduced clean-room. See `docs/UT-08_MYSQL_CLONE_AND_MARIADB_UPGRADE.md` |
| Check, repair, checksum | native SQL | `operations.json` | Already native |
| Server install, service control | external host processes | `mariadb_host_services.py` | Keep as host operations |

### Firebird (network and embedded are separate rows)

| Utility | Network | Embedded | Evidence |
|---|---|---|---|
| Logical backup / restore (`gbak`) | **native** Services API through the driver | local reviewed routes (`local_backup.py`, `local_restore.py`); engine API, no subprocess found | `provider.py:1801,1837`, `backup_volumes.py`, `restore_files.py` |
| Physical backup / restore (`nbackup`) | **native** (`service.nbackup`, `nrestore`) | `local_physical_backup.py`, `local_physical_restore.py` (no subprocess found) | `provider.py:1886,1897` |
| Validate, repair, sweep, statistics (`gfix`, `gstat`) | Services API | not read | `operations.json`; `provider.py:147` |
| `isql` script runs | not external in the SQL editor | scripts run by our own cursor | `script_cursor.py`, `scripts.py` |
| Managed runtime: start/stop daemon, `gstat -h` for ODS, `gbak -c` for migration | **external** (`bin/firebird`, `bin/gstat`, `bin/gbak`) | same | `runtime_lifecycle.py:185,274,527` |
| `fb_lock_print` | **external**, no Services API equivalent found | same | `lock_print.py:568` |

`gstat -h` already has a raw page-0 header fallback in `runtime_lifecycle.py:267`, so the ODS check can be made fully native. The `gbak -c` ODS migration can use the same Services restore as the normal path.

### SQLite

| Utility | Runs through | Evidence | Note |
|---|---|---|---|
| Backup | native (`sqlite3` `Connection.backup`) | `providers/sqlite/backup.py:111` | |
| SQL script dump and import | native (UT-01) | `providers/sqlite/native_dump.py`; `sql_dump.py` imports no subprocess | Replaced the external `.dump`; the `test_structure_matches_cli` comparison is test-only |
| Interactive shell | **external** `sqlite3` | `shell_tool.py` | Optional; replace with the SQL editor |
| intck, rbu, expert, recovery | our own worker processes over the library | `intck.py`, `rbu.py`, `expert.py`, `recovery.py` | Native (workers run our Python) |

### DuckDB

| Utility | Runs through | Evidence | Note |
|---|---|---|---|
| Export / import database | native SQL | `duckdb/*`, `operations.json` | |
| SQL dump | native, documented as distinct from `EXPORT DATABASE` | `duckdb/sql_dump.py` | |
| Interactive shell | **external** CLI if present, otherwise a Python directive runner | `shell_tool.py` | Native fallback exists |

## 3. Matrix summary (declared, handler, native, test, live)

| Engine | Declared | Handler exists | Native with no vendor CLI | Test mentions tool | Run live in this audit |
|---|---|---|---|---|---|
| PostgreSQL | backup, restore, import/export, psql, basebackup, upgrade, amcheck, checksums, resetwal, rewind | yes (inherited + `postgresql_operations_hub`) | **No** (all external) | yes, few | no |
| MySQL | logical, instance, physical, binlog, clone, check/repair | yes | partial (SQL parts native; dump, restore, physical, binlog external) | yes (many `xtrabackup`, `mysqlsh`) | no (tools not on this host) |
| MariaDB | logical, physical, binlog, upgrade, check/repair | yes | partial (check/repair native; rest external) | yes | no (tools not on this host) |
| Firebird network | logical, physical, validate, repair, sweep, stats, test restore | yes | **Yes** for all but lock print and managed-runtime lifecycle | yes | test restore ran live on 11 December; others not in this audit |
| Firebird embedded | same | yes | yes except lock print and runtime lifecycle | yes | test restore ran live |
| SQLite | backup, restore, test restore, dump, checks | yes | **mostly**; SQL dump external | many | backup and test restore ran earlier |
| DuckDB | export, import, test restore, dump | yes | **yes** | many | not run in this audit |

## 4. Findings

1. **Firebird, SQLite and DuckDB are almost done.** Remaining external calls: Firebird managed-runtime lifecycle (`bin/firebird`, `gstat -h`, `gbak -c`) and `fb_lock_print`; SQLite `.dump`; the optional shells.
2. **PostgreSQL has no native backup or restore.** Everything is external, but the licence is the same as ours, so a port is allowed. This is the largest permitted-to-reuse gap.
3. **MySQL and MariaDB are the legally constrained group.** Logical dump/restore, physical backup, binlog reading and `mariadb-upgrade` are external and GPL. They need clean-room rewrites if the owner wants them native.
4. **Host-lifecycle tools are a different question.** Install, start/stop, `pg_ctl`, `mysqld`, `mysqlrouter`, offline page checkers and `pg_resetwal` act on a server host. A library cannot remove the need to run on that host. They need explicit execution-host handling, not a rewrite.
5. **None of the six alpha engines has the matrix verified live.** The tools are absent on this host for MySQL and MariaDB (`mysqlsh`, `mariadb-dump`, `mariadb-backup`, `xtrabackup`, `mysqlbinlog`), so those paths cannot be run here at all.

## 5. Owner decisions (12 December 2026)

1. **Clean-room for the GPL tools (MySQL, MariaDB): yes, with a rule.** The specification and the verification tests are written first, by Claude, from public documentation and observed behaviour of the running servers only, never from the GPL tool source. Each specification has fixed and finite goals and known outcomes, so completion is a pass/fail list, not a judgement. Implementation follows the specification, not the tool. The specification records its sources.
2. **Host-lifecycle tools stay as admitted host operations.** The "no external CLI" rule covers client-side utilities. It does not cover the engines or their own internal server utilities (install, start/stop, `pg_ctl`, `mysqld`, `mysqlrouter`, offline page checkers, `pg_resetwal` and similar).
3. **PostgreSQL native dump and restore port: approved.** It may be implemented as needed, but must be finished before the Alpha .4 release. The PostgreSQL licence permits reusing the code with notice.
4. **Firebird `fb_lock_print`: decode the lock table natively.**
5. **SQLite `.dump`: replace the matched CLI with a library function.** Output must stay identical, shown by a comparison test against the CLI.

## 6. Not yet done in this audit

- Firebird embedded validate/repair/sweep/statistics handlers were not read.
- MariaDB logical restore mechanism was not read.
- No cell was run live. The matrix needs a pass per cell on a host that has the tools, or on the native replacement once built.
- The utilities of other connector roots (Dolt, TiDB, CockroachDB and others) are out of scope (six alpha engines only).

## 7. Work packages (from the 12 December decisions)

Each package gets its own specification with fixed goals and a verification suite before any implementation. Done means the suite passes on the six-engine live fixtures. Deadline for all packages marked **A4**: before the Alpha .4 release.

| Id | Package | Basis | Specification sources | Deadline |
|---|---|---|---|---|
| UT-01 | SQLite SQL dump as a library function, structure identical to `sqlite3 .dump` | Public domain; compare against the CLI | `docs/UT-01_SQLITE_NATIVE_DUMP.md` | **Done 12 Dec 2026** (27 tests; 3.45.1 only) |
| UT-02 | Firebird managed runtime without `gstat -h` and `gbak -c` (native ODS read, Services restore) | Existing header fallback and Services API | `docs/UT-02_FIREBIRD_RUNTIME_NATIVE.md` | **Done 12 Dec 2026** (14 tests, live on 3.0, 4.0, 5.0.4) |
| UT-03 | Firebird lock table decoded natively (replaces `fb_lock_print`) | Owner decision 4 | `docs/UT-03_FIREBIRD_LOCK_TABLE_NATIVE.md` | **Done 12 Dec 2026** (16 tests, live; free-threaded run not possible here) |
| UT-04 | PostgreSQL native logical dump and restore (`pg_dump`, `pg_restore` formats) | Owner decision 3; licence allows reuse | `docs/UT-04_POSTGRESQL_NATIVE_DUMP_RESTORE.md` | A4. **Done 12 Dec 2026** within the declared scope (11 tests, live on 18.3, vendor tools as oracles in both directions; hub switched, `tar` refused). Objects outside the scope are refused by name; PostgreSQL 18.3 only |
| UT-05 | PostgreSQL native base backup and verify (`pg_basebackup`, `pg_verifybackup`) over the replication protocol | PostgreSQL licence | `docs/UT-05_POSTGRESQL_NATIVE_BASE_BACKUP.md` | A4. **Done 12 Dec 2026** within the declared scope (17 tests, live on 18.3, vendor tools as oracles in both directions; physical-backup jobs and standby bootstrap switched; `pg_combinebackup` stays a vendor host tool). PostgreSQL 18 only |
| UT-06 | MySQL and MariaDB logical dump and load (clean-room) | Owner decision 1 | `docs/UT-06_MYSQL_MARIADB_NATIVE_DUMP_LOAD.md` | **Done 12 Dec 2026**: library (live tests on both engines, vendor tools as oracle) and both provider routes, with checksum verify and MySQL archive protection (spec section 9.1). Instance dumps stay on MySQL Shell |
| UT-07 | MySQL and MariaDB binlog reader (clean-room) | Owner decision 1 | `docs/UT-07_MYSQL_MARIADB_NATIVE_BINLOG_READER.md` | A4. **Done 12 Dec 2026**: library plus job wiring (archive, receiver, raw and MariaDB replay run in-process; live on both engines and both targets). Tagged GTIDs refused (layout not public); MySQL Shell `loadBinlogs` and the MariaDB physical PITR decode stay outside (spec section 7) |
| UT-08 | MySQL `CLONE` as the native physical route; MariaDB `mariadb-upgrade` steps as SQL | Owner decision 1 | `docs/UT-08_MYSQL_CLONE_AND_MARIADB_UPGRADE.md` | **Done 12 Dec 2026**: CLONE local and remote verified live (4 tests); `mariadb-upgrade` classified a host-lifecycle step by the owner (system-table migration cannot be reproduced clean-room) |

Out of scope by decision 2: server install and lifecycle, `pg_ctl`, `mysqld`, `mysqlrouter`, `innochecksum`, `mariadb-backup`, `xtrabackup`, `pg_resetwal`, `pg_rewind`, `pg_upgrade` and the other tools that act on a data directory on the server host.

Ruled 12 December 2026: `mariadb-backup`, `xtrabackup` and `mariadb-upgrade` are host utilities, not client utilities. They stay as admitted host operations and are not replaced.
