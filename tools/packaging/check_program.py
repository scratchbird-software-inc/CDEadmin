##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Checks a stand-alone program on the computer that made it:    check_program.py FOLDER WORK

It starts the program with an empty home folder and nearly no environment, records every file it opens, loads the first page and its scripts, runs a script through it as
Studio's helpers do, stops it, starts it again, and looks for things that must not be given out. A computer without Python is still a separate test."""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SYSTEM = ('/lib', '/lib64', '/usr/lib', '/usr/share', '/etc', '/proc', '/sys', '/dev', '/tmp', '/run', '/var/cache/fontconfig', '/sbin/ldconfig')      # Python asks ldconfig where a library is
READ = '''import json, sys
from pgadmin.cdeadmin.workspace import sbn_facts as facts
wrong = read = 0
for case in json.load(open(sys.argv[1], encoding='utf-8')):
    given, job = case['input'], getattr(facts, case['job'])
    parts = [given[name] for name in ('baseline', 'draft', 'incoming')] if case['job'] == 'merge' else [given] + [case['engine']] * bool(case['engine'])
    try:
        answer = json.loads(json.dumps(job(*parts)))
        good = not case['refused'] and answer == case['answer']
    except facts.Refused:
        good = case['refused']
    read, wrong = read + 1, wrong + (not good)
print(read, 'files,', wrong, 'wrong')
'''
SQL = '''from pgadmin.cdeadmin.providers.postgresql.sql_tree import parse_sql, write
from pgadmin.cdeadmin.providers.postgresql.language import analyze
import sys
text = "SELECT a + 1 AS b FROM t WHERE (x AND y) IS NULL"
print(write(parse_sql(text)[0]) == text and analyze("SELCT 1", standard_strings="on")["grammar_valid"] is False and "pglast" not in sys.modules)
'''
problems = []


def say(good, text):
    print('%s %s' % ('ok     ' if good else 'PROBLEM', text))
    if not good:
        problems.append(text)


def start(program, home, trace):
    command = (['strace', '-f', '-qq', '-e', 'trace=openat,execve', '-e', 'signal=none', '-o', str(trace)] if trace else []) + [str(program), '--no-browser']
    environment = {'HOME': str(home), 'PATH': '/nowhere', 'LANG': 'C.UTF-8', 'TMPDIR': str(home / 'tmp')}
    if trace:
        command[0] = shutil.which('strace')
    began, lines = time.time(), []
    process = subprocess.Popen(command, env=environment, cwd=home, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    for line in process.stdout:
        lines.append(line)
        if line.startswith('http://'):
            return process, line.strip(), time.time() - began
    raise SystemExit('The program stopped:\n' + ''.join(lines[-30:]))


def stop(process):
    """Ctrl+C in a terminal goes to the whole group. True when nothing of it is left."""
    os.killpg(process.pid, signal.SIGINT)
    for _wait in range(50):
        process.poll()
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(.2)
    os.killpg(process.pid, signal.SIGKILL)
    return False


def page(address):
    """The first page and everything it names. Returns how many files came."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    base = re.match(r'http://[^/]+', address)[0]
    for _wait in range(60):
        try:
            text = opener.open(address, timeout=30).read().decode()
            break
        except urllib.error.URLError as error:
            if isinstance(error, urllib.error.HTTPError):
                return say(False, 'the first page answers %s' % error)
            time.sleep(.5)
    else:
        return say(False, 'the first page does not answer')
    named = sorted(set(re.findall(r'(?:src|href)="(/[^"]+\.(?:js|css|svg|png|ico)[^"]*)"', text)))
    bad = []
    for name in named:
        try:
            opener.open(base + name, timeout=30).read()
        except urllib.error.HTTPError as error:
            bad.append('%s (%d)' % (name, error.code))
    say(bool(named) and not bad, 'the first page and the %d files it names load%s' % (len(named), ': not ' + ', '.join(bad) if bad else ''))
    try:
        urllib.request.urlopen(base + '/browser/', timeout=30).read()
        say(False, 'the program can be used without its key')
    except urllib.error.HTTPError as error:
        say(error.code in (401, 403), 'without the key it answers %d' % error.code)


def main():
    folder, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    shutil.rmtree(work, ignore_errors=True)
    (work / 'home' / 'tmp').mkdir(parents=True)
    place = work / 'somewhere else'
    shutil.copytree(folder, place, symlinks=True)
    program, trace = place / 'studio', work / 'files.txt'

    script = work / 'helper.py'
    script.write_text('import sys, json, sqlite3, ssl; print(json.dumps([sys.argv[1:], sqlite3.sqlite_version]))')
    for form in (['-I', '-B', str(script), 'a'], ['-c', script.read_text(), 'a']):
        out = subprocess.run([str(program), *form], env={'HOME': str(work / 'home')}, capture_output=True, text=True, timeout=60)
        say(out.stdout.strip() == json.dumps([['a'], '3.53.0']), 'runs a helper with %s %s' % (form[0], (out.stdout + out.stderr).strip()[-200:]))

    # Catalogs, designs and a person's edits are read by Studio itself: nothing starts Node, which is not there (PATH is empty).
    cases = ROOT / 'tools/tests/fixtures/sbn_reader_cases.json'
    script.write_text(READ)
    out = subprocess.run([str(program), '-I', '-B', str(script), str(cases)], env={'HOME': str(work / 'home'), 'PATH': '/nowhere', 'TMPDIR': str(work / 'home/tmp')}, capture_output=True, text=True, timeout=120)
    say(out.stdout.strip().endswith('0 wrong'), 'reads catalogs and designs and combines edits, without Node: %s' % (out.stdout + out.stderr).strip()[-300:])

    out = subprocess.run([str(program), '-I', '-B', '-c', SQL], env={'HOME': str(work / 'home'), 'PATH': '/nowhere'}, capture_output=True, text=True, timeout=60)
    say(out.stdout.strip() == 'True', "reads and writes PostgreSQL's SQL %s" % (out.stdout + out.stderr).strip()[-300:])

    for turn in ('first', 'second'):
        process, address, seconds = start(program, work / 'home', trace if turn == 'first' and shutil.which('strace') else None)
        print('        %s start: %.1f s' % (turn, seconds))
        page(address)
        say(stop(process), 'stops and leaves nothing running')
    made = sorted(p.name for p in (work / 'home' / '.cdeadmin').glob('*'))
    say({'cdeadmin.fdb', 'cdeadmin.log'} <= set(made), 'keeps its data in the home folder: %s' % ', '.join(made))

    if trace.exists():
        opened = {m[1] for line in trace.read_text(errors='replace').split('\n') if ' = -1' not in line and (m := re.search(r'(?:openat\([^,]+, |execve\()"(/[^"]+)"', line))}
        outside = sorted(f for f in opened if not f.startswith((str(place), str(work / 'home'))) and not f.startswith(SYSTEM) and os.path.exists(f))
        say(not outside, 'opens %d files, none of this project or of a Python on this computer %s' % (len(opened), outside[:12]))
        python = sorted(f for f in opened if re.search(r'/usr/(lib|share)/python', f))
        say(not python, 'does not use the Python of the system %s' % python[:5])
        libraries = sorted({os.path.basename(f) for f in opened if f.startswith(('/lib', '/usr/lib')) and '.so' in f and os.path.exists(f)})
        print('        libraries it takes from the system: %s' % ', '.join(libraries))

    tools = sorted(str(p.relative_to(folder)) for p in folder.rglob('*') if p.name in ('node', 'node.exe') or p.suffix == '.mjs' or '/static/vendor/ddn' in p.as_posix() or p.name.startswith(('sbn-viewer', 'sbn-verifier', 'sbn-designer', 'sbn-loader')))
    say(not tools, 'holds none of the JavaScript tools of the notation project, and no Node %s' % tools[:5])

    marks = (b'createNativeRuntimeOptions', b'verifyDecodedSources', b'SBN_LOADER')      # names that only those tools use, should they be packed into another file
    packed = sorted(p.name for p in folder.rglob('*.js') if any(mark in p.read_bytes() for mark in marks))
    say(not packed, 'none of them is packed into a screen file %s' % packed[:5])

    private, names, compiled = [str(Path.home()).encode(), b'/SandBox/'], [], 0
    for file in (p for p in folder.rglob('*') if p.is_file() and not p.is_symlink()):
        inside = str(file.relative_to(folder))
        if re.search(r'(^|/)(config_local\.py|tests?/|SYSDBA\.password|.*\.map|\.env|.*\.log)($|/)', inside) and '/static/' not in inside:
            names.append(inside)
        if any(word in file.read_bytes() for word in private):
            if re.search(r'\.so(\.|$)', inside):
                compiled += 1
            else:
                names.append(inside + ' (a path of this computer)')
    say(not names, 'nothing in it that must not be given out %s' % names[:25])
    if compiled:
        print('NOTE    %d compiled files name a folder of this computer. This build is for trying out. One to give away is made on a computer that is not somebody\'s own.' % compiled)
    print('%d problem(s)' % len(problems))
    return bool(problems)


if __name__ == '__main__':
    sys.exit(main())
