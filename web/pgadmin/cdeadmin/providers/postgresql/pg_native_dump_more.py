"""Further object kinds for the native PostgreSQL dumper (UT-04 follow-up 1).

Collations, casts, row-level security, extended statistics, event triggers,
default privileges and column privileges.  Each function adds ``Item`` entries
to the dumper; the dumper's census no longer refuses these kinds.
"""
from . import pg_archive as pa


def _q(dumper, sql, args=None):
    from .pg_native_dump import q
    return q(dumper.c, sql, args)


def _literal(dumper, text):
    return _q(dumper, 'SELECT quote_literal(%s) AS l', (text,))[0]['l']


def _item(dumper, *args, **kwargs):
    from .pg_native_dump import Item
    return dumper.add(Item(*args, **kwargs))


def _ext(dumper, catalog, oid):
    return (catalog, oid) in dumper.extension_objects


def collations(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA
    version = int(_q(dumper, 'SHOW server_version_num')[0]['server_version_num'])
    locale_column = 'c.colllocale' if version >= 170000 else 'c.colliculocale'
    rows = _q(dumper, """SELECT c.oid, c.collname, c.collprovider, c.collisdeterministic, c.collcollate, c.collctype, %s AS locale,
                                %s AS rules, n.nspname, quote_ident(n.nspname) AS nsq, quote_ident(c.collname) AS q,
                                pg_get_userbyid(c.collowner) AS owner
                         FROM pg_collation c JOIN pg_namespace n ON n.oid=c.collnamespace WHERE %s""" % (
        locale_column, 'c.collicurules' if version >= 160000 else 'NULL', SYSTEM_SCHEMA))
    for row in rows:
        if not dumper.selected_schema(row['nspname']) or _ext(dumper, 'pg_collation', row['oid']):
            continue
        provider = {'i': 'icu', 'c': 'libc', 'b': 'builtin'}[row['collprovider']]
        parts = ['provider = ' + provider]
        if not row['collisdeterministic']:
            parts.append('deterministic = false')
        if row['collprovider'] == 'c':
            if row['collcollate'] == row['collctype']:
                parts.append('locale = ' + _literal(dumper, row['collcollate']))
            else:
                parts.append('lc_collate = ' + _literal(dumper, row['collcollate']))
                parts.append('lc_ctype = ' + _literal(dumper, row['collctype']))
        else:
            parts.append('locale = ' + _literal(dumper, row['locale']))
        if row['rules']:
            parts.append('rules = ' + _literal(dumper, row['rules']))
        name = '%s.%s' % (row['nsq'], row['q'])
        item = _item(dumper, ('pg_collation', row['oid']), 'COLLATION', row['collname'], namespace=row['nspname'], owner=row['owner'],
                     defn='CREATE COLLATION %s (%s);\n' % (name, ', '.join(parts)), drop_stmt='DROP COLLATION %s;\n' % name,
                     name_key='COLLATION ' + name)
        item.deps.add(('pg_namespace', _namespace_oid(dumper, row['nspname'])))


def _namespace_oid(dumper, name):
    return _q(dumper, 'SELECT oid FROM pg_namespace WHERE nspname=%s', (name,))[0]['oid']


def casts(dumper):
    rows = _q(dumper, """SELECT c.oid, c.castfunc, c.castcontext, c.castmethod, format_type(c.castsource, NULL) AS src,
                                format_type(c.casttarget, NULL) AS dst, c.castsource, c.casttarget,
                                CASE WHEN c.castfunc <> 0 THEN pg_get_function_identity_arguments(c.castfunc) END AS args,
                                CASE WHEN c.castfunc <> 0 THEN (SELECT quote_ident(n.nspname)||'.'||quote_ident(p.proname) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE p.oid=c.castfunc) END AS func
                         FROM pg_cast c WHERE c.oid >= 16384
                           AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid='pg_cast'::regclass AND d.objid=c.oid AND d.deptype IN ('e','i'))""")
    for row in rows:
        method = ('WITH FUNCTION %s(%s)' % (row['func'], row['args'])) if row['castfunc'] else ('WITH INOUT' if row['castmethod'] == 'i' else 'WITHOUT FUNCTION')
        context = {'i': ' AS IMPLICIT', 'a': ' AS ASSIGNMENT', 'e': ''}[row['castcontext']]
        spec = '(%s AS %s)' % (row['src'], row['dst'])
        item = _item(dumper, ('pg_cast', row['oid']), 'CAST', '%s AS %s' % (row['src'], row['dst']),
                     defn='CREATE CAST %s\n    %s%s;\n' % (spec, method, context), drop_stmt='DROP CAST %s;\n' % spec, name_key='CAST ' + spec)
        if row['castfunc']:
            item.deps.add(('pg_proc', row['castfunc']))
        dumper.cast_types = getattr(dumper, 'cast_types', [])
        dumper.cast_types.append((item.key, row['castsource'], row['casttarget']))


def transforms(dumper):
    """CREATE TRANSFORM (UT-04 follow-up 8): no schema and no owner; named by type and language."""
    rows = _q(dumper, """SELECT t.oid, t.trftype, t.trflang, format_type(t.trftype, NULL) AS type, quote_ident(l.lanname) AS lang,
                                NULLIF(t.trffromsql, 0)::oid AS fromsql, NULLIF(t.trftosql, 0)::oid AS tosql,
                                CASE WHEN t.trffromsql <> 0 THEN t.trffromsql::regprocedure::text END AS fromname,
                                CASE WHEN t.trftosql <> 0 THEN t.trftosql::regprocedure::text END AS toname
                         FROM pg_transform t JOIN pg_language l ON l.oid=t.trflang
                         WHERE NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid='pg_transform'::regclass AND d.objid=t.oid AND d.deptype='e')
                         ORDER BY t.oid""")
    for row in rows:
        target = 'FOR %s LANGUAGE %s' % (row['type'], row['lang'])
        parts = []
        if row['fromsql']:
            parts.append('    FROM SQL WITH FUNCTION %s' % row['fromname'])
        if row['tosql']:
            parts.append('    TO SQL WITH FUNCTION %s' % row['toname'])
        item = _item(dumper, ('pg_transform', row['oid']), 'TRANSFORM', target, owner='',
                     defn='CREATE TRANSFORM %s (\n%s\n);\n' % (target, ',\n'.join(parts)), drop_stmt='DROP TRANSFORM %s;\n' % target,
                     name_key='TRANSFORM ' + target)
        for function in (row['fromsql'], row['tosql']):
            if function:
                item.deps.add(('pg_proc', function))
        item.deps.add(('pg_language', row['trflang']))
        dumper.cast_types = getattr(dumper, 'cast_types', [])
        dumper.cast_types.append((item.key, row['trftype'], row['trftype']))       # same type dependency a cast has


def row_security(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA, ident
    rows = _q(dumper, """SELECT c.oid, c.relname, c.relrowsecurity, c.relforcerowsecurity, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS tq,
                                pg_get_userbyid(c.relowner) AS owner
                         FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                         WHERE (c.relrowsecurity OR c.relforcerowsecurity) AND c.relkind IN ('r','p') AND """ + SYSTEM_SCHEMA)
    for row in rows:
        if ('pg_class', row['oid']) not in dumper.items:
            continue
        text = ''
        if row['relrowsecurity']:
            text += 'ALTER TABLE %s ENABLE ROW LEVEL SECURITY;\n' % row['tq']
        if row['relforcerowsecurity']:
            text += 'ALTER TABLE %s FORCE ROW LEVEL SECURITY;\n' % row['tq']
        item = _item(dumper, ('row_security', row['oid']), 'ROW SECURITY', row['relname'], namespace=row['nspname'], owner=row['owner'],
                     defn=text, name_key='ROW SECURITY ' + row['tq'])
        item.deps.add(('pg_class', row['oid']))
    for row in _q(dumper, """SELECT p.oid, p.polname, p.polcmd, p.polpermissive, p.polroles, c.oid AS reloid, c.relname, n.nspname,
                                    quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS tq, quote_ident(p.polname) AS q,
                                    pg_get_expr(p.polqual, p.polrelid) AS qual, pg_get_expr(p.polwithcheck, p.polrelid) AS chk,
                                    pg_get_userbyid(c.relowner) AS owner,
                                    ARRAY(SELECT quote_ident(pg_get_userbyid(r)) FROM unnest(p.polroles) r WHERE r <> 0) AS names
                             FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid JOIN pg_namespace n ON n.oid=c.relnamespace ORDER BY p.oid"""):
        if ('pg_class', row['reloid']) not in dumper.items:
            continue
        command = {'r': 'SELECT', 'a': 'INSERT', 'w': 'UPDATE', 'd': 'DELETE'}.get(row['polcmd'])
        text = 'CREATE POLICY %s ON %s' % (row['q'], row['tq'])
        if not row['polpermissive']:
            text += ' AS RESTRICTIVE'
        if command:
            text += ' FOR ' + command
        if row['names']:
            text += ' TO ' + ', '.join(row['names'])
        if row['qual']:
            text += '\n  USING (%s)' % row['qual']
        if row['chk']:
            text += '\n  WITH CHECK (%s)' % row['chk']
        item = _item(dumper, ('pg_policy', row['oid']), 'POLICY', '%s %s' % (row['relname'], row['polname']), namespace=row['nspname'], owner=row['owner'],
                     defn=text + ';\n', drop_stmt='DROP POLICY %s ON %s;\n' % (row['q'], row['tq']), name_key='POLICY %s.%s' % (row['tq'], row['polname']))
        item.deps.add(('pg_class', row['reloid']))


def extended_statistics(dumper):
    for row in _q(dumper, """SELECT s.oid, s.stxname, s.stxrelid, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(s.stxname) AS sq,
                                    pg_get_statisticsobjdef(s.oid) AS d, pg_get_userbyid(s.stxowner) AS owner, s.stxstattarget
                             FROM pg_statistic_ext s JOIN pg_namespace n ON n.oid=s.stxnamespace ORDER BY s.oid"""):
        if not dumper.selected_schema(row['nspname']) or ('pg_class', row['stxrelid']) not in dumper.items or _ext(dumper, 'pg_statistic_ext', row['oid']):
            continue
        text = row['d'] + ';\n'
        if row['stxstattarget'] is not None:
            text += 'ALTER STATISTICS %s SET STATISTICS %d;\n' % (row['sq'], row['stxstattarget'])
        item = _item(dumper, ('pg_statistic_ext', row['oid']), 'STATISTICS', row['stxname'], namespace=row['nspname'], owner=row['owner'],
                     defn=text, drop_stmt='DROP STATISTICS %s;\n' % row['sq'], name_key='STATISTICS ' + row['sq'])
        item.deps.add(('pg_class', row['stxrelid']))


def event_triggers(dumper):
    for row in _q(dumper, """SELECT e.oid, e.evtname, e.evtevent, e.evtenabled, e.evttags, e.evtfoid, quote_ident(e.evtname) AS q,
                                    pg_get_userbyid(e.evtowner) AS owner,
                                    (SELECT quote_ident(n.nspname)||'.'||quote_ident(p.proname) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE p.oid=e.evtfoid) AS func
                             FROM pg_event_trigger e ORDER BY e.oid"""):
        if _ext(dumper, 'pg_event_trigger', row['oid']):
            continue
        text = 'CREATE EVENT TRIGGER %s ON %s' % (row['q'], row['evtevent'])
        if row['evttags']:
            text += '\n         WHEN TAG IN (%s)' % ', '.join(_literal(dumper, tag) for tag in row['evttags'])
        text += '\n   EXECUTE FUNCTION %s();\n' % row['func']
        modes = {'D': 'DISABLE', 'A': 'ENABLE ALWAYS', 'R': 'ENABLE REPLICA'}
        if row['evtenabled'] in modes:
            text += 'ALTER EVENT TRIGGER %s %s;\n' % (row['q'], modes[row['evtenabled']])
        item = _item(dumper, ('pg_event_trigger', row['oid']), 'EVENT TRIGGER', row['evtname'], owner=row['owner'], defn=text,
                     drop_stmt='DROP EVENT TRIGGER %s;\n' % row['q'], name_key='EVENT TRIGGER ' + row['q'])
        item.deps.add(('pg_proc', row['evtfoid']))


OBJECT_TYPES = {'r': 'TABLES', 'S': 'SEQUENCES', 'f': 'FUNCTIONS', 'T': 'TYPES', 'n': 'SCHEMAS'}


def default_privileges(dumper):
    rows = _q(dumper, """SELECT d.oid, d.defaclobjtype, d.defaclnamespace, pg_get_userbyid(d.defaclrole) AS owner, quote_ident(pg_get_userbyid(d.defaclrole)) AS ownerq,
                                (SELECT quote_ident(nspname) FROM pg_namespace WHERE oid=d.defaclnamespace) AS nsq,
                                (SELECT nspname FROM pg_namespace WHERE oid=d.defaclnamespace) AS ns,
                                d.defaclacl IS NOT NULL AS has
                         FROM pg_default_acl d ORDER BY d.oid""")
    for row in rows:
        kind = OBJECT_TYPES[row['defaclobjtype']]
        letter = row['defaclobjtype']
        grants = _q(dumper, """SELECT x.grantee, x.privilege_type AS priv, x.is_grantable,
                                      CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(x.grantee)) END AS who, pg_get_userbyid(x.grantor) AS grantor
                               FROM (SELECT (aclexplode(defaclacl)).* FROM pg_default_acl WHERE oid=%s) x ORDER BY x.grantee, x.privilege_type""", (row['oid'],))
        scope = 'ALTER DEFAULT PRIVILEGES FOR ROLE %s%s' % (row['ownerq'], (' IN SCHEMA ' + row['nsq']) if row['nsq'] else '')
        statements = []
        if not row['nsq']:
            # a database-wide default replaces the built-in one: revoke what is not listed, then grant what is
            builtin = _q(dumper, """SELECT x.grantee, CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(x.grantee)) END AS who
                                    FROM (SELECT (aclexplode(acldefault(%s, d.defaclrole))).* FROM pg_default_acl d WHERE d.oid=%s) x GROUP BY x.grantee""", (letter, row['oid']))
            present = {g['grantee'] for g in grants}
            for entry in builtin:
                if entry['grantee'] not in present:
                    statements.append('%s REVOKE ALL ON %s FROM %s;' % (scope, kind, entry['who']))
            for entry in builtin:
                if entry['grantee'] in present:
                    statements.append('%s REVOKE ALL ON %s FROM %s;' % (scope, kind, entry['who']))
        by_who = {}
        for g in grants:
            by_who.setdefault((g['who'], bool(g['is_grantable'])), []).append(g['priv'])
        for (who, grantable), privileges in by_who.items():
            statements.append('%s GRANT %s ON %s TO %s%s;' % (scope, ', '.join(privileges), kind, who, ' WITH GRANT OPTION' if grantable else ''))
        if not statements:
            continue
        item = _item(dumper, ('pg_default_acl', row['oid']), 'DEFAULT ACL', '%s %s' % (row['ns'] or '', kind), namespace=row['ns'] or '', owner=row['owner'],
                     defn='\n'.join(statements) + '\n', name_key='DEFAULT ACL %s %s %s' % (row['owner'], row['ns'] or '', kind))
        if row['defaclnamespace']:
            item.deps.add(('pg_namespace', row['defaclnamespace']))


def column_privileges(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA
    rows = _q(dumper, """SELECT c.oid, c.relname, c.relkind, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS tq, a.attnum, quote_ident(a.attname) AS col,
                                pg_get_userbyid(c.relowner) AS owner
                         FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                         WHERE a.attacl IS NOT NULL AND NOT a.attisdropped AND """ + SYSTEM_SCHEMA + ' ORDER BY c.oid, a.attnum')
    by_table = {}
    for row in rows:
        by_table.setdefault(row['oid'], []).append(row)
    for oid, columns in by_table.items():
        if ('pg_class', oid) not in dumper.items:
            continue
        statements = []
        table = columns[0]
        for column in columns:
            grants = _q(dumper, """SELECT x.privilege_type AS priv, x.is_grantable, CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(x.grantee)) END AS who,
                                          pg_get_userbyid(x.grantor) AS grantor
                                   FROM (SELECT (aclexplode(attacl)).* FROM pg_attribute WHERE attrelid=%s AND attnum=%s) x ORDER BY x.grantee, x.privilege_type""",
                       (oid, column['attnum']))
            if any(g['grantor'] != table['owner'] for g in grants):
                from .pg_native_dump import DumpUnsupported
                raise DumpUnsupported({'privilege granted by a role other than the owner': 1})
            by_who = {}
            for g in grants:
                by_who.setdefault((g['who'], bool(g['is_grantable'])), []).append('%s(%s)' % (g['priv'], column['col']))
            for (who, grantable), privileges in by_who.items():
                statements.append('GRANT %s ON TABLE %s TO %s%s;' % (', '.join(privileges), table['tq'], who, ' WITH GRANT OPTION' if grantable else ''))
        item = _item(dumper, ('column_acl', oid), 'ACL', 'COLUMN %s' % table['relname'], namespace=table['nspname'], owner=table['owner'],
                     defn='\n'.join(statements) + '\n', name_key='ACL COLUMNS ' + table['tq'])
        item.deps.add(('pg_class', oid))


# ---------------------------------------------------------------------------
# follow-up 2: aggregates, operators, conversions, text search objects,
# publications and procedural languages
# ---------------------------------------------------------------------------
def _fn(column):
    """SQL naming a function by oid as pg_dump prints it (qualified unless in pg_catalog)."""
    return ("(SELECT CASE WHEN fn.nspname='pg_catalog' THEN '' ELSE quote_ident(fn.nspname)||'.' END||quote_ident(fp.proname) "
            "FROM pg_proc fp JOIN pg_namespace fn ON fn.oid=fp.pronamespace WHERE fp.oid=%s)" % column)


def _not_extension(catalog, alias='x'):
    return " AND NOT EXISTS (SELECT 1 FROM pg_depend xd WHERE xd.classid='%s'::regclass AND xd.objid=%s.oid AND xd.deptype='e')" % (catalog, alias)


def aggregates(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA
    rows = _q(dumper, """SELECT p.oid, p.proname, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(p.proname) AS name, a.*,
                                pg_get_function_arguments(p.oid) AS args, pg_get_function_identity_arguments(p.oid) AS idargs,
                                a.aggtransfn::oid AS aggtransfn, a.aggfinalfn::oid AS aggfinalfn, a.aggcombinefn::oid AS aggcombinefn, a.aggserialfn::oid AS aggserialfn,
                                a.aggdeserialfn::oid AS aggdeserialfn, a.aggmtransfn::oid AS aggmtransfn, a.aggminvtransfn::oid AS aggminvtransfn, a.aggmfinalfn::oid AS aggmfinalfn,
                                pg_get_userbyid(p.proowner) AS owner, p.proparallel, p.pronargs,
                                format_type(a.aggtranstype, NULL) AS transtype, format_type(a.aggmtranstype, NULL) AS mtranstype,
                                CASE WHEN a.aggsortop <> 0 THEN (SELECT 'OPERATOR('||quote_ident(on_.nspname)||'.'||o.oprname||')' FROM pg_operator o JOIN pg_namespace on_ ON on_.oid=o.oprnamespace WHERE o.oid=a.aggsortop) END AS sortop,
                                %s AS transfn_n, %s AS finalfn_n, %s AS combinefn_n, %s AS serialfn_n, %s AS deserialfn_n,
                                %s AS mtransfn_n, %s AS minvtransfn_n, %s AS mfinalfn_n
                         FROM pg_aggregate a JOIN pg_proc p ON p.oid=a.aggfnoid JOIN pg_namespace n ON n.oid=p.pronamespace
                         WHERE %s%s ORDER BY p.oid""" % (
        _fn('a.aggtransfn'), _fn('NULLIF(a.aggfinalfn,0)'), _fn('NULLIF(a.aggcombinefn,0)'), _fn('NULLIF(a.aggserialfn,0)'),
        _fn('NULLIF(a.aggdeserialfn,0)'), _fn('NULLIF(a.aggmtransfn,0)'), _fn('NULLIF(a.aggminvtransfn,0)'), _fn('NULLIF(a.aggmfinalfn,0)'),
        SYSTEM_SCHEMA, _not_extension('pg_proc', 'p')))
    for row in rows:
        if not dumper.selected_schema(row['nspname']):
            continue
        details = ['    SFUNC = %s' % row['transfn_n'], '    STYPE = %s' % row['transtype']]
        if row['aggtransspace']:
            details.append('    SSPACE = %d' % row['aggtransspace'])
        normal_default = 'r' if row['aggkind'] == 'n' else 'w'      # the final function of an ordered-set aggregate may modify its state by default
        if row['finalfn_n']:
            details.append('    FINALFUNC = %s' % row['finalfn_n'])
            if row['aggfinalextra']:
                details.append('    FINALFUNC_EXTRA')
            if row['aggfinalmodify'] != normal_default:
                details.append('    FINALFUNC_MODIFY = %s' % {'s': 'SHAREABLE', 'w': 'READ_WRITE'}[row['aggfinalmodify']])
        if row['combinefn_n']:
            details.append('    COMBINEFUNC = %s' % row['combinefn_n'])
        if row['serialfn_n']:
            details.append('    SERIALFUNC = %s' % row['serialfn_n'])
        if row['deserialfn_n']:
            details.append('    DESERIALFUNC = %s' % row['deserialfn_n'])
        if row['agginitval'] is not None:
            details.append('    INITCOND = %s' % _literal(dumper, row['agginitval']))
        if row['mtransfn_n']:
            details.append('    MSFUNC = %s' % row['mtransfn_n'])
            details.append('    MINVFUNC = %s' % row['minvtransfn_n'])
            details.append('    MSTYPE = %s' % row['mtranstype'])
            if row['aggmtransspace']:
                details.append('    MSSPACE = %d' % row['aggmtransspace'])
            if row['mfinalfn_n']:
                details.append('    MFINALFUNC = %s' % row['mfinalfn_n'])
                if row['aggmfinalextra']:
                    details.append('    MFINALFUNC_EXTRA')
                if row['aggmfinalmodify'] != 'r':
                    details.append('    MFINALFUNC_MODIFY = %s' % {'s': 'SHAREABLE', 'w': 'READ_WRITE'}[row['aggmfinalmodify']])
            if row['aggminitval'] is not None:
                details.append('    MINITCOND = %s' % _literal(dumper, row['aggminitval']))
        if row['sortop']:
            details.append('    SORTOP = %s' % row['sortop'])
        if row['aggkind'] == 'h':
            details.append('    HYPOTHETICAL')
        if row['proparallel'] != 'u':
            details.append('    PARALLEL = %s' % {'s': 'safe', 'r': 'restricted', 'u': 'unsafe'}[row['proparallel']])
        signature = row['args'] if row['pronargs'] else '*'
        identity = row['idargs'] if row['pronargs'] else '*'
        defn = 'CREATE AGGREGATE %s(%s) (\n%s\n);\n' % (row['name'], signature, ',\n'.join(details))
        item = _item(dumper, ('pg_proc', row['oid']), 'AGGREGATE', '%s(%s)' % (row['proname'], identity), namespace=row['nspname'], owner=row['owner'],
                     defn=defn, drop_stmt='DROP AGGREGATE %s(%s);\n' % (row['name'], identity), name_key='AGGREGATE %s(%s)' % (row['name'], identity))
        for function in ('aggtransfn', 'aggfinalfn', 'aggcombinefn', 'aggserialfn', 'aggdeserialfn', 'aggmtransfn', 'aggminvtransfn', 'aggmfinalfn'):
            if row[function]:
                item.deps.add(('pg_proc', row[function]))


def operators(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA
    rows = _q(dumper, """SELECT o.oid, o.oprname, o.oprleft, o.oprright, o.oprcom, o.oprnegate, o.oprcanhash, o.oprcanmerge, o.oprcode::oid AS oprcode, n.nspname,
                                quote_ident(n.nspname) AS nsq, pg_get_userbyid(o.oprowner) AS owner,
                                CASE WHEN o.oprleft <> 0 THEN format_type(o.oprleft, NULL) END AS lt, CASE WHEN o.oprright <> 0 THEN format_type(o.oprright, NULL) END AS rt,
                                %s AS code, %s AS restrict, %s AS joinsel,
                                (SELECT 'OPERATOR('||quote_ident(cn.nspname)||'.'||c.oprname||')' FROM pg_operator c JOIN pg_namespace cn ON cn.oid=c.oprnamespace WHERE c.oid=o.oprcom) AS com,
                                (SELECT 'OPERATOR('||quote_ident(cn.nspname)||'.'||c.oprname||')' FROM pg_operator c JOIN pg_namespace cn ON cn.oid=c.oprnamespace WHERE c.oid=o.oprnegate) AS neg
                         FROM pg_operator o JOIN pg_namespace n ON n.oid=o.oprnamespace WHERE %s%s ORDER BY o.oid""" % (
        _fn('o.oprcode'), _fn('NULLIF(o.oprrest,0)'), _fn('NULLIF(o.oprjoin,0)'), SYSTEM_SCHEMA, _not_extension('pg_operator', 'o')))
    for row in rows:
        if not dumper.selected_schema(row['nspname']):
            continue
        details = ['    FUNCTION = %s' % row['code']]
        if row['lt']:
            details.append('    LEFTARG = %s' % row['lt'])
        if row['rt']:
            details.append('    RIGHTARG = %s' % row['rt'])
        if row['com']:
            details.append('    COMMUTATOR = %s' % row['com'])
        if row['neg']:
            details.append('    NEGATOR = %s' % row['neg'])
        if row['oprcanmerge']:
            details.append('    MERGES')
        if row['oprcanhash']:
            details.append('    HASHES')
        if row['restrict']:
            details.append('    RESTRICT = %s' % row['restrict'])
        if row['joinsel']:
            details.append('    JOIN = %s' % row['joinsel'])
        name = '%s.%s' % (row['nsq'], row['oprname'])
        signature = '%s, %s' % (row['lt'] or 'NONE', row['rt'] or 'NONE')
        item = _item(dumper, ('pg_operator', row['oid']), 'OPERATOR', row['oprname'], namespace=row['nspname'], owner=row['owner'],
                     defn='CREATE OPERATOR %s (\n%s\n);\n' % (name, ',\n'.join(details)), drop_stmt='DROP OPERATOR %s(%s);\n' % (name, signature),
                     name_key='OPERATOR %s(%s)' % (name, signature))
        item.deps.add(('pg_proc', row['oprcode']))
        for oid in (row['oprleft'], row['oprright']):
            if oid:
                dumper.operator_types = getattr(dumper, 'operator_types', [])
                dumper.operator_types.append((item.key, oid))


def conversions(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA
    for row in _q(dumper, """SELECT c.oid, c.conname, c.condefault, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.conname) AS name, pg_get_userbyid(c.conowner) AS owner,
                                    pg_encoding_to_char(c.conforencoding) AS src, pg_encoding_to_char(c.contoencoding) AS dst, c.conproc::oid AS conproc, %s AS func
                             FROM pg_conversion c JOIN pg_namespace n ON n.oid=c.connamespace WHERE %s%s ORDER BY c.oid""" % (
            _fn('c.conproc'), SYSTEM_SCHEMA, _not_extension('pg_conversion', 'c'))):
        if not dumper.selected_schema(row['nspname']):
            continue
        item = _item(dumper, ('pg_conversion', row['oid']), 'CONVERSION', row['conname'], namespace=row['nspname'], owner=row['owner'],
                     defn='CREATE %sCONVERSION %s FOR %s TO %s FROM %s;\n' % ('DEFAULT ' if row['condefault'] else '', row['name'], _literal(dumper, row['src']),
                                                                              _literal(dumper, row['dst']), row['func']),
                     drop_stmt='DROP CONVERSION %s;\n' % row['name'], name_key='CONVERSION ' + row['name'])
        item.deps.add(('pg_proc', row['conproc']))


def text_search(dumper):
    from .pg_native_dump import SYSTEM_SCHEMA
    def named(catalog, alias, ns_column, name_column):
        return ('quote_ident(n.nspname)||\'.\'||quote_ident(%s.%s)' % (alias, name_column))
    for row in _q(dumper, """SELECT p.oid, p.prsname, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(p.prsname) AS name,
                                    %s AS s, %s AS g, %s AS e, %s AS h, %s AS l, p.prsstart::oid AS prsstart, p.prstoken::oid AS prstoken, p.prsend::oid AS prsend, p.prsheadline::oid AS prsheadline, p.prslextype::oid AS prslextype
                             FROM pg_ts_parser p JOIN pg_namespace n ON n.oid=p.prsnamespace WHERE %s%s ORDER BY p.oid""" % (
            _fn('p.prsstart'), _fn('p.prstoken'), _fn('p.prsend'), _fn('NULLIF(p.prsheadline,0)'), _fn('p.prslextype'), SYSTEM_SCHEMA,
            _not_extension('pg_ts_parser', 'p'))):
        if not dumper.selected_schema(row['nspname']):
            continue
        details = ['    START = %s' % row['s'], '    GETTOKEN = %s' % row['g'], '    END = %s' % row['e']]
        if row['h']:
            details.append('    HEADLINE = %s' % row['h'])
        details.append('    LEXTYPES = %s' % row['l'])
        item = _item(dumper, ('pg_ts_parser', row['oid']), 'TEXT SEARCH PARSER', row['prsname'], namespace=row['nspname'],
                     defn='CREATE TEXT SEARCH PARSER %s (\n%s\n);\n' % (row['name'], ',\n'.join(details)), drop_stmt='DROP TEXT SEARCH PARSER %s;\n' % row['name'],
                     name_key='TEXT SEARCH PARSER ' + row['name'])
        for column in ('prsstart', 'prstoken', 'prsend', 'prsheadline', 'prslextype'):
            if row[column]:
                item.deps.add(('pg_proc', row[column]))
    for row in _q(dumper, """SELECT t.oid, t.tmplname, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(t.tmplname) AS name,
                                    %s AS i, %s AS l, t.tmplinit::oid AS tmplinit, t.tmpllexize::oid AS tmpllexize
                             FROM pg_ts_template t JOIN pg_namespace n ON n.oid=t.tmplnamespace WHERE %s%s ORDER BY t.oid""" % (
            _fn('NULLIF(t.tmplinit,0)'), _fn('t.tmpllexize'), SYSTEM_SCHEMA, _not_extension('pg_ts_template', 't'))):
        if not dumper.selected_schema(row['nspname']):
            continue
        details = (['    INIT = %s' % row['i']] if row['i'] else []) + ['    LEXIZE = %s' % row['l']]
        item = _item(dumper, ('pg_ts_template', row['oid']), 'TEXT SEARCH TEMPLATE', row['tmplname'], namespace=row['nspname'],
                     defn='CREATE TEXT SEARCH TEMPLATE %s (\n%s\n);\n' % (row['name'], ',\n'.join(details)), drop_stmt='DROP TEXT SEARCH TEMPLATE %s;\n' % row['name'],
                     name_key='TEXT SEARCH TEMPLATE ' + row['name'])
        for column in ('tmplinit', 'tmpllexize'):
            if row[column]:
                item.deps.add(('pg_proc', row[column]))
    for row in _q(dumper, """SELECT d.oid, d.dictname, d.dicttemplate, d.dictinitoption, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(d.dictname) AS name,
                                    pg_get_userbyid(d.dictowner) AS owner,
                                    (SELECT quote_ident(tn.nspname)||'.'||quote_ident(t.tmplname) FROM pg_ts_template t JOIN pg_namespace tn ON tn.oid=t.tmplnamespace WHERE t.oid=d.dicttemplate) AS template
                             FROM pg_ts_dict d JOIN pg_namespace n ON n.oid=d.dictnamespace WHERE %s%s ORDER BY d.oid""" % (SYSTEM_SCHEMA, _not_extension('pg_ts_dict', 'd'))):
        if not dumper.selected_schema(row['nspname']):
            continue
        details = ['    TEMPLATE = %s' % row['template']]
        if row['dictinitoption']:
            details.append('    ' + row['dictinitoption'])
        item = _item(dumper, ('pg_ts_dict', row['oid']), 'TEXT SEARCH DICTIONARY', row['dictname'], namespace=row['nspname'], owner=row['owner'],
                     defn='CREATE TEXT SEARCH DICTIONARY %s (\n%s\n);\n' % (row['name'], ',\n'.join(details)), drop_stmt='DROP TEXT SEARCH DICTIONARY %s;\n' % row['name'],
                     name_key='TEXT SEARCH DICTIONARY ' + row['name'])
        item.deps.add(('pg_ts_template', row['dicttemplate']))
    for row in _q(dumper, """SELECT c.oid, c.cfgname, c.cfgparser, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.cfgname) AS name, pg_get_userbyid(c.cfgowner) AS owner,
                                    (SELECT quote_ident(pn.nspname)||'.'||quote_ident(p.prsname) FROM pg_ts_parser p JOIN pg_namespace pn ON pn.oid=p.prsnamespace WHERE p.oid=c.cfgparser) AS parser
                             FROM pg_ts_config c JOIN pg_namespace n ON n.oid=c.cfgnamespace WHERE %s%s ORDER BY c.oid""" % (SYSTEM_SCHEMA, _not_extension('pg_ts_config', 'c'))):
        if not dumper.selected_schema(row['nspname']):
            continue
        text = 'CREATE TEXT SEARCH CONFIGURATION %s (\n    PARSER = %s\n);\n' % (row['name'], row['parser'])
        dictionaries = set()
        for mapping in _q(dumper, """SELECT t.alias, array_agg(DISTINCT m.mapdict) AS ids,
                                            array_agg(quote_ident(dn.nspname)||'.'||quote_ident(d.dictname) ORDER BY m.mapseqno) AS names
                                     FROM pg_ts_config_map m JOIN pg_ts_dict d ON d.oid=m.mapdict JOIN pg_namespace dn ON dn.oid=d.dictnamespace
                                          JOIN LATERAL ts_token_type(%s::oid) t ON t.tokid=m.maptokentype
                                     WHERE m.mapcfg=%s GROUP BY t.alias, m.maptokentype ORDER BY m.maptokentype""", (row['cfgparser'], row['oid'])):
            names = [name.replace('"pg_catalog".', 'pg_catalog.') if False else name for name in mapping['names']]
            text += 'ALTER TEXT SEARCH CONFIGURATION %s\n    ADD MAPPING FOR %s WITH %s;\n' % (row['name'], mapping['alias'], ', '.join(names))
            dictionaries.update(mapping['ids'])
        item = _item(dumper, ('pg_ts_config', row['oid']), 'TEXT SEARCH CONFIGURATION', row['cfgname'], namespace=row['nspname'], owner=row['owner'],
                     defn=text, drop_stmt='DROP TEXT SEARCH CONFIGURATION %s;\n' % row['name'], name_key='TEXT SEARCH CONFIGURATION ' + row['name'])
        item.deps.add(('pg_ts_parser', row['cfgparser']))
        for dictionary in dictionaries:
            item.deps.add(('pg_ts_dict', dictionary))


def languages(dumper):
    for row in _q(dumper, """SELECT l.oid, l.lanname, quote_ident(l.lanname) AS q, l.lanpltrusted, pg_get_userbyid(l.lanowner) AS owner,
                                    l.lanplcallfoid, l.laninline, l.lanvalidator,
                                    %s AS handler, %s AS inline, %s AS validator
                             FROM pg_language l WHERE l.oid >= 16384 AND NOT l.lanispl IS NULL AND l.lanispl%s ORDER BY l.oid""" % (
            _fn('NULLIF(l.lanplcallfoid,0)'), _fn('NULLIF(l.laninline,0)'), _fn('NULLIF(l.lanvalidator,0)'), _not_extension('pg_language', 'l'))):
        text = 'CREATE %sPROCEDURAL LANGUAGE %s' % ('TRUSTED ' if row['lanpltrusted'] else '', row['q'])
        if row['handler']:
            text += ' HANDLER %s' % row['handler']
        if row['inline']:
            text += ' INLINE %s' % row['inline']
        if row['validator']:
            text += ' VALIDATOR %s' % row['validator']
        item = _item(dumper, ('pg_language', row['oid']), 'PROCEDURAL LANGUAGE', row['lanname'], owner=row['owner'], defn=text + ';\n',
                     drop_stmt='DROP PROCEDURAL LANGUAGE %s;\n' % row['q'], name_key='PROCEDURAL LANGUAGE ' + row['q'])
        for column in ('lanplcallfoid', 'laninline', 'lanvalidator'):
            if row[column]:
                item.deps.add(('pg_proc', row[column]))


def publications(dumper):
    version = int(_q(dumper, 'SHOW server_version_num')[0]['server_version_num'])
    generated = 'p.pubgencols' if version >= 180000 else "'n'"
    for row in _q(dumper, """SELECT p.oid, p.pubname, quote_ident(p.pubname) AS q, p.puballtables, p.pubinsert, p.pubupdate, p.pubdelete, p.pubtruncate, p.pubviaroot,
                                    %s AS gen, pg_get_userbyid(p.pubowner) AS owner
                             FROM pg_publication p ORDER BY p.oid""" % generated):
        publish = [name for name, flag in (('insert', 'pubinsert'), ('update', 'pubupdate'), ('delete', 'pubdelete'), ('truncate', 'pubtruncate')) if row[flag]]
        options = ["publish = '%s'" % ', '.join(publish), 'publish_via_partition_root = %s' % ('true' if row['pubviaroot'] else 'false')]
        if row['gen'] == 's':
            options.append("publish_generated_columns = stored")
        text = 'CREATE PUBLICATION %s%s WITH (%s);\n' % (row['q'], ' FOR ALL TABLES' if row['puballtables'] else '', ', '.join(options))
        publication = _item(dumper, ('pg_publication', row['oid']), 'PUBLICATION', row['pubname'], owner=row['owner'], defn=text,
                            drop_stmt='DROP PUBLICATION %s;\n' % row['q'], name_key='PUBLICATION ' + row['q'], section=pa.SECTION_POST_DATA)
        for rel in _q(dumper, """SELECT r.oid, r.prrelid, c.relname, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(c.relname) AS tq,
                                        pg_get_expr(r.prqual, r.prrelid) AS qual,
                                        (SELECT string_agg(quote_ident(a.attname), ', ' ORDER BY a.attnum) FROM pg_attribute a WHERE a.attrelid=r.prrelid AND a.attnum = ANY (r.prattrs)) AS cols
                                 FROM pg_publication_rel r JOIN pg_class c ON c.oid=r.prrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                                 WHERE r.prpubid=%s ORDER BY r.oid""", (row['oid'],)):
            if ('pg_class', rel['prrelid']) not in dumper.items:
                continue
            text = 'ALTER PUBLICATION %s ADD TABLE ONLY %s' % (row['q'], rel['tq'])
            if rel['cols']:
                text += ' (%s)' % rel['cols']
            if rel['qual']:
                text += ' WHERE (%s)' % rel['qual']
            entry = _item(dumper, ('pg_publication_rel', rel['oid']), 'PUBLICATION TABLE', '%s %s' % (row['pubname'], rel['relname']), namespace=rel['nspname'],
                          owner=row['owner'], defn=text + ';\n', name_key='PUBLICATION TABLE %s %s' % (row['q'], rel['tq']), section=pa.SECTION_POST_DATA)
            entry.deps.update({publication.key, ('pg_class', rel['prrelid'])})
        for ns in _q(dumper, """SELECT r.oid, n.oid AS nsoid, n.nspname, quote_ident(n.nspname) AS nsq FROM pg_publication_namespace r JOIN pg_namespace n ON n.oid=r.pnnspid
                                WHERE r.pnpubid=%s ORDER BY r.oid""", (row['oid'],)):
            entry = _item(dumper, ('pg_publication_namespace', ns['oid']), 'PUBLICATION TABLES IN SCHEMA', '%s %s' % (row['pubname'], ns['nspname']), namespace=ns['nspname'],
                          owner=row['owner'], defn='ALTER PUBLICATION %s ADD TABLES IN SCHEMA %s;\n' % (row['q'], ns['nsq']),
                          name_key='PUBLICATION TABLES IN SCHEMA %s %s' % (row['q'], ns['nsq']), section=pa.SECTION_POST_DATA)
            entry.deps.update({publication.key, ('pg_namespace', ns['nsoid'])})


def _options(expression, separator=',\n    '):
    return ("(SELECT string_agg(quote_ident(option_name)||' '||quote_literal(option_value), '%s' ORDER BY option_name) "
            "FROM pg_options_to_table(%s))" % (separator.replace("'", "''"), expression))


def foreign_servers(dumper):
    """Foreign data wrappers, servers and user mappings (foreign tables are built with the other tables)."""
    for row in _q(dumper, """SELECT w.oid, w.fdwname, quote_ident(w.fdwname) AS q, pg_get_userbyid(w.fdwowner) AS owner, w.fdwhandler, w.fdwvalidator,
                                    %s AS handler, %s AS validator, %s AS opts
                             FROM pg_foreign_data_wrapper w WHERE w.oid >= 16384 ORDER BY w.oid""" % (
            _fn('NULLIF(w.fdwhandler,0)'), _fn('NULLIF(w.fdwvalidator,0)'), _options('w.fdwoptions'))):
        if _ext(dumper, 'pg_foreign_data_wrapper', row['oid']):
            continue
        text = 'CREATE FOREIGN DATA WRAPPER %s' % row['q']
        if row['handler']:
            text += '\n    HANDLER %s' % row['handler']
        if row['validator']:
            text += '\n    VALIDATOR %s' % row['validator']
        if row['opts']:
            text += '\n    OPTIONS (\n    %s\n)' % row['opts']
        item = _item(dumper, ('pg_foreign_data_wrapper', row['oid']), 'FOREIGN DATA WRAPPER', row['fdwname'], owner=row['owner'], defn=text + ';\n',
                     drop_stmt='DROP FOREIGN DATA WRAPPER %s;\n' % row['q'], name_key='FOREIGN DATA WRAPPER ' + row['q'])
        for column in ('fdwhandler', 'fdwvalidator'):
            if row[column]:
                item.deps.add(('pg_proc', row[column]))
    for row in _q(dumper, """SELECT s.oid, s.srvname, quote_ident(s.srvname) AS q, s.srvfdw, s.srvtype, s.srvversion, quote_ident(w.fdwname) AS wq,
                                    pg_get_userbyid(s.srvowner) AS owner, %s AS opts
                             FROM pg_foreign_server s JOIN pg_foreign_data_wrapper w ON w.oid=s.srvfdw ORDER BY s.oid""" % _options('s.srvoptions')):
        text = 'CREATE SERVER %s' % row['q']
        if row['srvtype']:
            text += ' TYPE %s' % _literal(dumper, row['srvtype'])
        if row['srvversion']:
            text += ' VERSION %s' % _literal(dumper, row['srvversion'])
        text += ' FOREIGN DATA WRAPPER %s' % row['wq']
        if row['opts']:
            text += '\n    OPTIONS (\n    %s\n)' % row['opts']
        server = _item(dumper, ('pg_foreign_server', row['oid']), 'SERVER', row['srvname'], owner=row['owner'], defn=text + ';\n',
                       drop_stmt='DROP SERVER %s;\n' % row['q'], name_key='SERVER ' + row['q'])
        server.deps.add(('pg_foreign_data_wrapper', row['srvfdw']))
        for mapping in _q(dumper, """SELECT m.oid, m.umuser, CASE WHEN m.umuser=0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(m.umuser)) END AS who,
                                            CASE WHEN m.umuser=0 THEN 'public' ELSE pg_get_userbyid(m.umuser) END AS rolename, %s AS opts
                                     FROM pg_user_mapping m WHERE m.umserver=%%s ORDER BY m.oid""" % _options('m.umoptions'), (row['oid'],)):
            text = 'CREATE USER MAPPING FOR %s SERVER %s' % (mapping['who'], row['q'])
            if mapping['opts']:
                text += '\n    OPTIONS (\n    %s\n)' % mapping['opts']
            entry = _item(dumper, ('pg_user_mapping', mapping['oid']), 'USER MAPPING', '%s SERVER %s' % (mapping['rolename'], row['srvname']), owner=row['owner'],
                          defn=text + ';\n', drop_stmt='DROP USER MAPPING FOR %s SERVER %s;\n' % (mapping['who'], row['q']),
                          name_key='USER MAPPING %s SERVER %s' % (mapping['who'], row['q']))
            entry.deps.add(server.key)


# ---------------------------------------------------------------------------
# follow-up 4: base types
# ---------------------------------------------------------------------------
ALIGNMENT = {'c': 'char', 's': 'int2', 'i': 'int4', 'd': 'double'}
STORAGE = {'p': 'plain', 'e': 'external', 'm': 'main', 'x': 'extended'}
SUPPORT = (('typinput', 'INPUT'), ('typoutput', 'OUTPUT'), ('typreceive', 'RECEIVE'), ('typsend', 'SEND'), ('typmodin', 'TYPMOD_IN'),
           ('typmodout', 'TYPMOD_OUT'), ('typanalyze', 'ANALYZE'), ('typsubscript', 'SUBSCRIPT'))


def base_types(dumper):
    """Base types: a shell type first (the support functions return it), the definition after the functions."""
    from .pg_native_dump import SYSTEM_SCHEMA
    for row in _q(dumper, """SELECT t.oid, t.typname, n.nspname, quote_ident(n.nspname)||'.'||quote_ident(t.typname) AS name, pg_get_userbyid(t.typowner) AS owner,
                                    t.typlen, t.typbyval, t.typalign, t.typstorage, t.typcategory, t.typispreferred, t.typdefault, t.typdelim, t.typcollation,
                                    t.typelem, CASE WHEN t.typelem <> 0 THEN format_type(t.typelem, NULL) END AS elem,
                                    t.typinput::oid AS typinput, t.typoutput::oid AS typoutput, t.typreceive::oid AS typreceive, t.typsend::oid AS typsend, t.typmodin::oid AS typmodin,
                                    t.typmodout::oid AS typmodout, t.typanalyze::oid AS typanalyze, t.typsubscript::oid AS typsubscript,
                                    %s AS f_typinput, %s AS f_typoutput, %s AS f_typreceive, %s AS f_typsend, %s AS f_typmodin, %s AS f_typmodout,
                                    %s AS f_typanalyze, %s AS f_typsubscript
                             FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
                             WHERE t.typtype='b' AND t.typrelid=0 AND NOT EXISTS (SELECT 1 FROM pg_type e WHERE e.typarray=t.oid) AND %s%s ORDER BY t.oid""" % (
            _fn('NULLIF(t.typinput,0)'), _fn('NULLIF(t.typoutput,0)'), _fn('NULLIF(t.typreceive,0)'), _fn('NULLIF(t.typsend,0)'),
            _fn('NULLIF(t.typmodin,0)'), _fn('NULLIF(t.typmodout,0)'), _fn('NULLIF(t.typanalyze,0)'), _fn('NULLIF(t.typsubscript,0)'),
            SYSTEM_SCHEMA, _not_extension('pg_type', 't'))):
        if not dumper.selected_schema(row['nspname']):
            continue
        details = ['    INTERNALLENGTH = %s' % ('variable' if row['typlen'] == -1 else row['typlen'])]
        for column, word in SUPPORT:
            if row['f_' + column]:
                details.append('    %s = %s' % (word, row['f_' + column]))
        if row['typcategory'] != 'U':
            details.append('    CATEGORY = %s' % _literal(dumper, row['typcategory']))
        if row['typispreferred']:
            details.append('    PREFERRED = true')
        if row['typdefault'] is not None:
            details.append('    DEFAULT = %s' % _literal(dumper, row['typdefault']))
        if row['elem']:
            details.append('    ELEMENT = %s' % row['elem'])
        if row['typdelim'] != ',':
            details.append('    DELIMITER = %s' % _literal(dumper, row['typdelim']))
        if row['typcollation']:
            details.append('    COLLATABLE = true')
        details.append('    ALIGNMENT = %s' % ALIGNMENT[row['typalign']])
        details.append('    STORAGE = %s' % STORAGE[row['typstorage']])
        if row['typbyval']:
            details.append('    PASSEDBYVALUE')
        shell = _item(dumper, ('shell', row['oid']), 'SHELL TYPE', row['typname'], namespace=row['nspname'], owner=row['owner'],
                      defn='CREATE TYPE %s;\n' % row['name'], name_key='SHELL TYPE ' + row['name'])
        full = _item(dumper, ('pg_type', row['oid']), 'TYPE', row['typname'], namespace=row['nspname'], owner=row['owner'],
                     defn='CREATE TYPE %s (\n%s\n);\n' % (row['name'], ',\n'.join(details)), drop_stmt='DROP TYPE %s CASCADE;\n' % row['name'],       # the type and its support functions depend on each other; dependents in the archive are already gone
                     name_key='TYPE ' + row['name'])
        full.deps.add(shell.key)
        dumper.support_functions = getattr(dumper, 'support_functions', {})
        for column, _ in SUPPORT:
            if row[column]:
                full.deps.add(('pg_proc', row[column]))
                dumper.support_functions[row[column]] = full.key


# ---------------------------------------------------------------------------
# follow-up 5: privileges changed on extension members
# ---------------------------------------------------------------------------
def _acl_rows(dumper, expression):
    return {(r['grantee'], r['priv']): (r['is_grantable'], r['grantor'], r['who']) for r in _q(
        dumper, """SELECT x.grantee, x.privilege_type AS priv, x.is_grantable, pg_get_userbyid(x.grantor) AS grantor,
                          CASE WHEN x.grantee=0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(x.grantee)) END AS who
                   FROM (SELECT (aclexplode(%s)).*) x""" % expression)}


def extension_privileges(dumper):
    """Grants and revokes on objects an extension owns, relative to the privileges its script left (pg_init_privs)."""
    from .pg_native_dump import DumpUnsupported
    specs = (
        ('pg_proc', 'proacl', 'proowner', "acldefault('f', o.proowner)", """SELECT o.oid, o.prokind AS kind, o.oid::regprocedure::text AS name, n.nspname, pg_get_userbyid(o.proowner) AS owner, o.proowner AS ownerid
                                                FROM pg_proc o JOIN pg_namespace n ON n.oid=o.pronamespace"""),
        ('pg_class', 'relacl', 'relowner', "(CASE WHEN o.relkind='S' THEN acldefault('s', o.relowner) ELSE acldefault('r', o.relowner) END)", """SELECT o.oid, o.relkind AS kind, quote_ident(n.nspname)||'.'||quote_ident(o.relname) AS name, n.nspname,
                                                pg_get_userbyid(o.relowner) AS owner, o.relowner AS ownerid
                                                FROM pg_class o JOIN pg_namespace n ON n.oid=o.relnamespace WHERE o.relkind IN ('r','p','v','m','f','S')"""),
        ('pg_type', 'typacl', 'typowner', "acldefault('T', o.typowner)", """SELECT o.oid, o.typtype AS kind, quote_ident(n.nspname)||'.'||quote_ident(o.typname) AS name, n.nspname, pg_get_userbyid(o.typowner) AS owner, o.typowner AS ownerid
                                                FROM pg_type o JOIN pg_namespace n ON n.oid=o.typnamespace WHERE o.typelem = 0 OR o.typtype <> 'b'"""),
    )
    from .pg_native_dump import SYSTEM_SCHEMA
    for catalog, acl, owner_column, letter, select in specs:
        glue = ' AND ' if ' WHERE ' in select else ' WHERE '
        rows = _q(dumper, """%s%s%s AND EXISTS (SELECT 1 FROM pg_depend xd WHERE xd.classid='%s'::regclass AND xd.objid=o.oid AND xd.deptype='e')
                              AND COALESCE(o.%s, %s) IS DISTINCT FROM
                                  COALESCE((SELECT ip.initprivs FROM pg_init_privs ip WHERE ip.classoid='%s'::regclass AND ip.objoid=o.oid AND ip.objsubid=0), %s)
                              ORDER BY o.oid""" % (select, glue, SYSTEM_SCHEMA, catalog, acl, letter, catalog, letter))
        for row in rows:
            if not dumper.selected_schema(row['nspname']):
                continue
            default = ("'s'" if row['kind'] == 'S' else "'r'") if catalog == 'pg_class' else ("'f'" if catalog == 'pg_proc' else "'T'")
            baseline = _acl_rows(dumper, "COALESCE((SELECT ip.initprivs FROM pg_init_privs ip WHERE ip.classoid='%s'::regclass AND ip.objoid=%d AND ip.objsubid=0), acldefault(%s, %d))" % (
                catalog, row['oid'], default, row['ownerid']))
            current = _acl_rows(dumper, "COALESCE((SELECT %s FROM %s WHERE oid=%d), acldefault(%s, %d))" % (acl, catalog, row['oid'], default, row['ownerid']))
            if any(entry[1] != row['owner'] for entry in current.values()):
                raise DumpUnsupported({'privilege granted by a role other than the owner': 1})
            if catalog == 'pg_proc':
                kind = 'PROCEDURE' if row['kind'] == 'p' else 'FUNCTION'
            elif catalog == 'pg_class':
                kind = 'SEQUENCE' if row['kind'] == 'S' else 'TABLE'
            else:
                kind = 'DOMAIN' if row['kind'] == 'd' else 'TYPE'
            target = '%s %s' % (kind, row['name'])
            statements = []
            for who in sorted({entry[2] for entry in baseline.values()} | {entry[2] for entry in current.values()}):
                for privilege in sorted({key[1] for key in list(baseline) + list(current)}):
                    before = next((v for k, v in baseline.items() if k[1] == privilege and v[2] == who), None)
                    after = next((v for k, v in current.items() if k[1] == privilege and v[2] == who), None)
                    if before == after or (before and after and before[0] == after[0]):
                        continue
                    if after is None:
                        statements.append('REVOKE %s ON %s FROM %s;' % (privilege, target, who))
                    elif before is None:
                        statements.append('GRANT %s ON %s TO %s%s;' % (privilege, target, who, ' WITH GRANT OPTION' if after[0] else ''))
                    elif before[0] and not after[0]:
                        statements.append('REVOKE GRANT OPTION FOR %s ON %s FROM %s;' % (privilege, target, who))
                    else:
                        statements.append('GRANT %s ON %s TO %s WITH GRANT OPTION;' % (privilege, target, who))
            if not statements:
                continue
            extension = _q(dumper, "SELECT refobjid FROM pg_depend WHERE classid=%s::regclass AND objid=%s AND deptype='e' AND refclassid='pg_extension'::regclass", (catalog, row['oid']))
            item = _item(dumper, ('extension_acl', catalog, row['oid']), 'ACL', '%s %s' % (kind, row['name']), namespace=row['nspname'], owner=row['owner'],
                         defn='\n'.join(statements) + '\n', name_key='ACL EXTENSION MEMBER %s %s' % (kind, row['name']), section=pa.SECTION_NONE)
            if extension:
                item.deps.add(('pg_extension', extension[0]['refobjid']))


def extension_config_data(dumper):
    """Rows of the tables an extension marked with pg_extension_config_dump (UT-04 follow-up 7).

    The table itself belongs to the extension and is recreated by CREATE EXTENSION; only the
    rows that match the registered condition are dumped, as the vendor tool does.  Sequences
    owned by those tables get their position restored too.
    """
    if not dumper.include_data:
        return
    rows = _q(dumper, """SELECT e.oid AS extoid, c.oid, c.relname, c.relkind, n.nspname, quote_ident(n.nspname) AS nsq, quote_ident(c.relname) AS q,
                                pg_get_userbyid(c.relowner) AS owner, c.relpersistence, cfg.condition
                         FROM pg_extension e
                         CROSS JOIN LATERAL unnest(e.extconfig, e.extcondition) AS cfg(tbl, condition)
                         JOIN pg_class c ON c.oid=cfg.tbl JOIN pg_namespace n ON n.oid=c.relnamespace
                         ORDER BY e.oid, cfg.tbl""")
    for row in rows:
        if not dumper.selected_table(row['nspname'], row['relname']) or row['relpersistence'] == 't':
            continue
        qualified = '%s.%s' % (row['nsq'], row['q'])
        if row['relkind'] == 'S':
            dumper.sequence(dict(row), identity=True)       # data only: the extension creates the sequence
            continue
        cols = [c['q'] for c in _q(dumper, """SELECT quote_ident(attname) AS q FROM pg_attribute
                                              WHERE attrelid=%s AND attnum > 0 AND NOT attisdropped AND attgenerated = '' ORDER BY attnum""", (row['oid'],))]
        condition = (row['condition'] or '').strip() or None
        copy = 'COPY %s (%s) FROM stdin;\n' % (qualified, ', '.join(cols))
        item = _item(dumper, ('data', row['oid']), 'TABLE DATA', row['relname'], namespace=row['nspname'], owner=row['owner'], copy_stmt=copy,
                     name_key='TABLE DATA ' + qualified, data_table=(row['oid'], qualified, cols, condition))
        item.deps.add(('pg_extension', row['extoid']))
        dumper.table_keys[row['oid']] = ('pg_class', row['oid'])
        for seq in _q(dumper, """SELECT s.oid, s.relname, sn.nspname, quote_ident(sn.nspname) AS nsq, quote_ident(s.relname) AS q, pg_get_userbyid(s.relowner) AS owner, s.relpersistence
                                 FROM pg_depend d JOIN pg_class s ON s.oid=d.objid AND s.relkind='S' JOIN pg_namespace sn ON sn.oid=s.relnamespace
                                 WHERE d.classid='pg_class'::regclass AND d.refclassid='pg_class'::regclass AND d.refobjid=%s AND d.deptype IN ('a','i')""", (row['oid'],)):
            dumper.sequence(dict(seq, relkind='S'), identity=True)
