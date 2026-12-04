# Operations blocked on a test environment

**Status: generated from the operation descriptors; do not edit by hand.** Run `python3 tools/test_environment_needs.py` after changing a descriptor.

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new generated document.*

An operation is `blocked` when it cannot be proven in the standard test environment. It is not dropped and it is not complete: the record below says what is missing, so that environment can be built and the operation then moved to `complete` with a real round trip (data & engine manager DM-EDIT-05).

**15 blocked operation(s).**

## SQLite built with SQLITE_DEBUG (`sqlite-debug-build`)

A SQLite library compiled with the SQLITE_DEBUG option, so the debugging pragmas (sql_trace, vdbe_listing, vdbe_trace, vdbe_addoptrace, vdbe_debug, vdbe_eqp, parser_trace) exist, loaded by the SQLite provider in place of the release build. A release build refuses them, which is the behaviour the release tests already prove.

| Engine | Operation | Why it is blocked |
| --- | --- | --- |
| sqlite | `set_connection_pragma_sql_trace` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |
| sqlite | `set_connection_pragma_vdbe_listing` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |
| sqlite | `set_connection_pragma_vdbe_trace` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |
| sqlite | `set_connection_pragma_vdbe_addoptrace` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |
| sqlite | `set_connection_pragma_vdbe_debug` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |
| sqlite | `set_connection_pragma_vdbe_eqp` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |
| sqlite | `set_connection_pragma_parser_trace` | The pragma exists only in a SQLite built with SQLITE_DEBUG; a release build refuses it (the refusal is tested, the effect cannot be). |

## SQLite native configuration helper built on this host (`sqlite-config-helper`)

The helper library (`_cdeadmin_dbconfig*`) that stages host-startup policy for the SQLite directory pragmas. `tools/development/native_assets.py` builds it (`build_sqlite_config`) into the owned runtime; it has not been built here, so `tools/tests/test_sqlite_startup_policy.py` skips. Building it and running that suite is the remaining proof.

| Engine | Operation | Why it is blocked |
| --- | --- | --- |
| sqlite | `set_connection_pragma_temp_store_directory` | Staging the host startup temp-store directory is proven by the startup-policy suite, which skips here because the native configuration helper is not built on this host. |
| sqlite | `set_connection_pragma_data_store_directory` | The pragma exists only in a SQLite built for Windows; it is absent on this host, so the stated refusal is all that can be tested. |

## A PostgreSQL server install, with its command-line tools, as the operator's tool directory (`postgresql-server-install-tools`)

Operations that start, stop, bootstrap or convert servers run PostgreSQL's own `initdb`, `pg_upgrade`, `pg_rewind` and `pg_createsubscriber` through the optional host-binary path (the product bundles no vendor command-line tool and these cannot be ported without a built server). `tools/tests/test_postgresql_batch2_utilities.py` qualifies them live against the PostgreSQL 17 and 18 installs under /usr/lib/postgresql on the development host; a portable test environment that provides both majors is still to be built.

| Engine | Operation | Why it is blocked |
| --- | --- | --- |
| postgresql | `host_initdb` | Needs the vendor tool (it cannot be ported without a built server), supplied by the operator's PostgreSQL install through the optional host-binary path. Proven live against the PostgreSQL 17 and 18 installs on the development host, but there is no portable test environment for it yet. |
| postgresql | `host_pg_createsubscriber` | Needs the vendor tool (it cannot be ported without a built server), supplied by the operator's PostgreSQL install through the optional host-binary path. Proven live against the PostgreSQL 17 and 18 installs on the development host, but there is no portable test environment for it yet. |
| postgresql | `host_pg_resetwal` | The dry run (the default) runs a native Python port of pg_resetwal that never writes and matches the C program on 57 option and damage cases; the destructive reset itself stays on the vendor tool through the optional host-binary path (the native port refuses to write), proven live only against the PostgreSQL install on the development host. |
| postgresql | `host_pg_rewind` | Needs the vendor tool (it cannot be ported without a built server), supplied by the operator's PostgreSQL install through the optional host-binary path. Proven live against the PostgreSQL 17 and 18 installs on the development host, but there is no portable test environment for it yet. |
| postgresql | `host_pg_upgrade` | Needs the vendor tool (it cannot be ported without a built server), supplied by the operator's PostgreSQL install through the optional host-binary path. Proven live against the PostgreSQL 17 and 18 installs on the development host, but there is no portable test environment for it yet. |

## A Windows host (`sqlite-windows-host`)

`PRAGMA data_store_directory` exists only in a SQLite built for Windows; other platforms have no such pragma. Needs the Windows platform team's qualification run.

| Engine | Operation | Why it is blocked |
| --- | --- | --- |
| sqlite | `set_connection_pragma_data_store_directory` | The pragma exists only in a SQLite built for Windows; it is absent on this host, so the stated refusal is all that can be tested. |

## A platform with SQLite proxy locking (`sqlite-proxy-locking-platform`)

`PRAGMA lock_proxy_file` needs a SQLite built with the proxy locking style (macOS builds). Elsewhere the pragma is absent and the refusal is the tested outcome. Needs the macOS platform team's qualification run.

| Engine | Operation | Why it is blocked |
| --- | --- | --- |
| sqlite | `set_connection_pragma_lock_proxy_file` | The pragma exists only in a SQLite built with proxy locking (macOS); on this host it is absent and the refusal is tested, the effect is not. |
