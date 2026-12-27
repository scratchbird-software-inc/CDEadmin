"""An Administrator holds every permission, including the ones the application registers beyond pgAdmin's own list (report.template.edit,
design.cube.accept, the AI permissions). ``User`` used flask-security's plain ``UserMixin``, so the ``CustomUserMixin`` bypass was never applied
and an Administrator was refused them: found 2026-12-27 in the running demo, where the Reporting template controls were missing for the
Administrator account."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.model import Role, User  # noqa: E402


def user_with(*names, permissions=()):
    roles = [Role(name=name, description=name, permissions=list(permissions)) for name in names]
    user = User(username='u', email='u@local.invalid', active=True)
    user.roles = roles
    return user


def test_administrator_holds_registered_permissions():
    admin = user_with('Administrator')
    for permission in ('report.template.edit', 'report.template.approve', 'design.cube.accept', 'tools_query_tool'):
        assert admin.has_permission(permission), permission


def test_an_ordinary_user_holds_only_granted_permissions():
    user = user_with('User', permissions=('tools_query_tool',))
    assert user.has_permission('tools_query_tool')
    assert not user.has_permission('report.template.edit')
