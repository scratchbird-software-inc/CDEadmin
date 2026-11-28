"""The SQL editor says what a Firebird failure was, from fixed texts, never from the statement."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.providers.firebird.error_diagnostics import describe_codes  # noqa: E402


def test_a_typo_in_a_string_literal_explains_itself():
    text = describe_codes((335544569, 335544436, 335544634))
    assert 'Token unknown' in text and 'single quotes' in text and '335544634' in text


def test_unknown_codes_are_listed_without_a_meaning_and_none_gives_nothing():
    assert describe_codes((1,)) == 'Firebird status codes 1.'
    assert describe_codes(()) == ''


def test_no_text_comes_from_the_statement():
    assert describe_codes((335544634,)).count('"') == 0
