"""The MAINTAIN privilege exists from PostgreSQL 17: every list that offers it carries the gate.

Recorded as a form gap until 2026-12-24 ("a single multiselect option cannot be
version-gated"); the option-level ``version`` gate already covered it.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ui_descriptors import UIDescriptorService  # noqa: E402


def _maintain(options):
    return [o for o in options if isinstance(o, dict) and o.get('value') == 'MAINTAIN']


def _lists(bundle):
    dialect = bundle['options']['dialect']['privileges']
    yield 'table', dialect['table']
    yield 'view', dialect['view']


def test_maintain_is_offered_from_postgresql_17_only():
    service = UIDescriptorService()
    for version, offered in (('16.9', False), ('17.0', True), ('18.3', True)):
        bundle = service.resolve_for_version('postgresql', version)
        for kind, options in _lists(bundle):
            found = _maintain(options)
            assert len(found) == 1, (kind, version)
            assert found[0]['available'] is offered, (kind, version)
            assert ('unavailable_reason' in found[0]) is (not offered)


def test_no_postgresql_privilege_list_offers_maintain_ungated():
    bundle = UIDescriptorService().resolve_for_version('postgresql', '16.9')
    for kind, options in bundle['options']['dialect']['privileges'].items():
        assert 'MAINTAIN' not in [o for o in options if isinstance(o, str)], kind
