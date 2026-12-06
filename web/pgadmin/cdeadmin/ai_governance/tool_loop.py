#########################################################################
#
# CDEadmin AI governance on the host: the tool loop.
#
# A model may ask the host to run a tool and is then shown what came of it. The host decides everything: which
# tools are offered (only read-class commands the assistant's session policy allows, the agent's tool policy permits
# and the catalog approves for automatic use), whether a request is honoured, how many rounds and calls one question
# may use, and what of a result the model may see. A call that is not offered, is over the limit, or fails is
# answered with its reason; nothing the model asks for can widen what it is offered. A change is never run here: a
# change goes through a plan and an approval.
#
#########################################################################

from __future__ import annotations

import json
from typing import Any, Callable

from .common import GovernanceError

#: Commands the loop may run for a model. Reading and preparing only; a mutation is a plan step with an approval.
LOOP_COMMANDS = ('ai.query.compile', 'ai.query.explain', 'ai.query.execute_read', 'ai.result.slice', 'ai.result.statistics',
                'ai.discovery.search', 'ai.discovery.describe')
MAX_ROUNDS = 3
MAX_CALLS = 8
MAX_OBSERVATION_CHARS = 8000


def offered(published, session_policy, *, run_commands=LOOP_COMMANDS) -> dict[str, dict[str, Any]]:
    """The tools this question may use: published to the agent, read-class, automatic, and named by the session policy."""
    allowed = set(session_policy['allowedReadToolIds'])
    return {tool['commandId']: tool for tool in published
            if tool['commandId'] in run_commands and tool['commandId'] in allowed and tool['approvalRule'] == 'auto'}


def describe(tool) -> dict[str, Any]:
    return {'commandId': tool['commandId'], 'description': tool['description'], 'arguments': tool['inputSchema']}


def _shown(value: Any) -> Any:
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= MAX_OBSERVATION_CHARS:
        return value
    return {'truncated': True, 'text': text[:MAX_OBSERVATION_CHARS]}


def _stop_if(cancelled) -> None:
    if cancelled():
        raise GovernanceError('The AI turn was cancelled.')


def run(*, ask: Callable[..., dict[str, Any]], tools: dict[str, dict[str, Any]], invoke: Callable[[str, dict], Any],
        admit: Callable[[str, Any], str | None], max_rounds: int = MAX_ROUNDS, max_calls: int = MAX_CALLS,
        cancelled: Callable[[], bool] = lambda: False):
    """Ask, run what the host allows, show the outcomes, and ask again, until the model answers without a request or
    the limits are reached. ``admit(commandId, result)`` returns a reason when the model may not see the result.

    ``cancelled()`` is checked before each model call and each tool call; a cancelled turn raises.

    Returns (the final answer, the calls made as [{commandId, ok}], why the loop stopped early or None)."""
    observations: list[dict[str, Any]] = []
    made: list[dict[str, Any]] = []
    rounds = 0
    while True:
        _stop_if(cancelled)
        remaining = max(0, min(max_rounds - rounds, max_calls - len(made))) if tools else 0
        answer = ask(tools=[describe(tool) for tool in tools.values()] if remaining else [], observations=list(observations),
                     calls_remaining=remaining)
        calls = answer['toolCalls']
        if not calls:
            return answer, made, None
        if not remaining:
            return answer, made, 'limit'
        rounds += 1
        for call in calls:
            _stop_if(cancelled)
            outcome = {'id': call['id'], 'commandId': call['commandId']}
            if len(made) >= max_calls:
                outcome.update(ok=False, error='The limit on tool calls for this question was reached.')
            elif call['commandId'] not in tools:
                outcome.update(ok=False, error='That tool is not offered.')
            else:
                try:
                    result = invoke(call['commandId'], call['arguments'])
                    withheld = admit(call['commandId'], result)
                    outcome.update(ok=withheld is None, **({'result': _shown(result)} if withheld is None
                                                           else {'error': 'Withheld: %s' % withheld}))
                except GovernanceError as error:
                    outcome.update(ok=False, error=str(error))
                made.append({'commandId': call['commandId'], 'ok': outcome['ok']})
            observations.append(outcome)
