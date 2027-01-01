*********************
Python runtime policy
*********************

Status: 14 October 2026
=======================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released): the owner direction of that day was added; the qualification results below are dated records and were not re-run.*

ScratchBird Studio requires Python **3.14 or newer**. The standard CPython 3.14
build is the first installation baseline for this policy. Python 3.15.0 was
released on 9 October 2026 and is the next version to qualify; a version
number accepted by the entry point does not by itself establish dependency,
provider or platform qualification. Older Python 3.9–3.13 dependency branches
and development/CI targets have been retired.

.. note::

   Owner direction, 2026-12-04: the target is a Python that does real
   multi-threading (a free-threaded build), with the Python code compiled to
   native code and all calculation kept in the host application
   (``docs/ENGINEERING_CONSTRAINTS.md``). This does not change what is true
   today: the installed baseline is the standard build, and the section "Qualification state"
   below lists what still blocks a GIL-free full product. Shared mutable state
   in new code needs a real lock either way.

Free-threaded CPython is a separate interpreter build, usually named
``python3.14t`` or ``python3.15t``. Merely installing Python 3.14 or 3.15 does
not disable the GIL. For a candidate free-threaded process, check both
``sysconfig.get_config_var('Py_GIL_DISABLED') == 1`` and
``sys._is_gil_enabled() is False`` *after* importing the application and the
providers in scope. An unsupported native extension can re-enable the GIL.
Do not force ``PYTHON_GIL=0`` around an extension whose free-threading safety
has not been established.

Qualification state
===================

The application and the current root, regression and reference-engine demo
requirements installed under standard Linux CPython 3.14.6. The application
module and representative PostgreSQL, grammar, Arrow and Milvus dependencies
imported. CPython 3.14.8 was also built with the SQLite 3.53.0 library required
by the exact SQLite provider profile; the generic 3.14.6 build bundled SQLite
3.53.1 and was correctly refused by that profile. An interpreter version does
not override a provider's exact native-runtime requirement. With that exact
3.14.8/SQLite 3.53.0 runtime, 1,496 selected PostgreSQL, SQLite, DuckDB and
affected shared Python tests passed, with 174 additional subtests. The portable
SQLite exact-runtime platform gate also completed with no failures. This does
not replace each provider's live or platform qualification. Existing Python
3.12 receipts remain historical evidence only.

.. note::

   Owner direction, 2026-10-29: SQLite is no longer limited to exactly 3.53.0.
   Any runtime at or above the declared floor (``version_range.minimum`` in
   ``web/pgadmin/cdeadmin/ui_descriptors/sqlite/capabilities.json``, currently
   3.35.0) is admitted; 3.53.0 remains the reference profile. Version-specific
   features are gated per runtime, and grammar/keyword tables track older and
   newer features until a version is explicitly retired. The refusal of SQLite
   3.53.1 described above was correct under the earlier rule, which is retained
   here as history.

   Implemented through 2026-10-29: admission, monitoring and in-process
   checks accept any admitted runtime; contract-planned operations are
   offered on a non-reference runtime only when they executed live on its
   tracked version; descriptor fields, options, operations and tools are
   filtered by the verified runtime. Tracked versions are 3.35.0, 3.45.1
   and 3.53.0 (``tools/reference_engine_demos/sqlite_tracked_versions.json``,
   each verified against its sqlite.org release log). Native helpers have
   their own minimums from a build matrix over the tracked versions
   (preupdate and recovery 3.45.1; session and array 3.53.0) and refuse a
   runtime older than the headers they were built with. Tracked builds use
   one recipe matching the reference library's options (recursive triggers
   off, corrected 2026-10-29). The ``tools/cdeadmin_sqlite_*`` qualification
   gates qualify the 3.53.0 reference only; other versions are qualified by
   the live task proof and the version matrix, which needs a Python whose
   ``_sqlite3`` links libsqlite3 dynamically.

.. note::

   Added 2026-11-02: the Linux development setup builds that interpreter.
   ``dev.sh interpreter`` builds CPython 3.14.8 with ``_sqlite3`` linked
   through RUNPATH to the tracked SQLite 3.53.0 library, which the native
   helpers are also built against, and reads the result back (library file,
   version and required compile options) before accepting it. The uv CPython
   3.14.6 build embeds SQLite 3.53.1 without the session, preupdate, carray
   or dbpage options, so the native helper suites and the 3.53.0 keyword
   observation cannot run under it. On this interpreter, with the helpers
   and headers selected automatically, the offline selection of 2026-11-02
   passed 12,698 tests with no failures. Of the 35 skipped, 34 need live
   engines or the preserved Firebird source and one applies only to runtimes
   without STRICT tables. OpenSSL is the
   host's system library (3.0.13 on the qualifying host); the macOS build
   uses Homebrew's ``openssl@3`` instead.

   Updated 2026-11-02: the stage now builds with profile-guided and
   link-time optimisation (``--enable-optimizations --with-lto``). The first
   build lacked them; a CPU-bound loop ran about 40% slower on it than on
   the uv release build, and about 15% faster once they were added. The
   offline result above was recorded on that unoptimised build. The
   application's startup budget is missed on the qualifying host with every
   interpreter tried, the uv release build included, so that is not an
   interpreter-build effect. Corrected later the same day: the miss came
   from running the tests with ``TMPDIR`` on an encrypted ext4 disk, where
   the measurement creates its fresh application database. With the
   default tmpfs ``/tmp`` the startup test passes in about 3 seconds.

.. note::

   Added 2026-11-30 (test environment). A run with no skips needs the reference
   interpreter, not a managed one: ``dev.sh interpreter`` builds CPython 3.14.8
   linked to the tracked SQLite 3.53.0, and ``dev.sh python`` builds ``.venv``
   from it (installing the patched MariaDB wheel and the rebuilt MySQL
   connector, then ``pip check``). On a managed CPython 3.14.6 ``.venv`` the
   native-helper SQLite suites skip (their selection requires exactly one mapped
   libsqlite3, and a static SQLite maps none), and the FTS5 ``insttoken``
   tests fail on any SQLite below 3.53 (they now skip with that reason).
   ``tools/development/test.sh`` runs pytest with the tracked SQLite library
   first on ``LD_LIBRARY_PATH`` and the pinned Firebird 5.0.4 runtime selected.
   Versions that tests assert on: pglast 8.5, pypdf 6.20.1 (PDF renderer),
   duckdb 1.5.2 (its cp314 binary hash is part of the dialect proof), pytest
   9.2.0, firebird-driver 1.10.11 and sqlalchemy-firebird 2.2.*. The default
   configuration store needs the Firebird driver and a Firebird 5 embedded
   engine at run time; ``requirements.txt`` pins the driver for that reason.

The root requirement set did **not** install under Linux CPython 3.14.6t.
``pymilvus==2.6.5`` depends on ``orjson``; the selected ``orjson==3.13.0``
source build rejects free-threaded Python explicitly. ``psycopg[c]`` is also
under upstream free-threading qualification. Therefore ScratchBird Studio does not
yet claim a GIL-free full-product runtime, even though the CPython 3.14t
interpreter itself starts with the GIL disabled.

An isolated ``psycopg[c]==3.3.4`` build and import on 3.14t left the GIL
disabled, but that observation is not a concurrency-safety approval. A
temporary install with Milvus omitted then stopped while compiling the
``cassandra-driver`` extension because the local build environment lacked
``ev.h``. That is a build-prerequisite failure, not a demonstrated
free-threading defect. The complete dependency set still has no successful
3.14t installation receipt.

The stable Python 3.15.0 source interpreter also loaded the exact SQLite
3.53.0 library, but the full dependency install did not finish: the pinned
``pyarrow==25.0.1`` selected a source build on this Linux CPython 3.15 ABI
and that build lacked the Arrow C++ package configuration. This is a packaging
dependency gap, not evidence that the application code failed. The 3.15
standard and 3.15t runtimes require separate exact-release qualification.

The next admission gate is a reproducible install of all required providers,
followed by app startup, imports with the GIL still disabled, connection and
session ownership tests under concurrent requests, monitoring/worker tests,
and CPU/memory/latency comparisons with standard CPython. Provider-specific
native modules must be reviewed individually; excluding a provider from a
test is not full-product acceptance. Each platform team must qualify its own
native extensions and client libraries.

References: `Python 3.14 free-threading guide
<https://docs.python.org/3.14/howto/free-threading-python.html>`_,
`Python 3.15.0 release <https://www.python.org/downloads/release/python-3150/>`_,
`orjson free-threading statement <https://github.com/ijl/orjson>`_, and
`Psycopg free-threading tracking <https://github.com/psycopg/psycopg/issues/1095>`_.
