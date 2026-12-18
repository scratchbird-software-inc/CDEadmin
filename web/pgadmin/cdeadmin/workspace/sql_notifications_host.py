"""SQL Editor notifications panel host actions (docs/en_US/sql_editor_notifications.rst, NTF-05, NTF-08, NTF-11).

Reading and clearing go to the engine's retained session. Listen, stop listening and send are ordinary statements
issued on that same session through the workspace execute path (so they are permission-checked, recorded in the SQL
history by their SQL text only, and follow the session's transaction state). The channel is quoted as an identifier and
the payload is a bound parameter, never spliced into SQL, so it appears in no history entry.
"""
import functools
import time

MAX_CHANNEL_BYTES = 63
MAX_PAYLOAD_BYTES = 7999


@functools.lru_cache(maxsize=64)
def declared(engine_id):
    """True when the engine's descriptor declares the ``sql_notifications`` capability (NTF-01, NTF-11)."""
    from ..ui_descriptors import UIDescriptorError, UIDescriptorService
    try:
        bundle = UIDescriptorService().engine(str(engine_id or ''))
    except (UIDescriptorError, OSError):
        return False
    return (bundle['capabilities'].get('sql_notifications') or {}).get('available') is True


def quote_channel(name):
    if not isinstance(name, str) or not name or '\x00' in name:
        raise ValueError('Enter a channel name.')
    if len(name.encode('utf-8')) > MAX_CHANNEL_BYTES:
        raise ValueError(f'A channel name is at most {MAX_CHANNEL_BYTES} bytes.')
    return '"' + name.replace('"', '""') + '"'


def statement(kind, channel, payload):
    """``(sql, parameters)`` for one panel command. The payload is only ever a bound parameter."""
    if kind == 'listen':
        return 'LISTEN ' + quote_channel(channel), []
    if kind == 'unlisten':
        return 'UNLISTEN ' + quote_channel(channel), []
    if kind == 'send':
        quote_channel(channel)
        if not isinstance(payload, str) or len(payload.encode('utf-8')) > MAX_PAYLOAD_BYTES or '\x00' in payload:
            raise ValueError('A payload is text of fewer than 8000 bytes.')
        return 'SELECT pg_notify(%s, %s)', [channel, payload]
    raise ValueError('Unknown notification command.')


def _run(workspace_service, server, surface, session_id, sql, parameters):
    occurrence = workspace_service.execute(
        server, session_id, sql, parameters, surface.database_target_id)
    occurrence_id = occurrence.get('occurrence_id')
    deadline = time.perf_counter() + 30
    while time.perf_counter() < deadline:
        response = workspace_service.poll(
            server, occurrence_id, buffer_rows=2, database_target_id=surface.database_target_id)
        state = response.get('occurrence') or {}
        if not (state.get('operation') or {}).get('terminal'):
            time.sleep(0.03)
            continue
        for extension in ((state.get('result') or {}).get('extensions') or {}).values():
            error = ((extension or {}).get('payload') or {}).get('error')
            if error:
                if error.get('sqlstate'):
                    raise ValueError(error.get('message_primary') or 'The server refused the command.')
                return {'outcome': 'unknown'}  # connection lost during the statement: never retried (NTF-12)
        return {'outcome': 'done'}
    return {'outcome': 'unknown'}


def serve(host, workspace_service, server, surface, sub_action, request):
    if not declared(surface.engine_id):
        raise ValueError('Notifications are unavailable for this engine.')
    empty = {'entries': [], 'last_sequence': 0, 'dropped': 0, 'channels': [], 'channels_known': False,
             'session_state': 'none', 'session_id': None}
    if sub_action in ('notifications_read', 'notifications_clear'):
        if not surface.session_id:
            return empty
        after = request.get('after_sequence', 0)
        if type(after) is not int or after < 0:
            raise ValueError('after_sequence must be a non-negative integer.')
        result = workspace_service.language_tool_action(server, 'session_notifications', {
            'session_id': surface.session_id, 'database_target_id': surface.database_target_id,
            'notification_action': 'read' if sub_action == 'notifications_read' else 'clear',
            'after_sequence': after})
        return dict(result, session_id=surface.session_id)
    sql, parameters = statement(
        str(request.get('command') or ''), request.get('channel'), request.get('payload'))
    transaction = ((surface.transaction or {}).get('provider_payload') or {})
    if transaction.get('prepare_state'):
        raise ValueError('Commit or roll back the prepared transaction first.')
    session_id = host._ensure_session(workspace_service, server, surface)
    try:
        outcome = _run(workspace_service, server, surface, session_id, sql, parameters)
    finally:
        try:
            surface.transaction = workspace_service.transaction(server, session_id, surface.database_target_id)
            observed = surface.transaction.get('provider_payload') or {}
            surface.tx_dirty_since_boundary = bool(
                observed.get('transaction_status') in (2, 3) or observed.get('session_reuse_blocked'))
        except Exception:
            pass
    return dict(outcome, command=str(request.get('command')), session_id=session_id)
