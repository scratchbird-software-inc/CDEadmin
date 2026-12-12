# UT-02: Firebird managed runtime without `gstat` and `gbak`

Status: specification and verification suite written 12 December 2026, before the implementation. Owner decision: audit decision 2 (client utilities are replaced; the engine and its own server utilities are not) and the audit work plan UT-02, deadline Alpha .4.

## 1. Scope

`providers/firebird/runtime_lifecycle.py` is the managed Firebird host runtime (a runtime tree under the application's control, with its own lock directory and daemon). It calls vendor executables in three places.

| Call | Purpose | Decision |
|---|---|---|
| `bin/gstat -h <file>` (`inspect_database_ods`) | read a database file's ODS version | **Replaced** by reading the file header page |
| `bin/gbak -c <backup> <database>` (`migrate_database`, route `gbak_backup_restore`) | restore an older-ODS backup into the 5.0.4 engine | **Replaced** by the Services API restore, through the Firebird driver in the same isolated worker the minor-upgrade route already uses |
| `bin/firebird -d ...` (`start_managed_daemon_process`) | start the server daemon | **Kept.** It is the engine itself, not a client utility |

`fb_lock_print` is UT-03. The runtime bundle still contains `isql`, `gbak`, `nbackup`, `gfix`, `gstat` because they are part of the Firebird server distribution that the runtime stages. Nothing in the application calls them after this package.

## 2. Header layout used (ODS 12 and 13)

Source: Firebird `ods.h` (IDPL licence; the layout facts are used, no code copied) and checked against `gstat -h` on three real databases (below). All integers little endian.

| Offset | Size | Field | Rule |
|---|---|---|---|
| 0 | 1 | page type | must be 1 (header page) |
| 16 | 2 | page size | power of two, 1024 to 65536 (65536 stored as 0 is not accepted: Firebird 5 maximum is 32768) |
| 18 | 2 | ODS version | bit 15 is the Firebird flag and must be set; low 15 bits are the major version |
| 64 | 2 | ODS minor version | |

A file whose version field has the Firebird flag in the other byte (`0x0d80` reads as big endian) is reported as a different byte order and is not read. A database from another byte order needs a backup and restore.

Measured with `gstat -h` on the official images: Firebird 3.0 gives ODS 12.0 (bytes `0c 80`, minor 0), Firebird 4 gives 13.0, Firebird 5.0.4 gives 13.1 (minor byte 1).

## 3. Fixed goals

| Goal | Statement | Test |
|---|---|---|
| G1 | The ODS read from the header equals what `gstat -h` reports for databases made by Firebird 3.0 (12.0), 4.0 (13.0) and 5.0.4 (13.1) | `test_header_matches_gstat` (needs Docker; skipped and reported otherwise) |
| G2 | The header reader refuses: a missing file, a directory, a symlink, a file shorter than 128 bytes, an empty file, a file that is not a Firebird database, a header with an impossible page size, and a database of the other byte order | `test_header_refusals` |
| G3 | `inspect_database_ods` returns the same keys and the same compatibility classification as before for 12.x, 13.0, 13.1 and an ODS newer than 13.1, with no `gstat` binary present and with process creation disabled | `test_inspect_without_gstat` |
| G4 | `migrate_database` with route `gbak_backup_restore` restores a Firebird 3.0 backup and a Firebird 4 backup into 5.0.4 at ODS 13.1 with the same tables, views and row counts, without starting any vendor executable | `test_migrate_old_backup` (needs the 5.0.4 runtime and Docker fixtures) |
| G5 | A backup that is not a Firebird backup fails with state `failed`, reports `partial_target_exists`, and leaves no target file | `test_migrate_bad_backup` |
| G6 | An existing target is refused before anything runs; a changed source is refused (both existing behaviours kept) | `test_migrate_refusals` |
| G7 | The `ods13_minor_upgrade` route still works from an ODS 13.0 database | `test_minor_upgrade` |
| G8 | No code path in `runtime_lifecycle.py` names `gstat` or `gbak` as an executable any more, shown by a source check that allows them only in the bundle file list | `test_no_client_binaries_named` |

## 4. Result of the page-size and byte-order rules for existing callers

`inspect_database_ods` previously preferred `gstat -h` output and fell back to the header bytes. It now uses the header bytes only. The result dictionary is unchanged: `database`, `ods_major`, `ods_minor`, `ods_text`, `compatibility`, `recommended_migration_route`, `sha256`.

## 5. Not covered

- Reading the ODS of an encrypted or shadowed database: the header page is not encrypted in Firebird 5, so this works; a database on a shadow is read from the file given.
- Migration of a database file directly (as opposed to a backup) is not offered and was not before.
- Running the migration against a Firebird server on another host: the route is local to the managed runtime.

## 6. Result (12 December 2026)

`tools/tests/test_firebird_runtime_native.py`: 14 passed on this host with the Firebird 5.0.4 managed runtime and the official Firebird 3.0, 4.0 and 5.0.4 images.

- G1: header ODS equals `gstat -h` on all three servers (12.0, 13.0, 13.1).
- G4: backups made by Firebird 3.0 and 4.0 restored into 5.0.4 at ODS 13.1; tables, views, procedure and row counts match; the guard in the test fails on any vendor executable and none started (only the application's own Python worker).
- G7: ODS 13.0 minor upgrade still works.
- G8: neither `bin/gbak` nor `bin/gstat` is named in `runtime_lifecycle.py`.

Two behaviours found while building it: the driver's `restore` returns as soon as the service starts, so the worker now collects the service output and fails on an error line or a missing target; a failed restore removes the partial target file (before, `gbak` could leave one, reported as `partial_target_exists`).

Not run: migration on a Windows or macOS runtime (the route is Linux only, as before); a restore of a backup made by Firebird 2.5 or earlier.
