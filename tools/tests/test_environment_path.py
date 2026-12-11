import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'web')]
from pgadmin.cdeadmin.estate.environments import EnvironmentPath, check_path, describe  # noqa: E402
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError  # noqa: E402


def test_the_default_path_until_the_user_sets_one(tmp_path):
    path = EnvironmentPath(WorkStore(tmp_path / 'work.fdb'))
    assert path.get(1) == {'path': ['Development', 'Staging', 'Production'], 'is_default': True}
    assert path.set(1, ['development', 'QA', 'Staging', 'Production'])['path'] == ['Development', 'QA', 'Staging', 'Production']
    assert path.get(2)['is_default'] is True  # per user
    assert path.set(1, ['Staging', 'Production'])['path'] == ['Staging', 'Production']
    assert path.reset(1)['is_default'] is True


@pytest.mark.parametrize('names', [[], ['Personal'], ['Analysis', 'Production'], ['Staging', 'staging'], [''], 'Staging', [3],
                                   ['x' * 33], ['a%d' % i for i in range(9)]])
def test_a_bad_path_is_refused(names):
    with pytest.raises(WorkStoreError):
        check_path(names)


def test_the_page_lists_every_environment_once_with_its_connections():
    stored = {'path': ['Development', 'Staging', 'Production'], 'is_default': True}
    view = describe(stored, [(1, 'shop', 'Production'), (2, 'scratch', 'Personal'), (3, 'lab', 'qa'), (4, 'old', None),
                             (5, 'api', 'production')])
    assert [e['name'] for e in view['path']] == ['Development', 'Staging', 'Production']
    assert [c['name'] for c in view['path'][2]['connections']] == ['api', 'shop']
    assert [e['name'] for e in view['outside']] == ['Personal', 'Analysis', 'qa']
    assert [c['name'] for c in view['outside'][0]['connections']] == ['scratch']
    assert [c['name'] for c in view['untagged']] == ['old']


def test_a_custom_environment_moves_onto_the_path():
    view = describe({'path': ['qa', 'Production'], 'is_default': False}, [(1, 'lab', 'qa')])
    assert [e['name'] for e in view['path']] == ['qa', 'Production']
    assert 'qa' not in [e['name'] for e in view['outside']]
