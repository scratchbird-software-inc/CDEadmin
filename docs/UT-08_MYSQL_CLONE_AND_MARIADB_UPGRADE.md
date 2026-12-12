# UT-08: MySQL CLONE as the native physical route; MariaDB `mariadb-upgrade`

Status: UT-08 done (12 Dec 2026). Part A verified live; part B decided by the owner on 12 Dec 2026: `mariadb-upgrade` is a host-lifecycle step (section 3).
Parent: `docs/DATA_ENGINE_UTILITY_AUDIT.md` section 7.

## 1. Part A: MySQL `CLONE` (native SQL, no utility)

`providers/mysql_family/mysql_clone.py` already ran `CLONE LOCAL DATA DIRECTORY` and `CLONE INSTANCE FROM ... DATA DIRECTORY` as SQL on a private connection, with the PFS observation (`clone_status`, `clone_progress`) correlated to the connection. The audit marked it "not run live here". It is now run live and guarded by `tools/tests/test_mysql_clone_live.py` (4 tests):

| Check | Result |
|---|---|
| Local clone through the module: state `Completed`, every stage (`FILE COPY`, `PAGE COPY`, `REDO COPY`) completed | pass |
| The clone directory is bootable: a `mysqld` started on it returns the cloned table (2 rows, 1 NULL blob) | pass |
| Cloning onto an existing directory is refused by the server | pass |
| Remote clone (`CLONE INSTANCE`) donor to recipient, TLS required, password delegated through the sealed lease, `clone_valid_donor_list` set, destination and source correlate in `clone_status` | pass |
| Option and policy refusals (confirmation mismatch, credential delegation off, donor hostname verification, multi-factor passwords) | pass |

Fixtures: the disposable MySQL 9.7.0 target `ut07-target-mysql` (donor and local source) and `ut08-recipient` (docker lines in the test docstring). MySQL 9.7 only; the module refuses other versions by design.

Open, unchanged by this work: the job and UI wiring around the transport was not re-run end to end; it is the existing clone job service.

## 2. Part B: `mariadb-upgrade`

What the program does (public documentation): it (1) checks the data directory's `mariadb_upgrade_info` stamp, (2) checks every table for upgrade need (`mysqlcheck --check-upgrade`) and repairs, (3) applies the version's system-table changes (the `mysql.*` privilege, event, proc and statistics tables and the `mariadb_schema` objects) and (4) flushes privileges and writes the stamp.

Steps 2 and 4's SQL parts are plain SQL and could be native (`CHECK TABLE ... FOR UPGRADE`, `REPAIR TABLE`, `ALTER TABLE ... FORCE`, `FLUSH PRIVILEGES`); the stamp is a file on the server host.

Step 3 is the obstacle. The system-table definitions and migrations are code and data shipped inside the server release being installed. They must match the target binary exactly, differ for every release, and are GPL. They cannot be written clean-room from documentation (the manual lists no column-level migration), and no server option runs them (`mariadbd --help` shows none). A hand-written subset would leave the privilege tables inconsistent with the binary: a correctness and security risk.

Where it runs today: only in `mariadb_host_upgrade.py`, directly after the host operation that switches the server binary, on the server host, with a private defaults file. That workflow is already a host-lifecycle operation (owner ruling 12 Dec 2026: lifecycle tools stay admitted host operations).

## 3. Decision (owner, 12 Dec 2026)

`mariadb-upgrade` is classified with `mariadb-backup` and `xtrabackup` as a **host-lifecycle step**. It stays an admitted host operation inside the binary-switch workflow (`mariadb_host_upgrade.py`), with explicit execution host and outcome handling. No clean-room replacement is built, because the system-table migration (step 3) ships with each server release, must match the binary exactly and cannot be reproduced from documentation.

Consequences:
- The product does not bundle it (owner direction 2026-11-13): it uses the server installation's own `mariadb-upgrade`, admitted by path and version prefix as today.
- A native read-only pre-upgrade check (`CHECK TABLE ... FOR UPGRADE`) and post-upgrade verification are optional follow-ups and need their `ui_descriptors` entry before they count; they are not part of UT-08.
