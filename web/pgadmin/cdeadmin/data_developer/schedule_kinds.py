##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The other two things that run unattended (docs/DATA_DEVELOPER.md DD-CDC, DD-REP): a **capture pass** of a change-capture flow and an **observation** of a server's replication.

Both use the schedule service of ``etl_schedule`` with their own kind, so authority, cron, pausing and the worker are the same. What differs is here:

* A capture flow is scheduled only when it is ready (it has a baseline, it has not stopped on a change of columns and no delivery is unknown). The schedule is for one saved version of the flow. A pass reads the source and, with a sink, delivers the new
  events to it: the main server is the sink's (it writes), the source's is read-only. The delivery rules of a manual pass hold: an unknown delivery pauses the schedule until a person has looked at the sink and settled it, and a flow that stops on a change
  to the table's columns pauses it (``flow_stopped``) because someone has to choose Add or Ignore.
* A replication observation reads one server and writes only Studio's own history, so nothing needs acknowledging and no database name is typed. The server's authority is read-only.
"""

from __future__ import annotations

from typing import Any, Callable

from . import cdc_store, repl_store
from .etl_schedule import ScheduleRefused, sides_from


class CaptureKind:
    name = 'capture'
    noun = 'capture flow'

    def __init__(self, app, store: Callable[[], Any] = cdc_store.shared_store, runner: Callable[..., dict] | None = None):
        self.app, self.store = app, store
        self.runner = runner

    def lookup(self, owner, subject_id):
        flow = self.store().flow(owner, subject_id)
        if flow is None:
            return None
        d = flow['definition']
        sink = d['sink']
        specs = [(d['source'], False)] + ([(sink, True)] if sink else [])
        sides = sides_from(specs)
        refuse = None
        if flow['state'] == 'new':
            refuse = 'Set the log up first.' if d.get('method') == 'log' else 'Take a baseline first, so a pass knows what the table held.'
        elif flow['state'] == 'stopped':
            refuse = 'This flow stopped on a change to the table\'s columns. Choose what to do with it first.'
        elif flow['state'] == 'unknown':
            refuse = 'The last delivery of this flow has an unknown outcome. Look at the sink and settle it first.'
        needs = {'deliver': 'Every run delivers the changes it finds to %s. Confirm that to schedule it.' % sink['table']} if sink else {}
        return {'version': flow['version'], 'name': d['name'], 'sides': sides, 'primary': str(int((sink or d['source'])['side']['sid'])), 'confirm': sink['label'] if sink else None, 'needs': needs, 'refuse': refuse}

    def run(self, owner, subject_id, version, name, trigger):
        from .cdc_routes import capture_pass
        store = self.store()
        flow = store.flow(owner, subject_id)
        result = (self.runner or capture_pass)(self.app, owner, store, flow)
        if result.get('state') == 'stopped':
            return {'state': 'failed', 'run': None, 'pause': 'flow_stopped'}
        delivery = (result.get('delivery') or {}).get('state')
        state = 'unknown' if delivery == 'unknown' else 'failed' if delivery == 'failed' else 'done'
        return {'state': state, 'run': str(result.get('to_seq') or '')[:36] or None}


class ReplicationKind:
    name = 'replication'
    noun = 'server observation'

    def __init__(self, app, store: Callable[[], Any] = repl_store.shared_store, runner: Callable[..., dict] | None = None):
        self.app, self.store = app, store
        self.runner = runner

    def lookup(self, owner, subject_id):
        try:
            sid = int(subject_id)
        except (TypeError, ValueError):
            raise ScheduleRefused('Choose a registered server.') from None
        return {'version': 1, 'name': 'Server %d' % sid, 'sides': {str(sid): {'writes': False, 'label': 'Server %d' % sid}}, 'primary': str(sid), 'confirm': None, 'needs': {}}

    def run(self, owner, subject_id, version, name, trigger):
        from .repl_routes import observe_side
        found = (self.runner or (lambda *a: observe_side(*a, scheduled=True)))(self.app, owner, {'sid': int(subject_id), 'label': name}, self.store())
        return {'state': 'done', 'run': None}
