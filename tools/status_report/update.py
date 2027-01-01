##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""One command that brings the report up to date: run the linked tests, keep their outcomes, check every record against the code, keep today's figures, and write the pages and the website resources.

It never raises a state. What it cannot decide it lists: code that changed since it was read, buttons with no record, screens that were seen before the code changed.
Those are read again by an audit, by the rules in docs/STATUS_REPORT.md section 9."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import covered
import gates
import history
import pages
import status_report as sr

SNAPSHOTS = sr.HERE / 'results' / 'snapshots.json'
AT_ONCE = 10


def linked(modules: list[str]) -> tuple[list[str], list[str]]:
    files = sorted({t.partition('::')[0] for m in modules for r in sr.recorded(m) for i in sr.items_of(r) for t in i.get('tests', [])})
    return [f for f in files if f.startswith(sr.JS_TESTS)], [f for f in files if f.startswith(sr.PY_TESTS)]


def run_tests(modules: list[str], work: Path) -> tuple[list[Path], list[Path]]:
    """The test files the records name, in parts that run at the same time. A part that dies leaves no file, and its tests count as not run."""
    screen, host = linked(modules)
    work.mkdir(parents=True, exist_ok=True)
    (work / 'tmp').mkdir(exist_ok=True)
    took: dict[str, float] = {}
    for old in work.glob('py-*.xml'):
        took[old.stem.removeprefix('py-')] = sum(float(c.get('time') or 0) for c in ET.parse(old).getroot().iter('testcase'))
        old.unlink()
    (work / 'jest.json').unlink(missing_ok=True)
    env = {**os.environ, 'TMPDIR': str(work / 'tmp'), 'PYTHONPATH': 'web', 'PYTHONDONTWRITEBYTECODE': '1'}
    found = subprocess.run([sys.executable, 'tools/development/firebird_runtime.py', '--env'], cwd=sr.ROOT, capture_output=True, text=True, check=False)
    env.update(dict(re.findall(r"^export (\w+)=['\"]?(.*?)['\"]?$", found.stdout, re.M)))
    jobs = {'jest': (['node_modules/.bin/jest', '--maxWorkers=4', '--cacheDirectory=%s' % (work / 'jest-cache'), '--json', '--outputFile=%s' % (work / 'jest.json')] + [f.removeprefix('web/') for f in screen], sr.ROOT / 'web')} if screen else {}
    # The longest file of last time first, so that none is left running alone at the end.
    for file in sorted(host, key=lambda f: -took.get(Path(f).stem, 0)):
        jobs[Path(file).stem] = ([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--junitxml=%s' % (work / ('py-%s.xml' % Path(file).stem)), file], sr.ROOT)

    def one(name: str) -> tuple[str, int]:
        with open(work / ('%s.log' % name), 'w', encoding='utf-8') as log:
            return name, subprocess.run(jobs[name][0], cwd=jobs[name][1], env=env, stdout=log, stderr=subprocess.STDOUT, check=False).returncode
    with ThreadPoolExecutor(AT_ONCE) as pool:
        bad = [name for name, code in pool.map(one, jobs) if code]
    print('Tests: %d screen and %d host files; %s (output in %s)' % (len(screen), len(host), 'not all passed: ' + ', '.join(bad) if bad else 'no failures', work))
    # Many parts at once can make a slow test run out of time. What failed runs once more with nothing beside it, and that outcome counts.
    again = work / 'jest-again.json'
    again.unlink(missing_ok=True)
    if 'jest' in bad and (work / 'jest.json').is_file():
        failed = [s['name'] for s in json.loads((work / 'jest.json').read_text(encoding='utf-8'))['testResults'] if s['status'] == 'failed']
        jobs['jest-again'] = (['node_modules/.bin/jest', '--maxWorkers=2', '--cacheDirectory=%s' % (work / 'jest-cache'), '--json', '--outputFile=%s' % again] + failed, sr.ROOT / 'web')
    still = [name for name in (['jest-again'] if 'jest-again' in jobs else []) + [b for b in bad if b != 'jest'] if one(name)[1]]
    if bad:
        print('Run again alone: %s; still not all passed: %s' % (', '.join(bad), ', '.join(still) or 'none'))
    return [p for p in [work / 'jest.json', again] if p.is_file()], sorted(work.glob('py-*.xml'))


def use_in_browser(modules: list[str], screens: Path, work: Path) -> None:
    """Run the browser script of each module that has one, against the running copy at SR_APP_URL. A script that cannot start leaves the last result as it was."""
    for module in modules:
        if not (sr.HERE / 'browser' / ('%s.mjs' % module)).is_file():
            continue
        made = work / ('browser-%s.json' % module)
        made.unlink(missing_ok=True)
        with open(work / ('browser-%s.log' % module), 'w', encoding='utf-8') as log:
            subprocess.run(['node', '--no-warnings', str(sr.HERE / 'browser/run.mjs'), module, str(made), str(screens)], stdout=log, stderr=subprocess.STDOUT, check=False)
        if made.is_file():
            data = json.loads(made.read_text(encoding='utf-8'))
            kept = sr.HERE / 'results' / 'browser' / made.name.removeprefix('browser-')
            kept.parent.mkdir(exist_ok=True)
            kept.write_text(json.dumps({**data, 'flows': {n: {k: v for k, v in f.items() if k != 'error'} for n, f in data['flows'].items()}}, indent=1) + '\n', encoding='utf-8')
            print('Browser, %s: %d of %d flows work' % (module, sum(f['result'] == 'worked' for f in data['flows'].values()), len(data['flows'])))
        else:
            print('Browser, %s: the script did not finish (see %s)' % (module, work / ('browser-%s.log' % module)))


def photograph_navigators(screens: Path, work: Path) -> None:
    """The navigator of every module, from the same running copy. If the script fails, the last photographs stay."""
    made = work / 'browser-navigators.json'
    made.unlink(missing_ok=True)
    with open(work / 'browser-navigators.log', 'w', encoding='utf-8') as log:
        subprocess.run(['node', '--no-warnings', str(sr.HERE / 'browser/navigators.mjs'), str(made), str(screens)], stdout=log, stderr=subprocess.STDOUT, check=False)
    if made.is_file():
        data = json.loads(made.read_text(encoding='utf-8'))
        (sr.HERE / 'results' / 'browser' / 'navigators.json').write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8')
        print('Navigators: %d photographed%s' % (len(data['photographs']), ''.join('; %s: %s' % gone for gone in data['missing'].items())))
    else:
        print('Navigators: the script did not finish (see %s)' % (work / 'browser-navigators.log'))


def run(modules: list[str], out: Path, screens: Path | None, work: Path, skip_tests: bool) -> int:
    work = Path(work).resolve()
    if sr.ROOT == work or sr.ROOT in work.parents:
        raise SystemExit('Keep the test output outside the repository.')
    work.mkdir(parents=True, exist_ok=True)
    if not skip_tests:
        jest, junit = run_tests(modules, work)
        for module in modules:
            path = sr.HERE / 'results' / ('%s.json' % module)
            path.write_text(json.dumps(sr.collect(module, jest, junit), indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    if os.environ.get('SR_APP_URL') and screens:
        use_in_browser(modules, Path(screens).resolve(), work)
        photograph_navigators(Path(screens).resolve(), work)
    again, errors = [], sr.finding_problems() + sr.id_problems() + covered.problems() + gates.problems()
    for module in modules:
        wrong, notices = sr.problems(module)
        errors += wrong
        again += notices
    (work / 'read-again.txt').write_text('\n'.join(again) + '\n' if again else '', encoding='utf-8')
    for line in errors:
        print('ERROR       ' + line)
    print('To read again: %d (listed in %s)' % (len(again), work / 'read-again.txt'))
    if errors:
        return 1
    judged = [sr.assess(m) for m in modules]
    if [m['id'] for m in sr.settings()['modules']] == modules:
        entries = json.loads(SNAPSHOTS.read_text(encoding='utf-8')) if SNAPSHOTS.is_file() else []
        SNAPSHOTS.write_text(json.dumps(history.keep(entries, history.snapshot(judged, sr.revision())), indent=1) + '\n', encoding='utf-8')
    print(pages.build(modules, out, screens))
    for module in judged:
        print('%s: %d%%, %d of %d do their job, %d seen working' % (module['meta']['title'], module['percent'], module['totals']['working'], module['totals']['accepted'], module['totals']['seen']))
    return 0
