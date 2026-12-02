#!/usr/bin/env python3
"""Writes the generator's capability table into docs/en_US/sql_builder.rst
from the engines' ui_descriptors (docs/ANALYTICS_MODULE.md SQ-24), so the
page cannot disagree with what each engine was run to support.

    python tools/generate_sql_builder_docs.py          rewrite the table
    python tools/generate_sql_builder_docs.py --check  fail if it is stale
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'web'))
from pgadmin.cdeadmin.sdk.sql_builder import OPTIONS  # noqa: E402

PAGE = ROOT / 'docs/en_US/sql_builder.rst'
ENGINES = (('sqlite', 'SQLite'), ('duckdb', 'DuckDB'), ('mysql', 'MySQL'),
           ('mariadb', 'MariaDB'), ('postgresql', 'PostgreSQL'),
           ('firebird', 'Firebird'))
BEGIN = '.. begin generated capability table'
END = '.. end generated capability table'


def table():
    declared = {}
    for engine, _name in ENGINES:
        path = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors' / engine / \
            'capabilities.json'
        declared[engine] = json.loads(path.read_text())['sql_builder']
    rows = [['Option', *[name for _e, name in ENGINES]]]
    for option, label in OPTIONS:
        row = [label]
        for engine, _name in ENGINES:
            entry = declared[engine]['options'][option]
            if not entry['available']:
                row.append('no')
            elif entry.get('version'):
                row.append('from ' + entry['version']['minimum'])
            else:
                row.append('yes')
        rows.append(row)
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    rule = '  '.join('=' * w for w in widths)
    lines = [rule, '  '.join(c.ljust(w) for c, w in zip(rows[0], widths)),
             rule]
    lines += ['  '.join(c.ljust(w) for c, w in zip(r, widths))
              for r in rows[1:]]
    lines.append(rule)
    return '\n'.join(lines)


def block():
    verified = []
    for engine, name in ENGINES:
        path = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors' / engine / \
            'capabilities.json'
        text = json.loads(path.read_text())['sql_builder']['verified']
        verified.append(f'* {name}: {text.split(" Earlier runs:")[0]}')
    return '\n'.join([BEGIN, '', table(), '', *verified, '', END])


def main(argv):
    page = PAGE.read_text()
    start, end = page.index(BEGIN), page.index(END) + len(END)
    new = page[:start] + block() + page[end:]
    if '--check' in argv:
        if new != page:
            print('docs/en_US/sql_builder.rst is out of date: run '
                  'tools/generate_sql_builder_docs.py')
            return 1
        print('sql_builder.rst capability table is up to date')
        return 0
    PAGE.write_text(new)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
