#!/usr/bin/env python3
"""Check what the documents point to: local links, images and repository paths (a mechanical part of a review).

A review (``docs/DOCUMENTATION_STATUS.md``) checks a document's claims against the build. This checks the part a program
can: every relative link, image and include resolves to a file, and every repository path named in backticks
(``web/...``, ``tools/...``, ``docs/...``) exists. It cannot say a description is true; a clean result is not a review.

Run from the repository root:  python3 tools/doc_check.py [--json] [path ...]
Exit status 1 when something does not resolve.
"""

import argparse
import json
import pathlib
import re
import sys
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parent.parent
GROUPS = ['README.md', 'CONTRIBUTING.md', 'SECURITY.md', 'wiki/*.md', 'website/*.html', 'docs/*.md', 'docs/visual-specification/*.md', 'docs/how-to/*.md',
          'docs/en_US/*.rst']
MD_LINK = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
HTML_REF = re.compile(r'(?:href|src)="([^"]+)"')
RST_REF = re.compile(r'^\s*\.\.\s+(?:image|figure|include|literalinclude)::\s+(\S+)', re.M)
RST_DOC = re.compile(r':doc:`(?:[^`<]*<)?([^`>]+)>?`')
RST_LINK = re.compile(r'`[^`<]*<([^>`]+)>`_')
TICKED = re.compile(r'`([^`\n]+)`')
REPO_PATH = re.compile(r'^(?:web|tools|docs|runtime|website|wiki|pkg)/[A-Za-z0-9_./\-]+$')
SKIP_SCHEMES = ('http://', 'https://', 'mailto:', 'tel:', 'data:', 'javascript:', '#')
CODE_FENCE = re.compile(r'^(```|~~~).*?^\1', re.M | re.S)
# Paths a document names on purpose although they are not in the tree (generated, per-machine or future).
GENERATED = ('web/pgadmin/static/js/generated/', 'temp-workarea/', '.devstate/', 'web/node_modules/', 'runtime/node_modules/',
             # made or installed on each machine, or named as planned
             'web/config_local.py', 'web/pgadmin/_frozen_manifest.py', 'runtime/cockroach_tools/', 'runtime/yugabyte_tools/',
             'runtime/vitess_tools/', 'runtime/tidb_tools/', 'runtime/bin/', 'runtime/fdb.cluster',
             # other projects' files that a document cites
             'pkg/pgsql/', 'pkg/database/', 'pkg/server/', 'docs/DDN/',
             # named on purpose: planned, or quoted as out of date in the findings log and the page that says so
             'tools/tests/fixtures/bi_interchange/', 'tools/dependency_patches/ddn-spatial-inspection.patch',
             'tools/check-analytics-parity')


def documents(paths):
    if paths:
        return [ROOT / p for p in paths]
    found = []
    for pattern in GROUPS:
        found.extend(sorted(ROOT.glob(pattern)))
    return found


def check(path):
    text = path.read_text(errors='replace')
    problems = []
    base = path.parent
    refs = []
    if path.suffix == '.md':
        refs += [(m, 'link') for m in MD_LINK.findall(CODE_FENCE.sub('', text))]
    elif path.suffix == '.html':
        refs += [(m, 'link') for m in HTML_REF.findall(text)]
    elif path.suffix == '.rst':
        refs += [(m, 'include') for m in RST_REF.findall(text)]
        refs += [(m.strip() + '.rst', 'doc') for m in RST_DOC.findall(text)]
        refs += [(m, 'link') for m in RST_LINK.findall(text) if not m.startswith(SKIP_SCHEMES)]
    for ref, kind in refs:
        if ref.startswith(SKIP_SCHEMES) or ref.startswith('/') and path.suffix != '.html':
            continue
        target = unquote(ref.split('#')[0].split('?')[0])
        if not target:
            continue
        resolved = (ROOT / target.lstrip('/')) if target.startswith('/') else (base / target)
        if kind == 'doc' and not resolved.exists():
            resolved = (ROOT / 'docs' / 'en_US' / target)
        if path.parent.name == 'wiki' and not resolved.exists():
            resolved = base / (target + '.md')          # a GitHub wiki links to a page by its name, without .md
        if not resolved.exists() and not any(g in target for g in GENERATED):
            problems.append({'kind': kind, 'ref': ref})
    scan = CODE_FENCE.sub('', text) if path.suffix == '.md' else text
    for literal in TICKED.findall(scan):
        # a command such as ``python tools/gate.py --route X`` names a path in a later word
        for token in literal.split():
            token = token.split('::')[0].strip('"\'').rstrip('.,:;')
            token = re.sub(r':\d+(?:-\d+)?$', '', token)
            if (not REPO_PATH.match(token) or '*' in token or any(g in token for g in GENERATED)
                    or token.rsplit('/', 1)[-1].isdigit()):
                continue
            if not (ROOT / token).exists():
                problems.append({'kind': 'path', 'ref': token})
    seen, unique = set(), []
    for item in problems:
        key = (item['kind'], item['ref'])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('paths', nargs='*')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    report = {}
    for path in documents(args.paths):
        problems = check(path)
        if problems:
            report[str(path.relative_to(ROOT))] = problems
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        for name, problems in report.items():
            print(name)
            for item in problems:
                print('  %-8s %s' % (item['kind'], item['ref']))
        total = sum(len(p) for p in report.values())
        print('%d unresolved reference%s in %d document%s' % (total, '' if total == 1 else 's', len(report),
                                                              '' if len(report) == 1 else 's'))
    return 1 if report else 0


if __name__ == '__main__':
    sys.exit(main())
