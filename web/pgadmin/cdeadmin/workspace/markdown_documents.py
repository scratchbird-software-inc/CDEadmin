##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A Markdown document as a project asset (docs/DESIGN_PLANNING.md DP-DOC-04).

The asset is ``cdeadmin.markdown-document.v1``: ``{format, text}``. The title, the folder and the version are the asset's own name, path and version, so a document is
versioned, listed and shared like every other project asset. Persistence never renders or fetches anything; the text is checked and kept as written.
"""

import re

ASSET_TYPE = 'cdeadmin.markdown-document.v1'
FORMAT = 'scratchrobin.markdown-document@1'
MAX_TEXT = 512 * 1024
SECRET = re.compile(
    r'-----BEGIN (?:ENCRYPTED |RSA |EC |OPENSSH )?PRIVATE KEY-----|'
    r'\b[a-z][a-z0-9+.-]*://[^\s/]+:[^\s/@]+@|'
    r'\b(?:password|passwd|access_token|refresh_token|client_secret|api_key)\s*[=:]\s*[\x22\x27]?[^\s\x22\x27,;]+', re.I)


def validate(value):
    """The strict content of a document: exactly a format and the text. Credential-looking text is refused (a guard, not a classifier: the author reviews what they write)."""
    if not isinstance(value, dict) or set(value) != {'format', 'text'}:
        raise ValueError('A document holds a format and its text only')
    if value['format'] != FORMAT:
        raise ValueError('Unsupported document format')
    text = value['text']
    if not isinstance(text, str) or '\x00' in text:
        raise ValueError('A document is text without null characters')
    if len(text.encode('utf-8')) > MAX_TEXT:
        raise ValueError('A document is at most %d KiB' % (MAX_TEXT // 1024))
    if SECRET.search(text):
        raise ValueError('Remove credential material before storing or sharing a document')
    return value
