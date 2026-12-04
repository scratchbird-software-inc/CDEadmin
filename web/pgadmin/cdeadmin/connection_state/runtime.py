##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The process-wide connection state service and its first producer.

Verification is the one place every registered endpoint passes through today, so
it is the first thing that reports: an endpoint that becomes verified is
``not_connected`` (it can be connected), and one that becomes unverified or stale
``needs_verification``. The session layer's own events (opened, closed, dropped,
recovered) are reported by the Data Studio service through ``report_session``.
"""

import threading

from .service import ConnectionStateService

_service = None
_lock = threading.Lock()


def service():
    """The one service for this process."""
    global _service
    with _lock:
        if _service is None:
            _service = ConnectionStateService()
        return _service


def reset_for_tests():
    global _service
    with _lock:
        _service = None
        _pending.clear()


def describe_endpoint(endpoint):
    """Id, engine, name, owner and tag of a registered endpoint, read only."""
    from pgadmin.cdeadmin.endpoints.environment_tags import (
        get_environment_tag,
    )
    from pgadmin.cdeadmin.endpoints.profiles import registration_profile

    server = getattr(endpoint, 'legacy_server', None) or getattr(
        endpoint, 'legacy_shared_server', None)
    try:
        engine = registration_profile(endpoint.profile_id)['engine_id']
    except Exception:  # noqa: BLE001 - an unknown profile is still a connection
        engine = str(getattr(endpoint, 'provider_id', None) or 'unknown')
    return {
        'connection_id': endpoint.id,
        'engine': engine,
        'name': getattr(server, 'name', None) or endpoint.id,
        'user_id': getattr(endpoint, 'user_id', None),
        'environment_tag': get_environment_tag(server) if server else None,
    }


def report_verification(endpoint, verification_state):
    """An endpoint's verification state changed: tell the service.

    Never raises: reporting state must not break verification."""
    try:
        details = describe_endpoint(endpoint)
        current = service()
        current.define(verification_state=verification_state, **details)
        current.report(details['connection_id'],
                       'verified' if verification_state == 'verified'
                       else 'verification_lost')
    except Exception:  # noqa: BLE001
        return None
    return None


_pending = {}       # session events that arrived before the connection was defined


def report_session(connection_id, event, error=None):
    """The session layer says what happened to a connection's session.

    Never raises: reporting must not break a session. A connection the service
    does not know yet (it is defined by verification or by the first dashboard
    read) keeps its latest event, which ``apply_pending`` replays once it is."""
    try:
        current = service()
        try:
            current.state(connection_id)
        except Exception:  # noqa: BLE001 - not defined yet
            with _lock:
                _pending[connection_id] = (event, error)
            return None
        current.report(connection_id, event, error=error)
    except Exception:  # noqa: BLE001
        return None
    return None


def apply_pending():
    """Replay events kept for connections that have since been defined."""
    try:
        current = service()
        with _lock:
            waiting = dict(_pending)
        for connection_id, (event, error) in waiting.items():
            try:
                current.state(connection_id)
            except Exception:  # noqa: BLE001 - still unknown
                continue
            with _lock:
                _pending.pop(connection_id, None)
            current.report(connection_id, event, error=error)
    except Exception:  # noqa: BLE001
        return None
    return None
