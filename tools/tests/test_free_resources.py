"""The fonts, icon outlines and drawing tables Studio uses are its own files, not those of the reference copy of the notation tools."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'web')]

import free_resources  # noqa: E402


def test_every_file_is_the_recorded_one_and_has_a_source():
    assert free_resources.problems() == []


def test_each_set_has_its_licence_beside_it():
    for folder in [free_resources.TABLES / 'standard', free_resources.TABLES / 'tabler']:
        assert (folder / 'LICENSE').is_file()
    for _, _, _, _, _, folder, _ in free_resources.FAMILIES:
        assert 'SIL OPEN FONT LICENSE' in (free_resources.FONTS / folder / 'OFL.txt').read_text().upper()


def test_the_program_reads_no_resource_from_the_reference_copy():
    names = subprocess.run(['git', 'ls-files', '--', 'web/pgadmin', 'tools'], cwd=ROOT, check=True, capture_output=True, text=True).stdout.split('\n')
    wanted = re.compile(r"(vendor/ddn/current/|vendor' */ *'ddn' */ *'current' */ *'|DDN */ *')(fonts|reference)\b")
    skip = ('web/pgadmin/static/vendor/', 'web/pgadmin/static/js/generated/', 'tools/tests/')
    found = [n for n in names if n.endswith(('.py', '.js', '.jsx', '.mjs', '.cjs', '.css')) and not n.startswith(skip) and (ROOT / n).is_file()
             and wanted.search((ROOT / n).read_text(errors='replace'))]
    assert found == []


def test_the_browser_draws_with_the_fonts_the_host_measures():
    from pgadmin.cdeadmin.ddn_render import painter
    css = (ROOT / 'web/pgadmin/static/css/pgadmin.css').read_text()
    for _, family, _, _, _, folder, files in free_resources.FAMILIES:
        named = next(v for v in painter.FONT_FAMILIES.values() if family in v).split(',')[0]
        assert '[data-cdeadmin-host-drawing] [font-family^="%s"]' % named in css
        for name, _, _, weight in files:
            assert re.search(r'notation/%s/%s"\)[^}]*font-weight: %s;' % (folder, re.escape(name), weight), css)
