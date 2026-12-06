#########################################################################
#
# CDEadmin AI governance on the host: which columns are sensitive.
#
# The data policy says how sensitive columns are treated; it does not say which columns they are. An administrator
# (``ai.admin``) says that here, per project, by connector and column name. A rule is an event in the sealed log
# (``column.rule``); the current rules are the fold of those events, so nothing is edited in place.
#
#   * a rule names a connector (or ``*`` for every connector) and a column name pattern (``*`` and ``?``, case
#     insensitive) and says whether the column is sensitive;
#   * a column is sensitive when any rule that matches it says so; a column no rule matches is not sensitive;
#   * a nested field of a document result is sensitive when its dotted path (``address.street``; a list adds no step)
#     matches a rule, or when its own name does: a rule for ``ssn`` therefore also covers ``customer.ssn`` at any depth.
#     To cover one path only, write the path (``customer.ssn``) and a pattern for the name is not needed;
#   * a connector with NO matching rule at all is unclassified: the host cannot tell, so the policy's handling
#     other than ``allowed`` and ``aggregated_only`` still refuses rows, as before. A rule that says
#     ``{"column": "*", "sensitive": false}`` declares a connector clear.
#
#########################################################################

from __future__ import annotations

import fnmatch
from typing import Any

from .common import GovernanceError, platform_value

KIND = 'column.rule'


def _key(connector: str, column: str) -> str:
    return '%s::%s' % (connector, column.lower())


class ColumnRules:
    def __init__(self, events):
        self._events = events

    def change(self, project: str, user_id, *, action, connector_id, column, sensitive=True) -> dict[str, Any]:
        project = platform_value(project, 'AI column rule project', 256)
        if action not in ('set', 'remove'):
            raise GovernanceError('An AI column rule action is set or remove.')
        connector = platform_value(connector_id, 'AI column rule connector', 256)
        pattern = platform_value(column, 'AI column rule column', 256)
        if action == 'set' and not isinstance(sensitive, bool):
            raise GovernanceError('An AI column rule says whether the column is sensitive (true or false).')
        self._events.append(KIND, user_id, subject_id=project, ref_id=_key(connector, pattern), payload={
            'action': action, 'connectorId': connector, 'column': pattern, 'sensitive': bool(sensitive)})
        return {'projectKey': project, 'rules': self.rules(project)}

    def rules(self, project: str) -> list[dict[str, Any]]:
        current: dict[str, dict[str, Any]] = {}
        for record in self._events.by_subject(str(project), KIND):
            payload = record['payload']
            key = record['ref_id']
            if payload['action'] == 'remove':
                current.pop(key, None)
            else:
                current[key] = {'connectorId': payload['connectorId'], 'column': payload['column'],
                                'sensitive': payload['sensitive']}
        return sorted(current.values(), key=lambda rule: (rule['connectorId'], rule['column'].lower()))

    def matcher(self, project: str, connector_id: str):
        """A function that says whether one field name or dotted path is sensitive, or ``None`` when no rule applies to the
        connector at all. The same rules classify top-level columns and nested fields (see ``classify``)."""
        rules = [rule for rule in self.rules(project) if rule['connectorId'] in ('*', str(connector_id))]
        if not rules:
            return None
        patterns = [rule['column'].lower() for rule in rules if rule['sensitive']]
        return lambda name: any(fnmatch.fnmatchcase(str(name).lower(), pattern) for pattern in patterns)

    def classify(self, project: str, connector_id: str, columns) -> dict[str, Any] | None:
        """The columns of a result that are sensitive, or ``None`` when no rule applies to the connector at all."""
        rules = [rule for rule in self.rules(project) if rule['connectorId'] in ('*', str(connector_id))]
        if not rules:
            return None
        sensitive = []
        for column in columns:
            name = str(column).lower()
            if any(rule['sensitive'] and fnmatch.fnmatchcase(name, rule['column'].lower()) for rule in rules):
                sensitive.append(str(column))
        return {'sensitive': sensitive}
