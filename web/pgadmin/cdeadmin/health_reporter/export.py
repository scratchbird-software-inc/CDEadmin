##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Write a configuration back as Nagios files (HR-NAG-IMP-03, HR-D37): one file per object type, templates and inheritance as written.

Only what was in the imported definitions is written; the values of resource macros are never held, so they are never written. The object
file and folder lines of the main configuration are replaced by the files written here; every other option is kept in its order.
"""

from __future__ import annotations

from .nagios_parse import MainConfig


def _escaped(value: str) -> str:
    return value.replace('\r', ' ').replace('\n', ' ').replace(';', '\\;')


def object_files(definitions) -> dict[str, str]:
    grouped: dict[str, list] = {}
    for definition in definitions:
        grouped.setdefault(definition.type, []).append(definition)
    files = {}
    for kind in sorted(grouped):
        blocks = []
        for definition in grouped[kind]:
            width = max((len(name) for name in definition.attrs), default=0) + 4
            lines = ['    %s%s' % (name.ljust(width), _escaped(value)) for name, value in definition.attrs.items()]
            blocks.append('define %s {\n%s\n}\n' % (kind, '\n'.join(lines)))
        files['%s.cfg' % kind] = '\n'.join(blocks)
    return files


def export_files(definitions, main: MainConfig | None = None) -> dict[str, str]:
    """``{file name: text}``, including ``nagios.cfg``."""
    files = object_files(definitions)
    options = ['%s=%s' % (name, _escaped(value)) for name, value, _line in (main.options if main else [])
               if name not in ('cfg_file', 'cfg_dir')]
    files['nagios.cfg'] = '\n'.join(['cfg_file=%s' % name for name in sorted(files)] + options) + '\n'
    return files
