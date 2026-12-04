##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Recently used connections (DM-CONN-08), read from the activity journal.

A connection counts as used when a session on it opened (``connection.opened``).
Each connection appears once, newest first. The journal is per user, so this is
the user's own recents and nothing else."""

DEFAULT_RECENTS = 8
_SCAN = 200          # entries read to find that many distinct connections


def recent_connections(journal, user_id, limit=DEFAULT_RECENTS):
    """``[{connection_id, name, engine, at}]``, newest first, no repeats."""
    limit = max(1, min(int(limit), 50))
    seen = {}
    for entry in journal.entries(user_id, kinds=['connection.opened'],
                                 limit=_SCAN):
        connection_id = entry.get('subject_id')
        if not connection_id or connection_id in seen:
            continue
        seen[connection_id] = {
            'connection_id': connection_id,
            'name': entry.get('target') or connection_id,
            'engine': entry.get('engine'),
            'at': entry.get('occurred_at'),
        }
        if len(seen) >= limit:
            break
    return list(seen.values())
