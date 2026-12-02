"""Levels on jobs and job collections (docs/ANALYTICS_MODULE.md AD-3, AN-SHR-01 to AN-SHR-06), on the real Firebird store."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
import uuid
from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import BIJob, BIJobCollection, BIJobPlacement, Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi.access import BIPermissionDenied
from pgadmin.cdeadmin.bi.models import BIError
from pgadmin.cdeadmin.bi_jobs.access import JobAccess


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijobaccess')


@pytest.fixture()
def env(folder):
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    s = Session(eng)
    seed_baseline(s, schema_version=65, email='a@b.co', password_hash='x')
    s.commit()
    role = Role(name='analysts', description='')
    other_role = Role(name='ops', description='')
    guests = Role(name='guests', description='')
    s.add_all([role, other_role, guests])
    users = {}
    for name in ('owner', 'ann', 'bob', 'cy', 'dee'):
        u = User(email=f'{name}@x.co', username=name, password='x', active=True, auth_source=f'src-{name}')
        s.add(u)
        users[name] = u
    s.commit()
    users['ann'].roles.append(role)
    users['bob'].roles.append(role)
    users['dee'].roles.append(other_role)
    users['cy'].roles.append(guests)
    users['owner'].roles.extend([role, other_role, guests])    # a principal is offered only to people who share a role
    s.commit()
    projects = {}
    access = JobAccess(s, project_access=lambda ref, uid: projects.get((ref, uid)))
    now = datetime(2026, 12, 2)

    def job(name='J', project_ref=None):
        row = BIJob(id=str(uuid.uuid4()), user_id=users['owner'].id, type='private_local', name=name, status='WIP', revision=1,
                    project_ref=project_ref, model_json='{}', created_at=now, updated_at=now, version=1)
        s.add(row)
        s.commit()
        return row.id

    def collection(name='C', parent=None):
        row = BIJobCollection(id=str(uuid.uuid4()), user_id=users['owner'].id, parent_id=parent, name=name, description='',
                              created_at=now, updated_at=now)
        s.add(row)
        s.commit()
        return row.id

    def place(job_id, collection_id):
        s.add(BIJobPlacement(job_id=job_id, collection_id=collection_id))
        s.commit()
    ids = {k: v.id for k, v in users.items()}
    yield access, ids, job, collection, place, projects
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def test_a_job_with_no_grants_is_the_owners_alone_and_others_see_nothing(env):
    access, u, job, *_ = env
    j = job()
    assert access.level(u['owner'], j) == 'manage'
    for other in ('ann', 'bob', 'cy', 'dee'):
        assert access.level(u[other], j) is None
        with pytest.raises(BIError, match='unavailable'):          # no view access looks like a missing job
            access.require(u[other], j)
    with pytest.raises(BIError, match='unavailable'):
        access.require(u['owner'], 'no-such-job')


def test_direct_and_role_grants_take_the_highest_level(env):
    access, u, job, *_ = env
    j = job()
    a = access.access
    a.add_grant(u['owner'], 'job', 'bi-jobs', j, 'user', u['ann'], 'view')
    a.add_grant(u['owner'], 'job', 'bi-jobs', j, 'role', _role_id(access, 'analysts'), 'edit')
    assert access.level(u['ann'], j) == 'edit'       # view directly, edit through the analysts role: the highest applies
    assert access.level(u['bob'], j) == 'edit'
    assert access.level(u['cy'], j) is None and access.level(u['dee'], j) is None
    with pytest.raises(BIPermissionDenied):
        access.require(u['ann'], j, 'manage', 'share')
    assert access.require(u['ann'], j, 'edit') == 'edit'


def _role_id(access, name):
    return next(r['id'] for r in access.access.directory.search(1, '', ('role',), limit=None) if r['name'] == name)


def test_a_collection_grant_flows_down_until_an_override_stops_it(env):
    access, u, job, collection, place, _ = env
    top, inner = collection('top'), None
    inner = collection('inner', top)
    j1, j2 = job('in-inner'), job('overridden')
    place(j1, inner)
    place(j2, inner)
    a = access.access
    a.add_grant(u['owner'], 'collection', 'bi-jobs', top, 'user', u['cy'], 'view')
    assert access.level(u['cy'], j1) == 'view' and access.level(u['cy'], j2) == 'view'
    a.set_inherit(u['owner'], 'job', 'bi-jobs', j2, False)
    assert access.level(u['cy'], j2) is None and access.level(u['cy'], j1) == 'view'
    a.add_grant(u['owner'], 'job', 'bi-jobs', j2, 'user', u['cy'], 'edit')          # an override keeps its own grants
    assert access.level(u['cy'], j2) == 'edit'
    a.set_inherit(u['owner'], 'collection', 'bi-jobs', inner, False)               # stops the flow for everything inside it
    assert access.level(u['cy'], j1) is None


def test_the_project_role_maps_onto_a_level_and_the_highest_applies(env):
    access, u, job, _, _, projects = env
    j = job(project_ref='proj1')
    projects[('proj1', u['bob'])] = 'viewer'
    projects[('proj1', u['cy'])] = 'editor'
    projects[('proj1', u['dee'])] = 'manager'
    assert [access.level(u[n], j) for n in ('bob', 'cy', 'dee', 'ann')] == ['view', 'edit', 'manage', None]
    access.access.add_grant(u['owner'], 'job', 'bi-jobs', j, 'user', u['bob'], 'edit')
    assert access.level(u['bob'], j) == 'edit'
    assert job(project_ref=None) and access.level(u['cy'], job()) is None


def test_only_manage_may_grant_and_the_audit_records_every_change(env):
    access, u, job, *_ = env
    j = job('Quarterly')
    a = access.access
    g = a.add_grant(u['owner'], 'job', 'bi-jobs', j, 'user', u['ann'], 'edit')
    with pytest.raises(BIPermissionDenied):
        a.add_grant(u['ann'], 'job', 'bi-jobs', j, 'user', u['cy'], 'view')
    with pytest.raises(BIError, match='unavailable'):
        a.add_grant(u['cy'], 'job', 'bi-jobs', j, 'user', u['cy'], 'view')           # cannot even see it
    with pytest.raises(BIError):                                   # the owner is not offered as a principal of their own job
        a.add_grant(u['owner'], 'job', 'bi-jobs', j, 'user', u['owner'], 'view')
    a.update_grant(u['owner'], 'job', 'bi-jobs', j, g['grant_id'], 'manage')
    assert access.level(u['ann'], j) == 'manage'
    a.remove_grant(u['owner'], 'job', 'bi-jobs', j, g['grant_id'])
    assert access.level(u['ann'], j) is None
    trail = a.audit_trail(u['owner'], 'job', 'bi-jobs', j)
    assert [e['action'] for e in trail] == ['grant.remove', 'grant.update', 'grant.add']
    with pytest.raises(BIError):
        a.audit_trail(u['ann'], 'job', 'bi-jobs', j)


def test_owner_transfer_needs_the_typed_name_and_leaves_the_old_owner_edit_access(env):
    access, u, job, *_ = env
    j = job('Plan')
    a = access.access
    with pytest.raises(BIError, match='exact name'):
        a.transfer_owner(u['owner'], 'job', 'bi-jobs', j, u['ann'], confirm='plan')
    a.transfer_owner(u['owner'], 'job', 'bi-jobs', j, u['ann'], confirm='Plan')
    assert access.level(u['ann'], j) == 'manage' and access.level(u['owner'], j) == 'edit'


def test_principal_search_is_limited_to_the_callers_roles_and_never_returns_an_email(env):
    access, u, *_ = env
    seen = access.access.search_principals(u['ann'], '', None, 50)
    assert {(i['type'], i['name']) for i in seen} == {('role', 'analysts'), ('user', 'bob'), ('user', 'owner')}   # roles of ann, co-members only (not cy or dee)
    assert all(set(i) == {'type', 'id', 'name'} for i in seen)
    admin = access.access.search_principals(u['owner'], 'o', None, 50)
    assert all('email' not in i for i in admin)
    assert access.visible_ids(u['ann']) == {}
