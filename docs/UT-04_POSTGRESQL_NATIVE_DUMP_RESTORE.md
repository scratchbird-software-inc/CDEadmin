# UT-04: PostgreSQL native logical dump and restore

Status: library and hub wiring done (12 Dec 2026), within the declared scope in section 3. Basis: owner decision 3 (the PostgreSQL licence allows reuse; the PostgreSQL 18.3 `pg_dump` source was consulted for the archive layout and the object ordering).
Parent: `docs/DATA_ENGINE_UTILITY_AUDIT.md` section 7.

## 1. Goals (pass/fail)

| Id | Goal | Verified by |
|---|---|---|
| G1 | Our dump, restored by our restorer, reproduces the source: vendor `pg_dump -s` text identical (the random `\restrict` token aside), per-table row count and content digest identical, sequence values identical | `test_native_dump_restored_by_native_restore` |
| G2 | Our custom archive is accepted by the vendor `pg_restore` (`--exit-on-error`) and gives the same result | `test_native_dump_restored_by_vendor_pg_restore`, `test_archive_toc_is_readable_by_vendor_pg_restore_list` |
| G3 | A vendor `pg_dump -Fc` archive is restored by our restorer with the same result | `test_vendor_dump_restored_by_native_restore` |
| G4 | Our plain script runs under the vendor `psql` (`ON_ERROR_STOP`) with the same result; and `pg_script.run_script` runs a plain script natively | `test_plain_script_runs_under_psql`, hub parity test |
| G5 | The archive reader and writer round-trip a vendor archive (TOC and data) | `test_archive_layer_round_trips_a_vendor_archive` |
| G6 | One consistent snapshot (repeatable read, read only, `ACCESS SHARE` locks first) while writers run | `test_snapshot_is_consistent_while_writers_run` |
| G7 | Parallel dump and restore use real threads on their own connections (dump connections import the exported snapshot) | `test_parallel_dump_and_restore_use_real_threads` |
| G8 | Restore options: dry run, schema only, data only, clean, no owner, no privileges, no comments, schema and table selection, single transaction, continue on error | `test_restore_options` |
| G9 | Anything the dumper does not cover is refused by name before any output is written (nothing silently dropped); `allow_unsupported` dumps the rest and reports what was left out | `test_unsupported_objects_are_refused_by_name_not_dropped` |
| G10 | No process is started and no vendor tool is used by the code under test | `test_no_vendor_process_is_started`, hub code carries no `subprocess` |

## 2. Format

Custom archive version 1.16.0 as written by PostgreSQL 18: header, table of contents written twice (placeholder offsets, then in place), one gzip stream per table in 64 KiB chunks. Reading accepts 1.14 to 1.16 with none, gzip or zstd data; LZ4 and archives written to a pipe (no offsets) are refused by name. Plain format is the SQL script `pg_dump -Fp` would print for the same entries, with `clean` adding tolerant drops in reverse order.

Order: object-type priority (as in `pg_dump_sort.c`) repaired by `pg_depend` and by the structure the dumper knows (type of a column, default expression, view body, trigger function, inheritance, partition parent, foreign-key target data first so a data-only restore into an existing schema works; a loop of mutual keys skips the edge). Sections: pre-data, data, post-data; comments and privileges directly after their object.

## 3. Declared scope

Covered: schemas, extensions, enum, composite, domain and range types, sequences (with values and ownership), ordinary, unlogged, partitioned, partition and inheriting tables (identity, generated, collation, storage, compression, statistics, options, tablespace, access method, replica identity), check, primary, unique, exclusion and foreign-key constraints, indexes (cluster, replica identity, partition attach), views and materialized views (with data refresh), functions and procedures, triggers and their enable state, rules, comments, privileges and ownership, table data through `COPY`; and (follow-up 1, 12 Dec 2026, `pg_native_dump_more.py`) collations, casts, row-level security (enable/force and policies), extended statistics, event triggers, default privileges and column privileges; and (follow-up 2, same file) aggregates (ordinary, with moving-aggregate and parallel options), operators, conversions, text search parsers, templates, dictionaries and configurations (with mappings), publications (tables with column lists and row filters, tables in schema, all tables) and procedural languages; and (follow-up 3) foreign data wrappers, foreign servers, user mappings and foreign tables (column and table options, inheritance, partitions, comments, privileges); and (follow-up 4) base types (shell type, support functions, then the definition, with all options); and (follow-up 5) privileges changed on extension-owned functions, procedures, tables, views, sequences and types, written as grants and revokes relative to the privileges the extension script left (`pg_init_privs`); and (follow-up 6) typed tables (`CREATE TABLE t OF type`, restating only the columns whose default, `NOT NULL`, identity or generation differs from the type, with `WITH OPTIONS`); and (follow-up 7) extension configuration tables (the rows of each table registered with `pg_extension_config_dump`, only those matching the registered condition, as the vendor tool does, plus the position of the sequences those tables own; the table itself is recreated by `CREATE EXTENSION`); and (follow-up 8) transforms (`CREATE TRANSFORM FOR type LANGUAGE lang`, with the from-SQL and to-SQL functions, comments; no schema and no owner, so a schema-filtered restore leaves them out like casts); and (follow-up 9) ordered-set and hypothetical-set aggregates (`ORDER BY` argument lists, `HYPOTHETICAL`, the read-write final-function default, and privileges named by the plain argument list).

Refused by name (census before output): privileges changed on extension member columns (a census, so they are not dropped silently), large objects, security labels, and privileges granted by a role other than the owner. Each is a gap to close, not an inapplicable feature (project rule); they are the next increments.

## 4. Hub wiring

`workspace/postgresql_operations_hub.py` `logical_backup_*` now runs these modules: the catalog reports `engine: native` and formats `custom`, `plain`; review keeps the digest contract; start runs backup, restore (custom through `pg_native_restore`, plain through `pg_script`) and archive contents in process. The `tar` format is refused by name (not produced natively). New request field `jobs` (1 to 8). The Logical Tools form no longer offers tar and no longer names the vendor programs.

## 5. Known limits

- Follow-up 4: a base type and its support functions depend on each other, so `clean` drops the type with `CASCADE`; everything in the archive that uses it is dropped first (reverse order), but a dependent outside the archive (a schema-filtered restore) would go with it. A domain's default copied from its base type is not restated (`CREATE DOMAIN` copies it); a vendor archive restates it, which restores as an equal but differently written default. The domain default fix also applies to ordinary domains whose default was copied.

- Follow-up 3: user mappings carry their option values (including passwords) into the archive, as `pg_dump` does when run by a superuser; protect the archive. A foreign table's replica identity is not written (the server reports `NOTHING` for every foreign table). Extension entries now carry no owner, as the vendor tool writes them.

- Follow-up 2: a language that uses system handlers is dumped by the vendor tool without them (`CREATE OR REPLACE PROCEDURAL LANGUAGE x;`), which no vendor restore replays; the native dump names the handlers. Operator owner statements are derived from the definition because the archive tag carries the name only, as the vendor tag does.

- Follow-up 1 kinds are verified by the same round trip as the rest: the restored database's `pg_dump -s` text equals the source's. A schema filter leaves database-wide casts, collations in other schemas and event triggers out, as `pg_restore -n` does, so a filtered `clean` restore needs them dropped first.

- Tested on PostgreSQL 18.3 only. Older server versions need their catalog differences read (for example `attstattarget`, not-null constraints in `pg_constraint`, generated virtual columns) before the claim is made.
- The restorer runs the archive's statements; it does not re-order by dependency (the archive carries the order). A vendor archive restores because `pg_dump` already sorted it.
- Parallel restore loads table data after the pre-data entries and before post-data, as `pg_restore -j` does, but does not parallelise index builds.
- Plain-script runner accepts the `\restrict` / `\unrestrict` guard lines only; any other backslash command is refused.
- Not run on a free-threaded interpreter here (threads are real by design).
