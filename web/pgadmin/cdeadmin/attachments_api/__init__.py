##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The shared attachment routes (docs/ATTACHMENTS.md), ``/cdeadmin/attachments/...``, for every module.

A module names the items that may carry attachments by registering an *owner kind* (``hr.host``) with a function that says whether an owner id exists and who may
view, attach and remove (AT-D1, AT-11). The routes do the same for every module: files and links are stored by :class:`AttachmentService`, are never executed or
fetched (AT-D3), and a file is sent back only as the bytes it is: an image of a safe type inline, everything else as a download, never as a page that could run.

Permissions: ``attachment.attach``, ``attachment.remove`` and ``attachment.sensitive.view`` are proposed keys (``docs/PERMISSION_REGISTER.md``). Viewing follows the
module's own check, given when the owner kind is registered.
"""

from __future__ import annotations

import os

OWNERS = {}                        # owner kind -> {'exists': fn(owner_id) -> bool, 'can_view': fn() -> bool}
ATTACH, REMOVE, SENSITIVE = 'attachment.attach', 'attachment.remove', 'attachment.sensitive.view'
INLINE_IMAGES = ('image/png', 'image/jpeg', 'image/gif', 'image/webp')
UPLOAD_LIMIT = 52428800 + 1048576


def register_owner(kind, exists, can_view=lambda: True):
    """A module declares an owner kind. ``exists(owner_id)`` says whether the item is there; ``can_view()`` is the module's own view permission."""
    OWNERS[kind] = {'exists': exists, 'can_view': can_view}


def init_app(app, store_factory=None):
    from flask import Blueprint, Response, jsonify, request
    from flask_security import current_user
    from pgadmin.user_login_check import pga_login_required

    from pgadmin.cdeadmin.design_store.attachments import AttachmentRefused, AttachmentService
    from pgadmin.cdeadmin.design_store.service import APP_EXTENSION_KEY, DesignStoreNotFound

    if 'cdeadmin_attachments' in app.blueprints:
        return
    api = Blueprint('cdeadmin_attachments', __name__)
    base = '/cdeadmin/attachments'

    def service():
        store = store_factory() if store_factory else app.extensions[APP_EXTENSION_KEY]
        return AttachmentService(store)

    def holds(permission):
        check = getattr(current_user, 'has_permission', None)
        try:
            return bool(check(permission)) if callable(check) else False
        except Exception:  # noqa: BLE001 - an unreadable permission is no permission
            return False

    def user_id():
        found = getattr(current_user, 'id', None)
        return int(found) if isinstance(found, int) else 0

    def fail(message, status=400, code='invalid'):
        return jsonify(success=0, errormsg=message, code=code), status

    def owner_of(kind, owner_id):
        """The registered owner, or a refusal."""
        owner = OWNERS.get(kind)
        if owner is None:
            return None, fail('Attachments are not offered for this kind of item.', 400, 'unknown_owner')
        if not owner['can_view']():
            return None, fail('You do not have the permission to see this item.', 403, 'forbidden')
        if not owner['exists'](owner_id):
            return None, fail('There is no such item.', 404, 'not_found')
        return owner, None

    def view_of(record):
        return {k: record.get(k) for k in ('id', 'kind', 'title', 'note', 'file_name', 'media_type', 'size', 'url', 'link_state', 'sensitive', 'added_at', 'added_by', 'taken_at', 'replaces_id')}

    @api.route(base, methods=['GET'])
    @pga_login_required
    def listing():
        kind, owner_id = request.args.get('owner_kind', ''), request.args.get('owner_id', '')
        _owner, refusal = owner_of(kind, owner_id)
        if refusal:
            return refusal
        see = holds(SENSITIVE)
        items = service().list(kind, owner_id, can_view_sensitive=see)
        return jsonify(success=1, data={'items': [view_of(i) for i in items], 'can_attach': holds(ATTACH), 'can_remove': holds(REMOVE), 'can_see_sensitive': see,
                                        'limit': service().max_bytes})

    @api.route(base + '/file', methods=['POST'])
    @pga_login_required
    def add_file():
        if not holds(ATTACH):
            return fail('You do not have the permission this needs (%s).' % ATTACH, 403, 'forbidden')
        kind, owner_id = request.form.get('owner_kind', ''), request.form.get('owner_id', '')
        _owner, refusal = owner_of(kind, owner_id)
        if refusal:
            return refusal
        upload = request.files.get('file')
        if upload is None:
            return fail('Choose a file.')
        try:
            record = service().add_file(kind, owner_id, upload.filename or '', upload.read(UPLOAD_LIMIT), user_id=user_id(), title=request.form.get('title') or None,
                                        note=request.form.get('note', ''), sensitive=request.form.get('sensitive') == '1')
        except AttachmentRefused as error:
            return fail(str(error), 400, 'refused')
        return jsonify(success=1, data=view_of(record))

    @api.route(base + '/link', methods=['POST'])
    @pga_login_required
    def add_link():
        if not holds(ATTACH):
            return fail('You do not have the permission this needs (%s).' % ATTACH, 403, 'forbidden')
        data = request.get_json(silent=True) or {}
        _owner, refusal = owner_of(str(data.get('owner_kind') or ''), str(data.get('owner_id') or ''))
        if refusal:
            return refusal
        try:
            record = service().add_link(data['owner_kind'], data['owner_id'], str(data.get('url') or ''), str(data.get('title') or ''), user_id=user_id(), note=str(data.get('note') or ''),
                                        sensitive=data.get('sensitive') is True)
        except AttachmentRefused as error:
            return fail(str(error), 400, 'refused')
        return jsonify(success=1, data=view_of(record))

    def record_for(attachment_id):
        see = holds(SENSITIVE)
        try:
            record = service().get(attachment_id, can_view_sensitive=see)
        except DesignStoreNotFound:
            return None, fail('There is no such attachment.', 404, 'not_found')
        owner = OWNERS.get(record.get('owner_kind'))
        if owner is None or not owner['can_view']():
            return None, fail('You do not have the permission to see this item.', 403, 'forbidden')
        return record, None

    @api.route(base + '/<attachment_id>/file', methods=['GET'])
    @pga_login_required
    def download(attachment_id):
        """The bytes. A safe image type is shown inline; anything else is a download, and nothing is ever served as a page."""
        _record, refusal = record_for(attachment_id)
        if refusal:
            return refusal
        try:
            record, data = service().read_file(attachment_id, can_view_sensitive=holds(SENSITIVE))
        except AttachmentRefused as error:
            return fail(str(error), 400, 'refused')
        inline = record['media_type'] in INLINE_IMAGES
        name = os.path.basename(record['file_name'] or 'attachment').replace('"', '')
        response = Response(data, mimetype=record['media_type'] if inline else 'application/octet-stream')
        response.headers['Content-Disposition'] = '%s; filename="%s"' % ('inline' if inline else 'attachment', name)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Content-Security-Policy'] = "sandbox; default-src 'none'; img-src 'self' data:"
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    @api.route(base + '/<attachment_id>', methods=['DELETE'])
    @pga_login_required
    def remove(attachment_id):
        if not holds(REMOVE):
            return fail('You do not have the permission this needs (%s).' % REMOVE, 403, 'forbidden')
        _record, refusal = record_for(attachment_id)
        if refusal:
            return refusal
        try:
            service().remove(attachment_id, user_id=user_id())
        except AttachmentRefused as error:
            return fail(str(error), 400, 'refused')
        return jsonify(success=1, data={})

    @api.route(base + '/<attachment_id>/sensitive', methods=['POST'])
    @pga_login_required
    def sensitive(attachment_id):
        if not holds(ATTACH):
            return fail('You do not have the permission this needs (%s).' % ATTACH, 403, 'forbidden')
        _record, refusal = record_for(attachment_id)
        if refusal:
            return refusal
        service().set_sensitive(attachment_id, (request.get_json(silent=True) or {}).get('sensitive') is True, user_id=user_id())
        return jsonify(success=1, data={})

    app.register_blueprint(api)
