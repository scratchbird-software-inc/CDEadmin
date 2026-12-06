#########################################################################
#
# CDEadmin AI governance on the host: what of a result's rows a model may read.
#
# A model is first shown only the shape of a result (its handle). It may then ask to read a slice of the rows, or their
# statistics, and the host decides each read from the data policy, never from anything the model or the page says:
#
#   * the result must have been made by this turn's own query and be this person's;
#   * the data-egress rule that admitted its shape must admit its classification again, and the classification may not be
#     above the data policy's ceiling;
#   * a remote model reads samples only when the data policy allows remote samples;
#   * the policy's sensitive-column handling sets how much is shown. The host does not know which columns are sensitive,
#     so only ``allowed`` shows rows, ``aggregated_only`` shows statistics, and ``excluded``, ``masked`` and
#     ``tokenized`` show neither;
#   * rows and characters read over the whole turn are capped by the policy's sample-row and text limits.
#
# Every read, and every refusal, is recorded in the sealed event log.
#
#########################################################################

from __future__ import annotations

import json
from typing import Any, Callable

from .authorization import CLASSIFICATIONS
from .common import GovernanceError

RESULT_COMMANDS = ('ai.result.slice', 'ai.result.statistics')
#: What each sensitive-column setting lets a model read.
SHOWN = {'allowed': ('ai.result.slice', 'ai.result.statistics'), 'aggregated_only': ('ai.result.statistics',)}


class RowEgress:
    """One question's reads of its own results. Created by the turn; it holds what the turn has already shown."""

    def __init__(self, *, handles, events, user_id, project: str, model, data_policy, judged,
                 data_egress: Callable[..., dict[str, Any]]):
        self._handles, self._events, self._user = handles, events, user_id
        self._project, self._model, self._policy, self._judged, self._egress = project, model, data_policy, judged, data_egress
        self._made: set[str] = set()
        self.rows = 0
        self.characters = 0

    def note(self, value: Any) -> None:
        """Remember a result this turn's own query made."""
        handle = value.get('resultHandle') if isinstance(value, dict) else None
        if isinstance(handle, dict) and handle.get('handleId'):
            self._made.add(str(handle['handleId']))

    def _record(self, handle_id, operation, decision, **detail) -> None:
        self._events.append('ai.result.read', self._user, subject_id=self._project, ref_id=str(handle_id),
                            payload={'operation': operation, 'decision': decision, **detail})

    def _refuse(self, handle_id, operation, reason: str):
        self._record(handle_id, operation, 'refused', reason=reason)
        raise GovernanceError('The AI result cannot be read: %s' % reason)

    def read(self, command_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        handle_id = str(arguments['handleId'])
        if handle_id not in self._made:
            self._refuse(handle_id, command_id, 'the result was not made by this question.')
        # the owner check is the handle's own: another person's handle is the same refusal as an unknown one
        shape = self._handles.model_descriptor(handle_id, self._user)
        classification = shape['classification']
        if classification not in CLASSIFICATIONS:
            self._refuse(handle_id, command_id, 'the result has an unknown classification.')
        if CLASSIFICATIONS.index(classification) > CLASSIFICATIONS.index(self._policy['maxClassification']):
            self._refuse(handle_id, command_id, 'the data policy does not allow rows of this classification.')
        seen = self._egress({'riskClass': 'R0', 'commandId': 'ai.session.ask',
                             'modelVisibleContent': {'classification': classification}}, self._judged,
                            model=self._model, dataPolicy=self._policy)
        if not seen['allowed']:
            self._refuse(handle_id, command_id, seen['reason'])
        if self._model['runtimeClass'] == 'remote' and not self._policy['allowRemoteSamples']:
            self._refuse(handle_id, command_id, 'the data policy does not allow samples to a remote model.')
        if command_id not in SHOWN.get(self._policy['sensitiveColumnHandling'], ()):
            self._refuse(handle_id, command_id, 'the data policy\'s sensitive-column handling (%s) does not allow it.'
                         % self._policy['sensitiveColumnHandling'])
        if command_id == 'ai.result.statistics':
            value = self._handles.statistics(handle_id, self._user, arguments['fields'])
            rows = 0
        else:
            room = int(self._policy['maxSampleRows']) - self.rows
            limit = min(int(arguments.get('limit', 20)), room)
            if limit < 1:
                self._refuse(handle_id, command_id, 'the data policy\'s sample row limit for this question is used.')
            value = self._handles.slice(handle_id, self._user, offset=int(arguments.get('offset', 0)), limit=limit)
            while value['values'] and len(json.dumps(value['values'], ensure_ascii=False, default=str)) > (
                    int(self._policy['maxTextCharacters']) - self.characters):
                limit = len(value['values']) // 2          # fewer rows until the text limit holds
                value = self._handles.slice(handle_id, self._user, offset=value['offset'], limit=limit) if limit else (
                    {**value, 'values': []})
            if not value['values']:
                self._refuse(handle_id, command_id, 'the data policy\'s text limit for this question is used.')
            rows = len(value['values'])
        characters = len(json.dumps(value, ensure_ascii=False, default=str))
        if command_id == 'ai.result.statistics' and characters > int(self._policy['maxTextCharacters']) - self.characters:
            self._refuse(handle_id, command_id, 'the data policy\'s text limit for this question is used.')
        self.rows += rows
        self.characters += characters
        self._record(handle_id, command_id, 'allowed', classification=classification, rows=rows, characters=characters,
                     offset=int(arguments.get('offset', 0)) if command_id == 'ai.result.slice' else None)
        return value
