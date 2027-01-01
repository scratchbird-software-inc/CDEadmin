Moving the configuration store (cdeadmin.db) to Firebird
========================================================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked against the code that day: the files, counts, pins and the startup memory budget named below. The import, the bootstrap and the default-store switch were not re-run.*

Status (4 December 2026): **the move is done in code**: the application's default configuration store is a Firebird file (see "Default store and startup budget" below). The page keeps the order in which it was done, so its early sections describe the first step as it was on 2026-11-29. Owner direction: ``cdeadmin.db`` becomes a
Firebird database as soon as logically possible (``AGENTS.md``, 2026-11-29
amendment). This is the last SQLite store of ScratchBird Studio's own; the smaller
stores (surface layouts, SQL snippets, quick queries) are already imported into
``user_configuration.fdb``.

What it holds: 66 SQLAlchemy tables when the first step was written (servers, users and roles, project assets,
endpoints, the first-pass BI, report delivery, semantic models), 72 Alembic
migrations inherited from pgAdmin. Counted on 4 December 2026: 89 tables in the models and 80 migration files.

Dialect
-------

``sqlalchemy-firebird`` 2.2.0 (MIT licence, SQLAlchemy 2, ``firebird-driver``;
download 34 KB). MIT is compatible with the PostgreSQL Licence; its notice and
attribution must be recorded in the project's third-party notices before it is
referenced by the application. It was installed only into a scratch folder for
the spike.

Result of the first step
------------------------

``web/pgadmin/cdeadmin/config_store/firebird_dialect.py`` (URL scheme
``firebird+scratchrobin://``) extends the MIT dialect, and the models carry the
four adjustments below. ``tools/tests/test_config_store_firebird.py`` creates all
66 tables in a new Firebird file (16 KiB page), round-trips JSON (over 200 KB)
and checks the keys. The test skips when the dialect is not installed; it is now
in ``requirements.txt`` and ``NOTICE``. The four things were:

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - Problem
     - Tables
     - Fix
   * - The dialect cannot render ``JSON``
     - ``server``, ``sharedserver``, ``application_state``
     - Render it as ``BLOB SUB_TYPE TEXT`` in a small in-tree dialect subclass
       (and keep JSON serialisation in a type decorator).
   * - Unbounded ``String`` primary keys become BLOBs, which cannot be indexed
     - ``keys.name``, ``process.pid``, ``query_history.dbname``
     - Give them a length (255 used in the spike).
   * - The unique key ``(project_id, path)`` is too long for an index
     - ``cde_project_asset``
     - ``path`` to 512 characters (the longest stored path is 68).
   * - ``server_default='0'`` on a Boolean is a string
     - ``cde_endpoint_database_target``
     - Use ``false()`` / ``true()`` expressions. One such default was found.

Remaining work, in order
------------------------

#. (Done.) In-tree dialect, the four model adjustments, licence recorded.
#. (Done.) Migrations: ``config_store/alembic_impl.py`` is a small
   Firebird Alembic implementation (no wrapping transaction; the version table
   is committed before it is used; ``ADD`` / ``DROP`` without ``COLUMN``), and
   ``config_store/baseline.py`` creates a new store from the models in one step
   and stamps the head revision (``cde_project_hierarchy_v1``), refusing a store
   that already has tables. The 72 inherited revisions are not replayed on
   Firebird. Tested: baseline and stamp; a later migration that creates a table
   and adds, drops and renames columns, changes a column's type, nullability and
   default, and creates and drops indexes and unique constraints; the real
   ``migrations/env.py`` running a new revision on a bootstrapped store (it
   commits at the end for Firebird). A column rename uses ``ALTER COLUMN old TO
   new``. Firebird cannot rename a table, so asking for that fails with an
   explanation: create the new table, copy the rows and drop the old one.
#. (Not re-verified on 4 December 2026.) Review the 28 raw-SQL sites outside the provider code (``PRAGMA``,
   ``sqlite_master``, ``INSERT OR``, ``ON CONFLICT``, ``text()`` queries) and
   the SQLite-specific connection set-up in ``pgadmin/__init__.py``.
#. (Done: ``config_store/importer.py``; see "Importing an existing ``cdeadmin.db``" below.) One-time import of an existing ``cdeadmin.db`` into the Firebird file (read
   only, with a report, as the design store's import does), keeping every id.
#. (Done: ``config_store/default_store.py``; see "Default store and startup budget" below.) Switch ``SQLITE_PATH`` and ``CONFIG_DATABASE_URI`` defaults, run the whole
   suite, and tell users how an existing store is migrated.

Firebird reserved words (``value``, ``database``,
``user``, ``position``...) are quoted by SQLAlchemy Core and the ORM, but any
hand-written SQL that names such a column must quote it; the raw-SQL review
covers that.

Starting the application on a Firebird store
============================================

When ``CONFIG_DATABASE_URI`` names a ``firebird`` store and the store has no
version row, ``create_app`` calls ``config_store.bootstrap.bootstrap_firebird_store``
instead of the migration chain.  It builds the tables from the models, stamps
the head revision, and writes the starting rows (``config_store/seed.py``):
the schema version, the ``Administrator`` and ``User`` roles, the three signing
keys, the 22 macro key bindings, the first user with its ``Servers`` group, and
the editor preference categories.  The seed was checked against a fresh SQLite
store built by the real chain.  A second start finds the version row and opens
the store as it is.

``delete_adhoc_servers`` resets the ``server`` identity with
``ALTER TABLE ... RESTART WITH`` on Firebird.

Shell settings
==============

``workspace/shell_authority.py`` now keeps its key/value settings in
``shell_settings.fdb`` through the design store's Firebird connection layer.
On first open it copies the rows of an existing ``shell_settings.db`` once and
only reads that file.

Importing an existing ``cdeadmin.db``
=====================================

::

    python -m pgadmin.cdeadmin.config_store.importer ~/.cdeadmin/cdeadmin.db NEW.fdb

The SQLite file is opened read-only and never changed.  The target must not
exist; a failed import removes it.  The source must be at the head migration
revision (otherwise start the application on it once so it upgrades).  Rows
keep their ids, JSON/boolean/date columns convert through the model types, and
a NULL in a column the models declare NOT NULL takes the model default and is
reported.  Identity counters continue after the highest imported id and row
counts are compared table by table.  The report lists tables and columns that
exist on only one side.

Checked against a copy of the real store: 3158 rows in 28 tables, one repaired
NULL (``server.shared``), and the application opened the result with the same
user and roles.

Boolean columns whose model check is ``flag >= 0 AND flag <= 1`` get no check on
Firebird: its native BOOLEAN cannot be compared with integers and already holds
only true or false.

Tools and gates reach a store file directly through ``config_store/local_access.py``
(``open_existing`` never creates a store; ``config_transaction`` commits on
success; ``snapshot`` copies the committed state with the service backup and
restore, so it is consistent while the application has the file open). The
demo seed scripts and the qualification gates use it.

Requirements
============

The default store needs, at run time, ``firebird-driver==1.10.11`` and
``sqlalchemy-firebird==2.2.*`` (both pinned in ``requirements.txt``) and a
Firebird 5 client library with the embedded engine. The application looks for
the runtime that ``tools/development/firebird_runtime.py`` installs
(``.devstate/firebird-runtime/5.0.4``) and otherwise uses ``FIREBIRD`` and
``CDEADMIN_FIREBIRD_CLIENT_LIBRARY``. Tests run through
``tools/development/test.sh``, which sets those and the SQLite library path;
see ``docs/DEVELOPER_SETUP.md`` for the version table.

Default store and startup budget
================================

With no ``CONFIG_DATABASE_URI`` the application now uses ``<SQLITE_PATH stem>.fdb``
(``config_store/default_store.py``).  If only the SQLite file exists it is
imported once and left untouched; ``CDEADMIN_CONFIG_STORE=sqlite`` keeps the
SQLite store (needed to upgrade a file older than the head revision before
its import).  The first build runs with asynchronous writes and then returns
the file to forced writes; with forced writes the 66 tables took about 5 s on a
real disk and pushed startup past its 8 s budget.

Loading the embedded Firebird engine into the application process adds about
38 MiB (measured: 203 MiB before, 241 MiB after).  The startup memory budget in
``tools/cdeadmin_quality_policy.json`` was raised from 240000 to 262144 KiB for
that reason; the wall-time and route-count budgets are unchanged.
