##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""What the Data Manager offers a tool that uses connections (owner direction, 4 December 2026).

Three calls, so a tool can show the user a choice and see whether the connection it was given is up:

* ``list`` : every connection the user has defined, with its live state, for the tool to present a selection;
* ``connected`` : the connections that have a session open now (and whether the session layer has reported anything yet,
  because until it has, "none connected" would be a guess);
* ``start`` : try to bring one up for the tool, and answer whether it is up or not.

Nothing here lends a credential or a session. ``start`` opens and closes a trial session through the tool's own opener (the
connection's own credential path resolves what it needs), and only for a connection that can start without the user (it saves its credentials, or it is a file database that needs none): a connection
that prompts needs the user, so it answers "not up" and says why. The tool still needs the user to have given it the connection;
that rule belongs to the tool (for the AI, ``ai_governance/connection_access.py``).
"""

from __future__ import annotations

from typing import Any, Callable

from .runtime import service as state_service


def can_start_without_user(endpoint) -> bool:
    """Whether a connection can be opened with nobody there: it saves its credentials, or it needs none (a file database)."""
    from pgadmin.cdeadmin.endpoints.profiles import registration_profile

    server = getattr(endpoint, 'legacy_server', None) or getattr(endpoint, 'legacy_shared_server', None)
    if bool(getattr(server, 'save_password', 0)):
        return True
    try:
        return registration_profile(endpoint.profile_id).get('route_kind') == 'embedded_file'
    except Exception:  # noqa: BLE001 - an unknown profile is assumed to need the user
        return False


def endpoint_definitions(user_id) -> list[dict[str, Any]]:
    """The user's registered connections as the state service defines them, plus whether each saves its credentials."""
    from pgadmin.cdeadmin.connection_state.runtime import describe_endpoint
    from pgadmin.model import EndpointProfile

    rows = []
    for endpoint in EndpointProfile.query.filter_by(user_id=user_id).all():
        try:
            item = describe_endpoint(endpoint)
        except Exception:  # noqa: BLE001 - one bad registration hides no other
            continue
        runtime = getattr(endpoint, 'runtime_identity', None)
        item['verification_state'] = getattr(runtime, 'verification_state', None) or 'unverified'
        server = getattr(endpoint, 'legacy_server', None) or getattr(endpoint, 'legacy_shared_server', None)
        item['saves_credentials'] = bool(getattr(server, 'save_password', 0))
        item['starts_without_user'] = can_start_without_user(endpoint)
        rows.append(item)
    return rows


class ToolConnections:
    def __init__(self, definitions: Callable[[Any], list[dict[str, Any]]] = endpoint_definitions, state=None,
                 opener: Callable[[Any, str], Any] | None = None):
        self._definitions, self._state, self._opener = definitions, state, opener

    def _service(self):
        return self._state if self._state is not None else state_service()

    def _rows(self, user_id) -> list[dict[str, Any]]:
        service = self._service()
        definitions = list(self._definitions(user_id))
        for item in definitions:
            service.define(item['connection_id'], item['engine'], item.get('name'), user_id=item.get('user_id'),
                           environment_tag=item.get('environment_tag'),
                           verification_state=item.get('verification_state', 'unverified'))
        known = service.summary(user_id)['sessions_reported']
        rows = []
        for item in definitions:
            live = service.state(item['connection_id'])
            rows.append({'connectionId': item['connection_id'], 'name': live['name'], 'engine': live['engine'],
                         'state': live['state'], 'environmentTag': live.get('environment_tag'),
                         'savesCredentials': bool(item.get('saves_credentials')),
                         'startsWithoutUser': bool(item.get('starts_without_user', item.get('saves_credentials'))),
                         'sessionsKnown': known})
        return sorted(rows, key=lambda row: (row['name'].casefold(), row['connectionId']))

    def list(self, user_id) -> list[dict[str, Any]]:
        return self._rows(user_id)

    def connected(self, user_id) -> dict[str, Any]:
        rows = self._rows(user_id)
        return {'connections': [row for row in rows if row['state'] == 'connected'],
                'known': bool(rows[0]['sessionsKnown']) if rows else self._service().summary(user_id)['sessions_reported']}

    def status(self, user_id, connection_id: str) -> dict[str, Any]:
        for row in self._rows(user_id):
            if row['connectionId'] == connection_id:
                return row
        return {'connectionId': connection_id, 'state': 'unknown', 'name': None, 'engine': None,
                'savesCredentials': False, 'startsWithoutUser': False, 'sessionsKnown': False}

    def start(self, user_id, connection_id: str) -> dict[str, Any]:
        """Try to bring the connection up. The answer says whether it is up, the state, and why not."""
        row = self.status(user_id, connection_id)
        answer = {'connectionId': connection_id, 'up': False, 'state': row['state'], 'reason': ''}
        if row['state'] == 'unknown':
            answer['reason'] = 'This is not one of your connections.'
        elif row['state'] == 'connected':
            answer['up'] = True
        elif not row['startsWithoutUser']:
            answer['reason'] = 'The connection does not save its credentials, so it cannot be started without you.'
        elif row['state'] == 'needs_verification':
            answer['reason'] = 'The connection must be verified in the Data Manager first.'
        elif self._opener is None:
            answer['reason'] = 'No way of starting a connection is available to this tool.'
        else:
            try:
                self._opener(user_id, connection_id)
                answer['up'] = True
            except Exception as error:  # noqa: BLE001 - say why without any detail of the connection
                text = str(error) if type(error).__module__.startswith('pgadmin.cdeadmin.ai_governance') else type(error).__name__
                answer['reason'] = 'The connection did not start: %s' % text
            answer['state'] = self.status(user_id, connection_id)['state']
        return answer
