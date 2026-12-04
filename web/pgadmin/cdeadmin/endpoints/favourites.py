##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Favourite connections (DM-CONN-08, DM-D17).

A favourite is a flag on the registration, kept in the endpoint's extension
profile beside the environment tag, so it needs no table and travels with the
registration. Registrations belong to one user, so the flag is per user. Recent
connections are not stored here: they are read from the activity journal
(``connection_state/recents.py``).

Like ``environment_tags``, the functions take the server object and leave the
session commit to the caller.
"""

import json

from .environment_tags import EXTENSION_SCHEMA, _data, _extension

FAVOURITE_KEY = 'favourite'


def is_favourite(server):
    extension = _extension(server)
    return bool(extension is not None and
                _data(extension).get(FAVOURITE_KEY) is True)


def set_favourite(server, favourite):
    """Set or clear the flag; returns the stored value. The caller commits.

    Raises ``ValueError`` when the registration has no extension profile of this
    schema (for example a managed recovery registration), which is left alone."""
    extension = _extension(server)
    if extension is None:
        raise ValueError(
            'This registration has no extension profile to record the '
            'favourite flag in')
    data = _data(extension)
    if favourite:
        data[FAVOURITE_KEY] = True
    else:
        data.pop(FAVOURITE_KEY, None)
    extension.profile_data = json.dumps(
        data, sort_keys=True, separators=(',', ':'))
    return bool(favourite)
