##########################################################################
# CDEadmin AI governance, step 5: bounded background runs on the host.
##########################################################################

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
for path in (str(WEB), str(ROOT / 'tools' / 'tests')):
    if path not in sys.path:
        sys.path.insert(0, path)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance.background import BackgroundRuns  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.emergency import RunRegistry  # noqa: E402
from pgadmin.cdeadmin.ai_governance.events import EventStore  # noqa: E402

AGENT = {'profileId': 'agent', 'enabled': True, 'autonomyMode': 'BOUNDED_EXECUTION', 'connectorRefs': ['c1']}
TOOLS = {'allowBackgroundTasks': True}
BUDGET = {'maxRunMinutes': 30, 'maxBackgroundTasks': 2, 'maxToolCallsPerPlan': 4}


@pytest.fixture
def store(tmp_path):
    return EventStore(tmp_path / 'ai.fdb')


def runs(store, **kwargs):
    return BackgroundRuns(events=store, registry=RunRegistry(), **kwargs)


def start(service, take_turn, user=1, **over):
    values = dict(user_id=user, project='proj', agent=AGENT, tool_policy=TOOLS, budget=BUDGET, goal='Check the orders',
                  max_minutes=10, stop_on_approval=True, take_turn=take_turn)
    values.update(over)
    return service.start(**values)


def settle(service, run_id, user=1, state=None, wait=10):
    end = time.time() + wait
    while time.time() < end:
        shown = service.state(run_id, user)
        if shown['state'] != 'running' and (state is None or shown['state'] == state):
            return shown
        time.sleep(0.02)
    raise AssertionError('the run did not finish: %r' % service.state(run_id, user))


def scripted(*statuses):
    items = list(statuses)

    def take_turn(**detail):
        status = items.pop(0)
        return {'status': status, 'summary': 'turn %d said %s' % (detail['turn'], status), 'toolCallsMade': 1}
    return take_turn


def test_a_run_goes_on_turn_by_turn_until_the_model_answers_and_is_recorded(store):
    service = runs(store)
    started = start(service, scripted('continue', 'continue', 'completed'))
    assert started['maxTurns'] == 4 and started['state'] == 'running'          # the budget's plan-call limit
    done = settle(service, started['runId'])
    assert done['state'] == 'completed' and done['turns'] == 3 and 'turn 3' in done['message']
    assert [item['status'] for item in done['turnLog']] == ['continue', 'continue', 'completed']
    assert service.listing(1, 'proj')[0]['runId'] == started['runId']
    assert service.listing(2, 'proj') == []


def test_a_proposed_change_stops_the_run_unless_told_to_go_on_and_a_failed_or_endless_run_ends(store):
    service = runs(store)
    stopped = settle(service, start(service, scripted('continue', 'approval_required'))['runId'])
    assert stopped['state'] == 'approval_required' and stopped['turns'] == 2
    went_on = settle(service, start(service, scripted('approval_required', 'completed'), stop_on_approval=False)['runId'])
    assert went_on['state'] == 'completed' and went_on['turns'] == 2
    failed = settle(service, start(service, scripted('continue', 'failed'))['runId'])
    assert failed['state'] == 'failed'
    endless = settle(service, start(service, scripted(*['continue'] * 9))['runId'])
    assert endless['state'] == 'failed' and 'turn limit' in endless['message'] and endless['turns'] == 4


def test_an_error_in_a_turn_fails_the_run_with_a_plain_reason_and_a_refusal_keeps_its_own(store):
    service = runs(store)

    def broken(**detail):
        raise RuntimeError('secret connection string')
    failed = settle(service, start(service, broken)['runId'])
    assert failed['state'] == 'failed' and 'secret' not in failed['message']

    def refused(**detail):
        raise GovernanceError('The data policy forbids it.')
    assert 'forbids' in settle(service, start(service, refused)['runId'])['message']


@pytest.mark.parametrize('over, text', [
    ({'agent': {**AGENT, 'autonomyMode': 'ASSISTED'}}, 'do not allow bounded background'),
    ({'agent': {**AGENT, 'enabled': False}}, 'do not allow bounded background'),
    ({'tool_policy': {'allowBackgroundTasks': False}}, 'do not allow bounded background'),
    ({'max_minutes': 31}, 'exceeds its budget'),
    ({'max_minutes': 0}, 'site limit'),
    ({'max_minutes': True}, 'site limit'),
    ({'stop_on_approval': 'yes'}, 'must be explicit'),
    ({'goal': ''}, 'goal')])
def test_a_run_the_stored_policies_do_not_allow_is_refused(store, over, text):
    with pytest.raises(GovernanceError, match=text):
        start(runs(store), scripted('completed'), **over)


def test_concurrency_is_limited_per_person_by_the_budget_and_the_site(store):
    service = runs(store)
    release = threading.Event()

    def wait(**detail):
        release.wait(5)
        return {'status': 'completed', 'summary': 'ok'}
    first, second = start(service, wait), start(service, wait)
    with pytest.raises(GovernanceError, match='concurrency'):
        start(service, wait)
    other = start(service, wait, user=2)                               # another person has their own allowance
    release.set()
    for run_id, user in ((first, 1), (second, 1), (other, 2)):
        settle(service, run_id['runId'], user)
    assert start(service, scripted('completed'))['runId']              # room again once they finished


def test_only_the_starter_or_an_administrator_sees_or_cancels_and_cancelling_ends_the_turn(store):
    service = runs(store)
    stopped = threading.Event()
    release = threading.Event()

    def long(**detail):
        release.wait(5)
        return {'status': 'continue', 'summary': 'more'}
    run_id = start(service, long, stop=stopped.set)['runId']
    with pytest.raises(GovernanceError, match='Unknown AI background run'):
        service.state(run_id, 2)
    with pytest.raises(GovernanceError, match='Unknown AI background run'):
        service.cancel(run_id, 2)
    assert service.state(run_id, 2, administrator=True)['state'] == 'running'
    assert service.cancel(run_id, 2, administrator=True)['cancelled'] is True
    assert stopped.is_set()                                            # a turn in flight is asked to stop
    release.set()
    assert settle(service, run_id)['state'] == 'cancelled'
    assert service.cancel(run_id, 1) == {'runId': run_id, 'cancelled': False, 'state': 'cancelled'}


def test_the_emergency_registry_can_kill_a_run_in_scope(store):
    registry = RunRegistry()
    service = BackgroundRuns(events=store, registry=registry)
    release = threading.Event()

    def long(**detail):
        release.wait(5)
        return {'status': 'continue', 'summary': ''}
    run_id = start(service, long)['runId']
    assert run_id in registry.ids()
    registry.cancel_run(run_id, 'emergency')
    release.set()
    assert settle(service, run_id)['state'] == 'cancelled'
    assert run_id not in registry.ids()


def test_the_time_limit_is_the_hosts_clock(store):
    now = [1000.0]
    service = runs(store, clock=lambda: now[0])

    def slow(**detail):
        now[0] += 700                                                   # each turn takes more than ten minutes
        return {'status': 'continue', 'summary': ''}
    done = settle(service, start(service, slow)['runId'])
    assert done['state'] == 'failed' and 'time limit' in done['message'] and done['turns'] == 1


def test_a_restart_ends_a_run_the_log_started_and_reports_it_once(store):
    first = runs(store)
    gate = threading.Event()
    run_id = start(first, lambda **d: (gate.wait(5), {'status': 'completed', 'summary': ''})[1])['runId']
    second = runs(store)                                               # a new process: nothing is live in it
    shown = second.state(run_id, 1)
    assert shown['state'] == 'failed' and 'restarted' in shown['message']
    assert second.state(run_id, 1)['state'] == 'failed'
    assert sum(1 for e in store.by_ref('run.background', run_id) if e['payload'].get('interrupted')) == 1
    gate.set()
    end = time.time() + 10
    while run_id in first._live and time.time() < end:       # let the old process's thread end before the log goes
        time.sleep(0.02)
