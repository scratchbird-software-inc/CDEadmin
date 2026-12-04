#!/usr/bin/env python3
"""Check the labels and names a manual page uses against the source (a mechanical part of a documentation review).

For each page it collects what the page puts in emphasis or in literal text (``*Label*``, ``**Label**``, ``literal``) and looks for
each in the application's source, excluding generated bundles, vendored code, translation catalogues and the message template.
A label found there is **present in the source**; it is not proof the page describes the current screen. A label that is not found
may be a word of ordinary emphasis, a label that has been renamed, or a feature that is gone: the report lists them so a person can
tell.

    python3 tools/doc_labels.py [--json] page.rst [page.rst ...]
"""

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE_DIRS = ['web/pgadmin', 'web/setup.py', 'web/config.py', 'tools', 'runtime/src']
SUFFIXES = {'.py', '.js', '.jsx', '.json', '.html', '.ts', '.tsx', '.sh', '.rst'}
SKIP_PARTS = ('generated', 'node_modules', 'static/vendor', '/i18n/', 'translations', 'messages.pot', '/tests/', '/docs/')
LITERAL = re.compile(r'``([^`\n]+)``')
BOLD = re.compile(r'\*\*([^*\n]{3,80})\*\*')
ITALIC = re.compile(r'(?<![*\w])\*([A-Za-z][^*\n]{3,70})\*(?![*\w])')
_STRING = re.compile(r"""(?:'([^'\n]{3,90})'|"([^"\n]{3,90})"|`([^`\n]{3,90})`)""")
_WORD = re.compile(r'[A-Za-z0-9_.-]{3,}')
_corpus = None


def _norm(text):
    return re.sub(r'\s+', ' ', text.strip().strip('.…:;,').strip()).lower()


def corpus():
    """(quoted strings, words) found in the tracked source, normalised to lower case."""
    global _corpus
    if _corpus is None:
        import subprocess
        listing = subprocess.run(['git', 'ls-files'] + SOURCE_DIRS, cwd=ROOT, capture_output=True, text=True).stdout.split('\n')
        strings, words = set(), set()
        everything = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split('\n')
        words.update(n.rsplit('/', 1)[-1].lower() for n in everything if n)        # a file named by its own name exists
        for name in listing:
            path = ROOT / name
            if not name or path.suffix not in SUFFIXES or any(skip in '/' + name for skip in SKIP_PARTS) or not path.is_file():
                continue
            try:
                text = path.read_text(errors='replace')
            except OSError:
                continue
            for match in _STRING.findall(text):
                strings.add(_norm(next(x for x in match if x)))
            words.update(w.lower() for w in _WORD.findall(text))
        _corpus = (strings, words)
    return _corpus


def labels(text):
    found = set()
    for pattern in (LITERAL, BOLD, ITALIC):
        for raw in pattern.findall(text):
            for piece in re.split(r'\s*(?:>|→|->)\s*', raw):
                piece = piece.strip().strip('.…:;,()').strip()
                if len(piece) < 5 or len(piece) > 60 or re.fullmatch(r'[\d\W_]+', piece) or '\n' in piece:
                    continue
                if re.search(r'[/\\=<>{}\[\]|]', piece) and ' ' not in piece:
                    continue                  # a path, a command or code, not a label
                found.add(piece)
    return sorted(found)


def scan(path):
    text = pathlib.Path(path).read_text(errors='replace')
    names = labels(text)
    strings, words = corpus()
    missing = [name for name in names
               if _norm(name) not in strings and not (' ' not in name and name.lower() in words)]
    return {'page': str(path), 'labels': len(names), 'found': len(names) - len(missing), 'missing': missing}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('pages', nargs='+')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    results = [scan(page) for page in args.pages]
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for item in results:
            print('%3d/%3d found  %s%s' % (item['found'], item['labels'], item['page'],
                                           '  missing: ' + '; '.join(item['missing'][:6]) if item['missing'] else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
