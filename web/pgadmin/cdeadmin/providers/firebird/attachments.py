"""Firebird attachments (sessions): what each one is doing, and the reviewed way to end one or cancel its statement."""

from collections.abc import Mapping

from pgadmin.cdeadmin.sdk.relational import RelationalClientError
from pgadmin.cdeadmin.navigator import resource_native

OPERATIONS = frozenset({'inspect', 'cancel_statement', 'end_attachment'})
ATTACHMENTS = (
    'SELECT MON$ATTACHMENT_ID, MON$USER, MON$REMOTE_ADDRESS, MON$REMOTE_PROCESS, MON$TIMESTAMP, '
    'MON$STATE, MON$SYSTEM_FLAG, CURRENT_CONNECTION FROM MON$ATTACHMENTS ORDER BY MON$ATTACHMENT_ID')
STATEMENTS = (
    'SELECT MON$ATTACHMENT_ID, MON$STATEMENT_ID, MON$STATE, MON$TIMESTAMP, MON$SQL_TEXT '
    'FROM MON$STATEMENTS WHERE MON$STATE <> 0 ORDER BY MON$TIMESTAMP')
_STATEMENT_STATES = {1: 'active', 2: 'stalled'}


def metadata(attachment, statements):
    """One attachment's native facts. Firebird does not report which session blocks another, so none is claimed."""
    identifier, user, address, process, started, state, system, current = attachment
    own = [item for item in statements if item[0] == identifier]
    running = own[0] if own else None
    return {
        'attachment_id': str(identifier), 'user': (user or '').rstrip(), 'remote_address': address,
        'remote_process': process, 'started': None if started is None else str(started),
        'state': 'active' if state == 1 else 'idle', 'system_object': bool(system),
        'current_attachment': identifier == current,
        'statement_id': None if running is None else str(running[1]),
        'statement_state': None if running is None else _STATEMENT_STATES.get(running[2], 'unknown'),
        'statement_started': None if running is None or running[3] is None else str(running[3]),
        'sql_text': None if running is None else running[4],
        'blocked_by': 'not reported by Firebird',
    }


def compile_operation(operation, draft, target):
    """The native (statement, parameters) pairs for a reviewed operation."""
    if operation not in OPERATIONS - {'inspect'} or not isinstance(draft, Mapping):
        raise RelationalClientError('Unknown Firebird attachment task')
    if set(draft) - {'confirmation'}:
        raise RelationalClientError('Unknown Firebird attachment form fields')
    if not isinstance(target, Mapping) or target.get('resource_kind') != 'attachment':
        raise RelationalClientError('An inspected attachment is required')
    native = resource_native(target)
    identifier = native.get('attachment_id')
    if not isinstance(identifier, str) or not identifier.isdigit():
        raise RelationalClientError('The attachment identity is unavailable')
    if native.get('current_attachment'):
        raise RelationalClientError('This is the attachment ScratchBird Studio is using; it cannot end or cancel itself')
    if native.get('system_object'):
        raise RelationalClientError('System attachments cannot be ended or cancelled')
    if draft.get('confirmation') != identifier:
        raise RelationalClientError('Confirm the exact attachment number')
    if operation == 'cancel_statement':
        if not native.get('statement_id'):
            raise RelationalClientError('This attachment is not running a statement')
        return [('DELETE FROM MON$STATEMENTS WHERE MON$STATEMENT_ID = ? AND MON$ATTACHMENT_ID = ?',
                 (int(native['statement_id']), int(identifier)))]
    return [('DELETE FROM MON$ATTACHMENTS WHERE MON$ATTACHMENT_ID = ?', (int(identifier),))]


def form(operation, field):
    if operation == 'cancel_statement':
        return {'form_id': 'firebird.attachment.cancel_statement', 'title': 'Cancel statement',
                'fields': [field('confirmation', 'Confirm attachment number', 'text', True,
                                 'The running statement is cancelled; the attachment stays connected and its '
                                 'transaction stays open.')]}
    if operation == 'end_attachment':
        return {'form_id': 'firebird.attachment.end', 'title': 'End attachment',
                'fields': [field('confirmation', 'Confirm attachment number', 'text', True,
                                 'The connection is closed and its open transactions are rolled back, so '
                                 'uncommitted work is lost and the application sees the connection close.')]}
    raise RelationalClientError('Unknown Firebird attachment form')
