"""Studio asks no other website for a picture of its user, and the GPL package that did so stays out (release gate, condition 19)."""
import ast
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_package_is_not_required_and_nothing_imports_it():
    assert 'gravatar' not in (ROOT / 'requirements.txt').read_text(encoding='utf-8').lower()
    names = subprocess.run(['git', 'ls-files', '-z', 'web/*.py'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split('\0')
    for name in filter(None, names):
        path = ROOT / name
        text = path.read_text(encoding='utf-8') if path.is_file() else ''
        if 'gravatar' in text.lower():
            used = {a.name for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(ast.parse(text)) if isinstance(n, ast.ImportFrom)}
            assert 'libgravatar' not in used, name


def test_the_page_gets_no_address_of_a_picture():
    """The template that describes the signed-in person, and the menu that shows them, know no picture."""
    template = (ROOT / 'web/pgadmin/browser/templates/browser/js/utils.js').read_text(encoding='utf-8')
    info = re.search(r'userMenuInfo: \{(.*?)menus:', template, re.S)[1]
    assert re.findall(r'^\s*(\w+):', info, re.M) == ['username', 'auth_source']
    menu = (ROOT / 'web/pgadmin/static/js/AppMenuBar.jsx').read_text(encoding='utf-8')
    assert '<img' not in menu and '<AccountCircleRoundedIcon />' in menu
