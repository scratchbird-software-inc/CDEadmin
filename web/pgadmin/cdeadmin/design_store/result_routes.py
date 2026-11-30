##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""HTTP routes for the per-user result allowance of the BI result store.

Saved results belong to the user who ran the question, so the allowance is per
user and not per project.  Anyone may read their own usage and clear their own
saved results; setting an allowance (a user's, or the default for everyone) and
reading or clearing another user's results is for administrators.  In desktop
mode the one user is the administrator.
"""

from __future__ import annotations

from typing import Any, Callable

from .result_store import ResultStore
from .service import DesignStoreError, DesignStoreForbidden

RESULT_STORE_EXTENSION_KEY = 'cdeadmin_result_store'
_BASE = '/cdeadmin/api/results'


def result_store_for_app(app) -> ResultStore:
    store = app.extensions.get(RESULT_STORE_EXTENSION_KEY)
    if store is None:
        store = ResultStore()
        app.extensions[RESULT_STORE_EXTENSION_KEY] = store
    return store


def add_result_routes(
    api,
    *,
    request,
    current_app,
    login_required: Callable,
    principal: Callable[[], tuple[int, tuple[int, ...]]],
    is_administrator: Callable[[], bool],
    invoke: Callable,
) -> None:
    def body() -> dict[str, Any]:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def target_user(uid: int, raw: Any) -> int:
        """The user a request is about: yourself, or anyone for an administrator."""
        if raw in (None, ''):
            return uid
        try:
            who = int(raw)
        except (TypeError, ValueError):
            raise DesignStoreError('user_id must be a whole number') from None
        if who != uid and not is_administrator():
            raise DesignStoreForbidden("Only an administrator may act on another user's results")
        return who

    @api.route(f'{_BASE}/usage', methods=['GET'])
    @login_required
    def result_usage():
        uid, _roles = principal()
        raw = request.args.get('user_id')
        return invoke(lambda _s, _p: result_store_for_app(current_app).usage(
            target_user(uid, raw)))

    @api.route(f'{_BASE}/limit', methods=['PUT'])
    @login_required
    def result_limit():
        uid, _roles = principal()
        data = body()
        who = data.get('user_id')

        def run(_store, _process):
            if not is_administrator():
                raise DesignStoreForbidden('Only an administrator may set a result allowance')
            return result_store_for_app(current_app).set_limit(
                user_id=None if who in (None, '') else int(who),
                limit_bytes=data.get('limit_bytes'), actor_id=uid)
        return invoke(run)

    @api.route(_BASE, methods=['DELETE'])
    @login_required
    def result_clear():
        uid, _roles = principal()
        data = body()

        def run(_store, _process):
            if data.get('confirm') != 'CLEAR':
                raise DesignStoreError('Type CLEAR to delete the saved results')
            return result_store_for_app(current_app).clear_results(
                user_id=target_user(uid, data.get('user_id')))
        return invoke(run)
