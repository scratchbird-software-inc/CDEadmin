"""The list of packages by others in the stand-alone program, and the rule that the build stops when it is not followed."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/packaging')]
import packages  # noqa: E402

LISTED = json.loads(packages.LIST.read_text(encoding='utf-8'))


def test_the_list_is_whole_and_holds_nothing_under_the_gpl():
    assert list(LISTED) == sorted(LISTED) and all(len(v) == 2 and all(v) for v in LISTED.values())
    assert packages.check(set(LISTED), LISTED) == sorted(LISTED)


def test_a_package_that_is_not_listed_stops_the_build():
    with pytest.raises(SystemExit, match='newcomer is not in'):
        packages.check(set(LISTED) | {'newcomer'}, LISTED)


def test_a_listed_package_that_is_missing_stops_the_build():
    with pytest.raises(SystemExit, match='flask is in packages.json and did not come along'):
        packages.check(set(LISTED) - {'flask'}, LISTED)


@pytest.mark.parametrize('licence,refused', [('GPL 3', True), ('GNU General Public License v2', True), ('LGPL 3', False), ('MIT', False)])
def test_a_gpl_package_is_refused_even_when_it_is_listed(licence, refused):
    if refused:
        with pytest.raises(SystemExit, match='does not give out'):
            packages.check({'x'}, {'x': [licence, 'test']})
    else:
        assert packages.check({'x'}, {'x': [licence, 'test']}) == ['x']


def test_every_package_brings_its_licence_text():
    assert [n for n in LISTED if not packages.licences([n])] == [], 'put the licence text of these packages in tools/packaging/licences'


def test_cloud_deployment_is_off_in_the_program_and_on_from_the_source():
    assert re.search(r'^ENABLE_CLOUD_DEPLOYMENT = False$', (ROOT / 'tools/packaging/studio_settings.py').read_text(), re.M)
    assert re.search(r'^ENABLE_CLOUD_DEPLOYMENT = True$', (ROOT / 'web/config.py').read_text(), re.M)


def test_the_start_of_studio_does_not_need_the_command_line_tool():
    """web/setup.py needs typer and rich, which are not in the program."""
    start = (ROOT / 'web/pgAdmin4.py').read_text(encoding='utf-8')
    assert not re.search(r'^\s*(import|from) setup\b', start, re.M)
