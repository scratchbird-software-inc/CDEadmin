"""The website: pages are up to date, links lead somewhere, every language is whole, every theme can be read, and nothing is loaded from elsewhere."""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'website'
_spec = importlib.util.spec_from_file_location('website_build', ROOT / 'tools/website/build.py')
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)
PAGES = sorted([*SITE.glob('*.html'), *SITE.glob('status/*.html')])
CSS = (SITE / 'assets/site.css').read_text(encoding='utf-8')


def themes():
    first = re.search(r':root\{color-scheme:dark;([^}]*)\}', CSS)[1]
    found = {'dark': first, **{m[1]: m[2] for m in re.finditer(r':root\[data-theme=([a-z-]+)\]\{([^}]*)\}', CSS)}}
    return {name: dict(re.findall(r'--([a-z-]+):(#[0-9a-f]+)', body)) for name, body in found.items()}


def contrast(one, two):
    def light(colour):
        colour = colour[1:] if len(colour) > 4 else ''.join(c * 2 for c in colour[1:])
        parts = [int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        parts = [p / 12.92 if p <= .04045 else ((p + .055) / 1.055) ** 2.4 for p in parts]
        return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]
    high, low = sorted((light(one), light(two)), reverse=True)
    return (high + .05) / (low + .05)


def test_the_committed_site_is_what_the_generator_makes():
    done = subprocess.run([sys.executable, str(ROOT / 'tools/website/build.py'), '--check'], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-3000:]


def test_every_theme_of_the_list_has_its_colours():
    assert set(themes()) == set(build.THEMES) - {'system'}


@pytest.mark.parametrize('name', sorted(themes()))
def test_a_theme_can_be_read(name):
    c = themes()[name]
    for on in ('bg', 'surface'):
        for text in ('text', 'muted', 'link', 'amber', 'good'):
            assert contrast(c[text], c[on]) >= 4.5, (name, text, on)
        for shape in ('border-strong', 'focus', 'logo-a', 'logo-b'):
            assert contrast(c[shape], c[on]) >= 3, (name, shape, on)
    for on in ('brand', 'brand-hover'):
        assert contrast(c['on-brand'], c[on]) >= 4.5, (name, on)
    assert contrast(c['text'], c['input']) >= 4.5 and contrast(c['text'], c['selection']) >= 4.5 and contrast(c['muted'], c['input']) >= 4.5


@pytest.mark.parametrize('page', PAGES, ids=lambda p: p.relative_to(SITE).as_posix())
def test_links_and_files_of_a_page_exist(page):
    text = page.read_text(encoding='utf-8')
    for target in {re.sub(r'(?<=.)#.*|\?v=\w+$', '', t) for t in re.findall(r'(?:href|src)="([^"]+)"', text)}:
        if target.startswith(build.BLOB):
            assert (ROOT / target[len(build.BLOB):]).is_file(), target
        elif target.startswith(build.WIKI + '/'):
            assert (ROOT / 'wiki' / (target[len(build.WIKI) + 1:] + '.md')).is_file(), target
        elif target.startswith('#'):
            assert 'id="%s"' % target[1:] in text, target
        elif not target.startswith('https://'):
            assert (page.parent / target).is_file(), target


@pytest.mark.parametrize('page', PAGES, ids=lambda p: p.relative_to(SITE).as_posix())
def test_a_page_loads_nothing_from_elsewhere(page):
    text = page.read_text(encoding='utf-8')
    text = text.replace('<link rel="canonical" href="%s' % build.ADDRESS, '')      # the page's own address, for search engines: nothing is loaded from it
    assert not re.findall(r'(?:src|<link[^>]*href)="(?:https?:)?//', text)
    assert 'http' not in re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)


@pytest.mark.parametrize('code', sorted(build.LANGUAGES))
def test_a_language_is_whole(code):
    _, texts, _ = build.make()
    have = json.loads((ROOT / 'tools/website/languages' / ('%s.json' % code)).read_text(encoding='utf-8'))
    assert set(have) == set(texts.found.values())
    assert not {e: build.wrong(e, t) for e, t in have.items() if build.wrong(e, t)}


def test_only_the_status_report_says_how_far_the_program_is():
    """Other pages would grow old (owner, 1 January 2027)."""
    assert build.REPORT in [to for _name, to in build.MENUS]
    for path in (ROOT / 'tools/website/pages').glob('*.html'):
        text = path.read_text(encoding='utf-8')
        assert not re.search(r'\d ?%|\b\d+ of \d+\b|Works best today|Still thin|\{date\}', text), path.name


def test_a_page_names_the_version_of_its_styles_and_script():
    """A browser that kept the old file would show the new page with it (seen by the owner, 1 January 2027)."""
    for page in PAGES:
        text = page.read_text(encoding='utf-8')
        assert not re.search(r'(?:href|src)="[^":]*\.(?:css|js)"', text), page.name


def test_a_module_page_takes_its_marks_from_the_status_report():
    """Each feature is marked as working, partly working or planned by the build, never by hand (owner, 1 January 2027)."""
    for module, _title in build.MODULES:
        source = (ROOT / 'tools/website/pages' / (module + '.html')).read_text(encoding='utf-8')
        assert source.count('<tr parts="') == source.count('<tr') - 1 > 4, module          # all rows but the heading
        assert 'class="state' not in source, module
        assert (SITE / (module + '.html')).read_text(encoding='utf-8').count('class="state ') == source.count('<tr parts="'), module


def test_a_feature_works_only_when_all_its_accepted_parts_do(monkeypatch):
    def lines(*counts):
        found = [{'title': 'G%d' % n, 'accepted': a, 'working': w, 'partly': p} for n, (a, w, p) in enumerate(counts)]
        monkeypatch.setattr(build, 'report', lambda: {'modules': [{'id': 'some_module', 'areas': [{'id': 'area', 'lines': found}]}]})
    for counts, expected in (([(2, 2, 0), (1, 1, 0)], 'working'), ([(2, 2, 0), (1, 0, 0)], 'partly'), ([(2, 0, 1)], 'partly'), ([(2, 0, 0)], 'planned')):
        lines(*counts)
        assert 'class="state %s" href="status/some-module-area.html"' % expected in build.state('some-module', 'area'), counts
    lines((2, 2, 0), (1, 0, 0))
    assert 'state working' in build.state('some-module', 'area: G0')
    assert 'state planned' in build.state('some-module', '')
    with pytest.raises(SystemExit):
        build.state('some-module', 'area: Gone')


def test_the_status_report_says_only_how_many_security_faults_are_open():
    status = json.loads((SITE / 'status/resources/status.json').read_text(encoding='utf-8'))
    assert set(status['security_faults_open']) == {'open', 'as_of'}
    assert not [f['number'] for f in status['findings'] if f['kind'] == 'security' and f['state'] == 'open']
