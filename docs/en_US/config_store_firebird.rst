Moving the configuration store (cdeadmin.db) to Firebird
========================================================

Status: first step done (2026-11-29): dialect and model changes in; nothing uses the store yet. Owner direction: ``cdeadmin.db`` becomes a
Firebird database as soon as logically possible (``AGENTS.md``, 2026-11-29
amendment). This is the last SQLite store of ScratchRobin's own; the smaller
stores (surface layouts, SQL snippets, quick queries) are already imported into
``user_configuration.fdb``.

What it holds: 66 SQLAlchemy tables (servers, users and roles, project assets,
endpoints, the first-pass BI, report delivery, semantic models), 73 Alembic
migrations inherited from pgAdmin.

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
#. Migrations: the dialect ships no Alembic implementation. A new store is
   created from the models as one baseline revision and stamped; later schema
   changes use a small Firebird Alembic implementation. The 73 inherited
   revisions are not replayed on Firebird.
#. Review the 28 raw-SQL sites outside the provider code (``PRAGMA``,
   ``sqlite_master``, ``INSERT OR``, ``ON CONFLICT``, ``text()`` queries) and
   the SQLite-specific connection set-up in ``pgadmin/__init__.py``.
#. One-time import of an existing ``cdeadmin.db`` into the Firebird file (read
   only, with a report, as the design store's import does), keeping every id.
#. Switch ``SQLITE_PATH`` and ``CONFIG_DATABASE_URI`` defaults, run the whole
   suite, and tell users how an existing store is migrated.

Not yet done: everything after the first step. Nothing in the application uses
Firebird for this store yet. Firebird reserved words (``value``, ``database``,
``user``, ``position``...) are quoted by SQLAlchemy Core and the ORM, but any
hand-written SQL that names such a column must quote it; the raw-SQL review
covers that.
