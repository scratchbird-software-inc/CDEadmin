# SPDX-License-Identifier: PostgreSQL
"""The rows a new configuration store starts with.

The inherited migration chain seeded these (schema version, roles, signing
keys, macro key bindings, the first user and its server group, the editor
preference categories).  A baseline store is built from the models and does
not replay that chain, so ``seed_baseline`` writes the same rows from the
current models.  The reference for each value is a fresh SQLite store built
by the real chain.
"""

from __future__ import annotations

import base64
import os
import uuid

MACRO_BINDINGS = (
    [(False, True, str(n), 48 + n) for n in (1, 2, 3, 4, 5, 6, 7, 8, 9)]
    + [(False, True, '0', 48)]
    + [(True, False, f'F{n}', 111 + n) for n in range(1, 13)]
)

EDITOR_PREFERENCE_CATEGORIES = ('keyboard_shortcuts', 'sql_formatting', 'options')


def seed_baseline(session, *, schema_version: int, email: str,
                  password_hash: str, secret_key: str | None = None,
                  password_salt: str | None = None) -> None:
    """Write the starting rows.  The caller commits."""
    from pgadmin.model import (
        Keys, Macros, ModulePreference, PreferenceCategory, Role,
        ServerGroup, User, Version)

    def token() -> str:
        return base64.urlsafe_b64encode(os.urandom(32)).decode()

    session.add(Version(name='ConfigDB', value=schema_version))

    admin = Role(name='Administrator',
                 description='pgAdmin Administrator Role')
    user_role = Role(name='User', description='pgAdmin User Role',
                     permissions=['object_register_server', 'tools_q'])
    session.add_all([admin, user_role])

    session.add_all([
        Keys(name='CSRF_SESSION_KEY', value=token()),
        Keys(name='SECRET_KEY', value=secret_key or token()),
        Keys(name='SECURITY_PASSWORD_SALT',
             value=password_salt or token()),
    ])

    session.add_all([Macros(alt=alt, control=control, key=key, key_code=code)
                     for alt, control, key, code in MACRO_BINDINGS])

    first = User(email=email, username=email, password=password_hash,
                 active=True, auth_source='internal',
                 fs_uniquifier=uuid.uuid4().hex)
    first.roles.append(admin)
    session.add(first)
    session.flush()
    session.add(ServerGroup(user_id=first.id, name='Servers'))

    editor = ModulePreference(name='editor')
    session.add(editor)
    session.flush()
    session.add_all([PreferenceCategory(mid=editor.id, name=name)
                     for name in EDITOR_PREFERENCE_CATEGORIES])
