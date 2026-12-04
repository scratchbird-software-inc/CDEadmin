"""Favourite connections and recents (DM-CONN-08)."""
import json
import sys
import types
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.endpoints import favourites  # noqa: E402
from pgadmin.cdeadmin.endpoints.environment_tags import EXTENSION_SCHEMA  # noqa: E402
from pgadmin.cdeadmin.connection_state.recents import recent_connections  # noqa: E402
from pgadmin.cdeadmin.context_menu import endpoint_context_actions  # noqa: E402


def _server(data=None, schema=EXTENSION_SCHEMA):
    ext = types.SimpleNamespace(schema_reference=schema,
                                profile_data=json.dumps(data or {}))
    return types.SimpleNamespace(
        endpoint_profile=types.SimpleNamespace(extension_profile=ext)), ext


def test_flag_round_trips_and_keeps_other_choices():
    server, ext = _server({'environment_tag': 'Staging'})
    assert favourites.is_favourite(server) is False
    favourites.set_favourite(server, True)
    assert favourites.is_favourite(server) is True
    assert json.loads(ext.profile_data) == {
        'environment_tag': 'Staging', 'favourite': True}
    favourites.set_favourite(server, False)
    assert json.loads(ext.profile_data) == {'environment_tag': 'Staging'}


def test_foreign_extension_is_left_alone():
    server, ext = _server({'x': 1}, schema='other.schema')
    assert favourites.is_favourite(server) is False
    try:
        favourites.set_favourite(server, True)
        raise AssertionError('should refuse')
    except ValueError:
        pass
    assert json.loads(ext.profile_data) == {'x': 1}


class _Journal:
    def __init__(self, entries):
        self.entries_ = entries

    def entries(self, user_id, **kw):
        assert kw['kinds'] == ['connection.opened']
        return self.entries_


def test_recents_are_distinct_and_newest_first():
    rows = [
        {'subject_id': 'a', 'target': 'A', 'engine': 'sqlite', 'occurred_at': '3'},
        {'subject_id': 'b', 'target': 'B', 'engine': 'firebird', 'occurred_at': '2'},
        {'subject_id': 'a', 'target': 'A', 'engine': 'sqlite', 'occurred_at': '1'},
        {'subject_id': None, 'target': 'x', 'engine': None, 'occurred_at': '0'},
    ]
    got = recent_connections(_Journal(rows), 1, limit=5)
    assert [r['connection_id'] for r in got] == ['a', 'b']
    assert got[0]['name'] == 'A' and got[0]['at'] == '3'
    assert len(recent_connections(_Journal(rows), 1, limit=1)) == 1


def test_menu_offers_the_opposite_of_the_current_state():
    from pgadmin.cdeadmin.endpoints.profiles import registration_profile
    import pgadmin.cdeadmin.context_menu as cm
    profile = None
    for pid in ('sqlite-native', 'firebird-network', 'mysql-native'):
        try:
            profile = registration_profile(pid)
            break
        except Exception:
            continue
    assert profile is not None
    for fav, label, target in ((False, 'Add to favourites', True),
                               (True, 'Remove from favourites', False)):
        actions = endpoint_context_actions(profile, 'verified', favourite=fav)
        mine = [a for a in actions if a['handler'] == 'toggle_favourite']
        assert len(mine) == 1
        assert mine[0]['label'] == label
        assert mine[0]['arguments'] == {'favourite': target}
