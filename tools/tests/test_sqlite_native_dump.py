"""UT-01 verification suite: native SQLite SQL dump (docs/UT-01_SQLITE_NATIVE_DUMP.md)."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

import pytest

from pgadmin.cdeadmin.providers.sqlite import native_dump, sql_dump


def _fts5():
    with closing(sqlite3.connect(':memory:')) as c:
        try:
            c.execute('create virtual table x using fts5(a)')
            return True
        except sqlite3.Error:
            return False


def build_fixture(path):
    with closing(sqlite3.connect(path)) as c:
        c.executescript('''
create table "select"(id integer primary key autoincrement, "my ""col""" text, b blob, r real, n);
create table w(a int, b text, primary key(a,b)) without rowid;
create table noid(a,b);
create table child(x references w(a), g generated always as (x*2) virtual);
create index i1 on noid(a);
create view v as select * from w;
create trigger t1 after insert on w begin select 1; end;
create table "tab--le"(a, b); -- comment in stored text
''')
        c.executemany('insert into "select"("my ""col""",b,r,n) values(?,?,?,?)', [
            ("it's", b'\x00\xff\x10', 1.5, None),
            ('line1\nline2', b'', 1e300, -0.0),
            ('cr\r\nlf\ttab\x01\x1f', bytes(2), 0.1, 12345678901234),
            ('uni é 日本', None, 5e-324, 'x'),
            ('back\\nslash \\r', None, float('inf'), 2**63 - 1),
            ('x', None, -float('inf'), -2**63),
        ])
        c.executemany('insert into w values(?,?)', [(1, 'x'), (2, 'y')])
        c.executemany('insert into noid values(?,?)', [(None, 1), (3, b'blob'), (4.25, 'z')])
        c.execute('insert into "tab--le" values(1,2)')
        c.execute('insert into child(x) values(1)')
        if _fts5():
            c.execute('create virtual table ft using fts5(body)')
            c.execute("insert into ft values('hello world')")
        c.execute('analyze')
        c.commit()
    return path


def snapshot(path):
    """Every user table: schema text and (storage class, exact value) rows."""
    out = {}
    with closing(sqlite3.connect(path)) as c:
        c.text_factory = bytes
        for name, kind, sql in c.execute(
                "select name,type,sql from sqlite_schema where name not like 'sqlite_%' and sql is not null order by name"):
            out[('schema', bytes(name))] = (kind, sql)
        for (name,) in list(c.execute("select name from sqlite_schema where type='table' and sql is not null")):
            n = name.decode()
            cols = [r[1] for r in c.execute(f'pragma table_info("{n.replace(chr(34), chr(34) * 2)}")')]
            if not cols:
                continue
            sel = ','.join(f'typeof("{x.decode().replace(chr(34), chr(34) * 2)}"),'
                           f'quote("{x.decode().replace(chr(34), chr(34) * 2)}"),'
                           f'case when typeof("{x.decode().replace(chr(34), chr(34) * 2)}")=\'real\' '
                           f'then hex(cast("{x.decode().replace(chr(34), chr(34) * 2)}" as blob)) end'
                           for x in cols)
            rows = sorted(map(repr, c.execute(f'select {sel} from "{n.replace(chr(34), chr(34) * 2)}"').fetchall()))
            out[('rows', name)] = rows
    return out


def replay(script, target):
    with closing(sqlite3.connect(target, isolation_level=None)) as c:
        c.executescript(script)


@pytest.fixture
def fixture_db(tmp_path):
    return build_fixture(str(tmp_path / 'f.db'))


def dump(path, **kw):
    return native_dump.dump_database(path, **kw)['script']


def split_statements(script):
    out, buf = [], ''
    for line in script.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            out.append(buf.strip())
            buf = ''
    return out


# G1, G4
def test_replay_fidelity(fixture_db, tmp_path):
    script = dump(fixture_db)
    target = str(tmp_path / 'r.db')
    replay(script, target)
    a, b = snapshot(fixture_db), snapshot(target)
    # sqlite_sequence and stat tables compare through the same rows view
    assert a.keys() == b.keys()
    for k in a:
        assert a[k] == b[k], k


# G2
def test_numbers_exact(tmp_path):
    p = str(tmp_path / 'n.db')
    values = [0, 1, -1, 2**63 - 1, -2**63, 0.1, 1e300, 5e-324, -0.0, 0.0, 1.7976931348623157e308,
              float('inf'), -float('inf'), 1 / 3, 123456789.123456789]
    with closing(sqlite3.connect(p)) as c:
        c.execute('create table t(id integer primary key, v)')
        c.executemany('insert into t(v) values(?)', [(v,) for v in values])
        c.commit()
    target = str(tmp_path / 'n2.db')
    replay(dump(p), target)
    with closing(sqlite3.connect(target)) as c:
        got = [r[0] for r in c.execute('select v from t order by id')]
    assert [repr(x) for x in got] == [repr(x) for x in values]
    assert [type(x) for x in got] == [type(x) for x in values]


# G3
@pytest.mark.parametrize('raw', [
    b'plain', b"it's", b'a\nb', b'a\rb', b'a\r\nb', b'tab\there', b'\x01\x02\x1f', b'back\\nslash', b'\\r\\n',
    b'x\ny\\nz', 'uni é日'.encode(), b'', b'a\x00b', b'\xff\xfe invalid', b"'; DROP TABLE t; --",
    b'line\n' * 50,
])
def test_text_exact(tmp_path, raw):
    p = str(tmp_path / 't.db')
    with closing(sqlite3.connect(p)) as c:
        c.text_factory = bytes
        c.execute('create table t(v)')
        c.execute('insert into t values(cast(? as text))', (raw,))
        c.commit()
    target = str(tmp_path / 't2.db')
    replay(dump(p), target)
    with closing(sqlite3.connect(target)) as c:
        c.text_factory = bytes
        got, kind = c.execute('select cast(v as blob), typeof(v) from t').fetchone()
    assert (got, kind) == (raw, b'text')


# G5
def _matching_cli():
    # Prefer the CLI the suite provisioned for this interpreter's version
    # (tools/tests/conftest.py sets CDEADMIN_SQLITE_BINARY); the PATH one is
    # usually another release, which made this comparison skip on a host that
    # does have the matching tracked CLI.
    exe = os.environ.get('CDEADMIN_SQLITE_BINARY') or shutil.which('sqlite3')
    if not exe:
        return None
    out = subprocess.run([exe, '--version'], capture_output=True, text=True).stdout.split()
    return exe if out and out[0] == sqlite3.sqlite_version else None


def test_structure_matches_cli(fixture_db):
    exe = _matching_cli()
    if exe is None:
        pytest.skip(f'no sqlite3 CLI of library version {sqlite3.sqlite_version}: not run')
    cli = subprocess.run([exe, '-readonly', '-batch', fixture_db, '.dump'], capture_output=True, text=True).stdout
    mine = dump(fixture_db)

    def shape(script):
        counts, other = {}, []
        script = '\n'.join(l for l in script.splitlines() if not l.startswith('/* WARNING'))
        for st in split_statements(script):
            if st.upper().startswith('INSERT INTO') and 'sqlite_schema' not in st:
                head = st.split(' VALUES', 1)[0].replace('"', '').replace("'", '')
                counts[head] = counts.get(head, 0) + 1
            elif st != 'CREATE TABLE IF NOT EXISTS sqlite_sequence(name,seq);':
                # written by SQLite 3.51+ shells only; a 3.45 CLI does not write it
                other.append(st)
        return other, counts
    cli_other, cli_counts = shape(cli)
    my_other, my_counts = shape(mine)
    # index, trigger and view order is by schema rowid in a 3.45 shell and by type in 3.53; compare as sets

    def split(statements):
        objects = [x for x in statements if x.upper().startswith(('CREATE INDEX', 'CREATE TRIGGER', 'CREATE VIEW'))]
        return [x for x in statements if x not in objects], sorted(objects)
    assert split(my_other) == split(cli_other)
    assert my_counts == cli_counts


# G6
def test_options(fixture_db):
    base = dump(fixture_db)
    assert base.startswith('PRAGMA foreign_keys=OFF;\nBEGIN TRANSACTION;\n')
    assert base.rstrip().endswith('COMMIT;')
    assert 'sqlite_sequence' in base and 'ANALYZE sqlite_schema;' in base
    data = dump(fixture_db, data_only=True)
    assert 'BEGIN' not in data and 'COMMIT' not in data and 'CREATE' not in data and 'ANALYZE' not in data
    assert 'INSERT INTO "w"' in data
    nosys = dump(fixture_db, exclude_system=True)
    assert 'sqlite_sequence' not in nosys and 'sqlite_stat' not in nosys and 'ANALYZE' not in nosys
    one = dump(fixture_db, tables=['w'])
    assert 'CREATE TABLE w(' in one and 'CREATE TABLE noid' not in one
    assert 'INSERT INTO "w"' in one and 'INSERT INTO "noid"' not in one and 'INSERT INTO "select"' not in one
    if _fts5():
        fts = dump(fixture_db, tables=['ft'])
        assert "'ft_content'" in fts and 'INSERT INTO "ft_content"' in fts
        assert 'INSERT INTO "w"' not in fts
    assert 'INSERT INTO "w"' in dump(fixture_db, tables=['W'])  # case-insensitive match


# G7
def test_special_objects(fixture_db):
    s = dump(fixture_db)
    assert 'CREATE TABLE IF NOT EXISTS "select"' in s
    assert 'CREATE TABLE w(a int, b text, primary key(a,b)) without rowid;' in s
    assert 'INSERT INTO "select" VALUES' in s
    assert 'DELETE FROM sqlite_sequence;' in s and 'INSERT INTO "sqlite_sequence"' in s
    assert s.index('CREATE VIEW v') < s.index('CREATE TRIGGER t1') < s.index('CREATE INDEX i1')
    stmts = split_statements(s)
    child_ins = [x for x in stmts if x.startswith('INSERT INTO "child"')]
    assert child_ins == ['INSERT INTO "child" VALUES(1);']  # generated column not inserted
    assert s.count('PRAGMA writable_schema=ON;') <= 1
    if _fts5():
        assert "INSERT INTO sqlite_schema(type,name,tbl_name,rootpage,sql)VALUES('table','ft','ft',0," in s
    assert s.rstrip().endswith('PRAGMA writable_schema=OFF;\nCOMMIT;') or 'writable_schema' not in s


# G8
def test_source_unchanged(fixture_db):
    before = hashlib.sha256(Path(fixture_db).read_bytes()).hexdigest()
    mtime = os.stat(fixture_db).st_mtime_ns
    dump(fixture_db)
    assert hashlib.sha256(Path(fixture_db).read_bytes()).hexdigest() == before
    assert os.stat(fixture_db).st_mtime_ns == mtime
    assert not [f for f in os.listdir(os.path.dirname(fixture_db)) if f.endswith(('-wal', '-shm', '-journal'))]
    os.chmod(fixture_db, 0o444)
    try:
        assert dump(fixture_db)
    finally:
        os.chmod(fixture_db, 0o644)


# G9
def test_single_snapshot(tmp_path):
    p = str(tmp_path / 's.db')
    with closing(sqlite3.connect(p)) as c:
        c.execute('pragma journal_mode=wal')
        c.execute('create table a(x)')
        c.execute('create table b(x)')
        c.executemany('insert into a values(?)', [(i,) for i in range(1000)])
        c.executemany('insert into b values(?)', [(i,) for i in range(1000)])
        c.commit()
    writer = sqlite3.connect(p, isolation_level=None)

    def hook(table):
        if table == 'a':  # between the two tables
            writer.execute("insert into b values(99999)")
    result = native_dump.dump_database(p, _after_table=hook)
    writer.close()
    assert result['script'].count('INSERT INTO "b" VALUES(99999)') == 0
    assert result['script'].count('INSERT INTO "b"') == 1000


# G10
def test_budget(fixture_db):
    with pytest.raises(native_dump.DumpBudgetExceeded):
        native_dump.dump_database(fixture_db, max_bytes=200)


# G11
def test_no_external_process(fixture_db, monkeypatch):
    def refuse(*a, **k):
        raise AssertionError('external process started')
    monkeypatch.setattr(subprocess, 'Popen', refuse)
    monkeypatch.setattr(subprocess, 'run', refuse)
    monkeypatch.setattr(os, 'system', refuse)
    assert dump(fixture_db)


# G12
def test_export_contract(fixture_db, tmp_path, monkeypatch):
    def refuse(*a, **k):
        raise AssertionError('external process started')
    monkeypatch.setattr(subprocess, 'Popen', refuse)
    route = {'database': fixture_db, 'filesystem_root': str(tmp_path)}
    art = tmp_path / 'out' / 'dump.sql'
    result = sql_dump.export_sql_dump(route, {}, artifact_path=art)
    for key in ('format', 'byte_length', 'sha256', 'fidelity', 'warnings', 'script_preview', 'artifact_saved', 'engine'):
        assert key in result, key
    assert result['format'] == 'scratchrobin.sqlite.sql-dump@1'
    assert result['engine']['kind'] == 'native' and result['engine']['library_version'] == sqlite3.sqlite_version
    assert art.is_file() and (art.stat().st_mode & 0o777) == 0o600
    assert hashlib.sha256(art.read_bytes()).hexdigest() == result['sha256']
    target = tmp_path / 'imp.db'
    sqlite3.connect(target).close()
    out = sql_dump.apply_sql_script_import({'database': str(target), 'filesystem_root': str(tmp_path)},
                                           art.read_text(encoding='utf-8'))
    assert out['state'] == 'committed' and out['rediscovery_verified']
    assert snapshot(str(target)).keys() == snapshot(fixture_db).keys()


def test_empty_database(tmp_path):
    p = str(tmp_path / 'e.db')
    sqlite3.connect(p).close()
    assert dump(p) == 'PRAGMA foreign_keys=OFF;\nBEGIN TRANSACTION;\nCOMMIT;\n'
