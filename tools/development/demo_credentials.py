"""Save the demonstration passwords into the demo configuration, the way saving a connection password does.

Run by ``demo.sh`` inside the demo launcher (the application's own settings are already applied): it opens the
application, unlocks the demo vault, and for each registered demonstration server that has a password in
``runtime/connection_profiles.json`` stores it encrypted under the vault-derived key, so connecting does not prompt.
Only the demonstration passwords (``CDEadminDemo-2026!``) are stored; nothing else is read or changed.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / 'tools/reference_engine_demos'


def main(user_email, secret):
    sys.path.insert(0, str(ROOT / 'web'))
    import builtins
    builtins.SERVER_MODE = False
    import config
    from flask_login import login_user
    from pgadmin import create_app
    from pgadmin.cdeadmin.endpoints.service import EndpointService, service_for_app as endpoint_service_for_app
    from pgadmin.cdeadmin.user_config_db import get_user_config_db
    from pgadmin.model import Server, User, db

    document = json.loads((DEMO / 'runtime/connection_profiles.json').read_text())
    import os
    only = {name for name in os.environ.get('CDEADMIN_DEMO_ENGINES', '').split(',') if name}
    host = document.get('host', '127.0.0.1') if isinstance(document, dict) else '127.0.0.1'
    profiles = {item['name']: item for item in (document.get('profiles', document) if isinstance(document, dict) else document)
                if item.get('password') and (not only or item['engine'] in only)}
    app = create_app()
    stored, skipped = [], []
    with app.test_request_context('/'):
        ucfg = get_user_config_db()
        ucfg.unlock_and_authenticate(user_email, secret, secret, legacy_data_dir=config.DATA_DIR)
        user = User.query.filter_by(email=user_email).first()
        login_user(user)
        app.keyManager.set(ucfg.derived_session_crypt_key())
        service = endpoint_service_for_app(app)
        for server in Server.query.filter_by(user_id=user.id).all():
            item = profiles.get(server.name)
            if item is None:
                continue
            try:
                endpoint, profile = EndpointService._managed_endpoint(server)
            except Exception as error:  # not a provider-managed endpoint
                skipped.append(f'{server.name}: {error}')
                continue
            if not profile.get('secret_fields'):
                # A preserved PostgreSQL registration keeps the inherited saved-password form: the password is
                # encrypted under the key directly.
                from pgadmin.utils.crypto import encrypt
                server.password = encrypt(item['password'], app.keyManager.get())
                server.save_password = 1
                stored.append(server.name + ' (inherited form)')
                continue
            # An earlier version of this step wrote a malformed credential onto the database targets; targets carry no
            # credential of their own here (they use the server's), so clear it.
            for target in getattr(endpoint, 'database_targets', ()):
                target.registration_user = None
                target.registration_password = None
                target.registration_credentials = False
            # The application's own edit path: it tests the password against the running engine, binds the credential
            # reference records and encrypts under the vault-derived key, exactly as saving a password in the dialog.
            try:
                service.update_endpoint_profile(server, {
                    'name': server.name, 'host': host, 'port': item.get('port'), 'username': item.get('user'),
                    'password': item['password'], 'save_password': True})
                stored.append(server.name)
            except Exception as error:
                skipped.append(f'{server.name}: {error}')
                db.session.rollback()
        db.session.commit()
    print(json.dumps({'stored': stored, 'skipped': skipped}, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
