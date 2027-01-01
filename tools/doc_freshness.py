#!/usr/bin/env python3
"""Write docs/DOCUMENTATION_STATUS.md: how old every document is.

For each document the report shows the date of its last change in Git, how many
days that is before the report date, and whether the page carries a review
mark ("Documentation last reviewed: <date>" or "Last reviewed: <date>").  A
page with no mark has not been checked against the release being prepared.

Run from the repository root:  python3 tools/doc_freshness.py [--today YYYY-MM-DD]
"""

import argparse
import datetime
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'docs' / 'DOCUMENTATION_STATUS.md'
GROUPS = [
    ('Start here', ['README.md', 'CONTRIBUTING.md', 'SECURITY.md']),
    ('Wiki', ['wiki/*.md']),
    ('Website', ['website/*.html']),
    ('Guides and specifications (docs/)', ['docs/*.md', 'docs/visual-specification/*.md', 'docs/how-to/*']),
    ('Manual pages (docs/en_US/)', ['docs/en_US/*.rst']),
]
MARK = re.compile(
    r'(?:documentation last reviewed|last reviewed|reviewed)[^0-9A-Za-z]{0,6}'
    r'(\d{1,2} [A-Z][a-z]+ \d{4}|\d{4}-\d{2}-\d{2})', re.I)
MONTHS = {m: i for i, m in enumerate(
    ['january', 'february', 'march', 'april', 'may', 'june', 'july',
     'august', 'september', 'october', 'november', 'december'], 1)}


def depth(path):
    """How deep a review mark's own paragraph says the check went: 'unverified', 'program' or 'code'."""
    try:
        text = path.read_text(errors='replace')
    except OSError:
        return 'code'
    match = re.search(r'(?:documentation last reviewed|last reviewed)[^\n]{0,1500}', text[:8000], re.I)
    note = match.group(0) if match else ''
    if re.search(r'\*\*unverified|unverified\*\*|\*\*out of date|out of date for|are not confirmed', note, re.I):
        return 'unverified'
    if 'checked by a program' in note.lower():
        return 'program'
    return 'code'


def parse_date(text):
    text = text.strip()
    if re.match(r'\d{4}-\d{2}-\d{2}$', text):
        return datetime.date.fromisoformat(text)
    day, month, year = text.split()
    return datetime.date(int(year), MONTHS[month.lower()], int(day))


def last_change(path):
    out = subprocess.run(
        ['git', 'log', '-1', '--format=%as', '--', str(path)],
        cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return datetime.date.fromisoformat(out) if out else None


def review_mark(path):
    try:
        text = path.read_text(errors='replace')
    except OSError:
        return None
    found = MARK.search(text[:6000]) or MARK.search(text[-3000:])
    try:
        return parse_date(found.group(1)) if found else None
    except (ValueError, KeyError):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--today', default=datetime.date.today().isoformat())
    today = datetime.date.fromisoformat(parser.parse_args().today)
    rows, seen, kinds = [], set(), {}
    for title, patterns in GROUPS:
        files = []
        for pattern in patterns:
            files += [p for p in sorted(ROOT.glob(pattern)) if p.is_file()]
        for path in files:
            if path in seen or path == OUT:
                continue
            seen.add(path)
            changed = last_change(path.relative_to(ROOT))
            reviewed = review_mark(path)
            rows.append((title, path.relative_to(ROOT).as_posix(), changed, reviewed))
            if not reviewed and re.search(r'do not edit by hand', path.read_text(errors='replace')[:2000], re.I):
                kinds[path.relative_to(ROOT).as_posix()] = 'generated; refresh it with its generator'
            elif title.startswith('Manual') and not reviewed:
                name = path.name
                age = (today - changed).days if changed else 0
                kind = ('pgAdmin release history' if name.startswith('release_notes_')
                        else 'inherited pgAdmin reference' if age > 365
                        else 'ScratchBird Studio specification')
                kinds[path.relative_to(ROOT).as_posix()] = kind
    reviewed_now = sum(1 for r in rows if r[3] and (today - r[3]).days <= 1)
    depths = {'code': [], 'program': [], 'unverified': []}
    for _title, name, _changed, reviewed in rows:
        if reviewed and (today - reviewed).days <= 1:
            depths[depth(ROOT / name)].append(name)
    # Release notes of past versions are a record of what was true then; there is nothing to check them against.
    historical = sum(1 for name, kind in kinds.items() if kind == 'pgAdmin release history')
    generated = sum(1 for name, kind in kinds.items() if kind.startswith('generated'))
    lines = [
        '# Documentation status',
        '',
        f'**Report date: {today:%-d %B %Y}.** Written by `tools/doc_freshness.py`; '
        'run it again to refresh. Alpha 0.4 is in preparation and not released.',
        '',
        'A document is **reviewed** when it carries a line such as '
        '"Documentation last reviewed: 3 December 2026" and its content was '
        'checked against the development build on that date. A document with no '
        'such line has **not been checked for Alpha 0.4**, however recently it '
        'changed. "Days since change" counts from the last Git change to the '
        'report date.',
        '',
        f'* Documents listed: **{len(rows)}**',
        f'* Reviewed on the report date (or the day before): **{reviewed_now}**',
        f'* Release history (a record of past versions, not reviewed): **{historical}**',
        f'* Generated (refreshed by running their generator, not reviewed by hand): **{generated}**',
        f'* Not reviewed for Alpha 0.4: **{len(rows) - reviewed_now - historical - generated}**',
        '',
        'How deep the reviews on the report date went, from what each document\'s own review note says:',
        '',
        f'* **Checked against the code, pins or tooling** (some claims confirmed, the rest stated as not re-run): {len(depths["code"])}',
        f'* **Checked by a program only** (`tools/doc_labels.py`: labels and names are present in the source, not that a screen is as described): {len(depths["program"])}',
        f'* **Reviewed but unverified or out of date** (the note says so; a person must compare the page with the running application): **{len(depths["unverified"])}**',
        '',
    ]
    if depths['unverified']:
        lines += ['## Reviewed but unverified or out of date', '',
                  'The review note of each of these says it was not compared with the interface, or that the page is out of date.', '']
        lines += [f'* `{name}`' for name in sorted(depths['unverified'])]
        lines.append('')
    for title, _ in GROUPS:
        group = [r for r in rows if r[0] == title]
        if not group:
            continue
        group.sort(key=lambda r: (r[2] or datetime.date.min))
        lines += [f'## {title}', '', '| Document | Last changed | Days since change | Last reviewed |',
                  '| :--- | :--- | ---: | :--- |']
        if title.startswith('Manual'):
            counts = {}
            for k in kinds.values():
                counts[k] = counts.get(k, 0) + 1
            lines[-3:-3] = ['Pages not yet reviewed, by kind: ' + '; '.join(
                f'{n} {k}' for k, n in sorted(counts.items())) + '. '
                '"Inherited pgAdmin reference" pages are over a year old and describe '
                'pgAdmin, not ScratchBird Studio; "pgAdmin release history" pages are '
                'kept for provenance and are not counted as unreviewed.', '']
        for _, name, changed, reviewed in group:
            days = (today - changed).days if changed else ''
            kind = kinds.get(name)
            lines.append('| `{}`{} | {} | {} | {} |'.format(
                name, f' *({kind})*' if kind else '', changed or 'not in Git', days,
                f'{reviewed:%-d %b %Y}' if reviewed else '**not reviewed**'))
        lines.append('')
    OUT.write_text('\n'.join(lines))
    print(f'wrote {OUT.relative_to(ROOT)}: {len(rows)} documents, {reviewed_now} reviewed')


if __name__ == '__main__':
    main()
