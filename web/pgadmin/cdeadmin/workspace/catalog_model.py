##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A neutral table model of one database's live catalog, for the ERD designer.

Owner direction 2026-12-03: the ERD designer's "Live Database Catalog" import
must read every registered relational engine (Firebird, PostgreSQL, MariaDB,
MySQL, SQLite and DuckDB), not only a SQLite file path.  Each engine's catalog
export already captures its tables, columns and keys from the live database;
this module turns that same captured metadata into the neutral model the ERD
import understands (design_store/erd_extensions.py, "supplied snapshot").

The model is structured data only.  Nothing here runs native SQL: the caller
passes the resources captured by the engine's own catalog capture.

Contract, one entry per table or view in ``tables`` (sorted by schema, name):

    {
      'name': 'ORDERS',                  # object name, no schema
      'schema': 'main',                  # schema/owner; engines without one use 'main'
      'kind': 'table' | 'view',          # views and materialized views are 'view'
      'resource_id': '<native id>',      # the capture's resource id
      'fields': [                        # in column order
        {'name': 'ID', 'datatype': 'INTEGER', 'nullable': False, 'pk': True,
         'unique': False, 'default': '', 'references': ''},
      ],
      'foreign_keys': [                  # only keys whose target is in the capture
        {'name': 'FK_ORDERS_CUSTOMER', 'columns': ['CUSTOMER_ID'],
         'ref_table': 'CUSTOMER', 'ref_columns': ['ID'],
         'on_delete': 'NO ACTION', 'on_update': 'NO ACTION'},
      ],
      'indexes': [{'name': 'IX_ORDERS_DATE', 'columns': ['ORDER_DATE'], 'unique': False}],
    }

Fields carry no ``references``: foreign keys are listed only in ``foreign_keys``.
``ref_table`` is the target's bare name; when the target is in another schema it
is written ``schema.name``.  ``datatype`` is the engine's own type text, exact.
Missing facts are left empty or false, never guessed; an unreadable table or a
key whose target is outside the capture adds a human-readable string to
``warnings`` instead of failing the import.
"""

import contextlib
import contextvars

# Resources the engines capture, per engine, that the model draws as tables.
MODEL_ENGINES = ('firebird', 'postgresql', 'mysql', 'mariadb', 'sqlite', 'duckdb')


def build_model(engine, items, provenance):
    """Return ``{'engine', 'tables', 'warnings'}`` for the captured ``items``.

    ``items`` and ``provenance`` are what ``build_export`` passes to the
    engine's ``build_diagram``: the visible resources and the capture
    provenance.  Raises ValueError for an unsupported engine.
    """
    if engine in ('sqlite', 'duckdb'):
        from .catalog_model_embedded import build_tables
    elif engine in ('mysql', 'mariadb'):
        from .catalog_model_mysql import build_tables
    elif engine == 'postgresql':
        from .catalog_model_postgresql import build_tables
    elif engine == 'firebird':
        from .catalog_model_firebird import build_tables
    else:
        raise ValueError('This connection has no catalog model')
    tables, warnings = build_tables(engine, items, provenance)
    tables = sorted(tables, key=lambda item: (item['schema'], item['name']))
    for table in tables:
        # The foreign keys are carried once, in foreign_keys; a field-level
        # 'references' as well would make the ERD import draw each
        # single-column key twice.
        for field in table['fields']:
            field['references'] = ''
    return {'engine': engine, 'tables': tables, 'warnings': list(warnings)}


# The engines' catalog exports are shared with other features and are built
# through fixed request shapes, so the model is requested through a context
# flag rather than a new request field: build_export adds it only while a
# caller (catalog_diagrams.catalog_model) has asked for it.
_requested = contextvars.ContextVar('cdeadmin_catalog_model_requested', default=False)


@contextlib.contextmanager
def requested():
    token = _requested.set(True)
    try:
        yield
    finally:
        _requested.reset(token)


def is_requested():
    return _requested.get()
