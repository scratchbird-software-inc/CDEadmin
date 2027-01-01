"""The notation project's library is kept for comparison only: no file Studio serves may load it (docs/NOTATION_TOOLS.md)."""
import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[2] / 'web'
# An address, an import or a script tag that leads into the folder, or the names the library gives its loader.
LOADS = re.compile(r'vendor/(?:ddn|sbn)\b|\b(?:SBN|DDN)_LOADER\b|sbn-loader|@ddn/standalone[\'"]')
NOTE = re.compile(r'^\s*(?://|\*|/\*|"note")')         # a remark about it loads nothing
SKIPPED = ('static/vendor/', 'static/js/generated/')
HOST_ONLY = {'cdeadmin/workspace/ddn/workspace_admission.mjs'}         # started by node on the host, never served


def loading_lines(name, text):
    return [f'{name}:{number}: {line.strip()[:120]}' for number, line in enumerate(text.splitlines(), 1) if LOADS.search(line) and not NOTE.match(line)]


def test_no_served_file_loads_the_notation_library():
    found, read = [], 0
    for path in sorted((WEB / 'pgadmin').rglob('*')):
        name = path.relative_to(WEB / 'pgadmin').as_posix()
        if path.suffix not in ('.js', '.jsx', '.mjs', '.ts', '.tsx', '.html', '.css', '.py') or name.startswith(SKIPPED) or name in HOST_ONLY or 'node_modules' in name:
            continue
        read += 1
        found += loading_lines(name, path.read_text(encoding='utf-8', errors='replace'))
    for name in ('webpack.config.js', 'webpack.shim.js'):
        found += loading_lines(name, (WEB / name).read_text(encoding='utf-8'))
    assert read > 1000 and found == []


@pytest.mark.parametrize('line,loads', [
    ("import * as x from '../static/vendor/ddn/current/complete/sbn-viewer.js';", True), ("script.src = base + 'vendor/ddn/current/modular/sbn-loader.js';", True),
    ('<script src="/static/vendor/ddn/x.js"></script>', True), ('window.SBN_LOADER.load()', True),
    ('// once in static/vendor/ddn', False), ("import {x} from './integrations/ddn';", False)])
def test_what_counts_as_loading(line, loads):
    assert bool(loading_lines('x.js', line)) is loads
