#!/usr/bin/env python3
"""The conversion report of the earlier BI content into Analytics jobs, and the inventory of what retirement would remove (docs/ANALYTICS_MODULE.md P7, AD-15).

    python3 tools/analytics_conversion_report.py [--write]        # print, or write docs/ANALYTICS_CONVERSION_REPORT.md

It converts the questions and the dashboard the demonstration seeds and a corpus of richer forms, runs each earlier question and its conversion on the same SQLite data and compares the
rows, and reports what each conversion lost.  The retirement inventory is derived, not written by hand: which modules of the earlier ``bi`` package the Analytics code still imports (they
must be moved before anything is deleted) and which source files mention the earlier application ids.  This tool deletes nothing.  The output is deterministic.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import analytics_conversion_corpus as corp  # noqa: E402
from pgadmin.cdeadmin.bi_jobs.legacy_convert import plan_conversion  # noqa: E402

OUT = ROOT / 'docs/ANALYTICS_CONVERSION_REPORT.md'
PY_BI = ROOT / 'web/pgadmin/cdeadmin/bi'
PY_JOBS = ROOT / 'web/pgadmin/cdeadmin/bi_jobs'
JS = ROOT / 'web/pgadmin/static/js'
LEGACY_IDS = ('bi-designer', 'bi-library')
LEGACY_JS = ('BIDesignerSurface', 'BILibrarySurface', 'BIDesignsNavigator', 'biDesignerModule', 'libraryTib')


def outcome(plan):
    levels = {i['level'] for i in plan['report']}
    if not plan['displays']:
        return 'not converted'
    return 'converted with losses' if 'lost' in levels else 'converted'


def questions_table():
    rows = []
    demo = corp.demo_connection()
    shop = corp.shop_database()
    items = [('seeded', q['title'], q['question'], q['ordered'], demo) for q in corp.seeded_questions()]
    items += [('richer form', label, q, ordered, shop) for label, q, ordered in corp.corpus()]
    for kind, name, question, ordered, connection in items:
        if connection is None:
            rows.append((kind, name, 'not run: the demonstration database is not in this checkout', '', '', ''))
            continue
        plan, expected, _columns, got, equal = corp.compare(connection, name, question, ordered)
        sources = {d['object']['kind'] for d in plan['datasources']}
        notes = '; '.join(sorted({i['message'] for i in plan['report'] if i['level'] in ('lost', 'skipped') and i['kind'] == 'question'})) or '—'
        rows.append((kind, name, outcome(plan), ('query datasource' if sources == {'query'} else 'table datasource') if plan['datasources'] else '—',
                     f'{len(expected)} rows, {"same" if equal else "DIFFERENT"}' if expected is not None else 'not compared', notes))
    return rows


def dashboard_part():
    qs = corp.seeded_questions()
    board = corp.seeded_dashboard(qs)
    questions = [{'design_id': board['ids'][q['key']], 'name': q['title'], 'model': q['question']} for q in qs]
    plan = plan_conversion(questions, [board], corp.CONNECTION)
    converted = plan['dashboards'][0] if plan['dashboards'] else None
    cards = len(converted['cards']) if converted else 0
    notes = sorted({f'{i["name"]}: {i["message"]}' if i['kind'] == 'module' else i['message'] for i in plan['report'] if i['kind'] in ('dashboard', 'module')})
    return board, converted, cards, notes


def bi_imports(path: Path) -> dict[str, set]:
    """``{module of the earlier bi package: names imported from it}`` for one file; ``'*'`` stands for the whole module."""
    tree = ast.parse(path.read_text(encoding='utf-8'))
    found: dict[str, set] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        parts = (node.module or '').split('.')
        if 'bi' not in parts or 'bi_jobs' in parts:
            continue
        after = parts[parts.index('bi') + 1:]
        if after:
            found.setdefault(after[0], set()).update(a.name for a in node.names)
        else:
            for a in node.names:                                                 # ``from ..bi import embed_tokens as tokens``
                found.setdefault(a.name, set()).add('*')
    return found


def python_inventory():
    """What the Analytics code imports from the earlier ``bi`` package, symbol by symbol; every other module of it is a candidate to retire."""
    used: dict[str, set] = {}
    for path in PY_JOBS.rglob('*.py'):
        for module, names in bi_imports(path).items():
            used.setdefault(module, set()).update(names)
    every = sorted(p.stem for p in PY_BI.glob('*.py') if p.stem != '__init__')
    sizes = {m: sum(1 for _ in (PY_BI / f'{m}.py').open(encoding='utf-8')) for m in every}
    return {m: sorted(used[m]) for m in sorted(used) if m in sizes}, [m for m in every if m not in used], sizes


def python_callers() -> dict[str, list]:
    """Python files outside both packages that import from the earlier ``bi`` package, with the modules they import (retirement has to edit each)."""
    out = {}
    for path in sorted((ROOT / 'web/pgadmin').rglob('*.py')):
        rel = str(path.relative_to(ROOT))
        if '/cdeadmin/bi/' in rel or '/cdeadmin/bi_jobs/' in rel or '__pycache__' in rel or '/node_modules/' in rel:
            continue
        try:
            mods = bi_imports(path)
        except SyntaxError:
            continue
        if mods:
            out[rel] = sorted(mods)
    return out


def js_files():
    skip = ('generated', 'node_modules', '/vendor/')
    return [p for p in JS.rglob('*') if p.suffix in ('.js', '.jsx', '.json') and not any(s in str(p) for s in skip)]


def js_inventory():
    ids, consumers = {}, {}
    for path in js_files():
        text = path.read_text(encoding='utf-8', errors='ignore')
        rel = str(path.relative_to(ROOT))
        n = sum(text.count(i) for i in LEGACY_IDS)
        if n:
            ids[rel] = n
        if any(re.search(rf"import[^;]*['\"][^'\"]*{name}['\"]", text) for name in LEGACY_JS) or re.search(r"from ['\"][^'\"]*modules/bi['\"/]", text):
            consumers[rel] = True
    legacy_dir = [str(p.relative_to(ROOT)) for p in (JS / 'cdeadmin_ui/modules/bi').rglob('*') if p.is_file()]
    surfaces = [str(JS / f'cdeadmin_ui/integrations/ddn/{n}.jsx') for n in ('BIDesignerSurface', 'BILibrarySurface', 'BIDesignsNavigator')]
    surfaces = [str(Path(s).relative_to(ROOT)) for s in surfaces if Path(s).exists()]
    return ids, sorted(consumers), sorted(legacy_dir), surfaces


def build() -> str:
    q = questions_table()
    board, converted, cards, board_notes = dashboard_part()
    counts = {}
    for row in q:
        counts[row[2]] = counts.get(row[2], 0) + 1
    same = sum(1 for r in q if r[4].endswith(', same'))
    different = [r[1] for r in q if r[4].endswith('DIFFERENT')]
    used, retire, sizes = python_inventory()
    ids, consumers, legacy_dir, surfaces = js_inventory()
    callers = python_callers()
    L = ['# Conversion of the earlier BI content into Analytics jobs',
         '', '*Generated by `tools/analytics_conversion_report.py`; do not edit by hand. Deletes nothing.*', '',
         'Docs: `docs/ANALYTICS_MODULE.md` P7 and AD-15 (the earlier surfaces are retired after the owner accepts this report). The owner decides: **nothing is retired until this report is accepted.**', '',
         '## 1. What was measured', '',
         '* The six questions and the dashboard the demonstration seeds (`tools/development/seed_bi_samples.py`), run on the demonstration SQLite database.',
         f'* {len(corp.corpus())} richer forms the earlier module could hold (join, filter with a window, several measures, two groupings, in and between filters, sorted and limited rows, distinct values, saved SQL with a CTE), run on a small SQLite database built by the test.',
         '* Each earlier question is run with its own compiler; its conversion is run as a job would run it (a query datasource through the one SQL generator, or a table datasource under the display\'s aggregation); the rows are compared (floats to six places; in any order unless the question sorts).',
         '', '**What this does not show:** it is run on SQLite only (the generator is tested on all six engines separately, but earlier-versus-converted rows were compared on SQLite); the seeded content is small; and no real user\'s content was read. '
         'To see the report for your own content, open **Convert earlier designs** on a job and leave "apply" off: it shows this same report before anything is written.', '',
         '## 2. Result', '', '| Outcome | Questions |', '| --- | --- |'] + [f'| {k} | {v} |' for k, v in sorted(counts.items())] + [
         '', f'Rows compared and the same: **{same} of {len(q)}**.' + (f' Different: {", ".join(different)}.' if different else ''), '',
         '## 3. Each question', '', '| Content | Question | Outcome | Became | Rows compared | Left out or skipped |', '| --- | --- | --- | --- | --- | --- |'] + [
         '| ' + ' | '.join(str(c).replace('|', '/') for c in r) + ' |' for r in q] + [
         '', '## 4. The seeded dashboard', '',
         f'"{board["name"]}" has {len(board["model"].get("cards") or [])} cards (five questions and a text card). Converted: **{"yes" if converted else "no"}**, with {cards} cards.',
         ''] + [f'* {n}' for n in board_notes] + [
         '', '## 5. What is never converted', '',
         '* Alerts, subscriptions and embeds of the earlier module are runtime items, not part of a design. They are not carried over; make them again under **Deliver** (a person switches each on). A converter from a model\'s scheduled report to a subscription is deferred (AN-DLV-14).',
         '* Action buttons of a dashboard and live collector bindings: the snapshot values are kept; the live binding is not (owner decisions 2026-11-10).',
         '* A question parameter becomes a fixed value of its datasource; bind it to a dashboard filter in the editor.',
         '', '## 6. If this is accepted: what retirement would remove', '',
         'Nothing below has been changed. **The earlier `bi` package is not all earlier:** the Analytics delivery, embed, publication and access code reuses some of its modules, so those must be moved to a home of their own before the rest is deleted.', '',
         '### 6.1 Python: `web/pgadmin/cdeadmin/bi/`', '', '**What the Analytics code imports from it, symbol by symbol (move these first; the rest of each module is earlier code):**', '',
         '| Module | Lines | Used by Analytics |', '| --- | --- | --- |'] + [f'| `bi/{m}.py` | {sizes[m]} | ' + ('the whole module' if '*' in names else ', '.join(f'`{n}`' for n in names)) + ' |' for m, names in used.items()] + [
         '', '**Not imported by the Analytics code (candidates to retire):**', ''] + [f'* `bi/{m}.py` ({sizes[m]} lines)' for m in retire] + [
         '', 'Python files outside both packages that import from it (each would need editing, or goes with the module):', ''] + [f'* `{f}`: {", ".join(f"`{m}`" for m in mods)}' for f, mods in callers.items()] + [
         '', '### 6.2 JavaScript', '', f'Earlier surfaces ({len(surfaces)}): ' + ', '.join(f'`{s}`' for s in surfaces) + '.', '',
         f'The earlier module directory `modules/bi/` has {len(legacy_dir)} files; Analytics still imports `modules/bi/markdown.js` (the Markdown reader) from `bi_jobs/MarkdownView.jsx`, which must move first.', '',
         'Files that import the earlier surfaces or `modules/bi/` and would need editing:', ''] + [f'* `{c}`' for c in consumers] + [
         '', f'### 6.3 The earlier application ids (`{"`, `".join(LEGACY_IDS)}`)', '', 'Source files that name them (generated bundles excluded):', ''] + [f'* `{f}` ({n})' for f, n in sorted(ids.items())] + [
         '', '## 7. To decide', '',
         '1. Accept this report (or name the losses you accept) so that retirement can start.',
         '2. Move the shared modules of section 6.1 to a package of their own, before deleting the rest.',
         '3. Whether to keep reading the earlier designs after retirement (a one-time export) or delete the design-store builders once every project is converted.', '']
    return '\n'.join(L)


def main(argv):
    text = build()
    if '--write' in argv:
        OUT.write_text(text, encoding='utf-8')
        print(f'wrote {OUT.relative_to(ROOT)} ({len(text.splitlines())} lines)')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
