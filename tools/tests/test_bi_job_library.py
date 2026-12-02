"""Organising jobs: collections, placement, tags, pins, trash, duplicate, and the library list (AN-LIB, AD-2)."""
import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError, NotPermitted
from pgadmin.cdeadmin.bi_jobs.library import BIJobLibrary
from pgadmin.cdeadmin.bi_jobs.service import BIJobService, JobFrozen, JobNotFound

CONN = {'connection_ref': '7:main', 'server_id': 7, 'database_target_id': 'tgt1', 'label': 'pg / sales', 'engine': 'PostgreSQL',
        'account_name': 'sales_ro', 'database_name': 'sales'}
DS = {'name': 'orders', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.orders'},
      'columns': [{'name': 'order_id', 'primary_key': True}, {'name': 'amount'}],
      'cache': {'refresh': {'triggers': [{'kind': 'interval', 'seconds': 900}]}}}


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijoblib')


@pytest.fixture()
def env(folder):
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    s = Session(eng)
    seed_baseline(s, schema_version=69, email='a@b.co', password_hash='x')
    s.commit()
    team = Role(name='team', description='')
    s.add(team)
    users = {}
    for name in ('owner', 'ann', 'bob'):
        u = User(email=f'{name}@x.co', username=name, password='x', active=True, auth_source=f'src-{name}')
        s.add(u)
        users[name] = u
    s.commit()
    for u in users.values():
        u.roles.append(team)
    s.commit()
    purged = []
    service = BIJobService(s, purge_cache=lambda job_id, ds: purged.append((job_id, ds['name'])))
    ids = {k: v.id for k, v in users.items()}
    yield service, BIJobLibrary(service), ids, purged
    s.close()
    eng.dispose()
    import gc
    gc.collect()


def approved(service, user, name='Approved'):
    job = service.create(user, name=name)
    service.set_connections(user, job['job_id'], [CONN])
    service.set_datasource(user, job['job_id'], DS)
    service.set_display(user, job['job_id'], {'name': 'Orders', 'kind': 'chart', 'profile': 'chart.basic@1', 'datasources': ['orders']})
    for target in ('DRAFT', 'PENDING', 'APPROVED'):
        service.move_status(user, job['job_id'], target)
    return job['job_id']


def test_collections_nest_to_sixteen_keep_sibling_names_unique_and_never_move_into_themselves(env):
    service, lib, u, _ = env
    a = lib.create_collection(u['owner'], name='Sales')['collection_id']
    b = lib.create_collection(u['owner'], name='EMEA', parent_id=a)['collection_id']
    with pytest.raises(BIJobError, match='already exists'):
        lib.create_collection(u['owner'], name='sales')                      # sibling names are unique, ignoring case
    assert lib.create_collection(u['owner'], name='Sales', parent_id=b)       # the same name one level down is fine
    with pytest.raises(BIJobError, match='itself or a collection inside'):
        lib.move_collection(u['owner'], a, b)
    parent = None
    for i in range(16):
        parent = lib.create_collection(u['owner'], name=f'd{i}', parent_id=parent)['collection_id']
    with pytest.raises(BIJobError, match='at most 16'):
        lib.create_collection(u['owner'], name='too deep', parent_id=parent)
    with pytest.raises(BIJobError, match='empty the collection'):
        lib.delete_collection(u['owner'], a)
    assert lib.rename_collection(u['owner'], b, 'Europe')['name'] == 'Europe'
    with pytest.raises(JobNotFound):                                         # nobody else sees it
        lib.rename_collection(u['ann'], b, 'x')


def test_filing_tagging_and_pinning_never_change_a_jobs_version_even_when_it_is_frozen(env):
    service, lib, u, _ = env
    job = approved(service, u['owner'])
    folder = lib.create_collection(u['owner'], name='Quarter')['collection_id']
    before = service.get(u['owner'], job)
    lib.move_job(u['owner'], job, folder)
    lib.add_tag(u['owner'], job, 'finance')
    lib.set_flag(u['owner'], job, 'pinned', True)
    after = service.get(u['owner'], job)
    assert (after['version'], after['revision'], after['updated_at'], after['status']) == (
        before['version'], before['revision'], before['updated_at'], 'APPROVED')
    assert after['tags'] == ['finance'] and lib.placement(job) == folder
    with pytest.raises(JobFrozen):
        lib.rename_job(u['owner'], job, 'New name')                          # a rename is content; a new revision does it
    assert service.get(u['owner'], job)['name'] == 'Approved'


def test_a_viewer_may_bookmark_and_open_but_not_tag_move_or_trash(env):
    service, lib, u, _ = env
    job = service.create(u['owner'], name='Shared')['job_id']
    service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u['ann'], 'view')
    assert lib.set_flag(u['ann'], job, 'bookmarked', True)['bookmarked'] is True
    lib.opened(u['ann'], job)
    assert lib.recents(u['ann']) == [job]
    for call in (lambda: lib.add_tag(u['ann'], job, 't'), lambda: lib.move_job(u['ann'], job, None),
                 lambda: lib.trash(u['ann'], job), lambda: lib.duplicate_job(u['ann'], job)):
        with pytest.raises(NotPermitted):
            call()
    with pytest.raises(JobNotFound):
        lib.set_flag(u['bob'], job, 'pinned', True)                          # no access: the job does not exist for them
    assert service.get(u['owner'], job)['version'] == 1


def test_tags_are_added_removed_renamed_and_deleted_within_what_the_user_may_edit(env):
    service, lib, u, _ = env
    mine = service.create(u['owner'], name='Mine')['job_id']
    other = service.create(u['bob'], name='Bobs')['job_id']
    service.access.access.add_grant(u['bob'], 'job', 'bi-jobs', other, 'user', u['owner'], 'view')
    lib.add_tag(u['owner'], mine, 'Weekly  report')
    assert lib.add_tag(u['owner'], mine, 'weekly report') == ['Weekly report']      # same tag, spaces folded, case-insensitive
    lib.add_tag(u['bob'], other, 'Weekly report')
    assert lib.tag_counts(u['owner']) == [{'tag': 'Weekly report', 'count': 2}]
    assert lib.rename_tag(u['owner'], 'Weekly report', 'Monthly') == 1           # only the job the owner may edit changes
    assert service.get(u['bob'], other)['tags'] == ['Weekly report']
    assert lib.delete_tag(u['owner'], 'Monthly') == 1
    assert lib.remove_tag(u['bob'], other, 'Weekly report') == []


def test_the_library_list_searches_all_words_sorts_and_puts_pinned_first(env):
    service, lib, u, _ = env
    a = service.create(u['owner'], name='Alpha sales', description='north region')['job_id']
    b = service.create(u['owner'], name='Beta ops')['job_id']
    c = service.create(u['owner'], name='Gamma sales')['job_id']
    lib.add_tag(u['owner'], b, 'weekly')
    lib.set_flag(u['owner'], c, 'pinned', True)
    lib.set_flag(u['owner'], b, 'bookmarked', True)
    names = lambda **kw: [j['name'] for j in lib.items(u['owner'], **kw)]    # noqa: E731
    assert names(sort='title') == ['Gamma sales', 'Alpha sales', 'Beta ops']  # pinned first, then by title
    assert names(text='sales north', sort='title') == ['Alpha sales']        # AND of words over name, description and tags
    assert names(tag='weekly') == ['Beta ops'] and names(bookmarked=True) == ['Beta ops']
    folder = lib.create_collection(u['owner'], name='F')['collection_id']
    lib.move_job(u['owner'], a, folder)
    assert names(collection_id=folder) == ['Alpha sales']
    assert all(j['level'] == 'manage' and j['is_owner'] for j in lib.items(u['owner']))
    assert lib.items(u['ann']) == []                                         # nothing is visible without a grant
    assert a and b and c


def test_trash_restore_and_permanent_deletion_need_manage_typed_confirmation_and_respect_the_allowance(env):
    service, lib, u, purged = env
    job = service.create(u['owner'], name='Draft one')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, DS)
    lib.trash(u['owner'], job)
    assert service.list(u['owner']) == [] and [j['job_id'] for j in lib.trashed(u['owner'])] == [job]
    assert lib.restore(u['owner'], job)['trashed'] is False and [j['job_id'] for j in service.list(u['owner'])] == [job]
    lib.trash(u['owner'], job)
    with pytest.raises(BIJobError, match='exact name'):
        lib.delete_permanently(u['owner'], job, 'draft one')
    lib.delete_permanently(u['owner'], job, 'Draft one')
    assert purged == [(job, 'orders')]                                       # its caches go with it
    with pytest.raises(JobNotFound):
        service.get(u['owner'], job)
    with pytest.raises(BIJobError, match='EMPTY'):
        lib.empty_trash(u['owner'], 'yes')
    other = service.create(u['owner'], name='Other')['job_id']
    lib.trash(u['owner'], other)
    assert lib.empty_trash(u['owner'], 'EMPTY') == 1


def test_an_approved_job_is_never_trashed_and_the_allowance_is_enforced_without_a_timed_purge(env):
    service, lib, u, _ = env
    job = approved(service, u['owner'])
    with pytest.raises(JobFrozen, match='archived'):
        lib.trash(u['owner'], job)
    small = service.create(u['owner'], name='Small')['job_id']
    lib.set_trash_limit(u['owner'], 10)
    with pytest.raises(JobFrozen, match='allowance'):
        lib.trash(u['owner'], small)
    lib.set_trash_limit(u['owner'], 10 ** 6)
    lib.trash(u['owner'], small)
    assert lib.trash_used(u['owner']) > 0
    with pytest.raises(BIJobError):
        lib.set_trash_limit(u['owner'], -1)


def test_duplicate_makes_a_new_wip_job_owned_by_the_caller_with_no_approval_and_empty_caches(env):
    service, lib, u, _ = env
    job = approved(service, u['owner'])
    lib.add_tag(u['owner'], job, 'keep')
    service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u['ann'], 'edit')
    copy = lib.duplicate_job(u['ann'], job)
    assert copy['job_id'] != job and copy['status'] == 'WIP' and copy['revision'] == 1 and copy['approval'] is None
    assert copy['is_owner'] is True and copy['name'] == 'Approved (copy)' and copy['tags'] == ['keep']
    assert [c['connection_ref'] for c in copy['connections']] == ['7:main'] and copy['project_ref'] is None
    assert service.get(u['owner'], job)['status'] == 'APPROVED'
