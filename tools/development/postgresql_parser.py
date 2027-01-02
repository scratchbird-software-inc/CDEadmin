#!/usr/bin/env python3
##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Builds the PostgreSQL parser that Studio reads SQL with:    postgresql_parser.py FOLDER [--schema]

It is libpg_query (https://github.com/pganalyze/libpg_query, BSD-3-Clause): the parser of PostgreSQL itself as a library. One exact version is fetched, its hash
checked, and ``tools/native/postgresql_parser/options.patch`` applied, which lets the PL/pgSQL part read text under the string settings of a session.
The library goes to ``web/pgadmin/cdeadmin/providers/postgresql/native`` with its licence. Nothing is built when nothing has changed.

``--schema`` also writes ``sql_schema.json`` again, the list of nodes, fields and values that ``sql_tree.py`` works with. It comes from the library's own files."""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'tools/native/postgresql_parser'
PROVIDER = ROOT / 'web/pgadmin/cdeadmin/providers/postgresql'
TARGET = PROVIDER / 'native'
STEM = 'studio_postgresql_parser'
COMMIT = '776c2ac5efa2a736f45bc7f18e1fd06cb9c6504e'               # PostgreSQL 18.6
SHA256 = '2d8755e8544f65e3fe66c06be9bf658e1ba1c004765d332037e046332690b410'
ADDRESS = 'https://codeload.github.com/pganalyze/libpg_query/tar.gz/' + COMMIT
SCALARS = {'bool': 'b', 'int32': 'i', 'uint32': 'i', 'int64': 'i', 'uint64': 'i', 'double': 'd', 'string': 's'}


def sources(area):
    """The unpacked and patched library."""
    area.mkdir(parents=True, exist_ok=True)
    archive = area / ('libpg_query-%s.tar.gz' % COMMIT[:12])
    if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        with urllib.request.urlopen(ADDRESS, timeout=120) as reply:
            archive.write_bytes(reply.read())
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        archive.unlink()
        raise RuntimeError('The source of libpg_query is not the one this build expects')
    tree = area / ('libpg_query-' + COMMIT)
    shutil.rmtree(tree, ignore_errors=True)
    with tarfile.open(archive) as packed:
        packed.extractall(area, filter='data')
    subprocess.run(['git', 'apply', '--unsafe-paths', '--directory=' + tree.as_posix(), str(SOURCE / 'options.patch')], cwd=area, check=True,
                   env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(area.parent), 'GIT_DIR': str(area / 'none')})
    for name in ('pg_query.h', 'src/pg_query_parse_plpgsql.c'):                            # git can pass over a file and still say that all is well
        if 'pg_query_parse_plpgsql_opts' not in (tree / name).read_text(encoding='utf-8'):
            raise RuntimeError('The change to %s was not applied' % name)
    for name in ('studio_sql.c', 'CMakeLists.txt'):
        shutil.copy2(SOURCE / name, tree / name)
    return tree


def licences(tree):
    """The licences of everything inside the library, in one text."""
    top = (tree / 'vendor/xxhash/xxhash.h').read_text(encoding='utf-8')
    parts = [('libpg_query', (tree / 'LICENSE').read_text(encoding='utf-8')), ('upb', (tree / 'vendor/upb/LICENSE').read_text(encoding='utf-8')),
             ('xxHash', re.sub(r'(?m)^ \*+ ?/?', '', top[:top.index('*/')].removeprefix('/*'))),
             ('utf8_range', (tree / 'vendor/upb/third_party/utf8_range/LICENSE').read_text(encoding='utf-8')),
             ('PostgreSQL', (SOURCE / 'POSTGRESQL_COPYRIGHT.txt').read_text(encoding='utf-8'))]
    return '\n\n'.join('%s\n%s\n\n%s' % (name, '=' * len(name), text.strip()) for name, text in parts) + '\n'


def build(area):
    inputs = {'system': platform.system(), 'machine': platform.machine(), 'commit': COMMIT, 'build': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              **{p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(SOURCE.iterdir()) if p.is_file()}}
    marker = TARGET / 'build.json'
    if marker.is_file():
        previous = json.loads(marker.read_text(encoding='utf8'))
        library = TARGET / previous.get('library', 'missing')
        if previous.get('inputs') == inputs and library.is_file() and hashlib.sha256(library.read_bytes()).hexdigest() == previous.get('sha256'):
            return library
    area = Path(area).resolve() / 'postgresql-parser'
    tree = sources(area)
    made = area / 'build'
    extra = ['-A', 'ARM64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x64'] if os.name == 'nt' else []
    subprocess.run(['cmake', '-S', str(tree), '-B', str(made), '-DCMAKE_BUILD_TYPE=Release', *extra], check=True)
    subprocess.run(['cmake', '--build', str(made), '--config', 'Release', '--parallel', os.environ.get('JOBS', '4')], check=True)
    built = next((p for folder in (made, made / 'Release') for p in folder.glob(STEM + '.*') if p.suffix in ('.so', '.dll', '.dylib')), None)
    if built is None:
        raise RuntimeError('The build of the PostgreSQL parser did not produce a library')
    TARGET.mkdir(parents=True, exist_ok=True)
    library = TARGET / built.name
    staged = library.with_suffix('.new')                      # replaced in one step, so a running program keeps the file it has open
    shutil.copy2(built, staged)
    os.replace(staged, library)
    (TARGET / 'LICENSES.txt').write_text(licences(tree), encoding='utf-8')
    marker.write_text(json.dumps({'inputs': inputs, 'library': library.name, 'sha256': hashlib.sha256(library.read_bytes()).hexdigest()}, indent=2) + '\n', encoding='utf8')
    return library


def check(library):
    """Reads a few statements with the finished library, so that a build that went wrong is found here and not by the person who uses the program."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('studio_sql_tree', PROVIDER / 'sql_tree.py')
    sql = sys.modules['studio_sql_tree'] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sql)
    quoted, body = r"SELECT 'it\'s'", r"CREATE FUNCTION f() RETURNS text LANGUAGE plpgsql AS $$BEGIN RETURN 'it\'s'; END$$"

    def accepted(call, *given):
        try:
            call(*given)
        except sql.ParseError:
            return False
        return True
    statement = sql.parse_sql("SELECT 'é😀' AS shown FROM t WHERE (a AND b) IS NULL")[0].stmt
    off, no_quote = sql.PLAIN_STRINGS_OFF, sql.NO_BACKSLASH_QUOTE
    right = [statement.targetList[0].val.val.sval == 'é😀', sql.write(statement) == "SELECT 'é😀' AS shown FROM t WHERE (a AND b) IS NULL"]
    for _again in range(3):                                                    # the settings of one call must not stay for the next
        right += [accepted(sql.parse_json, quoted, off), not accepted(sql.parse_json, quoted), not accepted(sql.parse_json, quoted, off | no_quote),
                  accepted(sql.check_plpgsql, body, 0, off), not accepted(sql.check_plpgsql, body, off, 0), not accepted(sql.check_plpgsql, body, 0, off | no_quote)]
    if not all(right):
        raise RuntimeError('The PostgreSQL parser %s does not read SQL as it should: %s' % (library.name, right))
    return library


def schema(tree):
    """The nodes with their fields, and the values of the lists of words, as the library's own files give them."""
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', (tree / 'protobuf/pg_query.proto').read_text(encoding='utf-8'), flags=re.S)
    numbers = {name: {word: int(at) for word, at in re.findall(r'(\w+)\s*=\s*(\d+);', body)} for name, body in re.findall(r'\benum (\w+)\s*\{(.*?)\}', text, re.S)}
    in_c = {}
    for group in json.loads((tree / 'srcdata/enum_defs.json').read_text(encoding='utf-8')).values():
        for name, known in group.items():
            value = -1
            in_c[name] = {}
            for row in known['values']:
                if 'name' in row:                                  # as in C, a name without a number has the one after the name before it
                    value = in_c[name][row['name']] = row.get('value', value + 1)
    nodes, wrapped = {}, {}
    for name, body in re.findall(r'\bmessage (\w+)\s*\{((?:[^{}]|\{[^{}]*\})*)\}', text):
        rows = re.findall(r'(repeated\s+)?(\w+)\s+(\w+)\s*=\s*(\d+)\s*(?:\[json_name="(\w+)"\])?\s*;', body)
        if name == 'Node':
            wrapped = {(shown or plain): int(at) for _many, _kind, plain, at, shown in rows}
        elif name not in ('ScanResult', 'ScanToken', 'SummaryResult'):
            nodes[name] = [[shown or plain, int(at), SCALARS.get(kind, kind), bool(many)] for many, kind, plain, at, shown in rows]
    used = {kind for rows in nodes.values() for _name, _at, kind, _many in rows} & set(numbers)
    words = {}
    for name in sorted(used):
        known = {word: [in_c.get(name, {}).get(word), at] for word, at in numbers[name].items() if at}
        if None in [value for value, _at in known.values()]:
            raise RuntimeError('The values of %s are not in the library\'s files' % name)
        words[name] = known
    return {'note': 'Made by tools/development/postgresql_parser.py --schema from libpg_query %s (BSD-3-Clause). Do not edit.' % COMMIT[:12],
            'nodes': nodes, 'wrapped': wrapped, 'words': words}


def write_schema(area):
    found = schema(sources(Path(area).resolve() / 'postgresql-parser'))
    lines = ['{"note": %s,' % json.dumps(found['note']), '"nodes": {']
    lines.append(',\n'.join('%s: %s' % (json.dumps(name), json.dumps(rows, separators=(',', ':'))) for name, rows in found['nodes'].items()))
    lines += ['},', '"wrapped": %s,' % json.dumps(found['wrapped'], separators=(',', ':')), '"words": {']
    lines.append(',\n'.join('%s: %s' % (json.dumps(name), json.dumps(rows, separators=(',', ':'))) for name, rows in found['words'].items()))
    (PROVIDER / 'sql_schema.json').write_text('\n'.join(lines + ['}}']) + '\n', encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ['--schema']):
        sys.exit('usage: postgresql_parser.py <folder for the build files> [--schema]')
    if sys.argv[2:]:
        write_schema(sys.argv[1])
    print(check(build(sys.argv[1])))
