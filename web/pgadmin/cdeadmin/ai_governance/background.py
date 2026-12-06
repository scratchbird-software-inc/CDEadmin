#########################################################################
#
# CDEadmin AI governance on the host: bounded background runs.
#
# A run asks the model a goal, turn by turn, in the host: the run goes on whether or not the page stays open. A turn is
# one governed question (the same function as a person's ask: the tool loop, the data policy and the row-egress rule), so
# a turn can read and prepare but never change anything; a change is a plan step with an approval, and a run that is
# offered one stops (``approval_required``). The host owns the clock and the limits, taken from the stored agent, tool and
# budget policies and capped by the site's maximums; the page supplies only a goal, an agent and a duration.
#
# Runs live in memory and in the sealed event log. A host restart ends a run: the log has its start and no finish, and
# it is reported (and recorded once) as failed, interrupted. Nothing resumes by itself. Only the starter or an
# administrator sees or cancels a run; the emergency control can cancel every run in scope.
#
#########################################################################

from __future__ import annotations

import threading
import time
from typing import Any, Callable

from .common import GovernanceError, platform_value
from .events import EventStore
from pgadmin.cdeadmin.design_store.identifiers import uuid7

KIND = 'run.background'
TURN_STATUSES = ('continue', 'completed', 'approval_required', 'failed')


class BackgroundRuns:
    def __init__(self, *, events: EventStore, registry, clock: Callable[[], float] = time.time,
                 site_max_minutes: int = 1440, site_max_turns: int = 100, site_max_runs: int = 10):
        self._events, self._registry, self._clock = events, registry, clock
        self._max_minutes, self._max_turns, self._max_runs = site_max_minutes, site_max_turns, site_max_runs
        self._lock = threading.Lock()
        self._live: dict[str, dict[str, Any]] = {}

    # -- starting ---------------------------------------------------------------------------------------------------------
    def start(self, *, user_id, project: str, agent: dict[str, Any], tool_policy: dict[str, Any],
              budget: dict[str, Any], goal: str, max_minutes, stop_on_approval,
              take_turn: Callable[..., dict[str, Any]], stop: Callable[[], Any] = lambda: None) -> dict[str, Any]:
        """Validate the request against the stored policies, record the start and run the turns on a thread.

        ``take_turn(run_id=, turn=, max_turns=, prior=)`` asks one governed question and returns
        ``{'status': one of TURN_STATUSES, 'summary': text, 'toolCallsMade': n}``; ``stop()`` asks a turn in flight to end."""
        if not agent.get('enabled') or agent.get('autonomyMode') != 'BOUNDED_EXECUTION' or not tool_policy.get('allowBackgroundTasks'):
            raise GovernanceError('The agent and tool policy do not allow bounded background execution.')
        goal = platform_value(goal, 'AI background goal', 8000)
        if isinstance(max_minutes, bool) or not isinstance(max_minutes, int) or max_minutes < 1 or max_minutes > self._max_minutes:
            raise GovernanceError('AI background duration is outside the site limit.')
        if budget.get('maxRunMinutes') is not None and max_minutes > budget['maxRunMinutes']:
            raise GovernanceError('AI background duration exceeds its budget policy.')
        if not isinstance(stop_on_approval, bool):
            raise GovernanceError('AI background approval-stop policy must be explicit.')
        maximum_runs = min(self._max_runs, budget.get('maxBackgroundTasks') or self._max_runs)
        max_turns = min(self._max_turns, budget.get('maxToolCallsPerPlan') or self._max_turns)
        run_id = uuid7()
        with self._lock:
            if sum(1 for run in self._live.values() if run['owner'] == str(user_id)) >= maximum_runs:
                raise GovernanceError('AI background task concurrency exceeds its budget policy.')
            self._live[run_id] = run = {'owner': str(user_id), 'project': project, 'cancel': threading.Event(), 'stop': stop,
                                        'turns': 0}
        try:
            unregister = self._registry.register(run_id, lambda reason: self._cancel_flag(run_id), [agent['profileId'],
                                                 *agent.get('connectorRefs', [])])
            run['unregister'] = unregister
            self._events.append(KIND, user_id, subject_id=project, ref_id=run_id, payload={
                'event': 'started', 'agentProfileId': agent['profileId'], 'goal': goal[:200], 'maxMinutes': max_minutes,
                'maxTurns': max_turns, 'stopOnApproval': stop_on_approval})
        except Exception:
            self._forget(run_id)
            raise
        threading.Thread(target=self._run, daemon=True, name='ai-background-%s' % run_id[:8], args=(
            run_id, run, max_minutes, max_turns, stop_on_approval, take_turn)).start()
        return {'runId': run_id, 'state': 'running', 'maxTurns': max_turns, 'maxMinutes': max_minutes}

    # -- the turns --------------------------------------------------------------------------------------------------------
    def _run(self, run_id, run, max_minutes, max_turns, stop_on_approval, take_turn):
        deadline = self._clock() + max_minutes * 60
        prior = ''
        outcome: tuple[str, str] = ('failed', 'The run reached its turn limit.')
        try:
            for turn in range(1, max_turns + 1):
                if run['cancel'].is_set():
                    outcome = ('cancelled', 'The run was cancelled.')
                    break
                if self._clock() >= deadline:
                    outcome = ('failed', 'The run reached its time limit.')
                    break
                run['turns'] = turn
                result = take_turn(run_id=run_id, turn=turn, max_turns=max_turns, prior=prior)
                if run['cancel'].is_set():                         # a turn that ended because it was cancelled is not counted
                    outcome = ('cancelled', 'The run was cancelled.')
                    break
                status = result.get('status')
                if status not in TURN_STATUSES:
                    raise GovernanceError('The background turn returned an unknown status.')
                prior = str(result.get('summary') or '')
                self._events.append(KIND, run['owner'], subject_id=run['project'], ref_id=run_id, payload={
                    'event': 'turn', 'turn': turn, 'status': status, 'toolCalls': int(result.get('toolCallsMade') or 0)})
                if status == 'completed':
                    outcome = ('completed', prior[:2000])
                    break
                if status == 'approval_required' and stop_on_approval:
                    outcome = ('approval_required', 'The model proposed a change; a change needs a plan and an approval.')
                    break
                if status == 'failed':
                    outcome = ('failed', prior[:500] or 'A turn failed.')
                    break
        except GovernanceError as error:
            outcome = ('cancelled', str(error)) if run['cancel'].is_set() else ('failed', str(error))
        except Exception:  # noqa: BLE001 - the reason stays in the server log; the run's record says only that it failed
            import logging
            logging.getLogger(__name__).exception('AI background run %s failed', run_id)
            outcome = ('failed', 'A turn failed unexpectedly.')
        finally:
            self._finish(run_id, run, *outcome)

    def _finish(self, run_id, run, state, message):
        try:
            self._events.append(KIND, run['owner'], subject_id=run['project'], ref_id=run_id, payload={
                'event': 'finished', 'state': state, 'message': message, 'turns': run['turns']})
        finally:
            self._forget(run_id)

    def _forget(self, run_id):
        with self._lock:
            run = self._live.pop(run_id, None)
        if run and run.get('unregister'):
            run['unregister']()

    def _cancel_flag(self, run_id):
        run = self._live.get(run_id)
        if run:
            run['cancel'].set()
            run['stop']()

    # -- reading and cancelling -------------------------------------------------------------------------------------------
    def _events_of(self, run_id):
        return self._events.by_ref(KIND, str(run_id))

    def state(self, run_id, user_id, *, administrator: bool = False) -> dict[str, Any]:
        live = str(run_id) in self._live          # checked before the log is read: a run ends its record before it leaves
        events = self._events_of(run_id)
        if not events or (events[0]['user_id'] != str(user_id) and not administrator):
            raise GovernanceError('Unknown AI background run.')          # another person's is the same refusal
        started = events[0]['payload']
        finished = next((e['payload'] for e in events if e['payload'].get('event') == 'finished'), None)
        if finished is None and not live:
            # a restart ended it: the log has a start and no finish. Record that once.
            finished = {'event': 'finished', 'state': 'failed', 'message': 'The host restarted while the run was going.',
                        'turns': sum(1 for e in events if e['payload'].get('event') == 'turn'), 'interrupted': True}
            self._events.append(KIND, events[0]['user_id'], subject_id=events[0]['subject_id'], ref_id=str(run_id),
                                payload=finished)
        turns = [e['payload'] for e in events if e['payload'].get('event') == 'turn']
        return {'runId': str(run_id), 'projectKey': events[0]['subject_id'], 'agentProfileId': started['agentProfileId'],
                'goal': started['goal'], 'startedAt': events[0]['created_at'], 'maxTurns': started['maxTurns'],
                'state': finished['state'] if finished else 'running', 'message': finished['message'] if finished else None,
                'turns': len(turns), 'turnLog': turns}

    def listing(self, user_id, project: str) -> list[dict[str, Any]]:
        runs = {}
        for event in self._events.by_subject(project, KIND):
            if event['user_id'] == str(user_id) and event['payload'].get('event') == 'started':
                runs[event['ref_id']] = event
        rows = [self.state(run_id, user_id) for run_id in runs]
        return sorted(rows, key=lambda row: row['startedAt'], reverse=True)

    def cancel(self, run_id, user_id, *, administrator: bool = False) -> dict[str, Any]:
        shown = self.state(run_id, user_id, administrator=administrator)
        if shown['state'] != 'running':
            return {'runId': str(run_id), 'cancelled': False, 'state': shown['state']}
        self._cancel_flag(str(run_id))
        return {'runId': str(run_id), 'cancelled': True, 'state': 'running'}
