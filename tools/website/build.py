#!/usr/bin/env python3
"""Make the project website in ``website/`` from ``tools/website/pages`` (English) and ``tools/website/languages``.

    python3 tools/website/build.py                 write the pages and the language files
    python3 tools/website/build.py --check         fail when a file is out of date, or a translation is missing or damaged
    python3 tools/website/build.py --missing fr    print the English texts that a language still needs, as JSON

A tag with a bare ``t`` holds one translatable text; ``t-alt`` and the like mark a translatable attribute. A text is known by its
English words, so changing them makes its translations missing until they are done again. Links are ``<a1>`` in the language files.

``website/status/`` is the status report. tools/status_report writes its pages through ``report_page`` below; this program only renews the frame
around them. No other page states by hand how far the program is: such a statement would grow old. The module pages mark each feature as working,
partly working or planned (owner, 1 January 2027); ``state`` below counts that from the figures of the report, so it is never older than the report.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import struct
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent.parent / 'website'
LANGUAGES = {'cs': 'Čeština', 'de': 'Deutsch', 'es': 'Español', 'fr': 'Français', 'hi': 'हिन्दी', 'id': 'Bahasa Indonesia', 'it': 'Italiano', 'ja': '日本語', 'ko': '한국어', 'pa': 'ਪੰਜਾਬੀ',
             'pl': 'Polski', 'pt-BR': 'Português (Brasil)', 'ru': 'Русский', 'sv': 'Svenska', 'zh-Hans': '简体中文', 'zh-Hant': '繁體中文'}
THEMES = {'system': 'Follow this computer', 'dark': 'Dark', 'light': 'Light', 'midnight': 'Midnight', 'warm': 'Warm', 'forest': 'Forest', 'graphite': 'Graphite',
          'contrast-light': 'High contrast light', 'contrast-dark': 'High contrast dark'}
REPO = 'https://github.com/scratchbird-software-inc/ScratchBird-Studio'
ADDRESS = 'https://scratchbird-software-inc.github.io/ScratchBird-Studio/'      # where the site is published
WIKI = REPO + '/wiki'
BLOB = REPO + '/blob/master/'
NOTATION = 'https://scratchbird-software-inc.github.io/ScratchBird-Notation/'
REPORT = 'status/index.html'
CHECKED = '1 January 2027'          # when a person or an AI last read these pages through
MODULES = [('data-engine-manager', 'Data &amp; Engine Manager'), ('analytics', 'Analytics'), ('data-developer', 'Data Developer'), ('reporting', 'Reporting'), ('design-planning', 'Design &amp; Planning'),
           ('project-manager', 'Project Manager'), ('health-reporter', 'Health Reporter'), ('user-dashboard', 'User Dashboard')]
STATES = {'working': 'Working', 'partly': 'Partly working', 'planned': 'Planned'}
# A menu, or a page that stands in the menu line by itself
MENUS = [('Explore', [('tour.html', 'Pictures'), ('built-from-experience.html', 'Built from experience'), ('modules.html', 'Modules'), *[(m + '.html', t, 'sub') for m, t in MODULES], ('how-it-fits-together.html', 'How it fits together'), ('what-you-could-do.html', 'What you could do with it'), ('engines.html', 'Databases')]),
         ('Learn', [('who-is-it-for.html', 'Who it is for'), ('start.html', 'Getting started'), (WIKI, 'Wiki'), ('faq.html', 'Questions and answers')]),
         ('Status report', REPORT),
         ('Project', [('whats-in-alpha-0-4.html', 'What is in Alpha 0.4'), ('engineering.html', 'How we build it'), (REPO, 'Source code'), ('projects.html', 'Associated projects'), ('license.html', 'Licence')])]
TAG = re.compile(r'<(\w+)((?:\s[^<>]*?)?)\st((?:\s[^<>]*?)?)>(.*?)</\1>', re.S)
ATTRIBUTE = re.compile(r'\st-([a-z-]+)="([^"]*)"')
FIRST = """(()=>{const d=document.documentElement,n=['light','dark','midnight','warm','forest','graphite','contrast-light','contrast-dark'],m=q=>matchMedia(q).matches,g=k=>{try{return localStorage.getItem(k)}catch{return null}};
window.sbstudioSystemTheme=()=>{const k=m('(prefers-color-scheme: dark)');return m('(prefers-contrast: more)')||m('(forced-colors: active)')?(k?'contrast-dark':'contrast-light'):k?'dark':'light'};
window.sbstudioNotationTheme=()=>{try{const v=JSON.parse(g('sbn.interface.v1')||'null')?.name;return n.includes(v)?v:null}catch{return null}};
const q=new URLSearchParams(location.search).get('theme'),o=g('sbstudio.site.theme');d.dataset.theme=n.includes(q)?q:n.includes(o)?o:o==='system'?sbstudioSystemTheme():sbstudioNotationTheme()||sbstudioSystemTheme()})()"""


class Texts:
    """The English texts met while the pages are made: key -> text, with links numbered and figures as ``{name}``."""

    def __init__(self, figures: dict):
        self.figures, self.found = figures, {}

    def key(self, text: str) -> str:
        text = re.sub(r'\s+', ' ', text).strip()
        name = hashlib.sha256(text.encode()).hexdigest()[:8]
        assert self.found.setdefault(name, text) == text
        return name

    def fill(self, text: str, date: str | None = None) -> str:
        return re.sub(r'\{(\w+)\}', lambda m: date if date and m[1] == 'date' else str(self.figures[m[1]]), text)


def short(text: str) -> tuple[str, list[str]]:
    """``<a href=…>`` -> ``<a1>`` for the people who translate, and the opening tags to put back."""
    links = re.findall(r'<a\s[^>]*>', text)
    for n, tag in enumerate(links, 1):
        text = text.replace(tag, '<a%d>' % n, 1)
    return re.sub(r'\s+', ' ', text).strip(), links


def mark(page: str, texts: Texts, links: dict) -> str:
    def text(m):
        body, tags = short(m[4])
        key = texts.key(body)
        if links.setdefault(key, tags) != tags:
            raise SystemExit('One text with two sets of links: %s' % body)
        return '<%s%s%s data-t="%s">%s</%s>' % (m[1], m[2], m[3], key, texts.fill(re.sub(r'\s+', ' ', m[4]).strip()), m[1])

    def attribute(m):
        key = texts.key(html.unescape(m[2]))
        return ' %s="%s" data-t-%s="%s"' % (m[1], texts.fill(m[2]), m[1], key)
    return ATTRIBUTE.sub(attribute, TAG.sub(text, page))


def wrong(english: str, other: str) -> str | None:
    """Why a translation cannot be used: other tags or other figures than the English text."""
    tags = lambda t: sorted(re.findall(r'</?[a-z]+\d*[^>]*>', t))  # noqa: E731
    if tags(english) != tags(other):
        return 'other tags'
    if sorted(re.findall(r'\{\w+\}', english)) != sorted(re.findall(r'\{\w+\}', other)):
        return 'other figures'
    return None if other.strip() else 'empty'


def logo(name: str) -> str:
    """A mark of the family as part of the page, in the two logo colours of the theme."""
    art = (SITE / 'assets/brand' / ('%s-dark.svg' % name)).read_text(encoding='utf-8')
    art = re.sub(r'<\?xml.*?\?>|<!--.*?-->|<metadata.*?</metadata>', '', art, flags=re.S)
    ids = {i: '%s-%d' % (name, n) for n, i in enumerate(dict.fromkeys(re.findall(r'url\(#([^)]+)\)', art)))}
    art = re.sub(r'\sid="([^"]+)"', lambda m: ' id="%s"' % ids[m[1]] if m[1] in ids else '', art)
    art = re.sub(r'url\(#([^)]+)\)', lambda m: 'url(#%s)' % ids[m[1]], art)
    art = re.sub(r'(?<=fill:)#(?:fff(?:fff)?)\b', 'var(--logo-a)', re.sub(r'(?<=fill:)#(?:0c75bd|0d75b3)\b', 'var(--logo-b)', art))
    art = re.sub(r'(?<=stroke:)#(?:fff(?:fff)?)\b', 'var(--logo-a)', art)
    art = re.sub(r'(?<=fill=")#0c75bd', 'var(--logo-b)', art)
    return re.sub(r'\s+', ' ', art).replace('<svg ', '<svg aria-hidden="true" focusable="false" ', 1).replace('> <', '><').strip()


def version(*files: str) -> str:
    """``?v=…``, which changes with the files. A browser keeps a file for a while, and would show a new page with the old styles or an old language file."""
    return '?v=' + hashlib.sha256(b''.join(p.read_bytes() for f in files for p in sorted(SITE.parent.glob(f)))).hexdigest()[:8]


def frame(name: str, meta: dict, body: str, checked: str = '<p t>Page checked on {date}.</p>') -> str:
    """The header, the menus and the footer around a page."""
    def item(to, label, kind=''):
        return '<a href="%s"%s%s t>%s</a>' % (to, ' class="%s"' % kind if kind else '', ' aria-current="page"' if to == name else '', label)
    menus = ''.join(item(items, title) if isinstance(items, str) else '<details%s><summary t>%s</summary><div class="menu">%s</div></details>' % (' class="here"' if any(to in (name, meta.get('parent')) for to, *_ in items) else '', title, ''.join(item(*i) for i in items))
                    for title, items in MENUS)
    themes = ''.join('<option value="%s" t>%s</option>' % i for i in THEMES.items())
    languages = '<option value="en">English</option>' + ''.join('<option value="%s" lang="%s">%s</option>' % (c, c, n) for c, n in LANGUAGES.items())
    return f'''<!doctype html>
<!-- Made by tools/website/build.py. Change the text in tools/website/pages. -->
<html lang="en" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light">
<meta name="description" t-content="{html.escape(meta['description'])}"><title t>{meta['title']} · ScratchBird Studio</title>
<link rel="canonical" href="{ADDRESS}{"" if name == "index.html" else name}"><meta property="og:type" content="website"><meta property="og:site_name" content="ScratchBird Studio"><meta property="og:title" content="{html.escape(html.unescape(meta["title"]))}">
<meta property="og:description" content="{html.escape(meta["description"])}"><meta property="og:image" content="{ADDRESS}assets/screenshots/10-sql-editor.png">
<link rel="icon" href="assets/brand/favicon.ico"><link rel="icon" type="image/svg+xml" href="assets/brand/scratchrobin.svg">
<link rel="stylesheet" href="assets/site.css{version('website/assets/site.css')}"><script>{FIRST}</script></head>
<body data-layout="{meta['layout']}"><a class="skip" href="#main" t>Skip to content</a>
<header class="top"><div class="top-row"><a class="name" href="index.html">{logo('scratchrobin')}<span>ScratchBird Studio<small t>Explore · query · design</small></span></a>
<nav class="menus" id="menus" t-aria-label="Main menu">{menus}</nav>
<div class="controls"><form role="search" action="tour.html"><input type="search" name="q" t-placeholder="Search pictures" t-aria-label="Search pictures" autocomplete="off"></form>
<label><span class="hidden-text" t>Language</span><select data-language-list>{languages}</select></label>
<label><span class="hidden-text" t>Colours</span><select data-theme-list>{themes}</select></label>
<button class="menu-button" type="button" aria-expanded="false" aria-controls="menus" t>Menu</button></div></div>
<div class="licence-line"><div><p t><a href="who-is-it-for.html">Pre-release software · Intended for evaluation and testing · Not for production use</a></p><a class="cta main" href="start.html" t>Get started</a></div></div></header>
<main id="main">
{body.strip()}
</main>
<footer><div><p t>Open source (<a href="license.html">PostgreSQL Licence</a>) · By <a href="https://scratchbird.ca">ScratchBird Software Inc.</a></p>
<nav t-aria-label="More pages"><a href="{REPO}" t>Source code</a><a href="{REPO}/issues" t>Report a problem</a><a href="{BLOB}SECURITY.md" t>Security</a><a href="projects.html" t>Associated projects</a><a href="license.html" t>Licence</a></nav>
<p t>ScratchBird Studio was called ScratchRobin until 31 December 2026.</p>
<p t>It began as an independent fork of pgAdmin 4 (9.17) and is not affiliated with the pgAdmin Development Team.</p>
<p data-only-translated hidden t>This translation was made by AI and has not been checked by a person. If it differs from the English text, the English text is right.</p>
{checked}</div></footer>
<dialog t-aria-label="Large picture"><form method="dialog"><button class="cta" t>Close</button></form></dialog>
<script src="assets/site.js{version('website/assets/site.js', 'tools/website/languages/*.json')}"></script></body></html>
'''


def redirect(title: str, to: str) -> str:
    """A page that others link to and that has moved."""
    return ('<!doctype html>\n<html lang="en"><meta charset="utf-8"><title>%s</title><meta http-equiv="refresh" content="0; url=%s"><p>This page moved to <a href="%s">%s</a>.</p></html>\n' % (title, to, to, title))


def report_page(title: str, body: str, footer: str, texts: 'Texts | None' = None, links: dict | None = None) -> str:
    """A page of the status report (tools/status_report) in the frame of this site. The report itself is English; the frame around it follows the language chosen."""
    meta = {'title': html.escape(title, quote=False), 'description': 'What works in ScratchBird Studio, what is half done and what is missing. Made from the code and its tests by a program.', 'layout': 'report'}
    page = frame(REPORT, meta, '<p class="small" data-only-translated hidden t>The status report is in English only.</p><div class="report" lang="en">@@body@@</div>', '<div lang="en" class="made">@@footer@@</div>')
    page = page.replace(' t>%s · ScratchBird' % meta['title'], '>%s · ScratchBird' % meta['title'])      # a title of the report is not translated
    page = mark(page, texts or Texts({'date': CHECKED}), {} if links is None else links)
    page = re.sub(r'((?:href|src|action)=")(?!https?:|#)', r'\1../', page)                            # the report is one folder below the site
    page = page.replace('<html ', '<html data-up="../" ', 1)
    page = re.sub(r'(assets/site\.css[^"]*">)', lambda m: m[1] + '<link rel="stylesheet" href="report.css%s">' % version('tools/status_report/report.css'), page, count=1)
    return page.replace('@@body@@', '<!--report-->%s<!--/report-->' % body).replace('@@footer@@', '<!--made-->%s<!--/made-->' % footer)


def reframed(old: str, texts: Texts, links: dict) -> str:
    """A page of the report again, in the frame as it is now."""
    def part(name):
        return re.search(r'<!--%s-->(.*)<!--/%s-->' % (name, name), old, re.S)[1]
    return report_page(html.unescape(re.search(r'<title>(.*?) · ScratchBird Studio</title>', old, re.S)[1]), part('report'), part('made'), texts, links)


def state(module: str, parts: str) -> str:
    """The mark of one feature, from the figures of the status report. ``parts`` names what the feature is made of: ``area: group, dialog; area``; an area by
    itself means all of it, and nothing at all means a feature that has no work area yet."""
    areas = {a['id']: a for a in next(m for m in report()['modules'] if m['id'] == module.replace('-', '_'))['areas']}
    lines, page = [], module
    for n, part in enumerate(p.strip() for p in parts.split(';') if p.strip()):
        area, _, names = part.partition(':')
        have, names = areas[area.strip()]['lines'], [x.strip() for x in names.split(',') if x.strip()]
        for lost in set(names) - {line['title'] for line in have}:
            raise SystemExit('%s: the status report has no "%s" in %s' % (module, lost, area))
        lines += [line for line in have if not names or line['title'] in names]
        page = page if n else '%s-%s' % (module, area.strip())
    accepted, working, partly = (sum(line[key] for line in lines) for key in ('accepted', 'working', 'partly'))
    found = 'planned' if not working + partly else 'working' if working == accepted else 'partly'
    return '<td><a class="state %s" href="status/%s.html"><span t>%s</span>%s</a></td>' % (found, page, STATES[found], ' <small>%d / %d</small>' % (working, accepted) if accepted else '')


@lru_cache(maxsize=1)
def report() -> dict:
    return json.loads((SITE / 'status/resources/status.json').read_text(encoding='utf-8'))


def picture(m) -> str:
    """``@@picture name | what it shows (alt) | caption@@``"""
    name, alt, caption = [x.strip() for x in m[1].split('|')]
    wide, high = struct.unpack('>II', (SITE / 'assets/screenshots' / (name + '.png')).read_bytes()[16:24])
    return ('<figure><button class="zoom" type="button"><img src="assets/screenshots/%s.png" width="%d" height="%d" loading="lazy" t-alt="%s"></button><figcaption><p t>%s</p></figcaption></figure>'
            % (name, wide, high, html.escape(alt), caption))


def diagram(m) -> str:
    """``@@diagram name | label | caption@@``: a drawing made by diagrams.py, inline so that it uses the font of the page. It has no ids, so two can stand in one page."""
    name, label, caption = [x.strip() for x in m[1].split('|')]
    art = (SITE / 'assets/diagrams' / (name + '.svg')).read_text(encoding='utf-8').strip()
    assert ' id="' not in art, name
    wide = round(float(re.search(r'\swidth="([\d.]+)"', art)[1]) * 1.3)               # larger than this, its letters would be larger than the text of the page
    return ('<figure class="diagram" style="max-width:%dpx"><div role="img" t-aria-label="%s">%s</div><figcaption><span t>%s</span> <a href="assets/diagrams/%s.sbnd" t>The diagram as text</a></figcaption></figure>'
            % (wide, html.escape(label), art.replace('<svg ', '<svg aria-hidden="true" focusable="false" ', 1), caption, name))


def make() -> tuple[dict[str, str], Texts, dict[str, list[str]]]:
    texts, links, out = Texts({'date': CHECKED}), {}, {}
    values = {'REPO': REPO, 'WIKI': WIKI, 'BLOB': BLOB, 'NOTATION': NOTATION}
    for path in sorted((HERE / 'pages').glob('*.html')):
        source = path.read_text(encoding='utf-8')
        meta = dict(line.split(': ', 1) for line in re.match(r'<!--\n(.*?)\n-->', source, re.S)[1].split('\n'))
        body = source.partition('-->')[2]
        body = re.sub(r'@@picture (.*?)@@', picture, body, flags=re.S)
        body = re.sub(r'<tr parts="([^"]*)">(.*?)</tr>', lambda m: '<tr>%s%s</tr>' % (m[2], state(path.stem, m[1])), body, flags=re.S)
        body = re.sub(r'@@diagram (.*?)@@', diagram, body, flags=re.S)
        body = re.sub(r'@@logo (\w+)@@', lambda m: logo(m[1]), body)
        body = re.sub(r'@@(\w+)@@', lambda m: values[m[1]], body)
        out[path.name] = mark(frame(path.name, meta, body), texts, links)
        if '@@' in out[path.name]:
            raise SystemExit('%s still has a mark that nothing replaced' % path.name)
    for path in sorted((SITE / 'status').glob('*.html')):
        out['status/' + path.name] = reframed(path.read_text(encoding='utf-8'), texts, links)
    texts.key(CHECKED)                 # the date is a text too: every language writes it its own way
    out['sitemap.xml'] = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % ''.join(
        '<url><loc>%s%s</loc></url>\n' % (ADDRESS, '' if name == 'index.html' else name) for name in sorted(out))
    out['whats-in-alpha-400.html'] = redirect('What is in Alpha 0.4', 'whats-in-alpha-0-4.html')
    out['status.html'] = redirect('Status report', REPORT)
    return out, texts, links


def languages(texts: Texts, links: dict) -> tuple[dict[str, str], list[str]]:
    out, problems = {}, []
    for code in LANGUAGES:
        path = HERE / 'languages' / ('%s.json' % code)
        have = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        kept = {}
        for key, english in texts.found.items():
            other = have.get(english)
            why = 'missing' if other is None else wrong(english, other)
            if why:
                problems.append('%s: %s: %s' % (code, why, english[:90]))
                continue
            for n, tag in enumerate(links.get(key, []), 1):
                other = other.replace('<a%d>' % n, tag).replace('</a%d>' % n, '</a>')
            kept[key] = texts.fill(other, have.get(texts.figures['date']))
        problems += ['%s: no longer used: %s' % (code, e[:90]) for e in have if e not in texts.found.values()]
        out['assets/languages/%s.js' % code] = 'SBSTUDIO_LANGUAGE(%s,%s)\n' % (json.dumps(code), json.dumps(kept, ensure_ascii=False, separators=(',', ':')))
    return out, problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--missing', metavar='LANGUAGE')
    args = parser.parse_args()
    out, texts, links = make()
    if args.missing:
        path = HERE / 'languages' / ('%s.json' % args.missing)
        have = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        print(json.dumps([t for t in texts.found.values() if t not in have or wrong(t, have[t])], ensure_ascii=False, indent=0))
        return 0
    packs, problems = languages(texts, links)
    out.update(packs)
    old = [name for name, text in out.items() if not (SITE / name).is_file() or (SITE / name).read_text(encoding='utf-8') != text]
    if args.check:
        problems += ['out of date: %s' % name for name in old]
    else:
        for name in old:
            (SITE / name).write_text(out[name], encoding='utf-8')
    for line in problems[:40]:
        print(line)
    print('%d pages, %d texts, %d languages beside English, %d problems' % (len(out) - len(packs), len(texts.found), len(packs), len(problems)))
    return 1 if problems and args.check else 0


if __name__ == '__main__':
    sys.exit(main())
