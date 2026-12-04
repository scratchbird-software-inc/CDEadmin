# Operations blocked on a test environment

**Status: generated from the operation descriptors; do not edit by hand.** Run `python3 tools/test_environment_needs.py` after changing a descriptor.

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new generated document.*

An operation is `blocked` when it cannot be proven in the standard test environment. It is not dropped and it is not complete: the record below says what is missing, so that environment can be built and the operation then moved to `complete` with a real round trip (data & engine manager DM-EDIT-05).

**7 blocked operation(s).**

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
