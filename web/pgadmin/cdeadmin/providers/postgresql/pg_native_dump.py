"""PostgreSQL logical dump, native (UT-04): the catalog walk behind ``pg_dump``.

Produces the same kind of table of contents ``pg_dump`` builds (entries with
tag, description, section, definition, drop statement, COPY statement, owner
and dependencies) and writes it as a custom-format archive
(:mod:`pg_archive`) or as a plain SQL script.  The structure follows the
PostgreSQL 18 ``pg_dump`` source, which the PostgreSQL licence allows this
product to consult and reuse; the code is written for Python and psycopg.

Coverage (declared, enforced by a census): schemas, extensions, enum/composite/
domain/range types, sequences (with ownership and values), ordinary,
unlogged, partitioned and inherited tables with identity/generated columns,
check/primary/unique/exclusion/foreign-key constraints, indexes, views,
materialized views, functions and procedures, triggers, rules, comments and
privileges.  A database that uses anything else is refused by name before any
output is written (``allow_unsupported=True`` dumps the rest and reports what
was left out); nothing is dropped silently.

Consistency: one ``REPEATABLE READ`` read-only snapshot, every table locked
``ACCESS SHARE`` first as ``pg_dump`` does, table data streamed with ``COPY``.
With ``jobs`` > 1 the table data is read by real threads on their own
connections that import the exported snapshot.
"""
from dataclasses import dataclass, field
import heapq
import re
import os
import tempfile
import threading
import zlib

from psycopg import sql as psycopg_sql

from . import pg_archive as pa
from . import pg_native_dump_more as more

DUMP_VERSION = 'cdeadmin-native 1'

PRIORITY = {
    'ENCODING': 0, 'STDSTRINGS': 0, 'SEARCHPATH': 0,
    'SCHEMA': 1, 'PROCEDURAL LANGUAGE': 2, 'COLLATION': 3, 'EXTENSION': 5, 'CAST': 7, 'TRANSFORM': 8, 'AGGREGATE': 9, 'OPERATOR': 10, 'CONVERSION': 12,
    'TEXT SEARCH PARSER': 13, 'TEXT SEARCH TEMPLATE': 14, 'TEXT SEARCH DICTIONARY': 15, 'TEXT SEARCH CONFIGURATION': 16,
    'FOREIGN DATA WRAPPER': 17, 'SERVER': 18, 'USER MAPPING': 19, 'FOREIGN TABLE': 20, 'SHELL TYPE': 6, 'TYPE': 6, 'DOMAIN': 6, 'FUNCTION': 8, 'PROCEDURE': 8,
    'TABLE': 20, 'VIEW': 20, 'MATERIALIZED VIEW': 20, 'SEQUENCE': 20, 'TABLE ATTACH': 21,
    'DEFAULT': 23, 'SEQUENCE OWNED BY': 23,
    'TABLE DATA': 25, 'SEQUENCE SET': 26,
    'CONSTRAINT': 30, 'INDEX': 31, 'INDEX ATTACH': 32, 'RULE': 34, 'TRIGGER': 35, 'FK CONSTRAINT': 36, 'STATISTICS': 33, 'POLICY': 37, 'ROW SECURITY': 37, 'PUBLICATION': 38, 'PUBLICATION TABLE': 38, 'PUBLICATION TABLES IN SCHEMA': 38, 'DEFAULT ACL': 40, 'EVENT TRIGGER': 41,
    'COMMENT': 90, 'ACL': 91, 'MATERIALIZED VIEW DATA': 99,
}
SECTION = {
    'TABLE DATA': pa.SECTION_DATA, 'SEQUENCE SET': pa.SECTION_DATA, 'MATERIALIZED VIEW DATA': pa.SECTION_POST_DATA,
    'CONSTRAINT': pa.SECTION_POST_DATA, 'INDEX': pa.SECTION_POST_DATA, 'INDEX ATTACH': pa.SECTION_POST_DATA,
    'STATISTICS': pa.SECTION_POST_DATA, 'POLICY': pa.SECTION_POST_DATA, 'ROW SECURITY': pa.SECTION_POST_DATA, 'DEFAULT ACL': pa.SECTION_POST_DATA, 'EVENT TRIGGER': pa.SECTION_POST_DATA,
    'RULE': pa.SECTION_POST_DATA, 'TRIGGER': pa.SECTION_POST_DATA, 'FK CONSTRAINT': pa.SECTION_POST_DATA,
    'COMMENT': pa.SECTION_NONE, 'ACL': pa.SECTION_NONE,
}


class DumpError(RuntimeError):
    """The dump cannot be made exactly as asked."""


class DumpUnsupported(DumpError):
    """The database uses objects this dumper does not cover (named in the message)."""

    def __init__(self, found):
        self.found = found
        super().__init__('Unsupported objects: ' + ', '.join('%s (%d)' % item for item in sorted(found.items())))


@dataclass
class Item:
    key: tuple                  # (catalog, oid) or a synthetic key
    desc: str
    tag: str
    namespace: str = ''
    owner: str = ''
    defn: str = ''
    drop_stmt: str = ''
    copy_stmt: str = ''
    relkind: int = 0
    tablespace: str = ''
    tableam: str = ''
    deps: set = field(default_factory=set)       # keys
    section: int = 0
    data_table: tuple = None    # (oid, qualified name, columns[, row condition]) for TABLE DATA
    name_key: str = ''
    dump_id: int = 0


def q(connection, sql, args=None):
    cursor = connection.cursor()
    try:
        cursor.execute(sql, args)
        if cursor.description is None:
            return []
        names = [column.name for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


def ident(connection, name):
    return q(connection, 'SELECT quote_ident(%s) AS i', (name,))[0]['i']


SYSTEM_SCHEMA = "n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'"

# Objects the dumper does not cover, as (label, SQL returning a count).  Only objects outside
# extensions and system schemas count.
CENSUS = [
    ('large object', "SELECT count(*) FROM pg_largeobject_metadata"),
    ('privileges changed on extension member columns', "SELECT count(*) FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_depend d ON d.classid='pg_class'::regclass AND d.objid=c.oid AND d.deptype='e' "
     "WHERE a.attnum > 0 AND COALESCE(a.attacl, '{}'::aclitem[]) IS DISTINCT FROM COALESCE((SELECT ip.initprivs FROM pg_init_privs ip WHERE ip.classoid='pg_class'::regclass AND ip.objoid=c.oid AND ip.objsubid=a.attnum), '{}'::aclitem[])"),
    ('security label', "SELECT count(*) FROM pg_seclabel"),
]


def census(connection):
    found = {}
    for label, sql in CENSUS:
        count = q(connection, sql)[0]
        value = int(list(count.values())[0])
        if value:
            found[label] = value
    return found


COMMENTED_CATALOGS = ('pg_collation', 'pg_operator', 'pg_conversion', 'pg_ts_parser', 'pg_ts_template', 'pg_ts_dict', 'pg_ts_config', 'pg_event_trigger',
                      'pg_publication', 'pg_statistic_ext', 'pg_policy', 'pg_cast', 'pg_transform', 'pg_language', 'pg_foreign_data_wrapper', 'pg_foreign_server')
COMMENT_BY_NAME = ('FOREIGN TABLE', 'FOREIGN DATA WRAPPER', 'SERVER', 'AGGREGATE', 'OPERATOR', 'COLLATION', 'CONVERSION', 'STATISTICS', 'TEXT SEARCH PARSER', 'TEXT SEARCH TEMPLATE', 'TEXT SEARCH DICTIONARY',
                   'TEXT SEARCH CONFIGURATION', 'EVENT TRIGGER', 'PUBLICATION', 'CAST', 'TRANSFORM', 'PROCEDURAL LANGUAGE')


class Dumper:
    def __init__(self, connection, *, schemas=None, exclude_schemas=(), tables=None, exclude_tables=(),
                 include_schema=True, include_data=True, include_acl=True, include_owner=True,
                 include_comments=True, allow_unsupported=False):
        self.c = connection
        self.schemas = set(schemas) if schemas else None
        self.exclude_schemas = set(exclude_schemas)
        self.tables = set(tables) if tables else None
        self.exclude_tables = set(exclude_tables)
        self.include_schema = include_schema
        self.include_data = include_data
        self.include_acl = include_acl
        self.include_owner = include_owner
        self.include_comments = include_comments
        self.allow_unsupported = allow_unsupported
        self.items = {}
        self.order = []
        self.skipped = {}
        self.table_keys = {}        # oid -> key for relations
        self._id = 0

    # ------------------------------------------------------------ helpers
    def add(self, item):
        self.items[item.key] = item
        return item

    def selected_schema(self, name):
        if name.startswith('pg_') or name == 'information_schema':
            return False
        if self.schemas is not None and name not in self.schemas:
            return False
        return name not in self.exclude_schemas

    def selected_table(self, schema, name):
        if not self.selected_schema(schema):
            return False
        qualified = schema + '.' + name
        if self.tables is not None and qualified not in self.tables and name not in self.tables:
            return False
        return qualified not in self.exclude_tables and name not in self.exclude_tables

    def in_extension(self, catalog, oid):
        return bool(q(self.c, "SELECT 1 FROM pg_depend WHERE classid=%s::regclass AND objid=%s AND deptype='e'", (catalog, oid)))

    # ---------------------------------------------------------- collection
    def collect(self):
        unsupported = census(self.c)
        if unsupported and not self.allow_unsupported:
            raise DumpUnsupported(unsupported)
        self.skipped = unsupported
        self.extension_objects = {(row['classid'], row['objid']) for row in q(
            self.c, "SELECT classid::regclass::text AS classid, objid FROM pg_depend WHERE deptype='e' AND refclassid='pg_extension'::regclass")}
        self.preamble()
        # As pg_dump -t: naming tables selects those tables (with their indexes, constraints, triggers, rules,
        # comments and privileges) and nothing else; schemas, extensions, types and functions are not written.
        only_tables = self.tables is not None
        if not only_tables:
            self.schemas_()
            self.extensions()
            self.types()
            self.functions()
        self.relations()
        more.extension_config_data(self)
        self.constraints()
        self.indexes()
        self.rules_triggers()
        if self.include_schema and not only_tables:
            more.languages(self)
            more.base_types(self)
            more.collations(self)
            more.aggregates(self)
            more.operators(self)
            more.conversions(self)
            more.text_search(self)
            more.foreign_servers(self)
            more.casts(self)
            more.transforms(self)
            more.row_security(self)
            more.extended_statistics(self)
            more.event_triggers(self)
            more.publications(self)
            more.default_privileges(self)
        if self.include_comments:
            self.comments()
        if self.include_acl:
            self.acls()
            more.column_privileges(self)
            more.extension_privileges(self)
        self.dependencies()
        self.order_data_by_foreign_keys()

    def preamble(self):
        if not self.include_schema:
            return
        server_encoding = q(self.c, 'SHOW server_encoding')[0]['server_encoding']
        for desc, defn in (('ENCODING', "SET client_encoding = '%s';\n" % server_encoding),
                           ('STDSTRINGS', "SET standard_conforming_strings = 'on';\n"),
                           ('SEARCHPATH', "SELECT pg_catalog.set_config('search_path', '', false);\n")):
            self.add(Item(('preamble', desc), desc, desc, defn=defn, section=pa.SECTION_PRE_DATA))

    def schemas_(self):
        for row in q(self.c, """SELECT n.oid, n.nspname, quote_ident(n.nspname) AS q, pg_get_userbyid(n.nspowner) AS owner
                                FROM pg_namespace n WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'"""):
            if not self.selected_schema(row['nspname']) or ('pg_namespace', row['oid']) in self.extension_objects:
                continue
            key = ('pg_namespace', row['oid'])
            defn = '' if row['nspname'] == 'public' else 'CREATE SCHEMA %s;\n' % row['q']
            drop = '' if row['nspname'] == 'public' else 'DROP SCHEMA %s;\n' % row['q']
            if defn and self.include_schema:
                self.add(Item(key, 'SCHEMA', row['nspname'], owner=row['owner'], defn=defn, drop_stmt=drop,
                              relkind=0, name_key='SCHEMA ' + row['q']))
            elif self.include_schema:
                self.add(Item(key, 'SCHEMA', row['nspname'], owner=row['owner'], defn='', name_key='SCHEMA ' + row['q'],
                              drop_stmt=''))

    def extensions(self):
        for row in q(self.c, """SELECT e.oid, e.extname, quote_ident(e.extname) AS q, quote_ident(n.nspname) AS nsq,
                                       pg_get_userbyid(e.extowner) AS owner
                                FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname <> 'plpgsql'"""):
            if not self.include_schema:
                continue
            self.add(Item(('pg_extension', row['oid']), 'EXTENSION', row['extname'], owner='',      # the vendor tool records none; pg_restore refuses an owner here
                          defn='CREATE EXTENSION IF NOT EXISTS %s WITH SCHEMA %s;\n' % (row['q'], row['nsq']),
                          drop_stmt='DROP EXTENSION %s;\n' % row['q'], name_key='EXTENSION ' + row['q']))

    def types(self):
        if not self.include_schema:
            return
        rows = q(self.c, """SELECT t.oid, t.typname, t.typtype, t.typbasetype, t.typtypmod, t.typnotnull, t.typdefault, t.typdefaultbin IS NULL AS rawdefault, t.typdefault IS NOT DISTINCT FROM (SELECT b.typdefault FROM pg_type b WHERE b.oid=t.typbasetype) AS inherited_default, quote_literal(t.typdefault) AS defaultliteral,
                                   t.typcollation, t.typrelid, n.nspname, quote_ident(n.nspname) AS nsq, quote_ident(t.typname) AS q,
                                   pg_get_userbyid(t.typowner) AS owner, format_type(t.typbasetype, t.typtypmod) AS basetype,
                                   (SELECT quote_ident(cn.nspname)||'.'||quote_ident(cc.collname) FROM pg_collation cc JOIN pg_namespace cn ON cn.oid=cc.collnamespace
                                     WHERE cc.oid=t.typcollation AND t.typcollation <> (SELECT typcollation FROM pg_type WHERE oid=t.typbasetype)) AS collation
                            FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
                            WHERE t.typtype IN ('e','d','r','c','m') AND """ + SYSTEM_SCHEMA)
        for row in rows:
            if not self.selected_schema(row['nspname']) or ('pg_type', row['oid']) in self.extension_objects:
                continue
            if row['typtype'] == 'c':
                relkind = q(self.c, 'SELECT relkind FROM pg_class WHERE oid=%s', (row['typrelid'],))[0]['relkind']
                if relkind != 'c':
                    continue            # row type of a table or view
            if row['typtype'] == 'm':
                continue                # multirange types follow their range
            qualified = '%s.%s' % (row['nsq'], row['q'])
            key = ('pg_type', row['oid'])
            if row['typtype'] == 'e':
                labels = q(self.c, 'SELECT quote_literal(enumlabel) AS l FROM pg_enum WHERE enumtypid=%s ORDER BY enumsortorder', (row['oid'],))
                defn = 'CREATE TYPE %s AS ENUM (\n    %s\n);\n' % (qualified, ',\n    '.join(label['l'] for label in labels))
                desc = 'TYPE'
            elif row['typtype'] == 'c':
                attrs = q(self.c, """SELECT quote_ident(attname) AS n, format_type(atttypid, atttypmod) AS t,
                                            (SELECT quote_ident(cn.nspname)||'.'||quote_ident(c.collname) FROM pg_collation c JOIN pg_namespace cn ON cn.oid=c.collnamespace
                                              WHERE c.oid=a.attcollation AND a.attcollation <> (SELECT typcollation FROM pg_type WHERE oid=a.atttypid)) AS coll
                                     FROM pg_attribute a WHERE attrelid=%s AND attnum>0 AND NOT attisdropped ORDER BY attnum""", (row['typrelid'],))
                body = ',\n    '.join('%s %s%s' % (a['n'], a['t'], (' COLLATE ' + a['coll']) if a['coll'] else '') for a in attrs)
                defn = 'CREATE TYPE %s AS (\n    %s\n);\n' % (qualified, body)
                desc = 'TYPE'
            elif row['typtype'] == 'd':
                defn = 'CREATE DOMAIN %s AS %s' % (qualified, row['basetype'])
                if row['collation']:
                    defn += '\n    COLLATE ' + row['collation']
                if row['typdefault'] is not None and not (row['rawdefault'] and row['inherited_default']):      # CREATE DOMAIN copies the base default itself
                    defn += '\n    DEFAULT ' + (row['defaultliteral'] if row['rawdefault'] else row['typdefault'])    # a default copied from the base type is raw text
                if row['typnotnull']:
                    defn += '\n    NOT NULL'
                for con in q(self.c, "SELECT quote_ident(conname) AS n, pg_get_constraintdef(oid) AS d, convalidated FROM pg_constraint WHERE contypid=%s AND contype='c' ORDER BY conname", (row['oid'],)):
                    defn += '\n    CONSTRAINT %s %s' % (con['n'], con['d'])
                defn += ';\n'
                desc = 'DOMAIN'
            else:   # range
                r = q(self.c, """SELECT format_type(r.rngsubtype, NULL) AS sub, r.rngsubdiff::regproc::text AS diff, r.rngcanonical::regproc::text AS canon,
                                        (SELECT quote_ident(cn.nspname)||'.'||quote_ident(c.collname) FROM pg_collation c JOIN pg_namespace cn ON cn.oid=c.collnamespace WHERE c.oid=r.rngcollation AND r.rngcollation<>0
                                           AND r.rngcollation <> (SELECT typcollation FROM pg_type WHERE oid=r.rngsubtype)) AS coll,
                                        (SELECT quote_ident(on_.nspname)||'.'||quote_ident(oc.opcname) FROM pg_opclass oc JOIN pg_namespace on_ ON on_.oid=oc.opcnamespace WHERE oc.oid=r.rngsubopc AND NOT oc.opcdefault) AS opclass
                                 FROM pg_range r WHERE r.rngtypid=%s""", (row['oid'],))[0]
                parts = ['subtype = ' + r['sub']]
                if r['opclass']:
                    parts.append('subtype_opclass = ' + r['opclass'])
                if r['coll']:
                    parts.append('collation = ' + r['coll'])
                if r['canon'] != '-':
                    parts.append('canonical = ' + r['canon'])
                if r['diff'] != '-':
                    parts.append('subtype_diff = ' + r['diff'])
                defn = 'CREATE TYPE %s AS RANGE (\n    %s\n);\n' % (qualified, ',\n    '.join(parts))
                desc = 'TYPE'
            self.add(Item(key, desc, row['typname'], namespace=row['nspname'], owner=row['owner'], defn=defn,
                          drop_stmt='DROP %s %s;\n' % (desc, qualified), name_key=desc + ' ' + qualified))
            if row['typtype'] == 'd':
                self.items[key].relkind = 0

    def functions(self):
        if not self.include_schema:
            return
        rows = q(self.c, """SELECT p.oid, p.proname, p.prokind, n.nspname, quote_ident(n.nspname) AS nsq, quote_ident(p.proname) AS q,
                                   pg_get_userbyid(p.proowner) AS owner, pg_get_function_identity_arguments(p.oid) AS idargs,
                                   p.prolang, l.lanname
                            FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
                            WHERE p.prokind IN ('f','p','w') AND """ + SYSTEM_SCHEMA +
                            " AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid='pg_proc'::regclass AND d.objid=p.oid AND d.deptype='i')")
        for row in rows:
            if not self.selected_schema(row['nspname']) or ('pg_proc', row['oid']) in self.extension_objects:
                continue
            definition = q(self.c, 'SELECT pg_get_functiondef(%s) AS d', (row['oid'],))[0]['d']
            kind = 'PROCEDURE' if row['prokind'] == 'p' else 'FUNCTION'
            qualified = '%s.%s(%s)' % (row['nsq'], row['q'], row['idargs'])
            tag = '%s(%s)' % (row['proname'], row['idargs'])
            self.add(Item(('pg_proc', row['oid']), kind, tag, namespace=row['nspname'], owner=row['owner'],
                          defn=definition.rstrip(';\n') + ';\n', drop_stmt='DROP %s %s;\n' % (kind, qualified),
                          name_key=kind + ' ' + qualified))

    # -------------------------------------------------------------- relations
    def owned_by_selected_table(self, sequence_oid):
        """A sequence owned by (or the identity sequence of) a column of a table the filter selects goes with that table."""
        for owner in q(self.c, """SELECT tn.nspname, t.relname FROM pg_depend d JOIN pg_class t ON t.oid=d.refobjid
                                  JOIN pg_namespace tn ON tn.oid=t.relnamespace
                                  WHERE d.classid='pg_class'::regclass AND d.objid=%s AND d.refclassid='pg_class'::regclass
                                    AND d.deptype IN ('a','i')""", (sequence_oid,)):
            if self.selected_table(owner['nspname'], owner['relname']):
                return True
        return False

    def relations(self):
        rows = q(self.c, """SELECT c.oid, c.relname, c.relkind, c.relpersistence, c.relispartition, c.reloptions, c.relhasindex,
                                   n.nspname, quote_ident(n.nspname) AS nsq, quote_ident(c.relname) AS q, pg_get_userbyid(c.relowner) AS owner,
                                   c.reloftype, c.relispopulated, c.relreplident,
                                   (SELECT quote_ident(t.spcname) FROM pg_tablespace t WHERE t.oid=c.reltablespace) AS tablespace,
                                   (SELECT quote_ident(a.amname) FROM pg_am a WHERE a.oid=c.relam AND c.relkind IN ('r','p','m')) AS am,
                                   (SELECT amname FROM pg_am WHERE oid=(SELECT oid FROM pg_am WHERE amname=current_setting('default_table_access_method'))) AS defaultam
                            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                            WHERE c.relkind IN ('r','p','v','m','S','f') AND """ + SYSTEM_SCHEMA + " ORDER BY c.oid")
        for row in rows:
            if ('pg_class', row['oid']) in self.extension_objects:
                continue
            if not self.selected_table(row['nspname'], row['relname']) and not (
                    row['relkind'] == 'S' and self.tables is not None and self.owned_by_selected_table(row['oid'])):
                continue
            kind = row['relkind']
            if kind == 'S':
                if self.is_identity_sequence(row['oid']):
                    self.table_keys[row['oid']] = ('pg_class', row['oid'])
                    self.sequence(row, identity=True)
                else:
                    self.sequence(row)
            elif kind in ('r', 'p', 'f'):
                self.table(row)
            elif kind == 'v':
                self.view(row)
            elif kind == 'm':
                self.matview(row)
            self.table_keys[row['oid']] = ('pg_class', row['oid'])

    def is_identity_sequence(self, oid):
        return bool(q(self.c, "SELECT 1 FROM pg_depend WHERE classid='pg_class'::regclass AND objid=%s AND deptype='i' AND refclassid='pg_class'::regclass", (oid,)))

    def sequence(self, row, identity=False):
        if not self.include_schema and not self.include_data:
            return
        s = q(self.c, """SELECT format_type(seqtypid, NULL) AS t, seqstart, seqincrement, seqmax, seqmin, seqcache, seqcycle
                         FROM pg_sequence WHERE seqrelid=%s""", (row['oid'],))[0]
        qualified = '%s.%s' % (row['nsq'], row['q'])
        key = ('pg_class', row['oid'])
        if self.include_schema and not identity:
            defn = 'CREATE SEQUENCE %s\n    AS %s\n    START WITH %d\n    INCREMENT BY %d\n    MINVALUE %d\n    MAXVALUE %d\n    CACHE %d%s;\n' % (
                qualified, s['t'], int(s['seqstart']), int(s['seqincrement']), int(s['seqmin']), int(s['seqmax']), int(s['seqcache']), '\n    CYCLE' if s['seqcycle'] else '')
            if row['relpersistence'] == 'u':
                defn = defn.replace('CREATE SEQUENCE', 'CREATE UNLOGGED SEQUENCE', 1)
            self.add(Item(key, 'SEQUENCE', row['relname'], namespace=row['nspname'], owner=row['owner'], defn=defn,
                          drop_stmt='DROP SEQUENCE %s;\n' % qualified, relkind=ord('S'), name_key='SEQUENCE ' + qualified))
            owner = q(self.c, """SELECT d.refobjid, d.refobjsubid, quote_ident(tn.nspname)||'.'||quote_ident(t.relname) AS tq, quote_ident(a.attname) AS col
                                 FROM pg_depend d JOIN pg_class t ON t.oid=d.refobjid JOIN pg_namespace tn ON tn.oid=t.relnamespace
                                 JOIN pg_attribute a ON a.attrelid=t.oid AND a.attnum=d.refobjsubid
                                 WHERE d.classid='pg_class'::regclass AND d.objid=%s AND d.deptype='a' AND d.refclassid='pg_class'::regclass""", (row['oid'],))
            if owner:
                o = owner[0]
                item = self.add(Item(('seq-owned', row['oid']), 'SEQUENCE OWNED BY', row['relname'], namespace=row['nspname'], owner=row['owner'],
                                     defn='ALTER SEQUENCE %s OWNED BY %s.%s;\n' % (qualified, o['tq'], o['col']), name_key='SEQUENCE OWNED BY ' + qualified))
                item.deps.add(key)
                item.deps.add(('pg_class', o['refobjid']))
        if self.include_data:
            value = q(self.c, 'SELECT last_value, is_called FROM %s' % qualified)[0]
            owning = q(self.c, "SELECT refobjid FROM pg_depend WHERE classid='pg_class'::regclass AND objid=%s AND refclassid='pg_class'::regclass AND deptype='i'", (row['oid'],))
            item = self.add(Item(('seq-set', row['oid']), 'SEQUENCE SET', row['relname'], namespace=row['nspname'], owner=row['owner'],
                                 defn="SELECT pg_catalog.setval('%s', %d, %s);\n" % (qualified.replace("'", "''"), int(value['last_value']), 'true' if value['is_called'] else 'false'),
                                 name_key='SEQUENCE SET ' + qualified))
            item.deps.add(key)
            if owning:
                item.deps.add(('pg_class', owning[0]['refobjid']))

    def table(self, row):
        oid = row['oid']
        qualified = '%s.%s' % (row['nsq'], row['q'])
        key = ('pg_class', oid)
        attrs = q(self.c, """SELECT a.attnum, a.attname, quote_ident(a.attname) AS q, format_type(a.atttypid, a.atttypmod) AS t, a.attnotnull, a.atthasdef,
                                    a.attislocal, a.attidentity, a.attgenerated, a.attstorage, t.typstorage, a.attcompression,
                                    a.attstattarget, a.attoptions, pg_get_expr(d.adbin, d.adrelid) AS def,
                                    (SELECT string_agg(quote_ident(option_name)||' '||quote_literal(option_value), ', ' ORDER BY option_name) FROM pg_options_to_table(a.attfdwoptions)) AS fdwopts,
                                    (SELECT quote_ident(cn.nspname)||'.'||quote_ident(cc.collname) FROM pg_collation cc JOIN pg_namespace cn ON cn.oid=cc.collnamespace
                                      WHERE cc.oid=a.attcollation AND a.attcollation <> t.typcollation) AS coll,
                                    (SELECT conname FROM pg_constraint WHERE conrelid=a.attrelid AND contype='n' AND conkey=ARRAY[a.attnum]::int2[] LIMIT 1) AS nnname,
                                    (SELECT conislocal FROM pg_constraint WHERE conrelid=a.attrelid AND contype='n' AND conkey=ARRAY[a.attnum]::int2[] LIMIT 1) AS nnlocal
                             FROM pg_attribute a JOIN pg_type t ON t.oid=a.atttypid LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
                             WHERE a.attrelid=%s AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum""", (oid,))
        parents = q(self.c, """SELECT quote_ident(pn.nspname)||'.'||quote_ident(p.relname) AS pq, p.oid FROM pg_inherits i JOIN pg_class p ON p.oid=i.inhparent
                               JOIN pg_namespace pn ON pn.oid=p.relnamespace WHERE i.inhrelid=%s ORDER BY i.inhseqno""", (oid,))
        inherits = bool(parents) and not row['relispartition']
        foreign = row['relkind'] == 'f'
        typed_table = bool(row['reloftype'])
        columns = []
        post = []
        for a in attrs:
            if inherits and not a['attislocal']:
                # inherited column: only local differences need restating
                if a['attnotnull'] and (a['nnname'] is None or a['nnlocal']):      # an inherited constraint comes with the parent
                    post.append('ALTER TABLE ONLY %s ALTER COLUMN %s SET NOT NULL;' % (qualified, a['q']))
                continue
            text = ('%s WITH OPTIONS' % a['q']) if typed_table else '%s %s' % (a['q'], a['t'])
            if foreign and a['fdwopts']:
                text += ' OPTIONS (%s)' % a['fdwopts']
            if a['coll'] and not typed_table:
                text += ' COLLATE ' + a['coll']
            if a['attidentity']:
                seq = q(self.c, """SELECT quote_ident(sn.nspname)||'.'||quote_ident(s.relname) AS sq, ps.seqstart, ps.seqincrement, ps.seqmax, ps.seqmin, ps.seqcache, ps.seqcycle
                                   FROM pg_depend d JOIN pg_class s ON s.oid=d.objid JOIN pg_namespace sn ON sn.oid=s.relnamespace JOIN pg_sequence ps ON ps.seqrelid=s.oid
                                   WHERE d.refclassid='pg_class'::regclass AND d.refobjid=%s AND d.refobjsubid=%s AND d.deptype='i' AND d.classid='pg_class'::regclass""", (oid, a['attnum']))[0]
                text += ' GENERATED %s AS IDENTITY (\n        SEQUENCE NAME %s\n        START WITH %d\n        INCREMENT BY %d\n        MINVALUE %d\n        MAXVALUE %d\n        CACHE %d%s\n    )' % (
                    'ALWAYS' if a['attidentity'] == 'a' else 'BY DEFAULT', seq['sq'], int(seq['seqstart']), int(seq['seqincrement']), int(seq['seqmin']), int(seq['seqmax']), int(seq['seqcache']), '\n        CYCLE' if seq['seqcycle'] else '')
            elif a['attgenerated']:
                text += ' GENERATED ALWAYS AS (%s) %s' % (a['def'], 'STORED' if a['attgenerated'] == 's' else 'VIRTUAL')
            elif a['atthasdef']:
                text += ' DEFAULT ' + a['def']
            if a['attnotnull']:
                default_name = '%s_%s_not_null' % (row['relname'], a['attname'])
                if a['nnname'] and a['nnname'] != default_name:
                    text += ' CONSTRAINT %s NOT NULL' % ident(self.c, a['nnname'])
                else:
                    text += ' NOT NULL'
            if not (typed_table and text == '%s WITH OPTIONS' % a['q']):       # a typed table restates only what differs from its type
                columns.append(text)
            if a['attstorage'] != a['typstorage']:
                names = {'p': 'PLAIN', 'e': 'EXTERNAL', 'm': 'MAIN', 'x': 'EXTENDED'}
                post.append('ALTER TABLE ONLY %s ALTER COLUMN %s SET STORAGE %s;' % (qualified, a['q'], names[a['attstorage']]))
            if a['attcompression']:
                names = {'p': 'pglz', 'l': 'lz4'}
                post.append('ALTER TABLE ONLY %s ALTER COLUMN %s SET COMPRESSION %s;' % (qualified, a['q'], names[a['attcompression']]))
            if a['attstattarget'] is not None and int(a['attstattarget']) != -1:
                post.append('ALTER TABLE ONLY %s ALTER COLUMN %s SET STATISTICS %d;' % (qualified, a['q'], int(a['attstattarget'])))
            if a['attoptions']:
                post.append('ALTER TABLE ONLY %s ALTER COLUMN %s SET (%s);' % (qualified, a['q'], ', '.join(a['attoptions'])))
        for con in q(self.c, """SELECT quote_ident(conname) AS n, pg_get_constraintdef(oid) AS d, convalidated, conislocal FROM pg_constraint
                                WHERE conrelid=%s AND contype='c' ORDER BY conname""", (oid,)):
            if not con['conislocal']:
                continue
            if con['convalidated']:
                columns.append('CONSTRAINT %s %s' % (con['n'], con['d']))
            else:
                post.append('ALTER TABLE ONLY %s ADD CONSTRAINT %s %s;' % (qualified, con['n'], con['d']))
        persistence = 'UNLOGGED ' if row['relpersistence'] == 'u' else ''
        defn = 'CREATE %s%sTABLE %s' % (persistence, 'FOREIGN ' if foreign else '', qualified)
        if typed_table:
            defn += ' OF ' + q(self.c, 'SELECT format_type(%s, NULL) AS t', (row['reloftype'],))[0]['t']
            if columns:
                defn += ' (\n    ' + ',\n    '.join(columns) + '\n)'
        else:
            defn += ' (\n    ' + ',\n    '.join(columns) + '\n)' if columns or not (parents and inherits) else ' (\n)'
        if inherits:
            defn += '\nINHERITS (%s)' % ', '.join(p['pq'] for p in parents)
        if foreign:
            server = q(self.c, """SELECT s.oid, quote_ident(s.srvname) AS q, (SELECT string_agg(quote_ident(option_name)||' '||quote_literal(option_value), ',\n    ' ORDER BY option_name)
                                      FROM pg_options_to_table(ft.ftoptions)) AS opts FROM pg_foreign_table ft JOIN pg_foreign_server s ON s.oid=ft.ftserver WHERE ft.ftrelid=%s""", (oid,))[0]
            defn += '\nSERVER ' + server['q']
            if server['opts']:
                defn += '\nOPTIONS (\n    %s\n)' % server['opts']
        if row['relkind'] == 'p':
            defn += '\nPARTITION BY ' + q(self.c, 'SELECT pg_get_partkeydef(%s) AS d', (oid,))[0]['d']
        if row['am'] and row['am'] != row['defaultam']:
            defn += '\nUSING ' + row['am']
        if row['reloptions']:
            defn += '\nWITH (%s)' % ', '.join(row['reloptions'])
        if row['tablespace']:
            defn += '\nTABLESPACE ' + row['tablespace']
        defn += ';\n'
        if post:
            defn += '\n'.join(post) + '\n'
        if row['relreplident'] not in ('d',) and not foreign:
            names = {'n': 'NOTHING', 'f': 'FULL'}
            if row['relreplident'] in names:
                defn += 'ALTER TABLE ONLY %s REPLICA IDENTITY %s;\n' % (qualified, names[row['relreplident']])
        if self.include_schema:
            description = 'FOREIGN TABLE' if foreign else 'TABLE'
            item = self.add(Item(key, description, row['relname'], namespace=row['nspname'], owner=row['owner'], defn=defn,
                                 drop_stmt='DROP %s %s;\n' % (description, qualified), relkind=ord(row['relkind']), name_key=description + ' ' + qualified,
                                 tablespace=row['tablespace'] or '', tableam=row['am'] or ''))
            if foreign:
                item.deps.add(('pg_foreign_server', server['oid']))
            if typed_table:
                item.deps.add(('pg_type', row['reloftype']))
            if row['relispartition']:
                bound = q(self.c, """SELECT pg_get_expr(relpartbound, oid) AS b, (SELECT quote_ident(pn.nspname)||'.'||quote_ident(p.relname) FROM pg_inherits i JOIN pg_class p ON p.oid=i.inhparent
                                       JOIN pg_namespace pn ON pn.oid=p.relnamespace WHERE i.inhrelid=c.oid) AS parent, (SELECT inhparent FROM pg_inherits WHERE inhrelid=c.oid) AS parent_oid
                                     FROM pg_class c WHERE oid=%s""", (oid,))[0]
                attach = self.add(Item(('attach', oid), 'TABLE ATTACH', row['relname'], namespace=row['nspname'], owner=row['owner'],
                                       defn='ALTER TABLE ONLY %s ATTACH PARTITION %s %s;\n' % (bound['parent'], qualified, bound['b']),
                                       name_key='TABLE ATTACH ' + qualified))
                attach.deps.update({key, ('pg_class', bound['parent_oid'])})
        if self.include_data and row['relkind'] == 'r' and (row['relpersistence'] != 't'):
            cols = [a['q'] for a in attrs if not a['attgenerated']]
            copy = 'COPY %s (%s) FROM stdin;\n' % (qualified, ', '.join(cols))
            item = self.add(Item(('data', oid), 'TABLE DATA', row['relname'], namespace=row['nspname'], owner=row['owner'], copy_stmt=copy,
                                 name_key='TABLE DATA ' + qualified, data_table=(oid, qualified, cols)))
            item.deps.add(key)

    def view(self, row):
        if not self.include_schema:
            return
        qualified = '%s.%s' % (row['nsq'], row['q'])
        body = q(self.c, 'SELECT pg_get_viewdef(%s, true) AS d', (row['oid'],))[0]['d'].rstrip(';\n')
        options = q(self.c, 'SELECT reloptions FROM pg_class WHERE oid=%s', (row['oid'],))[0]['reloptions']
        defn = 'CREATE VIEW %s' % qualified
        if options:
            defn += ' WITH (%s)' % ', '.join(options)
        defn += ' AS\n%s;\n' % body
        self.add(Item(('pg_class', row['oid']), 'VIEW', row['relname'], namespace=row['nspname'], owner=row['owner'], defn=defn,
                      drop_stmt='DROP VIEW %s;\n' % qualified, relkind=ord('v'), name_key='VIEW ' + qualified))

    def matview(self, row):
        if not self.include_schema:
            return
        qualified = '%s.%s' % (row['nsq'], row['q'])
        body = q(self.c, 'SELECT pg_get_viewdef(%s, true) AS d', (row['oid'],))[0]['d'].rstrip(';\n')
        defn = 'CREATE MATERIALIZED VIEW %s' % qualified
        if row['am'] and row['am'] != row['defaultam']:
            defn += '\nUSING ' + row['am']
        if row['reloptions']:
            defn += '\nWITH (%s)' % ', '.join(row['reloptions'])
        if row['tablespace']:
            defn += '\nTABLESPACE ' + row['tablespace']
        defn += ' AS\n%s\nWITH NO DATA;\n' % body
        key = ('pg_class', row['oid'])
        self.add(Item(key, 'MATERIALIZED VIEW', row['relname'], namespace=row['nspname'], owner=row['owner'], defn=defn,
                      drop_stmt='DROP MATERIALIZED VIEW %s;\n' % qualified, relkind=ord('m'), name_key='MATERIALIZED VIEW ' + qualified))
        if row['relispopulated'] and self.include_data:
            item = self.add(Item(('refresh', row['oid']), 'MATERIALIZED VIEW DATA', row['relname'], namespace=row['nspname'], owner=row['owner'],
                                 defn='REFRESH MATERIALIZED VIEW %s;\n' % qualified, name_key='MATERIALIZED VIEW DATA ' + qualified))
            item.deps.add(key)

    # ------------------------------------------------------- post-data objects
    def constraints(self):
        if not self.include_schema:
            return
        rows = q(self.c, """SELECT c.oid, c.conname, quote_ident(c.conname) AS q, c.contype, c.conrelid, c.confrelid, c.conindid, c.convalidated, c.conislocal,
                                   quote_ident(n.nspname)||'.'||quote_ident(t.relname) AS tq, n.nspname, t.relname, pg_get_userbyid(t.relowner) AS owner,
                                   pg_get_constraintdef(c.oid) AS d, t.relkind, c.conparentid
                            FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace
                            WHERE c.contype IN ('p','u','x','f') AND """ + SYSTEM_SCHEMA + ' ORDER BY c.oid')
        for row in rows:
            if ('pg_class', row['conrelid']) not in self.items or not self.selected_table(row['nspname'], row['relname']):
                continue
            if row['conparentid']:
                continue                # created through the parent constraint
            desc = 'FK CONSTRAINT' if row['contype'] == 'f' else 'CONSTRAINT'
            defn = 'ALTER TABLE ONLY %s\n    ADD CONSTRAINT %s %s;\n' % (row['tq'], row['q'], row['d'])
            item = self.add(Item(('pg_constraint', row['oid']), desc, '%s %s' % (row['relname'], row['conname']), namespace=row['nspname'],
                                 owner=row['owner'], defn=defn, drop_stmt='ALTER TABLE ONLY %s DROP CONSTRAINT %s;\n' % (row['tq'], row['q']),
                                 name_key=desc + ' ' + row['tq'] + '.' + row['q']))
            item.deps.add(('pg_class', row['conrelid']))
            if row['confrelid']:
                item.deps.add(('pg_class', row['confrelid']))
                # a foreign key needs a unique constraint or index on the referenced table first
            if row['contype'] in ('p', 'u', 'x'):
                self.index_constraint = getattr(self, 'index_constraint', {})
                self.index_constraint[row['conindid']] = ('pg_constraint', row['oid'])

    def indexes(self):
        if not self.include_schema:
            return
        constrained = getattr(self, 'index_constraint', {})
        rows = q(self.c, """SELECT i.indexrelid, i.indrelid, i.indisclustered, i.indisreplident, c.relname, quote_ident(c.relname) AS q, n.nspname,
                                   quote_ident(n.nspname) AS nsq, pg_get_indexdef(i.indexrelid) AS d, pg_get_userbyid(t.relowner) AS owner,
                                   t.relname AS tname, quote_ident(n.nspname)||'.'||quote_ident(t.relname) AS tq, c.relispartition,
                                   (SELECT inhparent FROM pg_inherits WHERE inhrelid=i.indexrelid) AS parent,
                                   (SELECT quote_ident(pn.nspname)||'.'||quote_ident(p.relname) FROM pg_inherits ih JOIN pg_class p ON p.oid=ih.inhparent JOIN pg_namespace pn ON pn.oid=p.relnamespace WHERE ih.inhrelid=i.indexrelid) AS parentq
                            FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_class t ON t.oid=i.indrelid JOIN pg_namespace n ON n.oid=t.relnamespace
                            WHERE """ + SYSTEM_SCHEMA + ' ORDER BY i.indexrelid')
        for row in rows:
            if ('pg_class', row['indrelid']) not in self.items or not self.selected_table(row['nspname'], row['tname']):
                continue
            if row['indexrelid'] in constrained:
                owner = constrained[row['indexrelid']]
                if row['indisclustered']:
                    self.cluster_on(row, owner)
                continue
            key = ('index', row['indexrelid'])
            item = self.add(Item(key, 'INDEX', row['relname'], namespace=row['nspname'], owner=row['owner'], defn=row['d'] + ';\n',
                                 drop_stmt='DROP INDEX %s.%s;\n' % (row['nsq'], row['q']), name_key='INDEX %s.%s' % (row['nsq'], row['q'])))
            item.deps.add(('pg_class', row['indrelid']))
            self.index_keys = getattr(self, 'index_keys', {})
            self.index_keys[row['indexrelid']] = key
            if row['indisclustered']:
                item.defn += 'ALTER TABLE %s CLUSTER ON %s;\n' % (row['tq'], row['q'])
            if row['indisreplident']:
                item.defn += 'ALTER TABLE ONLY %s REPLICA IDENTITY USING INDEX %s;\n' % (row['tq'], row['q'])
            if row['parent']:
                attach = self.add(Item(('index-attach', row['indexrelid']), 'INDEX ATTACH', row['relname'], namespace=row['nspname'], owner=row['owner'],
                                       defn='ALTER INDEX %s ATTACH PARTITION %s.%s;\n' % (row['parentq'], row['nsq'], row['q']),
                                       name_key='INDEX ATTACH %s.%s' % (row['nsq'], row['q'])))
                attach.deps.update({key, ('index', row['parent'])})

    def cluster_on(self, row, owner):
        item = self.items[owner]
        item.defn += 'ALTER TABLE %s CLUSTER ON %s;\n' % (row['tq'], row['q'])

    def rules_triggers(self):
        if not self.include_schema:
            return
        for row in q(self.c, """SELECT r.oid, r.rulename, pg_get_ruledef(r.oid) AS d, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS tq, c.oid AS reloid,
                                       c.relname, pg_get_userbyid(c.relowner) AS owner
                                FROM pg_rewrite r JOIN pg_class c ON c.oid=r.ev_class JOIN pg_namespace n ON n.oid=c.relnamespace
                                WHERE r.rulename <> '_RETURN' AND """ + SYSTEM_SCHEMA):
            if ('pg_class', row['reloid']) not in self.items:
                continue
            item = self.add(Item(('pg_rewrite', row['oid']), 'RULE', '%s %s' % (row['relname'], row['rulename']), namespace=row['nspname'], owner=row['owner'],
                                 defn=row['d'], drop_stmt='DROP RULE %s ON %s;\n' % (ident(self.c, row['rulename']), row['tq']),
                                 name_key='RULE %s.%s' % (row['tq'], row['rulename'])))
            item.deps.add(('pg_class', row['reloid']))
        for row in q(self.c, """SELECT t.oid, t.tgname, pg_get_triggerdef(t.oid) AS d, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS tq, c.oid AS reloid,
                                       c.relname, pg_get_userbyid(c.relowner) AS owner, t.tgenabled, t.tgfoid
                                FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                                WHERE NOT t.tgisinternal AND """ + SYSTEM_SCHEMA):
            if ('pg_class', row['reloid']) not in self.items:
                continue
            defn = row['d'] + ';\n'
            modes = {'D': 'DISABLE', 'A': 'ENABLE ALWAYS', 'R': 'ENABLE REPLICA'}
            if row['tgenabled'] in modes:
                defn += 'ALTER TABLE %s %s TRIGGER %s;\n' % (row['tq'], modes[row['tgenabled']], ident(self.c, row['tgname']))
            item = self.add(Item(('pg_trigger', row['oid']), 'TRIGGER', '%s %s' % (row['relname'], row['tgname']), namespace=row['nspname'], owner=row['owner'],
                                 defn=defn, drop_stmt='DROP TRIGGER %s ON %s;\n' % (ident(self.c, row['tgname']), row['tq']),
                                 name_key='TRIGGER %s.%s' % (row['tq'], row['tgname'])))
            item.deps.update({('pg_class', row['reloid']), ('pg_proc', row['tgfoid'])})

    # --------------------------------------------------------- comments, ACL
    def comments(self):
        objects = []
        for item in list(self.items.values()):
            if item.key[0] in ('pg_namespace', 'pg_extension', 'pg_type', 'pg_proc', 'pg_constraint', 'pg_trigger', 'pg_rewrite', 'index') or \
                    item.key[0] in COMMENTED_CATALOGS or \
                    (item.key[0] == 'pg_class' and item.desc in ('TABLE', 'VIEW', 'MATERIALIZED VIEW', 'SEQUENCE', 'FOREIGN TABLE')):
                objects.append(item)
        for item in objects:
            catalog, oid = item.key
            if catalog == 'index':
                catalog = 'pg_class'
            rows = q(self.c, "SELECT objsubid, description FROM pg_description WHERE classoid=%s::regclass AND objoid=%s ORDER BY objsubid", (catalog, oid))
            for row in rows:
                text = q(self.c, 'SELECT quote_literal(%s) AS l', (row['description'],))[0]['l']
                if row['objsubid'] == 0:
                    target = self.comment_target(item)
                    tag = item.desc + ' ' + item.tag
                else:
                    if item.desc not in ('TABLE', 'VIEW', 'MATERIALIZED VIEW', 'FOREIGN TABLE'):
                        continue
                    column = q(self.c, 'SELECT quote_ident(attname) AS q, attname FROM pg_attribute WHERE attrelid=%s AND attnum=%s', (oid, row['objsubid']))
                    if not column:
                        continue
                    target = 'COLUMN %s.%s' % (item.name_key.split(' ', 1)[1] if item.desc == 'TABLE' else item.name_key.split(' ', 1)[1], column[0]['q'])
                    if item.desc == 'FOREIGN TABLE':
                        target = 'COLUMN %s.%s' % (item.name_key.split(' ', 2)[2], column[0]['q'])
                    if item.desc in ('VIEW', 'MATERIALIZED VIEW'):
                        target = 'COLUMN %s.%s' % (item.name_key.split(' ', 1)[1] if item.desc == 'VIEW' else item.name_key.split(' ', 2)[2], column[0]['q'])
                    tag = 'COLUMN %s.%s' % (item.tag, column[0]['attname'])
                if target is None:
                    continue
                comment = self.add(Item(('comment', catalog, oid, row['objsubid']), 'COMMENT', tag, namespace=item.namespace, owner=item.owner,
                                        defn='COMMENT ON %s IS %s;\n' % (target, text), name_key='COMMENT ' + tag))
                comment.deps.add(item.key)

    @staticmethod
    def comment_target(item):
        name = item.name_key
        if item.desc == 'SCHEMA':
            return name
        if item.desc in ('TABLE', 'VIEW', 'SEQUENCE', 'TYPE', 'DOMAIN', 'FUNCTION', 'PROCEDURE', 'EXTENSION'):
            return name
        if item.desc == 'MATERIALIZED VIEW':
            return name
        if item.desc == 'INDEX':
            return name
        if item.desc in ('CONSTRAINT', 'FK CONSTRAINT'):
            table, constraint = name.split(' ', 1)[1].rsplit('.', 1)
            return 'CONSTRAINT %s ON %s' % (constraint, table)
        if item.desc in COMMENT_BY_NAME:
            return name
        if item.desc in ('TRIGGER', 'RULE', 'POLICY'):
            table, trig = name.split(' ', 1)[1].rsplit('.', 1)
            return '%s %s ON %s' % (item.desc, ident_static(trig), table)
        return None

    def acls(self):
        letters = {'TABLE': 'r', 'VIEW': 'r', 'MATERIALIZED VIEW': 'r', 'SEQUENCE': 's', 'SCHEMA': 'n', 'FUNCTION': 'f', 'PROCEDURE': 'f', 'AGGREGATE': 'f', 'TYPE': 'T', 'DOMAIN': 'T',
               'FOREIGN TABLE': 'r', 'FOREIGN DATA WRAPPER': 'F', 'SERVER': 'S'}
        for item in list(self.items.values()):
            if item.desc not in letters or item.key[0] not in ('pg_class', 'pg_namespace', 'pg_proc', 'pg_type', 'pg_foreign_data_wrapper', 'pg_foreign_server'):
                continue
            catalog, oid = item.key
            column = {'pg_class': ('relacl', 'relowner'), 'pg_namespace': ('nspacl', 'nspowner'), 'pg_proc': ('proacl', 'proowner'), 'pg_type': ('typacl', 'typowner'),
                      'pg_foreign_data_wrapper': ('fdwacl', 'fdwowner'), 'pg_foreign_server': ('srvacl', 'srvowner')}[catalog]
            row = q(self.c, '''SELECT %s IS NOT NULL AND %s <> acldefault(%%s, %s)
                                      AND NOT EXISTS (SELECT 1 FROM pg_init_privs ip WHERE ip.classoid=%%s::regclass AND ip.objoid=%s.oid AND ip.objsubid=0 AND ip.initprivs=%s)
                                      AS custom FROM %s WHERE oid=%%s''' % (column[0], column[0], column[1], catalog, column[0], catalog), (letters[item.desc], catalog, oid))
            if not row or not row[0]['custom']:
                continue
            grants = q(self.c, """SELECT x.grantor, x.grantee, x.privilege_type AS priv, x.is_grantable,
                                         CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(x.grantee)) END AS who, pg_get_userbyid(x.grantor) AS grantor_name
                                  FROM (SELECT (aclexplode(%s)).* FROM %s WHERE oid=%%s) x ORDER BY x.grantee, x.privilege_type""" % (column[0], catalog), (oid,))
            owner = item.owner
            if any(g['grantor_name'] != owner for g in grants):
                raise DumpUnsupported({'privilege granted by a role other than the owner': 1})
            object_kind = {'TABLE': 'TABLE', 'VIEW': 'TABLE', 'MATERIALIZED VIEW': 'TABLE', 'SEQUENCE': 'SEQUENCE', 'SCHEMA': 'SCHEMA', 'FUNCTION': 'FUNCTION', 'AGGREGATE': 'FUNCTION',
                           'PROCEDURE': 'PROCEDURE', 'TYPE': 'TYPE', 'DOMAIN': 'DOMAIN', 'FOREIGN TABLE': 'TABLE',
                           'FOREIGN DATA WRAPPER': 'FOREIGN DATA WRAPPER', 'SERVER': 'FOREIGN SERVER'}[item.desc]
            target = '%s %s' % (object_kind, item.name_key[len(item.desc) + 1:])
            if item.desc == 'AGGREGATE':
                target = target.replace('(*)', '()')       # privileges name an aggregate as a function
                if ' ORDER BY ' in target:                   # an ordered-set aggregate lists its direct arguments, then its ordered ones
                    head, _, tail = target.partition('(')
                    direct, _, ordered = tail[:-1].partition(' ORDER BY ')
                    arguments = [a.strip().replace('VARIADIC ', '', 1) for a in (direct.split(', ') if direct else []) + ordered.split(', ')]
                    target = '%s(%s)' % (head, ', '.join(arguments))
            statements = ['REVOKE ALL ON %s FROM PUBLIC;' % target, 'REVOKE ALL ON %s FROM %s;' % (target, ident_static(owner))]
            by_grantee = {}
            for g in grants:
                by_grantee.setdefault((g['who'], False), []).append(g['priv']) if not g['is_grantable'] else by_grantee.setdefault((g['who'], True), []).append(g['priv'])
            for (who, grantable), privs in by_grantee.items():
                statements.append('GRANT %s ON %s TO %s%s;' % (', '.join(privs), target, who, ' WITH GRANT OPTION' if grantable else ''))
            acl = self.add(Item(('acl', catalog, oid), 'ACL', '%s %s' % (item.desc, item.tag), namespace=item.namespace, owner=item.owner,
                                defn='\n'.join(statements) + '\n', name_key='ACL ' + item.name_key))
            acl.deps.add(item.key)

    # ------------------------------------------------------------ dependencies
    def dependencies(self):
        known = set(self.items)
        type_to_item = {}
        for row in q(self.c, """SELECT t.oid, t.typrelid, t.typelem, t.typtype, t.typbasetype FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
                                WHERE """ + SYSTEM_SCHEMA):
            if row['typrelid'] and ('pg_class', row['typrelid']) in known:
                type_to_item[row['oid']] = ('pg_class', row['typrelid'])
            elif ('pg_type', row['oid']) in known:
                type_to_item[row['oid']] = ('pg_type', row['oid'])
            elif row['typelem'] and ('pg_type', row['typelem']) in known:
                type_to_item[row['oid']] = ('pg_type', row['typelem'])
            elif row['typelem'] and row['typelem'] in type_to_item:
                type_to_item[row['oid']] = type_to_item[row['typelem']]
        for key, source_type, target_type in getattr(self, 'cast_types', []):
            for type_oid in (source_type, target_type):
                target = type_to_item.get(type_oid)
                if target in known:
                    self.items[key].deps.add(target)
        for key, type_oid in getattr(self, 'operator_types', []):
            target = type_to_item.get(type_oid)
            if target in known:
                self.items[key].deps.add(target)
        attrdefs = {row['oid']: row['adrelid'] for row in q(self.c, 'SELECT oid, adrelid FROM pg_attrdef')}
        for row in q(self.c, """SELECT classid::regclass::text AS classid, objid, refclassid::regclass::text AS refclassid, refobjid
                                FROM pg_depend WHERE deptype='n' AND refclassid IN ('pg_class'::regclass,'pg_type'::regclass,'pg_proc'::regclass,'pg_namespace'::regclass)"""):
            source = (row['classid'], row['objid'])
            if row['classid'] == 'pg_attrdef':
                source = ('pg_class', attrdefs.get(row['objid']))
            elif row['classid'] == 'pg_rewrite':
                continue                # view dependencies are read below through the _RETURN rule
            if row['classid'] == 'pg_type':
                source = type_to_item.get(row['objid'], source)
            target = (row['refclassid'], row['refobjid'])
            if row['refclassid'] == 'pg_type':
                target = type_to_item.get(row['refobjid'], target)
            if source[0] == 'pg_proc' and self.support_functions_of(source) == target:
                target = ('shell', target[1])         # a type's own functions need only its shell
            if source in known and target in known and source != target:
                self.items[source].deps.add(target)
        # views depend through their rewrite rule
        for row in q(self.c, """SELECT r.ev_class AS view, d.refclassid::regclass::text AS refclassid, d.refobjid FROM pg_rewrite r
                                JOIN pg_depend d ON d.classid='pg_rewrite'::regclass AND d.objid=r.oid AND d.deptype='n'
                                WHERE r.rulename='_RETURN'"""):
            source = ('pg_class', row['view'])
            target = (row['refclassid'], row['refobjid'])
            if row['refclassid'] == 'pg_type':
                target = type_to_item.get(row['refobjid'], target)
            if source in known and target in known and source != target:
                self.items[source].deps.add(target)
        # schema membership
        namespaces = {row['oid']: ('pg_namespace', row['oid']) for row in q(self.c, 'SELECT oid FROM pg_namespace')}
        for catalog, column, table in (('pg_class', 'relnamespace', 'pg_class'), ('pg_type', 'typnamespace', 'pg_type'), ('pg_proc', 'pronamespace', 'pg_proc')):
            for row in q(self.c, 'SELECT oid, %s AS ns FROM %s' % (column, table)):
                key = (catalog, row['oid'])
                if key in known and namespaces[row['ns']] in known:
                    self.items[key].deps.add(namespaces[row['ns']])
        # inheritance parents
        for row in q(self.c, 'SELECT inhrelid, inhparent FROM pg_inherits'):
            if ('pg_class', row['inhrelid']) in known and ('pg_class', row['inhparent']) in known:
                self.items[('pg_class', row['inhrelid'])].deps.add(('pg_class', row['inhparent']))
        # constraints: a foreign key needs a unique constraint or unique index on the referenced table
        for item in self.items.values():
            if item.desc == 'FK CONSTRAINT':
                for other in self.items.values():
                    if other.desc in ('CONSTRAINT', 'INDEX') and other is not item:
                        pass
        # extension members
        for item in self.items.values():
            if item.desc != 'EXTENSION':
                continue

    def support_functions_of(self, source):
        return getattr(self, 'support_functions', {}).get(source[1])

    def order_data_by_foreign_keys(self):
        """Child table data after parent table data, so a data-only restore into an existing schema works.

        An edge that would close a loop (mutually referencing tables) is skipped; those need the
        constraints to load later, which the full restore does.
        """
        data = {item.key[1]: item for item in self.items.values() if item.desc == 'TABLE DATA'}
        edges = {}

        def reaches(start, goal):
            seen, stack = set(), [start]
            while stack:
                node = stack.pop()
                if node == goal:
                    return True
                if node in seen:
                    continue
                seen.add(node)
                stack.extend(edges.get(node, ()))
            return False

        for row in q(self.c, "SELECT conrelid, confrelid FROM pg_constraint WHERE contype='f' ORDER BY oid"):
            child, parent = row['conrelid'], row['confrelid']
            if child == parent or child not in data or parent not in data:
                continue
            if reaches(parent, child):
                continue                    # would close a loop
            edges.setdefault(child, set()).add(parent)
            data[child].deps.add(data[parent].key)

    def ordered(self):
        """Entries in dump order: priority first, repaired by dependencies (stable)."""
        items = [item for item in self.items.values() if item.desc != '' ]
        for item in items:
            item.section = SECTION.get(item.desc, pa.SECTION_PRE_DATA) if not item.section else item.section
        # constraint-like items of one table keep PRIORITY order; dependencies decide the rest
        indegree = {item.key: 0 for item in items}
        users = {item.key: [] for item in items}
        for item in items:
            for dep in item.deps:
                if dep in indegree and dep != item.key:
                    indegree[item.key] += 1
                    users[dep].append(item.key)
        def rank(item):
            return (PRIORITY.get(item.desc, 50), item.name_key, item.dump_id)
        ready = [(rank(item), item.key) for item in items if indegree[item.key] == 0]
        heapq.heapify(ready)
        result = []
        done = set()
        while ready:
            _, key = heapq.heappop(ready)
            if key in done:
                continue
            done.add(key)
            result.append(self.items[key])
            for follower in users[key]:
                indegree[follower] -= 1
                if indegree[follower] == 0:
                    heapq.heappush(ready, (rank(self.items[follower]), follower))
        if len(result) != len(items):
            left = [self.items[k].name_key for k in indegree if k not in done]
            raise DumpError('Dependency loop among: ' + ', '.join(sorted(left)[:8]))
        # sections stay in order: pre-data, data, post-data, none-section entries follow their objects
        by_section = {pa.SECTION_PRE_DATA: [], pa.SECTION_DATA: [], pa.SECTION_POST_DATA: []}
        trailing = []
        for item in result:
            if item.section == pa.SECTION_NONE:
                trailing.append(item)
            else:
                by_section[item.section].append(item)
        merged = by_section[pa.SECTION_PRE_DATA] + by_section[pa.SECTION_DATA] + by_section[pa.SECTION_POST_DATA]
        position = {item.key: index for index, item in enumerate(merged)}
        ordered = list(merged)
        for item in trailing:       # comments and privileges directly after the object they describe
            target = max((position[d] for d in item.deps if d in position), default=len(ordered))
            ordered.insert(min(target + 1, len(ordered)), item)
            position = {entry.key: index for index, entry in enumerate(ordered)}
        for number, item in enumerate(ordered, 1):
            item.dump_id = number
        return ordered


def ident_static(name):
    """Always-quoted identifier: safe for reserved words and odd characters."""
    return '"' + name.replace('"', '""') + '"'


def search_path_value(namespace):
    return ident_static(namespace) if namespace else ''


# --------------------------------------------------------------------------- output

COPY_END = b'\\.\n\n\n'


def table_data(connection, table):
    """Yield the COPY text rows of one table, then the end marker."""
    _oid, qualified, cols = table[:3]
    condition = table[3] if len(table) > 3 else None
    statement = ('COPY (SELECT %s FROM %s %s) TO STDOUT' % (', '.join(cols), qualified, condition) if condition
                 else 'COPY %s (%s) TO STDOUT' % (qualified, ', '.join(cols)))
    with connection.cursor() as cursor:
        with cursor.copy(statement) as copy:
            for chunk in copy:
                yield bytes(chunk)
    yield COPY_END


def dump_database(connection, path, *, format='custom', compression='gzip', jobs=1, connection_factory=None,
                  lock_tables=True, clean=False, **options):
    """Dump the connected database to ``path``; returns a report dict.

    ``format`` is ``custom`` (``pg_dump -Fc``, readable by ``pg_restore``) or ``plain`` (SQL script).
    """
    if format not in ('custom', 'plain'):
        raise DumpError('Select the custom or plain format')
    if jobs < 1 or jobs > 32:
        raise DumpError('Select between 1 and 32 jobs')
    if jobs > 1 and connection_factory is None:
        raise DumpError('Parallel data dump needs a connection factory')
    connection.autocommit = True
    with _snapshot(connection) as snapshot:
        dumper = Dumper(connection, **options)
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_catalog.set_config('search_path', '', false)")
        if lock_tables:
            _lock(connection, dumper)
        dumper.collect()
        ordered = dumper.ordered()
        by_key = {item.key: item for item in ordered}
        entries = []
        for item in ordered:
            entry = pa.TocEntry(item.dump_id, item.tag, item.desc, item.section, defn=item.defn, drop_stmt=item.drop_stmt,
                                copy_stmt=item.copy_stmt, namespace=item.namespace, tablespace=item.tablespace, tableam=item.tableam,
                                relkind=item.relkind, owner=item.owner, had_dumper=item.data_table is not None)
            entry.dependencies = sorted({by_key[dep].dump_id for dep in item.deps if dep in by_key})
            entries.append(entry)
        info = connection.info
        dbname = info.dbname
        version = _server_version(connection)
        by_id = {item.dump_id: item for item in ordered}
        temporary = None
        try:
            if jobs > 1:
                temporary = tempfile.mkdtemp(prefix='cdeadmin-pgdump-')
                files = _parallel_data(by_id, entries, jobs, connection_factory, snapshot, temporary)
                def data_for(entry):
                    return _file_pieces(files[entry.dump_id])
            else:
                def data_for(entry):
                    return table_data(connection, by_id[entry.dump_id].data_table)
            if format == 'custom':
                pa.write_archive(path, entries, data_for, dbname=dbname, remote_version=version, dump_version=DUMP_VERSION,
                                 compression=compression)
            else:
                write_plain(path, entries, data_for, dbname=dbname, remote_version=version, clean=clean)
        finally:
            if temporary:
                import shutil
                shutil.rmtree(temporary, ignore_errors=True)
    return {'entries': len(entries), 'tables_with_data': sum(1 for e in entries if e.had_dumper), 'format': format,
            'jobs': jobs, 'unsupported': dumper.skipped, 'server_version': version, 'snapshot': snapshot}


import contextlib


@contextlib.contextmanager
def _snapshot(connection):
    """One repeatable-read, read-only transaction owned by the dump (explicit BEGIN on an autocommit connection)."""
    with connection.cursor() as cursor:
        cursor.execute('BEGIN ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        cursor.execute('SELECT pg_export_snapshot()')
        name = cursor.fetchone()[0]
    try:
        yield name
    finally:
        with connection.cursor() as cursor:
            cursor.execute('ROLLBACK')


def _lock(connection, dumper):
    rows = q(connection, """SELECT quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS q FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                            WHERE c.relkind IN ('r','p','v') AND """ + SYSTEM_SCHEMA + ' ORDER BY c.oid')
    for row in rows:
        with connection.cursor() as cursor:
            cursor.execute('LOCK TABLE %s IN ACCESS SHARE MODE NOWAIT' % row['q'])


def _server_version(connection):
    return q(connection, 'SHOW server_version')[0]['server_version']


def _file_pieces(path, size=1 << 20):
    with open(path, 'rb') as stream:
        while True:
            block = stream.read(size)
            if not block:
                return
            yield block


def _parallel_data(by_id, entries, jobs, factory, snapshot, directory):
    """Read table data with real threads, each on its own connection in the exported snapshot."""
    work = [entry for entry in entries if entry.had_dumper]
    work.sort(key=lambda entry: -1)          # order kept: the archive writes in TOC order
    queue = list(work)
    lock = threading.Lock()
    files = {}
    errors = []

    def worker():
        connection = factory()
        try:
            connection.autocommit = True
            with connection.cursor() as cursor:
                cursor.execute('BEGIN ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                cursor.execute(psycopg_sql.SQL('SET TRANSACTION SNAPSHOT {}').format(psycopg_sql.Literal(snapshot)))
                cursor.execute("SELECT pg_catalog.set_config('search_path', '', false)")
            while True:
                with lock:
                    if errors or not queue:
                        return
                    entry = queue.pop(0)
                path = os.path.join(directory, '%d.data' % entry.dump_id)
                with open(path, 'xb') as out:
                    for piece in table_data(connection, by_id[entry.dump_id].data_table):
                        out.write(piece)
                with lock:
                    files[entry.dump_id] = path
        except BaseException as error:      # noqa: BLE001 - reported to the caller
            with lock:
                errors.append(error)
        finally:
            try:
                connection.execute('ROLLBACK')
                connection.close()
            except Exception:
                pass

    threads = [threading.Thread(target=worker, name='pg-dump-%d' % number) for number in range(min(jobs, max(1, len(work))))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if errors:
        raise errors[0]
    return files


def write_plain(path, entries, data_for, *, dbname, remote_version, clean=False):
    """Plain SQL script: the statements ``pg_restore -f`` would print for these entries."""
    with open(path, 'xb') as out:
        os.chmod(path, 0o600)
        header = ('--\n-- PostgreSQL database dump (cdeadmin native)\n--\n\n-- Dumped from database version %s\n\n'
                  'SET statement_timeout = 0;\nSET lock_timeout = 0;\nSET idle_in_transaction_session_timeout = 0;\n'
                  'SET transaction_timeout = 0;\nSET row_security = off;\n\n' % remote_version)
        out.write(header.encode('utf8'))
        if clean:
            out.write(clean_text(entries).encode('utf8'))
        for entry in entries:
            out.write(statement_text(entry).encode('utf8'))
            if entry.had_dumper:
                out.write(entry.copy_stmt.encode('utf8'))
                for piece in data_for(entry):
                    out.write(piece)


CLEAN_DESCS = ('FK CONSTRAINT', 'SCHEMA', 'EXTENSION', 'TYPE', 'DOMAIN', 'FUNCTION', 'PROCEDURE', 'SEQUENCE', 'TABLE', 'VIEW', 'MATERIALIZED VIEW', 'CAST', 'TRANSFORM', 'COLLATION', 'EVENT TRIGGER',
               'AGGREGATE', 'OPERATOR', 'CONVERSION', 'TEXT SEARCH PARSER', 'TEXT SEARCH TEMPLATE', 'TEXT SEARCH DICTIONARY', 'TEXT SEARCH CONFIGURATION',
               'PUBLICATION', 'PROCEDURAL LANGUAGE', 'FOREIGN TABLE', 'SERVER', 'FOREIGN DATA WRAPPER', 'USER MAPPING')
_DROP_KINDS = ('FOREIGN TABLE', 'SERVER', 'FOREIGN DATA WRAPPER', 'USER MAPPING', 'CAST', 'TRANSFORM', 'COLLATION', 'EVENT TRIGGER', 'AGGREGATE', 'OPERATOR', 'CONVERSION', 'TEXT SEARCH PARSER', 'TEXT SEARCH TEMPLATE',
               'TEXT SEARCH DICTIONARY', 'TEXT SEARCH CONFIGURATION', 'PUBLICATION', 'PROCEDURAL LANGUAGE', 'TABLE', 'VIEW', 'MATERIALIZED VIEW', 'SEQUENCE', 'TYPE', 'DOMAIN', 'FUNCTION', 'PROCEDURE', 'SCHEMA', 'EXTENSION')


def tolerant_drop(entry):
    """The entry's drop statements made tolerant of an object that is already gone (one statement per line)."""
    return ''.join(_tolerant_statement(line + '\n') for line in entry.drop_stmt.splitlines() if line.strip())


def _tolerant_statement(text):
    if text.startswith('ALTER TABLE ONLY ') and ' DROP CONSTRAINT ' in text:
        return text.replace('ALTER TABLE ONLY ', 'ALTER TABLE IF EXISTS ONLY ', 1).replace(' DROP CONSTRAINT ', ' DROP CONSTRAINT IF EXISTS ', 1)
    for kind in _DROP_KINDS:
        prefix = 'DROP %s ' % kind
        if text.startswith(prefix):
            return text if text[len(prefix):].startswith('IF EXISTS ') else prefix + 'IF EXISTS ' + text[len(prefix):]
    return text


def clean_text(entries):
    """Drops for the clean option of a plain script: dependents first (reverse dump order)."""
    lines = ['--\n-- Drop what this script recreates\n--\n\n']
    for entry in reversed(entries):
        if entry.desc in CLEAN_DESCS and entry.drop_stmt:
            lines.append(tolerant_drop(entry))
    lines.append('\n')
    return ''.join(lines)


def statement_text(entry):
    """The script text of one entry (header comment, search path, definition, owner)."""
    lines = ['--\n-- Name: %s; Type: %s; Schema: %s; Owner: %s\n--\n\n' % (
        entry.tag.replace('\n', ' '), entry.desc, entry.namespace or '-', entry.owner or '-')]
    if entry.desc in ('ENCODING', 'STDSTRINGS', 'SEARCHPATH'):
        return lines[0] + entry.defn + '\n'
    lines.append("SELECT pg_catalog.set_config('search_path', '%s', false);\n\n" % search_path_value(entry.namespace).replace("'", "''"))
    if entry.defn:
        lines.append(entry.defn + '\n')
    owner = owner_statement(entry)
    if owner:
        lines.append(owner + '\n')
    return ''.join(lines)


OWNED = {'TABLE': 'TABLE', 'VIEW': 'VIEW', 'MATERIALIZED VIEW': 'MATERIALIZED VIEW', 'SEQUENCE': 'SEQUENCE', 'TYPE': 'TYPE',
         'DOMAIN': 'DOMAIN', 'FUNCTION': 'FUNCTION', 'PROCEDURE': 'PROCEDURE', 'SCHEMA': 'SCHEMA', 'COLLATION': 'COLLATION', 'STATISTICS': 'STATISTICS',
         'AGGREGATE': 'AGGREGATE', 'OPERATOR': 'OPERATOR', 'CONVERSION': 'CONVERSION', 'TEXT SEARCH DICTIONARY': 'TEXT SEARCH DICTIONARY',
         'TEXT SEARCH CONFIGURATION': 'TEXT SEARCH CONFIGURATION', 'PUBLICATION': 'PUBLICATION', 'EVENT TRIGGER': 'EVENT TRIGGER',
         'PROCEDURAL LANGUAGE': 'PROCEDURAL LANGUAGE', 'FOREIGN TABLE': 'FOREIGN TABLE', 'SERVER': 'SERVER', 'FOREIGN DATA WRAPPER': 'FOREIGN DATA WRAPPER'}


def owner_statement(entry):
    kind = OWNED.get(entry.desc)
    if not kind or not entry.owner:
        return ''
    if entry.desc in ('SCHEMA', 'PUBLICATION', 'EVENT TRIGGER', 'PROCEDURAL LANGUAGE', 'SERVER', 'FOREIGN DATA WRAPPER'):
        target = ident_static(entry.tag)
    elif entry.desc == 'OPERATOR':
        sides = [re.search(r'^\s+%s = (.+?),?$' % word, entry.defn, re.M) for word in ('LEFTARG', 'RIGHTARG')]
        target = '%s.%s (%s, %s)' % (ident_static(entry.namespace), entry.tag, *(m.group(1) if m else 'NONE' for m in sides))
    elif entry.desc in ('FUNCTION', 'PROCEDURE', 'AGGREGATE'):
        name, _, args = entry.tag.partition('(')
        target = '%s.%s(%s' % (ident_static(entry.namespace), ident_static(name), args)
    else:
        target = '%s.%s' % (ident_static(entry.namespace), ident_static(entry.tag))
    return 'ALTER %s %s OWNER TO %s;\n' % (kind, target, ident_static(entry.owner))
