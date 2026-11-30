# SPDX-License-Identifier: PostgreSQL
"""Create a new Firebird configuration store at application start.

Replaces the inherited migration chain for a Firebird store: tables from the
models, the head revision stamped, then the starting rows.
"""

from __future__ import annotations

import base64
import os


def bootstrap_firebird_store(app, db, schema_version: int) -> str:
    """Build and seed an empty Firebird store; returns the stamped revision."""
    import config
    from flask_security import Security, SQLAlchemyUserDatastore
    from flask_security.utils import hash_password

    from pgadmin.model import Role, User
    from pgadmin.setup import user_info

    from .baseline import create_baseline
    from .firebird_dialect import make_synchronous
    from .seed import seed_baseline

    email, password = user_info()

    salt = getattr(config, 'SECURITY_PASSWORD_SALT', None) \
        or base64.urlsafe_b64encode(os.urandom(32)).decode()
    secret = getattr(config, 'SECRET_KEY', None) \
        or base64.urlsafe_b64encode(os.urandom(32)).decode()
    app.config['SECURITY_PASSWORD_SALT'] = salt
    app.config['SECRET_KEY'] = secret
    if app.extensions.get('security') is None:
        Security(app, SQLAlchemyUserDatastore(db, User, Role),
                 register_blueprint=False)
    config.SECURITY_PASSWORD_SALT = salt
    config.SECRET_KEY = secret
    password_hash = hash_password(password)

    revision = create_baseline(db.engine, db.metadata)
    seed_baseline(db.session, schema_version=schema_version, email=email,
                  password_hash=password_hash, secret_key=secret,
                  password_salt=salt)
    db.session.commit()
    db.engine.dispose()   # no connection may hold the file while its write mode changes
    make_synchronous(db.engine.url.database)
    return revision
