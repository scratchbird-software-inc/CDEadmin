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
#   * the policy's sensitive-column handling sets how much is shown. ``allowed`` shows rows and statistics and
#     ``aggregated_only`` statistics. For ``excluded``, ``masked`` and ``tokenized`` the host needs the administrator's
#     column rules (column_rules.py) for the result's connector: without any it cannot tell which columns are sensitive
#     and shows nothing. With them, ``excluded`` drops the sensitive columns from a slice, ``masked`` replaces their values
#     with a fixed placeholder and ``tokenized`` with a token (the same value is the same token within the question, a
#     keyed hash whose key is made for the question and never leaves it). Statistics of a sensitive column are refused;
#   * rows and characters read over the whole turn are capped by the policy's sample-row and text limits.
#
# Every read, and every refusal, is recorded in the sealed event log.
#
#########################################################################

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any, Callable

from .authorization import CLASSIFICATIONS
from .common import GovernanceError

RESULT_COMMANDS = ('ai.result.slice', 'ai.result.statistics')
#: What each sensitive-column setting lets a model read.
SHOWN = {'allowed': ('ai.result.slice', 'ai.result.statistics'), 'aggregated_only': ('ai.result.statistics',)}
BY_RULE = ('excluded', 'masked', 'tokenized')
MASK = '[masked]'


class RowEgress:
    """One question's reads of its own results. Created by the turn; it holds what the turn has already shown."""

    def __init__(self, *, handles, events, user_id, project: str, model, data_policy, judged,
                 data_egress: Callable[..., dict[str, Any]], column_rules=None):
        self._handles, self._events, self._user = handles, events, user_id
        self._project, self._model, self._policy, self._judged, self._egress = project, model, data_policy, judged, data_egress
        self._rules, self._key, self._known = column_rules, os.urandom(16), set()
        self._match: Callable[[str], bool] | None = None      # the rules as a test of one field name or path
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

    def _sensitive(self, handle_id: str, handling: str):
        """The sensitive columns of a result under a handling that needs the administrator's rules, or None when the
        handling is not one of those or no rule applies to the result's connector."""
        if handling not in BY_RULE or self._rules is None:
            return None
        descriptor = self._handles.descriptor(handle_id, self._user)
        columns = (descriptor.get('schemaSummary') or {}).get('columns')
        if not isinstance(columns, list) or not columns:
            return None
        names = [c.get('name') if isinstance(c, dict) else c for c in columns]
        found = self._rules.classify(self._project, descriptor['connectorId'], [n for n in names if n is not None])
        if found is None:
            return None
        self._known = {str(n) for n in names if n is not None}
        self._match = self._rules.matcher(self._project, descriptor['connectorId'])
        return set(found['sensitive'])

    def _token(self, value: Any) -> str:
        text = json.dumps(value, ensure_ascii=False, default=str, sort_keys=True)
        return 'tok_' + hmac.new(self._key, text.encode('utf-8'), hashlib.sha256).hexdigest()[:12]

    def _shown(self, value: dict[str, Any], sensitive: set[str], handling: str) -> dict[str, Any]:
        """A slice with the sensitive columns dropped, masked or tokenized. Records that are not plain column maps cannot
        be treated column by column and are withheld whole when there is anything to hide."""
        if not sensitive and not self._known and self._match is None:
            return value
        # a key the result's own schema does not list cannot be classified, so it is treated as sensitive
        sensitive = set(sensitive) | {k for r in value['values'] if isinstance(r, dict) for k in r if str(k) not in self._known}
        if not sensitive and self._match is None:
            return value
        rows = []
        paths: set[str] = set()
        for record in value['values']:
            if not isinstance(record, dict):
                rows.append(MASK if handling != 'excluded' else None)
                continue
            shown = {}
            for key, item in record.items():
                if key in sensitive:
                    if handling != 'excluded':
                        shown[key] = self._hide(item, handling)
                else:
                    shown[key] = self._nested(item, str(key), handling, paths)
            rows.append(shown)
        if not sensitive and not paths:
            return value                                       # nothing the rules name is in these rows
        return {**value, 'values': [r for r in rows if r is not None], 'handling': handling,
                'sensitiveColumns': sorted(sensitive), **({'sensitivePaths': sorted(paths)[:50]} if paths else {})}

    def _hide(self, value: Any, handling: str) -> Any:
        if value is None:
            return None
        return MASK if handling == 'masked' else self._token(value)

    def _nested(self, value: Any, path: str, handling: str, found: set[str]) -> Any:
        """A document field with the nested fields the rules call sensitive dropped, masked or tokenized. A path is the
        dotted names from the column down (a list adds no step); a field is sensitive if its path or its own name matches."""
        if self._match is None:
            return value
        if isinstance(value, list):
            return [self._nested(item, path, handling, found) for item in value]
        if not isinstance(value, dict):
            return value
        shown = {}
        for key, item in value.items():
            here = '%s.%s' % (path, key)
            if self._match(here) or self._match(str(key)):
                found.add(here)
                if handling != 'excluded':
                    shown[key] = self._hide(item, handling)
            else:
                shown[key] = self._nested(item, here, handling, found)
        return shown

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
        handling = self._policy['sensitiveColumnHandling']
        sensitive: set[str] = set()
        if command_id not in SHOWN.get(handling, ()):
            sensitive = self._sensitive(handle_id, handling)
            if sensitive is None:
                self._refuse(handle_id, command_id, 'the data policy\'s sensitive-column handling (%s) does not allow it.'
                             % handling)
            if command_id == 'ai.result.statistics' and sensitive & set(map(str, arguments['fields'])):
                self._refuse(handle_id, command_id, 'a sensitive column cannot be summarised under the data policy\'s handling (%s).'
                             % handling)
        if command_id == 'ai.result.statistics':
            value = self._handles.statistics(handle_id, self._user, arguments['fields'])
            rows = 0
        else:
            room = int(self._policy['maxSampleRows']) - self.rows
            limit = min(int(arguments.get('limit', 20)), room)
            if limit < 1:
                self._refuse(handle_id, command_id, 'the data policy\'s sample row limit for this question is used.')
            value = self._shown(self._handles.slice(handle_id, self._user, offset=int(arguments.get('offset', 0)), limit=limit),
                                sensitive, handling)
            while value['values'] and len(json.dumps(value['values'], ensure_ascii=False, default=str)) > (
                    int(self._policy['maxTextCharacters']) - self.characters):
                limit = len(value['values']) // 2          # fewer rows until the text limit holds
                value = self._shown(self._handles.slice(handle_id, self._user, offset=value['offset'], limit=limit),
                                    sensitive, handling) if limit else {**value, 'values': []}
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
