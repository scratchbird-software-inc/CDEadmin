"""The masking engine of a masked copy (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05). Pure Python: no database."""
import datetime
import decimal
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.data_developer.masking import MaskingError, MaskingPlan, canonical  # noqa: E402
from pgadmin.cdeadmin.data_developer.suggestions import accepted_plan_rules, luhn, suggest_rules  # noqa: E402

KEY = b'k' * 32


def plan(rules, **kw):
    return MaskingPlan(rules, key=kw.pop('key', KEY), **kw)


def test_every_rule_does_what_it_says_and_null_stays_null_except_for_a_fixed_value():
    p = plan({'t': {'keep': 'keep', 'gone': 'null', 'const': {'rule': 'fixed', 'value': 'X'},
                    'hashed': {'rule': 'hash', 'length': 10}, 'num': {'rule': 'hash', 'as': 'integer', 'digits': 6},
                    'pick': {'rule': 'fake', 'values': ['a', 'b', 'c']},
                    'card': {'rule': 'partial', 'keep_first': 0, 'keep_last': 4}}})
    cols = ['keep', 'gone', 'const', 'hashed', 'num', 'pick', 'card']
    out = p.apply_batch('t', cols, [['k', 'g', 'c', 'secret', 42, 'v', '4111111111111111'], [None] * 7])
    first, nulls = out
    assert first[0] == 'k' and first[1] is None and first[2] == 'X'
    assert len(first[3]) == 10 and first[3] != 'secret' and isinstance(first[4], int) and 0 <= first[4] < 10 ** 6
    assert first[5] in 'abc' and first[6] == '*' * 12 + '1111'
    assert nulls == [None, None, 'X', None, None, None, None]                    # only a fixed value replaces NULL


def test_masking_is_deterministic_so_a_key_and_its_foreign_keys_still_join_and_other_keys_do_not():
    rules = {'customers': {'id': {'rule': 'hash', 'as': 'integer', 'domain': 'customer'}},
             'orders': {'customer_id': {'rule': 'hash', 'as': 'integer', 'domain': 'customer'},
                        'note': {'rule': 'hash'}},
             'invoices': {'customer_id': {'rule': 'hash', 'as': 'integer'}}}
    p = plan(rules)
    c = p.apply_batch('customers', ['id'], [[7], [8]])
    o = p.apply_batch('orders', ['customer_id', 'note'], [[7, 'x'], [8, 'x']])
    i = p.apply_batch('invoices', ['customer_id'], [[7]])
    assert [r[0] for r in c] == [r[0] for r in o] and c[0][0] != c[1][0]               # the same domain joins
    assert i[0][0] != c[0][0]                                                           # no shared domain: not the same value
    again = plan(rules).apply_batch('customers', ['id'], [[7], [8]])
    assert again == c                                                                   # the same key gives the same result
    other = plan(rules, key=b'z' * 32).apply_batch('customers', ['id'], [[7], [8]])
    assert other != c                                                                   # another key does not


def test_the_same_value_hashes_the_same_whatever_type_the_engine_gave_it():
    assert canonical(5) == canonical(5.0) == canonical(decimal.Decimal('5.00')) == 'n:5'
    assert canonical(decimal.Decimal('1.50')) == canonical(1.5) == 'n:1.5'
    assert canonical(None) is None and canonical(True) == 'b:1'
    assert canonical('é') == canonical('é')                                  # composed and decomposed text agree
    assert canonical(datetime.date(2026, 12, 6)) == 'd:2026-12-06' and canonical(b'\x01\xff') == 'x:01ff'
    p = plan({'t': {'v': {'rule': 'hash', 'domain': 'd'}}})
    assert len({p.apply_batch('t', ['v'], [[x]])[0][0] for x in (5, 5.0, decimal.Decimal('5'))}) == 1


def test_partial_masks_the_middle_keeps_the_length_and_masks_a_value_too_short_to_hide_anything_whole():
    p = plan({'t': {'v': {'rule': 'partial', 'keep_first': 2, 'keep_last': 2, 'mask_char': '#'}}})
    assert [r[0] for r in p.apply_batch('t', ['v'], [['abcdefgh'], ['abcd'], ['ab'], [12345678]])] == [
        'ab####gh', '####', '##', '12####78']


def test_shuffle_permutes_the_non_null_values_within_the_batch_the_same_way_for_the_same_key():
    p = plan({'t': {'v': 'shuffle'}})
    rows = [[i] for i in range(1, 21)] + [[None], [None]]
    out = [r[0] for r in p.apply_batch('t', ['v'], rows)]
    assert sorted(x for x in out if x is not None) == list(range(1, 21)) and out[-2:] == [None, None]
    assert out != list(range(1, 21)) + [None, None]
    assert [r[0] for r in plan({'t': {'v': 'shuffle'}}).apply_batch('t', ['v'], rows)] == out


@pytest.mark.parametrize('rules, message', [
    ({}, 'at least one table'), ({'t': {}}, 'columns and their rules'), ({'t': {'c': 'explode'}}, 'the rule is one of'),
    ({'t': {'c': {'rule': 'keep', 'extra': 1}}}, 'has no setting'), ({'t': {'c': {'rule': 'fixed'}}}, 'needs a value'),
    ({'t': {'c': {'rule': 'hash', 'length': 0}}}, 'hash length'), ({'t': {'c': {'rule': 'hash', 'as': 'integer', 'digits': 19}}}, 'digits'),
    ({'t': {'c': {'rule': 'hash', 'as': 'base64'}}}, 'hex or integer'), ({'t': {'c': {'rule': 'fake', 'values': []}}}, 'fake rule needs'),
    ({'t': {'c': {'rule': 'fake', 'values': [{'a': 1}]}}}, 'fake rule needs'),
    ({'t': {'c': {'rule': 'partial', 'mask_char': '**'}}}, 'one character'), ({'t': {'c': {'rule': 'partial', 'keep_first': -1}}}, 'keep_first'),
    ({'t': {'c': {'rule': 'hash', 'domain': 5}}}, 'domain'),
])
def test_a_rule_that_is_not_valid_is_refused_with_a_message_that_holds_no_value(rules, message):
    with pytest.raises(MaskingError, match=message):
        MaskingPlan(rules, key=KEY)


def test_a_null_rule_on_a_column_that_does_not_accept_null_and_a_short_key_are_refused():
    with pytest.raises(MaskingError, match='does not accept NULL'):
        plan({'t': {'c': 'null'}}, nullable={'t': {'c': False}})
    plan({'t': {'c': 'null'}}, nullable={'t': {'c': True}})
    with pytest.raises(MaskingError, match='16 bytes'):
        MaskingPlan({'t': {'c': 'keep'}}, key=b'short')
    with pytest.raises(MaskingError, match='does not have the 2 columns'):
        plan({'t': {'a': 'keep'}}).apply_batch('t', ['a', 'b'], [[1]])


def test_the_key_is_never_part_of_the_plan_or_the_report_only_a_fingerprint_that_recognises_it():
    p = plan({'t': {'v': {'rule': 'hash'}}})
    p.apply_batch('t', ['v'], [['x']])
    shown = str(p.to_dict()) + str(p.report())
    assert KEY.decode() not in shown and p.key_fingerprint in shown
    restored = MaskingPlan.from_dict(p.to_dict(), key=KEY)
    assert restored.apply_batch('t', ['v'], [['x']]) == p.apply_batch('t', ['v'], [['x']])
    with pytest.raises(MaskingError, match='not the key'):
        MaskingPlan.from_dict(p.to_dict(), key=b'z' * 32)
    with pytest.raises(MaskingError, match='not a masking plan'):
        MaskingPlan.from_dict({})
    assert MaskingPlan({'t': {'v': 'keep'}}).key_fingerprint != MaskingPlan({'t': {'v': 'keep'}}).key_fingerprint   # a made key is random


def test_a_wildcard_table_rule_covers_that_column_in_every_table_and_a_table_rule_wins():
    p = plan({'*': {'email': {'rule': 'hash'}}, 'staff': {'email': 'keep'}})
    assert p.apply_batch('staff', ['email'], [['a@x.org']])[0][0] == 'a@x.org'
    assert p.apply_batch('customers', ['email'], [['a@x.org']])[0][0] != 'a@x.org'


def test_the_report_says_what_was_done_lists_unmasked_columns_checks_counts_and_never_says_anonymous():
    p = plan({'t': {'email': {'rule': 'hash'}, 'note': 'null', 'kind': 'keep', 'amount': 'shuffle'}})
    p.apply_batch('t', ['email', 'note', 'kind', 'amount', 'free_text'], [['a@x', 'n', 'k', 1, 'private'], [None, 'n', 'k', 2, 'private']])
    p.apply_batch('t', ['email', 'note', 'kind', 'amount', 'free_text'], [['b@x', 'n', 'k', 3, 'private']])
    report = p.report(source_rows={'t': 3}, target_rows={'t': 3})
    table = report['tables']['t']
    assert table['rows_masked'] == 3 and table['batches'] == 2 and table['row_counts_match'] is True
    assert table['columns']['email'] == {'rule': 'hash', 'masked': 2, 'kept': 0, 'nulled': 0, 'null_in': 1, 'fixed': 0,
                                         'deterministic': True, 'domain': '(this column only)'}
    assert table['columns']['note']['nulled'] == 3 and table['columns']['kind']['kept'] == 3
    assert table['columns']['amount']['scope'] == 'within each batch of the copy'
    assert table['unmasked'] == [{'column': 'free_text', 'values_copied_as_they_are': 3}] and report['unmasked_columns'] == 1
    assert 'not anonymisation' in report['statement'] and 'anonymous' not in report['statement'].replace('not anonymisation', '')
    assert plan({'t': {'v': 'keep'}}).report(source_rows={'t': 2}, target_rows={'t': 1})['tables']['t']['row_counts_match'] is False


# ---- suggestions (DD-TD-04) -----------------------------------------------------------------------------------------------

def test_suggestions_come_from_names_and_say_why_and_a_column_nothing_matches_gets_none():
    columns = [{'table': 'u', 'name': n} for n in ('password_hash', 'email', 'first_name', 'last_name', 'phone', 'card_number', 'ssn',
                                                  'date_of_birth', 'salary', 'customer_id', 'colour', 'sin', 'business')]
    got = {s['column']: s for s in suggest_rules(columns)}
    assert got['password_hash']['rule'] == {'rule': 'null'} and got['email']['rule']['rule'] == 'hash'
    assert got['first_name']['rule']['rule'] == 'fake' and 'Alex' in got['first_name']['rule']['values']
    assert got['phone']['rule']['rule'] == 'partial' and got['card_number']['rule']['keep_last'] == 4
    assert got['ssn']['rule']['rule'] == 'hash' and got['date_of_birth']['rule'] == {'rule': 'shuffle'}
    assert got['customer_id']['rule'] == {'rule': 'keep'} and 'one domain' in got['customer_id']['reason']
    assert got['sin']['rule']['rule'] == 'hash' and 'colour' not in got and 'business' not in got
    assert all(s['basis'] == 'name' and s['reason'] for s in got.values())


def test_suggestions_read_sample_values_and_content_beats_a_misleading_name():
    assert luhn('4111111111111111') and not luhn('4111111111111112') and not luhn('12345')
    samples = {('t', 'notes'): ['a@b.org', 'c@d.org', 'e@f.org', 'plain'], ('t', 'ref'): ['4111 1111 1111 1111', '5500-0000-0000-0004', '4012888888881881'],
               ('t', 'contact'): ['+1 (555) 123-4567', '555-123-4567', '5551234567x', '555 123 4567'], ('t', 'comment'): ['hello', 'world', 'again']}
    columns = [{'table': 't', 'name': n} for n in ('notes', 'ref', 'contact', 'comment', 'email')]
    got = {s['column']: s for s in suggest_rules(columns, {**samples, ('t', 'email'): ['not', 'an', 'address', 'at all']})}
    assert got['notes']['rule']['rule'] == 'hash' and got['notes']['basis'] == 'content'
    assert got['ref']['rule']['keep_last'] == 4 and got['contact']['rule']['rule'] == 'partial' and 'comment' not in got
    assert got['email']['basis'] == 'name'                                               # the values do not look like addresses
    both = {s['column']: s for s in suggest_rules([{'table': 't', 'name': 'email'}], {('t', 'email'): ['a@b.org', 'c@d.org', 'e@f.org']})}
    assert both['email']['basis'] == 'name and content'
    mismatch = suggest_rules([{'table': 't', 'name': 'first_name'}], {('t', 'first_name'): ['a@b.org', 'c@d.org', 'e@f.org']})[0]
    assert mismatch['basis'] == 'content' and 'the name suggests' in mismatch['reason']
    assert suggest_rules([{'table': 't', 'name': 'x'}], {('t', 'x'): ['a@b.org']}) == []   # too few samples to judge


def test_only_what_the_person_accepts_becomes_a_plan_and_a_key_column_flag_is_honoured():
    columns = [{'table': 'u', 'name': 'email'}, {'table': 'u', 'name': 'phone'}, {'table': 'u', 'name': 'code', 'key': True}]
    found = suggest_rules(columns)
    assert {s['column']: s['rule']['rule'] for s in found}['code'] == 'keep'
    rules = accepted_plan_rules(found, [('u', 'email')])
    assert rules == {'u': {'email': {'rule': 'hash', 'length': 16}}}
    masked = MaskingPlan(rules, key=KEY).apply_batch('u', ['email', 'phone'], [['a@b.org', '555-1111']])[0]
    assert masked[0] != 'a@b.org' and masked[1] == '555-1111'                           # the phone rule was not accepted
