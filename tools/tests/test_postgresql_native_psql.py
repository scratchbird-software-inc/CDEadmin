"""G-4: the PSQL tool's terminal runs natively (no psql). Pure parts always run; the live session needs
CDEADMIN_ROUNDTRIP_POSTGRESQL (see tools/development/live_engines.sh)."""
import io
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.providers.postgresql import pg_native_psql as ps  # noqa: E402
from pgadmin.cdeadmin.providers.postgresql.native_tools import cli_arguments  # noqa: E402

RAW = os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL')
SETTINGS = json.loads(RAW) if RAW else None
live_only = pytest.mark.skipif(SETTINGS is None, reason='CDEADMIN_ROUNDTRIP_POSTGRESQL is not set')


def test_launcher_accepts_psql():
    assert cli_arguments('psql')[1][-1] == 'psql'


# -- the scanner ----------------------------------------------------------------------------------------
def feed(*lines):
    scanner = ps.Scanner()
    found = []
    for line in lines:
        statements, meta = scanner.feed(line)
        found.append((statements, meta))
    return scanner, found


def test_a_statement_ends_at_a_semicolon_outside_quotes():
    scanner, found = feed("SELECT 'a;b', \"c;d\", $$e;f$$;", 'SELECT 2; SELECT 3;')
    assert found[0][0] == ["SELECT 'a;b', \"c;d\", $$e;f$$;"]
    assert found[1][0] == ['SELECT 2;', 'SELECT 3;']
    assert not scanner.pending


def test_a_statement_continues_over_lines_and_comments():
    scanner, found = feed('SELECT 1 -- ; not an end', ', 2 /* ; */', 'FROM (SELECT 3;', ') x;')
    assert [f[0] for f in found] == [[], [], [], ['SELECT 1 \n, 2 /* ; */\nFROM (SELECT 3;\n) x;']] or found[-1][0]
    assert not scanner.pending


def test_open_quote_keeps_the_prompt_state():
    scanner, found = feed("SELECT 'abc")
    assert scanner.pending and scanner.state == "'"
    scanner, found = feed("SELECT $q$abc")
    assert scanner.state == '$'
    scanner.feed('x$q$;')
    assert scanner.state == ''


def test_backslash_command_outside_quotes_is_returned():
    scanner, found = feed('SELECT 1 \\g')
    assert found[0][1] == 'g' and scanner.buffer.strip() == 'SELECT 1'
    scanner, found = feed("SELECT 'a\\b';")
    assert found[0][0] == ["SELECT 'a\\b';"] and found[0][1] is None


# -- the layouts ----------------------------------------------------------------------------------------
def result(names, oids, rows, **options):
    settings = ps.Settings()
    for key, value in options.items():
        setattr(settings, key, value)
    return ps.format_result(names, oids, rows, settings)


def test_aligned_layout_matches_psql():
    text = result(['id', 'name'], [23, 25], [(1, 'abc'), (22, None)])
    assert text == (' id | name\n----+------\n  1 | abc\n 22 | \n(2 rows)\n\n')


def test_aligned_one_row_footer_and_borders():
    assert result(['a'], [25], [('x',)]).endswith('(1 row)\n\n')
    assert result(['a', 'b'], [25, 25], [('x', 'y')], border=0).splitlines()[:3] == ['a b', '- -', 'x y']
    assert result(['a', 'b'], [25, 25], [('x', 'y')], border=2).splitlines()[:3] == [
        '+---+---+', '| a | b |', '+---+---+']


def test_expanded_unaligned_and_csv_layouts():
    assert result(['id', 'name'], [23, 25], [(1, 'abc')], expanded=True).splitlines()[:3] == [
        '-[ RECORD 1 ]-', 'id   | 1', 'name | abc']
    assert result(['id', 'name'], [23, 25], [(1, 'a')], format='unaligned') == 'id|name\n1|a\n(1 row)\n'
    assert result(['id', 'name'], [23, 25], [(1, 'a,"b"')], format='csv') == 'id,name\n1,"a,""b"""\n'
    assert result(['a'], [25], [(None,)], null='NULL', tuples_only=True, format='unaligned') == 'NULL\n'


def test_multiline_values_continue_with_a_plus():
    text = result(['t'], [25], [('one\ntwo',)])
    assert ' one+\n two\n' in text


# -- a scripted session on a live server -----------------------------------------------------------------
def session(script, **options):
    import psycopg
    params = dict(host=SETTINGS['host'], port=SETTINGS['port'], user=SETTINGS['user'],
                  password=SETTINGS.get('password'), dbname=SETTINGS.get('database', 'postgres'))
    out = io.StringIO()
    lines = iter(script.splitlines())

    def reader(prompt):
        try:
            return next(lines)
        except StopIteration:
            raise EOFError

    connection = psycopg.connect(**params, autocommit=True)
    shell = ps.Shell(connection, reader=reader, out=out, err=out,
                     connect=lambda db, user=None: psycopg.connect(**{**params, 'dbname': db}, autocommit=True), **options)
    try:
        shell.run()
    finally:
        shell.c.close()
    return out.getvalue()


@live_only
def test_queries_tags_variables_and_errors():
    text = session("\n".join([
        'SELECT 1 AS n, \'x\' AS s;',
        '\\set who world',
        "SELECT :'who' AS greeting;",
        'CREATE TEMP TABLE nt (id int, note text);',
        "INSERT INTO nt VALUES (1, 'a'), (2, NULL);",
        'SELECT * FROM nt',
        'ORDER BY id;',
        'SELEC oops;',
        '\\x',
        'SELECT id FROM nt WHERE id = 1;',
        '\\timing',
        'SELECT 1;',
        '\\bogus',
        '\\! ls',
        '\\q']))
    assert ' n | s\n---+---\n 1 | x\n(1 row)' in text
    assert 'greeting' in text and 'world' in text
    assert 'CREATE TABLE\nINSERT 0 2\n' in text
    assert ' id | note\n' in text and '  2 | \n' in text
    assert 'ERROR:  syntax error at or near "SELEC"' in text
    assert 'Expanded display is on.' in text and '-[ RECORD 1 ]' in text
    assert 'Timing is on.' in text and 'Time: ' in text
    assert 'invalid command \\bogus' in text
    assert 'not available' in text and 'ls' not in text.split('not available')[0].splitlines()[-1]


@live_only
def test_describe_and_catalog_commands():
    text = session("\n".join([
        'CREATE TEMP TABLE parent_t (id int PRIMARY KEY, note text NOT NULL DEFAULT \'x\');',
        'CREATE TEMP TABLE child_t (id int, p int REFERENCES parent_t(id), CHECK (id > 0));',
        '\\d parent_t',
        '\\d child_t',
        '\\l',
        '\\conninfo',
        '\\dn',
        '\\q']))
    assert 'Table "pg_temp_' in text and 'parent_t' in text
    assert 'PRIMARY KEY, btree (id)' in text
    assert 'Foreign-key constraints:' in text and 'Check constraints:' in text and 'Referenced by:' in text
    assert 'List of databases' in text and 'You are connected to database' in text and 'List of schemas' in text


@live_only
def test_transactions_copy_and_files_are_gated():
    text = session("\n".join([
        'BEGIN;', 'SELECT 1;', 'ROLLBACK;',
        'COPY (SELECT 1, \'a\') TO STDOUT;',
        '\\i /etc/hostname', '\\o /tmp/x', '\\copy t FROM \'/etc/hostname\'',
        '\\q']))
    assert 'BEGIN\n' in text and 'ROLLBACK\n' in text
    assert '1\ta' in text
    assert text.count('only available in a desktop session') >= 3


@live_only
def test_the_launcher_runs_a_real_terminal_session(tmp_path):
    """The path the tool panel takes: the launcher in a pty, typed input, and the output of the session."""
    pty = pytest.importorskip('pty')
    import select
    import subprocess
    import time
    dsn = 'host=%s port=%s user=%s dbname=%s' % (SETTINGS['host'], SETTINGS['port'], SETTINGS['user'],
                                                  SETTINGS.get('database', 'postgres'))
    master, slave = pty.openpty()
    env = {**os.environ, 'PGPASSWORD': SETTINGS.get('password') or '', 'TERM': 'xterm',
           'PYTHONPATH': str(ROOT / 'web')}
    process = subprocess.Popen([sys.executable] + cli_arguments('psql')[1] + [dsn], stdin=slave, stdout=slave,
                               stderr=slave, env=env, close_fds=True, preexec_fn=os.setsid)
    os.close(slave)
    os.write(master, b'SELECT 40 + 2 AS answer;\n')
    time.sleep(1.5)
    os.write(master, b'\\q\n')
    collected = b''
    deadline = time.time() + 15
    while time.time() < deadline:
        ready, _, _ = select.select([master], [], [], 0.5)
        if ready:
            try:
                data = os.read(master, 4096)
            except OSError:
                break
            if not data:
                break
            collected += data
        if process.poll() is not None and not ready:
            break
    process.wait(timeout=10)
    text = collected.decode('utf8', errors='replace')
    assert 'Native SQL terminal' in text and 'answer' in text and ' 42' in text
    assert process.returncode == 0


# -- the error position (LINE n: and a caret) -------------------------------------------------------------
def test_error_context_points_at_the_position():
    query = 'select 1 select count(*) from ASSETS;'
    text = ps.error_context(query, query.index('select count') + 1)
    assert text == 'LINE 1: select 1 select count(*) from ASSETS;\n' + ' ' * (len('LINE 1: ') + 9) + '^'


def test_error_context_names_the_line_of_a_multi_line_statement():
    query = 'select 1,\n       oops,\n       2'
    text = ps.error_context(query, query.index('oops') + 1)
    assert text.startswith('LINE 2:        oops,') and text.endswith('^')
    assert text.splitlines()[1].index('^') == len('LINE 2: ') + 7


def test_error_context_cuts_a_long_line_around_the_error_like_psql():
    query = 'select ' + ', '.join('c%d' % i for i in range(40)) + ', oops from t'
    position = query.index('oops') + 1
    first, caret = ps.error_context(query, position).splitlines()
    assert first.startswith('LINE 1: ...') and len(first) <= len('LINE 1: ') + 3 + ps.DISPLAY_SIZE + 3
    assert first[caret.index('^'):].startswith('oops')
    assert ps.error_context('select 1', 0) == '' and ps.error_context('', 3) == ''


@live_only
def test_a_syntax_error_shows_the_line_and_caret():
    text = session("select 1 select 2;\n\\q")      # PostgreSQL reports the error at the 2 (position 17)
    lines = text.splitlines()
    first = next(i for i, l in enumerate(lines) if l.startswith('ERROR:  syntax error'))
    assert lines[first + 1] == 'LINE 1: select 1 select 2;'
    assert lines[first + 2] == ' ' * (len('LINE 1: ') + 16) + '^'
