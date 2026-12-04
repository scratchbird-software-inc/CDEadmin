##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Rules the writers share, so every format treats the document alike."""

import re
import unicodedata

from .document import Heading

SENSITIVE_NOTE = 'Sensitive content omitted'
UNFILLED_LABEL = 'To be written'
CHART_LABEL = 'Chart unavailable'
SIGN_OFF_WORDS = {
    'approved': 'Approved',
    'changes_requested': 'Changes requested',
    'pending': 'Waiting',
}
_SAFE_SCHEMES = ('http://', 'https://', 'mailto:')
_BAD_URL = re.compile(r'[\x00-\x20\x7f<>"\\^`{|}]')


def omitted(block, include_sensitive):
    """Whether the block is left out: a sensitive block is never written
    unless the sender chose to include it (RP-D7, AT-10)."""
    return bool(getattr(block, 'sensitive', False)) and not include_sensitive


def safe_link(url):
    """The address if it is a plain web or mail address, else ``None``.

    A link is data, not a command: scripts, data addresses and anything with
    spaces or markup characters are written as plain text instead."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    if not url.lower().startswith(_SAFE_SCHEMES) or _BAD_URL.search(url):
        return None
    return url


def github_slug(text):
    """The anchor a Markdown renderer gives a heading (GitHub's rule)."""
    text = unicodedata.normalize('NFKC', text).strip().lower()
    text = re.sub(r'[^\w\- ]', '', text)
    return text.replace(' ', '-')


class Anchors:
    """Unique anchors for headings, numbering repeats the GitHub way."""

    def __init__(self, prefix=''):
        self._seen = {}
        self._prefix = prefix

    def for_text(self, text):
        base = github_slug(text) or 'section'
        count = self._seen.get(base, 0)
        self._seen[base] = count + 1
        slug = base if count == 0 else '%s-%d' % (base, count)
        return self._prefix + slug


def outline(blocks, max_level, include_sensitive):
    """The headings that appear in the output, with their anchors."""
    anchors = Anchors()
    result = []
    for block in blocks:
        if isinstance(block, Heading) and not omitted(
                block, include_sensitive):
            anchor = anchors.for_text(block.text)
            if block.level <= max_level:
                result.append((block, anchor))
    return result


def meta_parts(meta):
    """The header and footer facts in a fixed order, only those that are set."""
    parts = []
    if meta.template_name:
        label = meta.template_name
        if meta.template_version is not None:
            label += ' v%d' % meta.template_version
        parts.append(('Template', label))
    if meta.generated_at:
        parts.append(('Generated', meta.generated_at))
    if meta.as_of:
        parts.append(('Data as of', meta.as_of))
    if meta.author:
        parts.append(('Author', meta.author))
    return parts
