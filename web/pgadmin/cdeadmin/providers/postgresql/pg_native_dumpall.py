##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Native cluster dump: what the Backup dialog's *server* and *global objects* backups ask of ``pg_dumpall``.

Written from the PostgreSQL SQL reference and the system catalogs (clean room): the output is a plain SQL script of

* roles (attributes, password hashes, comments, security labels), their memberships and their own settings,
* tablespaces (owner, location, options, privileges, comments, security labels), and
* for a server backup, each database that accepts connections: its CREATE DATABASE, owner, settings, privileges,
  comment, then ``\\connect`` and the native per-database dump (``pg_native_dump``) of its contents.

``pg_script.run_script(..., connect=...)`` replays such a script, ``\\connect`` included.

An option the native code does not implement is refused by the caller, never ignored.
"""
import os
import tempfile

from .pg_native_dump import DumpError, dump_database, ident_static, q

GUC_LIST_QUOTE = frozenset({
    'local_preload_libraries', 'search_path', 'session_preload_libraries', 'shared_preload_libraries',
    'temp_tablespaces', 'unix_socket_directories'})
ACL_LETTER = {'DATABASE': 'd', 'TABLESPACE': 't'}
ACL_CATALOG = {'DATABASE': ('pg_database', 'datacl', 'datdba'), 'TABLESPACE': ('pg_tablespace', 'spcacl', 'spcowner')}
PERMANENT_DATABASES = ('template1', 'postgres')


class ClusterDumpError(DumpError):
    """The cluster cannot be dumped as asked."""


def lit(text):
    """A string literal; the script sets ``standard_conforming_strings`` so only the quote needs doubling."""
    return "'" + str(text).replace("'", "''") + "'"


def _split_list(value):
    """The elements of a GUC list value as stored (comma separated, identifier-quoted when needed)."""
    items, current, quoted, index = [], [], False, 0
    while index < len(value):
        char = value[index]
        if quoted:
            if char == '"':
                if value[index + 1:index + 2] == '"':
                    current.append('"')
                    index += 1
                else:
                    quoted = False
            else:
                current.append(char)
        elif char == '"':
            quoted = True
        elif char == ',':
            items.append(''.join(current).strip())
            current = []
        else:
            current.append(char)
        index += 1
    items.append(''.join(current).strip())
    return items


def setting_statement(prefix, setting):
    """``ALTER ... SET name TO value`` from one ``pg_db_role_setting.setconfig`` element (``name=value``)."""
    name, _, value = setting.partition('=')
    if name in GUC_LIST_QUOTE:
        values = ', '.join(lit(item) for item in _split_list(value)) if value else "''"
    else:
        values = lit(value)
    return '%s SET %s TO %s;\n' % (prefix, name, values)


class ClusterDumper:
    def __init__(self, connection, *, include_roles=True, include_tablespaces=True, include_databases=True,
                 include_schema=True, include_data=True, include_owner=True, include_acl=True,
                 include_comments=True, include_security_labels=True, include_tablespace_clauses=True,
                 include_role_passwords=True, clean=False, if_exists=False):
        self.c = connection
        self.include_roles = include_roles
        self.include_tablespaces = include_tablespaces
        self.include_databases = include_databases
        self.include_schema = include_schema
        self.include_data = include_data
        self.include_owner = include_owner
        self.include_acl = include_acl
        self.include_comments = include_comments
        self.include_security_labels = include_security_labels
        self.include_tablespace_clauses = include_tablespace_clauses
        self.include_role_passwords = include_role_passwords
        self.clean = clean
        self.if_exists = if_exists
        self.version = connection.info.server_version
        self.role_count = 0
        self.tablespace_count = 0
        if self.version < 140000:
            raise ClusterDumpError('The native cluster dump supports PostgreSQL 14 and later')

    # ------------------------------------------------------------ helpers
    def drop(self, kind, name):
        return 'DROP %s %s%s;\n' % (kind, 'IF EXISTS ' if self.if_exists else '', ident_static(name))

    def comment_and_labels(self, kind, name, comment, labels):
        text = ''
        if self.include_comments and comment is not None:
            text += 'COMMENT ON %s %s IS %s;\n' % (kind, ident_static(name), lit(comment))
        if self.include_security_labels:
            for provider, label in labels:
                text += 'SECURITY LABEL FOR %s ON %s %s IS %s;\n' % (ident_static(provider), kind, ident_static(name), lit(label))
        return text

    def labels(self, catalog, oid):
        rows = q(self.c, 'SELECT provider, label FROM pg_catalog.pg_shseclabel WHERE objoid = %s AND '
                         'classoid = %s::pg_catalog.regclass ORDER BY provider', (oid, catalog))
        return [(row['provider'], row['label']) for row in rows]

    def acl_text(self, kind, name, oid, owner):
        catalog, column, owner_column = ACL_CATALOG[kind]
        row = q(self.c, 'SELECT %s IS NOT NULL AND %s <> pg_catalog.acldefault(%%s, %s) AS custom FROM pg_catalog.%s WHERE oid = %%s'
                % (column, column, owner_column, catalog), (ACL_LETTER[kind], oid))
        if not row or not row[0]['custom']:
            return ''
        grants = q(self.c, """SELECT x.privilege_type AS priv, x.is_grantable, pg_catalog.pg_get_userbyid(x.grantor) AS grantor_name,
                                     CASE WHEN x.grantee = 0 THEN 'PUBLIC' ELSE pg_catalog.quote_ident(pg_catalog.pg_get_userbyid(x.grantee)) END AS who
                              FROM (SELECT (pg_catalog.aclexplode(%s)).* FROM pg_catalog.%s WHERE oid = %%s) x
                              ORDER BY x.grantee, x.privilege_type""" % (column, catalog), (oid,))
        if any(g['grantor_name'] != owner for g in grants):
            raise ClusterDumpError('A privilege on %s %s was granted by a role other than its owner; the native cluster dump '
                                   'does not reproduce that' % (kind.lower(), name))
        target = '%s %s' % (kind, ident_static(name))
        statements = ['REVOKE ALL ON %s FROM PUBLIC;' % target, 'REVOKE ALL ON %s FROM %s;' % (target, ident_static(owner))]
        grouped = {}
        for grant in grants:
            grouped.setdefault((grant['who'], bool(grant['is_grantable'])), []).append(grant['priv'])
        for (who, grantable), privileges in grouped.items():
            statements.append('GRANT %s ON %s TO %s%s;' % (', '.join(privileges), target, who, ' WITH GRANT OPTION' if grantable else ''))
        return '\n'.join(statements) + '\n'

    # ------------------------------------------------------------ roles
    def roles(self):
        source = 'pg_catalog.pg_authid' if self.include_role_passwords else 'pg_catalog.pg_roles'
        password = 'rolpassword' if self.include_role_passwords else 'NULL::text AS rolpassword'
        try:
            rows = q(self.c, """SELECT oid, rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin, rolreplication,
                                       rolbypassrls, rolconnlimit, %s, rolvaliduntil::text AS rolvaliduntil,
                                       pg_catalog.shobj_description(oid, 'pg_authid') AS comment
                                FROM %s WHERE rolname !~ '^pg_' ORDER BY rolname""" % (password, source))
        except Exception as error:      # noqa: BLE001
            raise ClusterDumpError('Reading the role passwords needs a superuser; choose "No role passwords" or connect '
                                   'as one (%s)' % error) from error
        self.role_count = len(rows)
        text = '--\n-- Roles\n--\n\n'
        current = q(self.c, 'SELECT current_user AS name')[0]['name']
        for role in rows:
            name = role['rolname']
            if self.clean and name != current:
                text += self.drop('ROLE', name)
        for role in rows:
            name = role['rolname']
            text += 'CREATE ROLE %s;\n' % ident_static(name)
            attributes = [('SUPERUSER' if role['rolsuper'] else 'NOSUPERUSER'), ('INHERIT' if role['rolinherit'] else 'NOINHERIT'),
                          ('CREATEROLE' if role['rolcreaterole'] else 'NOCREATEROLE'), ('CREATEDB' if role['rolcreatedb'] else 'NOCREATEDB'),
                          ('LOGIN' if role['rolcanlogin'] else 'NOLOGIN'), ('REPLICATION' if role['rolreplication'] else 'NOREPLICATION'),
                          ('BYPASSRLS' if role['rolbypassrls'] else 'NOBYPASSRLS')]
            if role['rolconnlimit'] != -1:
                attributes.append('CONNECTION LIMIT %d' % role['rolconnlimit'])
            if role['rolpassword'] is not None:
                attributes.append('PASSWORD %s' % lit(role['rolpassword']))
            if role['rolvaliduntil'] is not None:
                attributes.append('VALID UNTIL %s' % lit(role['rolvaliduntil']))
            text += 'ALTER ROLE %s WITH %s;\n' % (ident_static(name), ' '.join(attributes))
            text += self.comment_and_labels('ROLE', name, role['comment'], self.labels('pg_authid', role['oid']))
        text += '\n'
        text += self.memberships()
        for row in q(self.c, """SELECT r.rolname, s.setconfig FROM pg_catalog.pg_db_role_setting s
                                JOIN pg_catalog.pg_roles r ON r.oid = s.setrole WHERE s.setdatabase = 0 AND r.rolname !~ '^pg_'
                                ORDER BY r.rolname"""):
            for setting in row['setconfig']:
                text += setting_statement('ALTER ROLE %s' % ident_static(row['rolname']), setting)
        return text + '\n'

    def memberships(self):
        modern = self.version >= 160000
        options = ', a.inherit_option, a.set_option' if modern else ''
        rows = q(self.c, """SELECT ur.rolname AS role_name, um.rolname AS member_name, a.admin_option, ug.rolname AS grantor_name%s
                            FROM pg_catalog.pg_auth_members a
                            LEFT JOIN pg_catalog.pg_roles ur ON ur.oid = a.roleid
                            LEFT JOIN pg_catalog.pg_roles um ON um.oid = a.member
                            LEFT JOIN pg_catalog.pg_roles ug ON ug.oid = a.grantor
                            WHERE NOT (ur.rolname ~ '^pg_' AND um.rolname ~ '^pg_')
                            ORDER BY 1, 2, 4""" % options)
        if not rows:
            return ''
        text = '--\n-- Role memberships\n--\n\n'
        for row in rows:
            if modern:
                clause = 'WITH ADMIN %s, INHERIT %s, SET %s' % tuple(
                    'TRUE' if row[key] else 'FALSE' for key in ('admin_option', 'inherit_option', 'set_option'))
            else:
                clause = 'WITH ADMIN OPTION' if row['admin_option'] else ''
            granted = ' GRANTED BY %s' % ident_static(row['grantor_name']) if row['grantor_name'] else ''
            text += 'GRANT %s TO %s %s%s;\n' % (ident_static(row['role_name']), ident_static(row['member_name']), clause, granted)
        return text.replace(' ;', ';') + '\n'

    # ------------------------------------------------------------ tablespaces
    def tablespaces(self):
        rows = q(self.c, """SELECT oid, spcname, pg_catalog.pg_get_userbyid(spcowner) AS owner, pg_catalog.pg_tablespace_location(oid) AS location,
                                   spcoptions, pg_catalog.shobj_description(oid, 'pg_tablespace') AS comment
                            FROM pg_catalog.pg_tablespace WHERE spcname !~ '^pg_' ORDER BY spcname""")
        if not rows:
            return ''
        self.tablespace_count = len(rows)
        text = '--\n-- Tablespaces\n--\n\n'
        if self.clean:
            for row in rows:
                text += self.drop('TABLESPACE', row['spcname'])
        for row in rows:
            name = row['spcname']
            owner = ' OWNER %s' % ident_static(row['owner']) if self.include_owner else ''
            text += 'CREATE TABLESPACE %s%s LOCATION %s;\n' % (ident_static(name), owner, lit(row['location']))
            if row['spcoptions']:
                text += 'ALTER TABLESPACE %s SET (%s);\n' % (ident_static(name), ', '.join(
                    '%s=%s' % (item.partition('=')[0], lit(item.partition('=')[2])) for item in row['spcoptions']))
            if self.include_acl:
                text += self.acl_text('TABLESPACE', name, row['oid'], row['owner'])
            text += self.comment_and_labels('TABLESPACE', name, row['comment'], self.labels('pg_tablespace', row['oid']))
        return text + '\n'

    # ------------------------------------------------------------ databases
    def database_names(self):
        rows = q(self.c, """SELECT datname FROM pg_catalog.pg_database WHERE datallowconn AND datname <> 'template0'
                            ORDER BY (datname <> 'template1'), datname""")
        return [row['datname'] for row in rows]

    def database_header(self, name):
        """Everything that precedes ``\\connect``: DROP/CREATE DATABASE, attributes, settings, privileges, comment."""
        row = q(self.c, """SELECT d.oid, d.datname, pg_catalog.pg_get_userbyid(d.datdba) AS owner, pg_catalog.pg_encoding_to_char(d.encoding) AS encoding,
                                  to_jsonb(d) AS facts, t.spcname AS tablespace, pg_catalog.shobj_description(d.oid, 'pg_database') AS comment
                           FROM pg_catalog.pg_database d LEFT JOIN pg_catalog.pg_tablespace t ON t.oid = d.dattablespace
                           WHERE d.datname = %s""", (name,))[0]
        facts = row['facts']
        text = '--\n-- Database %s\n--\n\n' % ident_static(name)
        if name not in PERMANENT_DATABASES:
            if self.clean:
                text += self.drop('DATABASE', name)
            options = ['TEMPLATE = template0', 'ENCODING = %s' % lit(row['encoding'])]
            provider = facts.get('datlocprovider')
            if provider is not None:
                options.append('LOCALE_PROVIDER = %s' % {'c': 'libc', 'i': 'icu', 'b': 'builtin'}[provider])
            collate, ctype = facts.get('datcollate'), facts.get('datctype')
            icu_locale = facts.get('datlocale', facts.get('daticulocale'))
            if provider in ('i', 'b') and icu_locale is not None:
                options.append('%s = %s' % ('BUILTIN_LOCALE' if provider == 'b' else 'ICU_LOCALE', lit(icu_locale)))
            if collate is not None and collate == ctype:
                options.append('LOCALE = %s' % lit(collate))
            else:
                if collate is not None:
                    options.append('LC_COLLATE = %s' % lit(collate))
                if ctype is not None:
                    options.append('LC_CTYPE = %s' % lit(ctype))
            if facts.get('daticurules'):
                options.append('ICU_RULES = %s' % lit(facts['daticurules']))
            if self.include_tablespace_clauses and row['tablespace'] and row['tablespace'] != 'pg_default':
                options.append('TABLESPACE = %s' % ident_static(row['tablespace']))
            text += 'CREATE DATABASE %s WITH %s;\n' % (ident_static(name), ' '.join(options))
            if self.include_owner:
                text += 'ALTER DATABASE %s OWNER TO %s;\n' % (ident_static(name), ident_static(row['owner']))
            extra = []
            if not facts.get('datallowconn', True):
                extra.append('ALLOW_CONNECTIONS = false')
            if facts.get('datconnlimit', -1) != -1:
                extra.append('CONNECTION LIMIT = %d' % facts['datconnlimit'])
            if facts.get('datistemplate'):
                extra.append('IS_TEMPLATE = true')
            if extra:
                text += 'ALTER DATABASE %s WITH %s;\n' % (ident_static(name), ' '.join(extra))
            text += self.comment_and_labels('DATABASE', name, row['comment'], self.labels('pg_database', row['oid']))
            if self.include_acl:
                text += self.acl_text('DATABASE', name, row['oid'], row['owner'])
        else:
            text += self.comment_and_labels('DATABASE', name, row['comment'], self.labels('pg_database', row['oid']))
        for setting_row in q(self.c, """SELECT r.rolname, s.setconfig FROM pg_catalog.pg_db_role_setting s
                                        LEFT JOIN pg_catalog.pg_roles r ON r.oid = s.setrole
                                        WHERE s.setdatabase = %s ORDER BY r.rolname NULLS FIRST""", (row['oid'],)):
            prefix = ('ALTER ROLE %s IN DATABASE %s' % (ident_static(setting_row['rolname']), ident_static(name))
                      if setting_row['rolname'] else 'ALTER DATABASE %s' % ident_static(name))
            for setting in setting_row['setconfig']:
                text += setting_statement(prefix, setting)
        return text + '\n'


HEADER = ('--\n-- PostgreSQL database cluster dump (cdeadmin native)\n--\n\n'
          'SET default_transaction_read_only = off;\n\nSET client_encoding = \'UTF8\';\nSET standard_conforming_strings = on;\n\n')


def dump_cluster(connection, path, *, open_database, role=None, **options):
    """Write the cluster dump script to ``path`` (which must not exist); returns a report dict.

    ``open_database(name)`` returns a new connection to that database (the caller closes nothing it did not
    open here); the options are those of :class:`ClusterDumper` plus ``per_database`` options of the native
    dump in ``options['database_options']``."""
    database_options = options.pop('database_options', {}) or {}
    dumper = ClusterDumper(connection, **options)
    report = {'roles': 0, 'tablespaces': 0, 'databases': []}
    with open(path, 'xb') as out:
        os.chmod(path, 0o600)

        def write(text):
            out.write(text.encode('utf8'))
        write(HEADER)
        if dumper.include_schema:
            if dumper.include_roles:
                write(dumper.roles())
                report['roles'] = dumper.role_count
            if dumper.include_tablespaces:
                write(dumper.tablespaces())
                report['tablespaces'] = dumper.tablespace_count
        if dumper.include_databases:
            for name in dumper.database_names():
                if dumper.include_schema:
                    write(dumper.database_header(name))
                write('\\connect %s\n\n' % ident_static(name))
                handle, scratch = tempfile.mkstemp(prefix='cdeadmin-dumpall-')
                os.close(handle)
                os.unlink(scratch)
                try:
                    with open_database(name) as database_connection:
                        outcome = dump_database(
                            database_connection, scratch, format='plain', compression='none',
                            connection_factory=lambda database=name: open_database(database),
                            clean=dumper.clean and name in PERMANENT_DATABASES,
                            include_schema=dumper.include_schema, include_data=dumper.include_data,
                            include_acl=dumper.include_acl, include_owner=dumper.include_owner,
                            include_comments=dumper.include_comments, **database_options)
                    with open(scratch, 'rb') as source:
                        while True:
                            chunk = source.read(1 << 20)
                            if not chunk:
                                break
                            out.write(chunk)
                finally:
                    if os.path.exists(scratch):
                        os.unlink(scratch)
                write('\n')
                report['databases'].append({'name': name, 'entries': outcome['entries'], 'tables_with_data': outcome['tables_with_data']})
    return report

