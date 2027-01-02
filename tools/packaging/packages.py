##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""The packages by others in the stand-alone program. packages.json is the whole list: ``{name: [licence, what it is for]}``."""

import importlib.metadata
import json
import re
from pathlib import Path

LIST = Path(__file__).with_name('packages.json')
TEXTS = Path(__file__).with_name('licences')      # of packages that bring none, taken from where they are developed
REFUSED = re.compile(r'(?<!L)GPL|General Public', re.I)
LICENCE = re.compile(r'(^|/)(LICEN[CS]E|COPYING|NOTICE|AUTHORS|COPYRIGHT)[^/]*$', re.I)


def _name(text):
    return re.sub(r'[-_.]+', '-', text).lower()


def _plain(path):
    """``a/b/c.cpython-314-x86_64-linux-gnu.so`` or ``a/b/__init__.py`` as the name of the module."""
    return re.sub(r'(\.cpython-[^/]*|\.abi3)?\.(pyd|so|py)$', '', str(path)).replace('\\', '/').replace('/', '.').removesuffix('.__init__')


def inside(modules):
    """The packages that these modules (``a.b.c`` or ``a/b.so``) belong to, or the build stops: one is not on the list, or one on the list did not come along.
    Several packages can share the first name (``google``), so each module is looked up by itself."""
    owner = {_plain(f): _name(d.metadata['Name']) for d in importlib.metadata.distributions() for f in d.files or [] if str(f).endswith(('.py', '.so', '.pyd'))}
    return check({owner[m] for m in map(_plain, modules) if m in owner}, json.loads(LIST.read_text(encoding='utf-8')))


def check(found, listed):
    wrong = ['%s is not in tools/packaging/packages.json' % n for n in sorted(found - set(listed))] + ['%s is in packages.json and did not come along' % n for n in sorted(set(listed) - found)]
    wrong += ['%s has a licence that Studio does not give out (%s)' % (n, listed[n][0]) for n in sorted(set(listed) & found) if REFUSED.search(listed[n][0]) and not listed[n][0].startswith('LGPL')]
    if wrong:
        raise SystemExit('The packages of the program are not as agreed:\n  ' + '\n  '.join(wrong))
    return sorted(found)


def licences(names):
    """Where the licence texts of these packages go, as PyInstaller wants it: ``(place in the program, file, 'DATA')``."""
    made = []
    for name in names:
        if (TEXTS / (name + '.txt')).is_file():
            made.append(('licences/packages/%s/LICENSE.txt' % name, str(TEXTS / (name + '.txt')), 'DATA'))
            continue
        files = [f for f in importlib.metadata.files(name) or [] if LICENCE.search(str(f)) and '.dist-info' in str(f)] or [f for f in importlib.metadata.files(name) or [] if LICENCE.search(str(f))]
        made += [('licences/packages/%s/%s' % (name, Path(str(f)).name), str(f.locate()), 'DATA') for f in files if Path(f.locate()).is_file()]
    return made
