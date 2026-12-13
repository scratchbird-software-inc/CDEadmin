# UT-05: PostgreSQL native base backup and backup verification

Status: library and job wiring done (12 Dec 2026), within the declared scope in section 3. The physical-backup jobs (`continuity_native.NativePhysicalTools`) and the HA standby bootstrap call it; `pg_combinebackup` stays a vendor host tool. Basis: the PostgreSQL licence allows reuse; the replication-protocol chapter, the base-backup manifest chapter and the 18.3 `pg_basebackup`/`pg_verifybackup` sources were consulted.
Parent: `docs/DATA_ENGINE_UTILITY_AUDIT.md` section 7.

## 1. Goals (pass/fail)

| Id | Goal | Verified by |
|---|---|---|
| G1 | A native plain backup (streamed WAL, one mapped tablespace) is accepted by the vendor `pg_verifybackup` (files, sizes, checksums, WAL parse) and a server started from it serves the source data | `test_native_plain_backup_passes_vendor_verifybackup_and_starts` |
| G2 | Vendor plain and tar backups pass the native verifier | `test_vendor_backups_pass_the_native_verifier_plain_and_tar` |
| G3 | Manifest checksum algorithms CRC32C, SHA224, SHA256, SHA384, SHA512 and NONE all verify | `test_manifest_checksum_algorithms_all_verify` |
| G4 | Tar format, none/gzip/lz4/zstd, client-side and server-side compression, stream and fetch WAL, verify with both verifiers | `test_tar_formats_and_compression_verify_with_both_verifiers`, `test_plain_with_server_side_compression_and_fetch_wal` |
| G5 | Incremental backup (manifest upload) combined by the vendor `pg_combinebackup` verifies natively and serves the later data | `test_incremental_backup_combined_by_vendor_serves_new_data` |
| G6 | Damage is found by both verifiers: changed byte, extra file, missing file, changed size, damaged or missing WAL, damaged tar, tampered manifest | `test_corruption_is_detected_by_both_verifiers`, `test_wal_damage_is_detected_by_both_verifiers`, `test_tar_corruption_and_manifest_tampering_are_detected` |
| G7 | Slot policy (named persistent, temporary), standby configuration without the password | `test_slot_policy_and_recovery_configuration` |
| G8 | Refusals by name, a refused destination is left alone, a failed or cancelled backup cleans up, cancellation reaches the server | `test_option_and_destination_refusals`, `test_cancellation_stops_the_backup_and_cleans_up` |
| G9 | WAL streaming runs on its own thread and connection; verification hashes on several threads | `test_wal_streaming_and_verification_use_real_threads` |
| G10 | No process is started by the code under test | `test_no_vendor_process_is_started` |
| G11 | CRC-32C vectors, unsafe tar members refused, WAL reader rejects damaged and short ranges | `test_crc32c_known_vectors`, `test_tar_extractor_refuses_unsafe_members`, `test_wal_reader_rejects_a_damaged_record_and_short_range` |

## 2. Design

Modules in `providers/postgresql/`:

* `pg_replication.py`: `ReplicationConnection` (a `replication=true` libpq connection through `psycopg.pq`; the cursor API cannot follow the several result sets and COPY streams of `BASE_BACKUP`), `WalStreamer` (a real thread with its own connection: `START_REPLICATION PHYSICAL`, status replies, segment files written pre-sized like the vendor tool, optional temporary slot created on that connection because a temporary slot belongs to its session).
* `pg_native_basebackup.py`: `base_backup(parameters, destination, options, tablespaces=, incremental_manifest=, on_progress=, cancel_signal=)`. Options are the existing `continuity.backup_options` set, so the job layer needs no new vocabulary.
* `pg_tar_stream.py`: push-style tar extractor (ustar, pax, GNU long names, base-256 sizes) and streaming codecs for gzip, lz4 and zstd.
* `pg_native_verifybackup.py`: `verify_backup(path, format=, parse_wal=, skip_checksums=, ignore=, jobs=)`.
* `pg_wal_reader.py`, `pg_crc32c.py`: record-level WAL validation (page headers, continuation lengths, previous-record chain, CRC-32C) for the ranges named in the manifest.

Plain backups are extracted as the stream arrives; tablespace archives go to the mapped directory and `pg_tblspc/<oid>` points there. Tar backups store each archive (`base.tar`, `<oid>.tar`, `pg_wal.tar`) with the chosen compression. `backup_manifest` is written from the server's own stream.

## 3. Declared scope

Covered: plain and tar format; WAL methods stream, fetch, none; checkpoint fast or spread; label; manifest checksums; page-checksum verification and size estimate switches; transfer-rate limit; server-side gzip, lz4 and zstd (levels as detail); client-side compression of tar archives; replication slots (named existing, named created, temporary); standby signal and connection settings; incremental backups; tablespace mapping; durable sync (fsync walk, or `syncfs` on Linux); progress and cancellation; clean-up on failure.

Verification covers the manifest checksum, existence, size and checksum of every listed file, unlisted files (with the vendor exemptions), tar archives of every codec, and the WAL ranges. It reports problems with a code (`manifest_checksum`, `missing`, `extra`, `size`, `checksum`, `archive`, `wal`).

## 4. Safety decisions

* The server controls archive content, so a member name is refused when absolute, when it contains `..`, when its parent resolves outside the destination, or when it is a link other than `pg_tblspc/<oid>`; the link target comes from the caller's mapping, never from the archive.
* A tablespace without a caller mapping is refused in plain format ("Map tablespace ...") instead of writing to a path the server chose, which `pg_basebackup` would do.
* The standby connection string omits the password; the receipt records that. Provide a password file for the standby.
* A failed or cancelled backup removes what it created; a destination that was refused (not empty) is never touched.

## 5. Known limits

* PostgreSQL 18 servers only (checked by the connection; the WAL page magic is the 18 value).
* `write_recovery_conf` is plain format only (the vendor tool rewrites `base.tar` to inject it).
* Verification of a tar backup reads WAL from `pg_wal.tar` or from `pg_wal/` members; the manifest of a backup taken with `wal_method='none'` still names WAL ranges, so verify it with `parse_wal=False` or supply `wal_path`.
* CRC-32C in pure Python runs at a few MB/s (a compiled `crc32c` or `google_crc32c` module is used when installed). SHA-2 manifests are not affected.
* Multi-timeline WAL ranges are read per range; timeline history files are not consulted.
* The manifest is parsed whole (`json.load`); a manifest listing tens of millions of files needs memory in proportion.
* `pg_combinebackup`, `pg_receivewal`, `pg_recvlogical` are not part of this package (the first works on local files; the others are the logical/physical streaming receivers).
* Not run on a free-threaded interpreter (the build here has the GIL enabled).
