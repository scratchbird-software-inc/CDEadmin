##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Delivering a decided notice to the tray (HR-NAG-NOT-01; HR-D33; docs/USER_DASHBOARD.md section 6).

Only the in-application channel exists: a notice becomes an item in the contact's attention feed, which the user dashboard and the tray read. A contact
is tied to a Studio user by the custom variable ``_ROBIN_USER`` (the user's id); without it the notice is logged as not delivered and says why. E-mail and
notification commands are not built (commands also need HR-D9), so nothing leaves Studio from here.

A problem raises one open item per object (raising it again updates it); a recovery clears it and the clearing stays in the feed. A reminder updates the item.
"""

from __future__ import annotations

SEVERITY = {'CRITICAL': 'critical', 'DOWN': 'critical', 'WARNING': 'warning', 'UNKNOWN': 'warning', 'UNREACHABLE': 'warning', 'OK': 'info', 'UP': 'info'}
NO_USER = 'not delivered: the contact is not tied to a Studio user (custom variable _ROBIN_USER)'
NO_CHANNEL = 'not delivered: delivery is not built'


def item_key(check_key):
    return 'health:' + ''.join(ch if ch.isalnum() or ch in ':._-' else '_' for ch in check_key.lower())[:70]


def label(check):
    return check.host if check.kind == 'host' else '%s / %s' % (check.host, check.description)


class TrayDelivery:
    """``feed`` is the attention feed; ``users`` maps a contact name to the Studio user id, or is built from the configuration."""

    def __init__(self, feed, config):
        self.feed, self.config = feed, config

    def user_of(self, contact):
        found = self.config.contacts.get(contact)
        return (found.user if found else '') or ''

    def deliver(self, check, state, decisions):
        """Set ``delivery`` on every decided notice. A fault delivering one is that notice's text, never an exception."""
        from pgadmin.cdeadmin.user_dashboard.attention import AttentionError
        for d in decisions:
            if d['outcome'] != 'decided':
                continue
            user = self.user_of(d['contact'])
            if not user:
                d['delivery'] = NO_USER
                continue
            key = item_key(check.key)
            try:
                if d['kind'] == 'recovery':
                    self.feed.clear(user, key, ('%s is %s' % (label(check), state.state))[:200])
                else:
                    text = '%s is %s' % (label(check), state.state)
                    if state.output:
                        text += ': ' + ' '.join(state.output.split())
                    severity = 'info' if d['kind'] in ('flapping-start', 'flapping-stop') else SEVERITY.get(state.state, 'warning')
                    self.feed.post(user, key=key, source='health_reporter', severity=severity, message=text[:200],
                                   subject={'kind': 'health', 'key': check.key}, action={'open': 'health', 'key': check.key})
                d['delivery'] = 'delivered to the tray of user %s' % user
            except AttentionError as error:
                d['delivery'] = 'not delivered: %s' % error
            except Exception:  # noqa: BLE001 - a feed that cannot be written must not stop checking
                d['delivery'] = 'not delivered: the attention feed could not be written'
