##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""HTTP routes of the BI library (collections, items, tags, trash).

Registered on the design-store blueprint, so they share its login check,
project access rules and error mapping.  Reading needs viewer access to the
project, changing the library needs editor access, and permanent deletion needs
manager access (the same as deleting a design).  A collection or design named in
a URL must belong to the project in the URL, otherwise it is reported as not
found rather than revealing it exists elsewhere.
"""

from __future__ import annotations

from typing import Any, Callable

from .library import LibraryService
from .library_trash import TrashCan
from .service import DesignStoreError, DesignStoreNotFound

_BASE = '/cdeadmin/api/projects/<project_id>/library'
_COLLECTION_ACTIONS = ('trash', 'restore')
_ITEM_ACTIONS = ('place', 'trash', 'restore', 'tag', 'untag', 'pin', 'duplicate', 'bookmark')


def add_library_routes(
    api,
    *,
    request,
    login_required: Callable,
    principal: Callable[[], tuple[int, tuple[int, ...]]],
    check_access: Callable[[int, tuple[int, ...], str, str], str],
    invoke: Callable,
) -> None:
    def library(store) -> LibraryService:
        return LibraryService(store)

    def body() -> dict[str, Any]:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def guard(project_id: str, needed: str) -> int:
        uid, roles = principal()
        check_access(uid, roles, project_id, needed)
        return uid

    def own_collection(lib: LibraryService, project_id: str, collection_id: str):
        row = lib.get_collection(collection_id)
        if row['project_id'] != project_id:
            raise DesignStoreNotFound(f'Collection {collection_id!r} was not found')
        return row

    def own_design(lib: LibraryService, project_id: str, design_id: str) -> None:
        if lib.design_project(design_id) != project_id:
            raise DesignStoreNotFound(f'Design {design_id!r} was not found')

    @api.route(f'{_BASE}/collections', methods=['GET', 'POST'])
    @login_required
    def library_collections(project_id: str):
        if request.method == 'GET':
            guard(project_id, 'viewer')
            tree = request.args.get('tree') in ('1', 'true')
            trashed = request.args.get('include_trashed') in ('1', 'true')
            return invoke(lambda store, _p: (
                library(store).collection_tree(project_id) if tree
                else library(store).list_collections(
                    project_id, include_trashed=trashed)
            ))
        uid = guard(project_id, 'editor')
        data = body()
        return invoke(lambda store, _p: library(store).create_collection(
            project_id=project_id,
            name=data.get('name'),
            actor_id=uid,
            parent_id=data.get('parent_id') or None,
            description=str(data.get('description') or ''),
            kind=str(data.get('kind') or 'shared'),
            owner_user_id=uid if data.get('kind') == 'personal' else None,
        ))

    @api.route(f'{_BASE}/collections/<collection_id>', methods=['PATCH', 'DELETE'])
    @login_required
    def library_collection(project_id: str, collection_id: str):
        data = body()
        if request.method == 'DELETE':
            uid = guard(project_id, 'manager')

            def delete(store, _p):
                lib = library(store)
                own_collection(lib, project_id, collection_id)
                return lib.delete_collection_permanently(
                    collection_id,
                    confirm_name=str(data.get('confirm_name') or ''),
                    actor_id=uid,
                )
            return invoke(delete)
        uid = guard(project_id, 'editor')

        def update(store, _p):
            lib = library(store)
            own_collection(lib, project_id, collection_id)
            changes: dict[str, Any] = {}
            if 'name' in data:
                changes['name'] = data['name']
            if 'description' in data:
                changes['description'] = data['description']
            if 'parent_id' in data:
                changes['parent_id'] = data['parent_id'] or None
            return lib.update_collection(collection_id, actor_id=uid, **changes)
        return invoke(update)

    @api.route(f'{_BASE}/collections/<collection_id>/<action>', methods=['POST'])
    @login_required
    def library_collection_action(project_id: str, collection_id: str, action: str):
        uid = guard(project_id, 'editor')

        def run(store, _p):
            if action not in _COLLECTION_ACTIONS:
                raise DesignStoreError(f'Unsupported collection action: {action}')
            lib = library(store)
            own_collection(lib, project_id, collection_id)
            if action == 'trash':
                return lib.trash_collection(collection_id, actor_id=uid)
            return lib.restore_collection(collection_id, actor_id=uid)
        return invoke(run)

    @api.route(f'{_BASE}/items', methods=['GET'])
    @login_required
    def library_items(project_id: str):
        guard(project_id, 'viewer')
        args = request.args
        kinds = [k for k in (args.get('kind') or '').split(',') if k]
        where: dict[str, Any] = {}
        if 'collection' in args:  # an empty value means the root
            where['collection_id'] = args.get('collection') or None
        uid, _roles = principal()
        return invoke(lambda store, _p: library(store).list_items(
            project_id,
            user_id=uid,
            kinds=kinds,
            tag=args.get('tag') or None,
            trashed=args.get('trashed') in ('1', 'true'),
            **where,
        ))

    @api.route(f'{_BASE}/items/<design_id>/<action>', methods=['POST'])
    @login_required
    def library_item_action(project_id: str, design_id: str, action: str):
        # A bookmark is personal, so a viewer may set their own.
        uid = guard(project_id, 'viewer' if action == 'bookmark' else 'editor')
        data = body()

        def run(store, _p):
            if action not in _ITEM_ACTIONS:
                raise DesignStoreError(f'Unsupported item action: {action}')
            lib = library(store)
            own_design(lib, project_id, design_id)
            if action == 'place':
                target = data.get('collection_id') or None
                if target is not None:
                    own_collection(lib, project_id, target)
                return lib.place_item(design_id, collection_id=target, actor_id=uid)
            if action == 'pin':
                current = lib.list_items(project_id)
                row = next((r for r in current if r['id'] == design_id), None)
                return lib.place_item(
                    design_id,
                    collection_id=row['collection_id'] if row else None,
                    actor_id=uid,
                    pinned=bool(data.get('pinned', True)),
                )
            if action == 'bookmark':
                return lib.set_bookmark(design_id, user_id=uid, on=bool(data.get('on', True)))
            if action == 'duplicate':
                return lib.duplicate_item(design_id, actor_id=uid)
            if action == 'trash':
                return lib.trash_item(design_id, actor_id=uid)
            if action == 'restore':
                return lib.restore_item(design_id, actor_id=uid)
            tag = data.get('tag')
            if action == 'tag':
                return lib.tag_item(
                    design_id, tag, project_id=project_id, actor_id=uid)
            return {'removed': lib.untag_item(
                design_id, str(tag or ''), project_id=project_id)}
        return invoke(run)

    @api.route(f'{_BASE}/items/<design_id>', methods=['DELETE'])
    @login_required
    def library_item_delete(project_id: str, design_id: str):
        uid = guard(project_id, 'manager')
        data = body()

        def run(store, _p):
            lib = library(store)
            own_design(lib, project_id, design_id)
            return lib.delete_item_permanently(
                design_id, confirm_title=str(data.get('confirm_title') or ''),
                actor_id=uid)
        return invoke(run)

    @api.route(f'{_BASE}/trash', methods=['GET'])
    @login_required
    def library_trash(project_id: str):
        uid = guard(project_id, 'viewer')
        everyone = request.args.get('all') in ('1', 'true')
        if everyone:
            guard(project_id, 'manager')
        return invoke(lambda store, _p: {
            'mine': TrashCan(store).usage(project_id, uid),
            **({'users': TrashCan(store).usage_by_user(project_id)} if everyone else {}),
        })

    @api.route(f'{_BASE}/trash/empty', methods=['POST'])
    @login_required
    def library_trash_empty(project_id: str):
        uid = guard(project_id, 'editor')
        data = body()
        target = data.get('user_id')
        target = uid if target in (None, '') else int(target)
        if target != uid:
            guard(project_id, 'manager')  # a manager may empty another user's trash

        def run(store, _p):
            if data.get('confirm') != 'EMPTY':
                raise DesignStoreError('Type EMPTY to empty the trash permanently')
            return TrashCan(store).empty(project_id, user_id=target)
        return invoke(run)

    @api.route(f'{_BASE}/trash/limit', methods=['PUT'])
    @login_required
    def library_trash_limit(project_id: str):
        uid = guard(project_id, 'owner')
        data = body()
        target = data.get('user_id')
        return invoke(lambda store, _p: TrashCan(store).set_limit(
            project_id, user_id=None if target in (None, '') else int(target),
            limit_bytes=data.get('limit_bytes'), actor_id=uid))

    @api.route(f'{_BASE}/tags', methods=['GET'])
    @login_required
    def library_tags(project_id: str):
        guard(project_id, 'viewer')
        return invoke(lambda store, _p: library(store).list_tags(project_id))

    @api.route(f'{_BASE}/tags/<name>', methods=['PATCH', 'DELETE'])
    @login_required
    def library_tag(project_id: str, name: str):
        if request.method == 'DELETE':
            guard(project_id, 'editor')
            return invoke(lambda store, _p: {
                'deleted': library(store).delete_tag(project_id, name)})
        guard(project_id, 'editor')
        data = body()
        return invoke(lambda store, _p: library(store).rename_tag(
            project_id, name, str(data.get('name') or '')))
