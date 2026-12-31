##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the report covers. The percentages say how far the judged work is; this says whether everything in the program was looked at. ``coverage.json`` sorts every application the program can open and
every file of its code: to the work areas that judge it, to shared or older code, or to "not audited". A new application, or a file in a place that no rule names, fails the check.
A new file in a folder that has a rule passes, so ``uncited`` counts the files that no record names as evidence and lists the screens among them."""

from __future__ import annotations

import json
import re
import subprocess
from functools import lru_cache

import status_report as sr

SHELL = 'web/pgadmin/static/js/cdeadmin_ui/shell/ProjectShell.jsx'
SCREENS = 'web/pgadmin/static/js/BrowserComponent.jsx'
SCREEN = re.compile(r'(Surface|Workspace|Dialogs?|Panel|Page|Navigator|Designer)\.jsx$')
_SKIP = ('/vendor/', '/generated/', '/tests/', '/migrations/', '/translations/')


@lru_cache(maxsize=1)
def rules() -> dict:
    return json.loads((sr.HERE / 'coverage.json').read_text(encoding='utf-8'))


def applications() -> list[str]:
    """The applications in the launcher's own list, and the module pages it can open."""
    shell, screens = sr._source(SHELL) or '', sr._source(SCREENS) or ''
    found = re.findall(r"^    id: '([a-z-]+)',$", shell.partition('CATALOG_APPLICATIONS = ')[2] or shell[:shell.find('useState(')], re.M)
    modules = re.findall(r"\{slug: '(\w+)', moduleId:", screens)
    if len(found) < 10 or len(modules) < 5:
        raise sr.RecordError('The list of applications has moved (%s, %s).' % (SHELL, SCREENS))
    return found + modules


@lru_cache(maxsize=1)
def files() -> list[str]:
    """The program's own code, new files that are not in Git yet included."""
    named = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', 'web/pgadmin', 'runtime/src'], cwd=sr.ROOT, capture_output=True, text=True, check=True).stdout.split('\n')
    return [f for f in dict.fromkeys(named) if (f.endswith(('.jsx', '.tsx', '.py')) or (f.endswith('.js') and ('/static/' in f or f.startswith('runtime/')))) and not any(x in f for x in _SKIP) and not f.endswith('__init__.py')]


@lru_cache(maxsize=None)
def _pattern(glob: str) -> re.Pattern:
    return re.compile(''.join('.*' if x == '**' else '[^/]*' if x == '*' else re.escape(x) for x in re.split(r'(\*\*|\*)', glob)) + '$')


@lru_cache(maxsize=1)
def sorted_files() -> tuple[dict[int, list[str]], list[str]]:
    """``({rule: files}, files that no rule names)``. The first rule that fits counts."""
    out: dict[int, list[str]] = {}
    left = []
    for file in files():
        at = next((n for n, rule in enumerate(rules()['files']) if any(_pattern(g).match(file) for g in rule['paths'])), None)
        if at is None:
            left.append(file)
        else:
            out.setdefault(at, []).append(file)
    return out, left


def problems() -> list[str]:
    known = {'%s/%s' % (m['id'], a['id']) for m in sr.settings()['modules'] for a in sr.load_areas(m['id'])}
    table, (found, left) = rules(), sorted_files()
    errors = ['coverage: no rule says what %s belongs to' % f for f in left[:20]] + (['coverage: and %d more files' % (len(left) - 20)] if len(left) > 20 else [])
    listed, there = table['applications'], applications()
    errors += ['coverage: the program can open "%s", and coverage.json does not name it' % a for a in there if a not in listed]
    errors += ['coverage: coverage.json names "%s", and the program has no such application' % a for a in listed if a not in there]
    errors += ['coverage: the rule "%s" fits no file' % rule['what'] for n, rule in enumerate(table['files']) if n not in found]
    for name, target in [(r['what'], r.get('areas') or r['kind']) for r in table['files']] + list(listed.items()):
        for one in target if isinstance(target, list) else [target]:
            if one not in (known if isinstance(target, list) else table['kinds']):
                errors.append('coverage: "%s" points at "%s", which does not exist' % (name, one))
    return errors


@lru_cache(maxsize=1)
def uncited() -> tuple[dict[int, int], list[str]]:
    """``({rule: files no record names as evidence}, the screens among them)``, for the rules that point at a judged work area. Such a file may be a part of a screen that was read, or a screen that was missed."""
    cited = {e['file'] for m in sr.settings()['modules'] for r in sr.recorded(m['id']) for i in sr.items_of(r) for e in i.get('evidence', [])}
    counts, screens = {}, []
    for n, held in sorted_files()[0].items():
        if 'areas' in rules()['files'][n]:
            left = [f for f in held if f not in cited]
            counts[n] = len(left)
            screens += [f for f in left if f.endswith('.jsx') and ('/Dialogs/' in f or SCREEN.search(f))]
    return counts, sorted(screens)


def totals() -> dict:
    """How many files go where."""
    out = {'judged': 0, **{kind: 0 for kind in rules()['kinds']}}
    for n, held in sorted_files()[0].items():
        rule = rules()['files'][n]
        out['judged' if 'areas' in rule else rule['kind']] += len(held)
    return out
