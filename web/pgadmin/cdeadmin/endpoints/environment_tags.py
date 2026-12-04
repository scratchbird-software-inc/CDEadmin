##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Environment tags on connections (foundation F6; DM-D17, DM-D18).

A connection carries one environment tag: a short label such as Production or
Staging. The standard set is Production, Staging, Development, Personal and
Analysis (Data & Engine Manager decision 15); the user can extend it by typing
another label. The tag is stored with the connection, in the endpoint's
extension profile, beside the other per-connection choices, so it needs no new
table and travels with the registration.

Consumers: Data Developer (the promotion path and the production confirmation),
the dropped-connection alert (critical for a Production tag, DM-D16), and the
user dashboard. This module only stores and reads the tag; the order of the
environments (the promotion path) is a separate page (DM-D18).

The functions take the server object the way ``postgresql_tree`` does, and
leave the session commit to the caller.
"""

import json
import re

EXTENSION_SCHEMA = 'cdeadmin.endpoint.extensions.v1'
ENVIRONMENT_TAG_KEY = 'environment_tag'

# The standard set, in the order the user is offered it.
STANDARD_TAGS = ('Production', 'Staging', 'Development', 'Personal',
                 'Analysis')
MAX_LENGTH = 32

_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_SPACES = re.compile(r'\s+')
_STANDARD_BY_FOLD = {tag.casefold(): tag for tag in STANDARD_TAGS}


def normalise_tag(text):
    """Return the tag to store for ``text``, or ``None`` for no tag.

    A standard tag, in any letter case, becomes its standard spelling. Any
    other label is kept as typed with its spaces collapsed. Raises
    ``ValueError`` for a label that is too long or has control characters.
    """
    if text is None:
        return None
    if not isinstance(text, str):
        raise ValueError('An environment tag is text')
    if _CONTROL.search(text):
        raise ValueError('An environment tag cannot contain control '
                         'characters')
    label = _SPACES.sub(' ', text).strip()
    if not label:
        return None
    if len(label) > MAX_LENGTH:
        raise ValueError(
            'An environment tag is at most %d characters' % MAX_LENGTH)
    return _STANDARD_BY_FOLD.get(label.casefold(), label)


def is_standard(tag):
    return tag is not None and tag.casefold() in _STANDARD_BY_FOLD


def is_production(tag):
    """Whether the tag marks a production connection."""
    return tag is not None and tag.casefold() == 'production'


def _extension(server):
    endpoint = getattr(server, 'endpoint_profile', None)
    extension = getattr(endpoint, 'extension_profile', None)
    if extension is None or getattr(
            extension, 'schema_reference', None) != EXTENSION_SCHEMA:
        return None
    return extension


def _data(extension):
    try:
        data = json.loads(extension.profile_data or '{}')
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def get_environment_tag(server):
    """The connection's tag, or ``None`` when it has none."""
    extension = _extension(server)
    if extension is None:
        return None
    value = _data(extension).get(ENVIRONMENT_TAG_KEY)
    if not isinstance(value, str):
        return None
    try:
        return normalise_tag(value)
    except ValueError:
        return None


def set_environment_tag(server, tag):
    """Store the tag on the connection; ``None`` or an empty label clears it.

    Returns the stored tag (or ``None``). The caller commits the session.
    Raises ``ValueError`` for a bad label or when the registration's
    extension profile holds another schema's data (for example a managed
    recovery registration), which is left alone.
    """
    label = normalise_tag(tag)
    extension = _extension(server)
    if extension is None:
        raise ValueError(
            'This registration has no extension profile to record the '
            'environment tag in')
    data = _data(extension)
    if label is None:
        data.pop(ENVIRONMENT_TAG_KEY, None)
    else:
        data[ENVIRONMENT_TAG_KEY] = label
    extension.profile_data = json.dumps(
        data, sort_keys=True, separators=(',', ':'))
    return label


def offered_tags(in_use=()):
    """The tags to offer: the standard set, then the user's own, sorted.

    ``in_use`` is the tags already on the user's connections. Standard tags in
    it are not repeated; other labels are added once, ignoring letter case.
    """
    custom = {}
    for tag in in_use:
        try:
            label = normalise_tag(tag)
        except ValueError:
            continue
        if label is None or is_standard(label):
            continue
        custom.setdefault(label.casefold(), label)
    return list(STANDARD_TAGS) + [
        custom[key] for key in sorted(custom)]


def tags_in_use(servers):
    """The tag of each connection that has one."""
    return [tag for tag in (get_environment_tag(s) for s in servers)
            if tag is not None]
