##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Who would be told about a change, and why not when nobody is (HR-NAG-NOT-01, 02, 04; HR-NAG-CTL-02; docs/HEALTH_REPORTER.md 5.3).

Pure functions. They decide and explain; they send nothing. Delivery (the tray, e-mail and notification commands under HR-D9) is not built, so
every decision is logged as "not delivered" and no outward effect is possible from here.

Rules follow the publicly documented behaviour of Nagios Core, written from scratch: only a hard problem, a recovery from a notified problem, and
flapping start or stop notify; the object's own options and the contact's options must both take the kind; the object's period and the contact's
period must both be open; the first notice waits for ``first_notification_delay``; reminders follow ``notification_interval`` (0 for none); and a
service problem is not notified while its host is down. Acknowledgement, downtime in force, flapping and switched-off notifications suppress.
"""

from __future__ import annotations

from . import model
from . import state as states

DELIVERY = 'not delivered: delivery is not built'
HOST_LETTERS = {'DOWN': 'd', 'UNREACHABLE': 'u', 'UP': 'r'}
SERVICE_LETTERS = {'WARNING': 'w', 'UNKNOWN': 'u', 'CRITICAL': 'c', 'OK': 'r'}


def letter(check, state_name, kind):
    if kind in ('flapping-start', 'flapping-stop'):
        return 'f'
    return (HOST_LETTERS if check.kind == 'host' else SERVICE_LETTERS).get(state_name)


def takes(options, wanted):
    """Does an option string take this letter? Empty means every kind; ``n`` alone means none; ``a`` is all."""
    if not options:
        return True
    if options == 'n':
        return False
    return 'a' in options or wanted in options


def kind_of(events, state):
    """The notification kind this step's events call for, or None."""
    names = {e.kind for e in events}
    if 'flapping-start' in names:
        return 'flapping-start'
    if 'flapping-stop' in names:
        return 'flapping-stop'
    if 'recovery' in names:
        return 'recovery'
    if 'hard' in names and state.state not in states.GOOD:
        return 'problem'
    return None


def escalated(config, check, number, now, letter_wanted):
    """``(contacts, interval)`` for the ``number``-th notice about a problem, applying escalations (HR-NAG-NOT-03).

    An escalation applies when the number is in its range, its period is open and it takes this kind of change. When any applies, the contacts are those of the
    escalations that apply (not the object's own), and the interval is the shortest the escalations name. Written from the public description of Nagios Core.
    """
    hits = [e for e in config.escalations.get(check.key, ())
            if e.first <= number and (e.last == 0 or number <= e.last) and model.in_period(config.periods, e.period, now) and (letter_wanted is None or takes(e.options, letter_wanted))]
    if not hits:
        return check.contacts, check.notify_interval
    who = tuple(dict.fromkeys(c for e in hits for c in e.contacts))
    named = [e.interval for e in hits if e.interval is not None]
    return who, (min(named) if named else check.notify_interval)


def decide(config, check, state, events, now, last, host_state=None, acknowledged=False, downtime=False, number=0):
    """What to do about this result: a list of ``{'contact', 'kind', 'outcome', 'reason'}``.

    ``number`` is how many notices about this problem were already decided (0 for the first); escalations count from it.
    ``last`` is the earlier notice for this object, ``{'at', 'kind'}`` or None. ``host_state`` is the state name of the object's host (for a service).
    """
    kind = kind_of(events, state)
    problem = state.state not in states.GOOD and state.state is not None and state.state_type == 'HARD'
    if kind is None and problem and not state.flapping and last and last['kind'] in ('problem', 'reminder'):
        _who, interval = escalated(config, check, number + 1, now, letter(check, state.state, 'reminder'))
        if interval > 0 and now - last['at'] >= interval:
            kind = 'reminder'
    if kind is None:
        return []
    out = []

    def say(contact, outcome, reason=''):
        out.append({'contact': contact, 'kind': kind, 'outcome': outcome, 'reason': reason})

    contacts = check.contacts
    if kind in ('problem', 'reminder'):
        contacts, _interval = escalated(config, check, number + 1, now, letter(check, state.state, kind))
    if not contacts:
        return [] if kind == 'reminder' else [{'contact': '', 'kind': kind, 'outcome': 'suppressed', 'reason': 'No contact is named for it.'}]
    quiet = None
    if not check.notify_on:
        quiet = 'Notifications are switched off for it.'
    elif kind == 'recovery' and not (last and last['kind'] in ('problem', 'reminder')):
        quiet = 'Nobody was told about the problem, so nobody is told it is over.'
    elif kind in ('problem', 'reminder', 'recovery') and acknowledged and kind != 'recovery':
        quiet = 'The problem is acknowledged.'
    elif kind != 'recovery' and downtime:
        quiet = 'It is in scheduled downtime.'
    elif kind in ('problem', 'reminder') and state.flapping:
        quiet = 'It is flapping.'
    elif check.kind == 'service' and kind in ('problem', 'reminder') and host_state not in (None, 'UP'):
        quiet = 'Its host is %s; the host problem is the one to act on.' % host_state.lower()
    elif kind == 'problem' and check.notify_delay > 0 and state.last_change is not None and now - state.last_change < check.notify_delay:
        quiet = 'The problem has not lasted the first-notice delay yet.'
    elif not model.in_period(config.periods, check.notify_period, now):
        quiet = 'The object\'s notification period is closed.'
    wanted = letter(check, state.state, kind)
    if quiet is None and wanted is not None and not takes(check.notify_options, wanted):
        quiet = 'The object does not notify for this kind of change.'
    for name in contacts:
        contact = config.contacts[name]
        options = contact.host_options if check.kind == 'host' else contact.service_options
        period = contact.host_period if check.kind == 'host' else contact.service_period
        if quiet:
            say(name, 'suppressed', quiet)
        elif not contact.enabled:
            say(name, 'suppressed', 'The contact has notifications switched off.')
        elif wanted is not None and not takes(options, wanted):
            say(name, 'suppressed', 'The contact does not take this kind of change.')
        elif not model.in_period(config.periods, period, now):
            say(name, 'suppressed', "The contact's notification period is closed.")
        else:
            say(name, 'decided')
    if kind == 'reminder':
        out = [o for o in out if o['outcome'] == 'decided']      # silence is not logged again at every step
    return out
