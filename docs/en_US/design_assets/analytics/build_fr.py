"""Builds French copies of the BI mockups into fr/ and adds the EN / FR language chip to every page.

    python3 build_fr.py            # after build_mockups.py and build_job_mockups.py

Purpose: review long French labels and the language switch before building (ANALYTICS_JOB_MODEL 11b, N12). Interface text comes from
mockup_fr.py; fixture data is not translated; numbers and dates use the French locale. Licence: PostgreSQL Licence.
"""
import glob
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mockup_fr import EXACT, FRAGMENTS  # noqa

FRAG_ORDER = sorted(FRAGMENTS, key=len, reverse=True)
NUM = re.compile(r'^\d{1,3}(,\d{3})+(\.\d+)?$|^\d+\.\d+$')
DATE = re.compile(r'^(\d{4})-(\d{2})-(\d{2})( \d{2}:\d{2})?$')
untranslated = {}


def fr_text(t, page):
    s = html.unescape(t)
    key = s.strip()
    if not key:
        return t
    lead, trail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]
    if key in EXACT:
        out = EXACT[key]
    elif key.endswith(' ▾') and key[:-2] in EXACT:
        out = EXACT[key[:-2]] + ' ▾'
    elif NUM.match(key):
        out = key.replace(',', ' ').replace('.', ',')
    elif DATE.match(key):
        m = DATE.match(key)
        out = f'{m.group(3)}/{m.group(2)}/{m.group(1)}{m.group(4) or ""}'
    else:
        out = key
        for f in FRAG_ORDER:
            if f in out:
                out = out.replace(f, FRAGMENTS[f])
        if out == key:
            untranslated.setdefault(page, set()).add(key)
    return html.escape(lead + out + trail, quote=True)


def fr_title(value, page):
    s = html.unescape(value)
    base, sep, icon = s.partition(' · icon:')
    return html.escape(fr_text(base, page).replace('&amp;', '&') if False else html.unescape(fr_text(base, page)) + sep + icon, quote=True)


def chip(lang, name):
    if lang == 'en':
        return f'<a class="r" href="fr/{name}" title="Français" style="text-decoration:none;color:inherit">EN ▾</a>'
    return f'<a class="r" href="../{name}" title="English" style="text-decoration:none;color:inherit">FR ▾</a>'


def build(path):
    name = os.path.basename(path)
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'<span class="r">E[NF] ▾</span>', chip('en', name), s)           # English page: link to French
    open(path, 'w', encoding='utf-8').write(s)
    head, sep, body = s.partition('</style>')
    body = re.sub(r'>([^<>]+)<', lambda m: '>' + fr_text(m.group(1), name) + '<', body)
    body = re.sub(r'title="([^"]*)"', lambda m: 'title="' + fr_title(m.group(1), name) + '"', body)
    out = (head + sep + body).replace('lang="en"', 'lang="fr"')
    out = out.replace(chip('en', name), chip('fr', name))
    os.makedirs(os.path.join(HERE, 'fr'), exist_ok=True)
    open(os.path.join(HERE, 'fr', name), 'w', encoding='utf-8').write(out)


if __name__ == '__main__':
    pages = [p for p in sorted(glob.glob(os.path.join(HERE, '*.html'))) if os.path.basename(p) not in ('index.html', '14-tib-sheet.html', '32-analytics-tib-sheet.html')]
    for p in pages:
        build(p)
    print('built', len(pages), 'French pages')
    job_pages = [os.path.basename(p) for p in pages if re.match(r'(1[5-9]|[23]\d)', os.path.basename(p))]
    for name in job_pages:
        left = sorted(t for t in untranslated.get(name, ()) if re.search('[A-Za-z]{3}', t))
        print(name, len(left))
        for t in left:
            print('   ', t[:110])
