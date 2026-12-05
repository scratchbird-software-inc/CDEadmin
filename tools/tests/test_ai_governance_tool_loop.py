"""The host's tool loop: what a model may ask the host to run, and what it is shown of the outcome."""
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance import tool_loop  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.gateway import parse_tool_calls  # noqa: E402


def tool(command, rule='auto'):
    return {'commandId': command, 'description': 'd', 'inputSchema': {'type': 'object'}, 'approvalRule': rule}


def answer(*calls):
    return {'toolCalls': [{'id': 'c%d' % i, 'commandId': c, 'arguments': a} for i, (c, a) in enumerate(calls)], 'output': {}}


class Script:
    """A model that gives the next canned answer and keeps what it was shown."""
    def __init__(self, *answers):
        self.answers, self.seen = list(answers), []

    def __call__(self, **extra):
        self.seen.append(extra)
        return self.answers.pop(0)


def run(script, tools, invoke=lambda c, a: {'ok': c}, admit=lambda c, v: None, **limits):
    return tool_loop.run(ask=script, tools=tools, invoke=invoke, admit=admit, **limits)


def test_only_read_class_automatic_tools_the_session_policy_names_are_offered():
    published = [tool('ai.query.compile'), tool('ai.query.execute_read'), tool('ai.query.execute_mutation'),
                 tool('ai.query.explain', rule='review'), tool('ai.plan.create')]
    policy = {'allowedReadToolIds': ['ai.query.compile', 'ai.query.execute_mutation', 'ai.query.explain', 'ai.plan.create']}
    assert list(tool_loop.offered(published, policy)) == ['ai.query.compile']


def test_a_request_is_run_and_the_outcome_is_shown_on_the_next_ask():
    script = Script(answer(('ai.query.compile', {'x': 1})), answer())
    final, made, stopped = run(script, {'ai.query.compile': tool('ai.query.compile')})
    assert made == [{'commandId': 'ai.query.compile', 'ok': True}] and stopped is None and final['toolCalls'] == []
    assert script.seen[0]['observations'] == [] and script.seen[0]['calls_remaining'] == 3
    assert script.seen[1]['observations'][0]['result'] == {'ok': 'ai.query.compile'}


def test_a_tool_that_is_not_offered_is_not_run_and_the_model_is_told():
    ran = []
    script = Script(answer(('ai.query.execute_mutation', {})), answer())
    run(script, {'ai.query.compile': tool('ai.query.compile')}, invoke=lambda c, a: ran.append(c))
    assert ran == [] and script.seen[1]['observations'][0] == {
        'id': 'c0', 'commandId': 'ai.query.execute_mutation', 'ok': False, 'error': 'That tool is not offered.'}


def test_a_refusal_by_the_service_is_the_outcome_and_does_not_stop_the_question():
    def refuse(command, arguments):
        raise GovernanceError('Not permitted.')
    script = Script(answer(('ai.query.compile', {})), answer())
    final, made, _ = run(script, {'ai.query.compile': tool('ai.query.compile')}, invoke=refuse)
    assert made == [{'commandId': 'ai.query.compile', 'ok': False}]
    assert script.seen[1]['observations'][0]['error'] == 'Not permitted.'


def test_a_result_the_data_policy_withholds_is_not_shown():
    script = Script(answer(('ai.query.execute_read', {})), answer())
    run(script, {'ai.query.execute_read': tool('ai.query.execute_read')}, invoke=lambda c, a: {'rows': 'SECRET'},
        admit=lambda c, v: 'Model is not approved for this classification of data.')
    shown = script.seen[1]['observations'][0]
    assert shown['ok'] is False and 'SECRET' not in str(shown) and shown['error'].startswith('Withheld:')


def test_rounds_and_calls_are_limited_and_the_last_ask_offers_no_tools():
    tools = {'ai.query.compile': tool('ai.query.compile')}
    script = Script(*[answer(('ai.query.compile', {}))] * 4)
    final, made, stopped = run(script, tools, max_rounds=2)
    assert stopped == 'limit' and len(made) == 2 and len(script.seen) == 3
    assert script.seen[2]['tools'] == [] and script.seen[2]['calls_remaining'] == 0
    script = Script(answer(('ai.query.compile', {}), ('ai.query.compile', {}), ('ai.query.compile', {})), answer())
    _, made, _ = run(script, tools, max_calls=2)
    assert len(made) == 2 and 'limit' in script.seen[1]['observations'][2]['error']


def test_with_no_tools_offered_nothing_is_asked_for_and_a_request_ends_the_loop():
    script = Script(answer(('ai.query.compile', {})))
    final, made, stopped = run(script, {})
    assert made == [] and stopped == 'limit' and script.seen[0]['tools'] == []


def test_a_large_result_is_cut_before_it_is_shown():
    script = Script(answer(('ai.query.compile', {})), answer())
    run(script, {'ai.query.compile': tool('ai.query.compile')}, invoke=lambda c, a: {'text': 'x' * 20000})
    shown = script.seen[1]['observations'][0]['result']
    assert shown['truncated'] and len(shown['text']) == tool_loop.MAX_OBSERVATION_CHARS


@pytest.mark.parametrize('value', ['x', [1], [{'commandId': 5}], [{'commandId': 'a', 'extra': 1}],
                                   [{'commandId': 'a'}] * 9])
def test_malformed_tool_calls_are_refused(value):
    with pytest.raises(GovernanceError):
        parse_tool_calls(value)


def test_a_cancelled_turn_stops_before_the_next_model_call_and_the_next_tool_call():
    state = {'stop': False}
    script = Script(answer(('ai.query.compile', {}), ('ai.query.compile', {})), answer())
    ran = []

    def invoke(command, arguments):
        ran.append(command)
        state['stop'] = True
        return {}
    with pytest.raises(GovernanceError, match='cancelled'):
        run(script, {'ai.query.compile': tool('ai.query.compile')}, invoke=invoke, cancelled=lambda: state['stop'])
    assert ran == ['ai.query.compile'] and len(script.seen) == 1


def test_turns_are_cancelled_per_user_and_an_early_cancel_is_kept_for_a_while():
    from pgadmin.cdeadmin.ai_governance.turns import Turns, EARLY_CANCEL_SECONDS
    now = [0.0]
    turns = Turns(clock=lambda: now[0])
    assert turns.begin('t1', 1) is False and turns.cancelled('t1', 1) is False
    assert turns.cancel('t1', 2)['running'] is False            # another person's cancel does not touch it
    assert turns.cancelled('t1', 1) is False
    assert turns.cancel('t1', 1)['running'] is True and turns.cancelled('t1', 1)
    turns.end('t1', 1)
    assert turns.cancelled('t1', 1) is False
    turns.cancel('t3', 1)                                        # arrives before the turn
    assert turns.begin('t3', 1) is True
    turns.cancel('t4', 1)
    now[0] += EARLY_CANCEL_SECONDS + 1
    assert turns.begin('t4', 1) is False                         # stale
    with pytest.raises(GovernanceError):
        turns.cancel('', 1)
