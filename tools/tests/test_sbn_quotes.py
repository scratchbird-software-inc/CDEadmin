##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""Quotation marks in a text survive writing and reading (standard, language reference: a doubled quote is one quote, and a quoted value stays on its line)."""

import pytest

from pgadmin.cdeadmin.ddn_render import parse, short_form
from pgadmin.cdeadmin.workspace import ddn_source, diagram_edit

TEXTS = ['"Hello" he said', '""', '"', '"all"', 'a "b"', '"a" "b"', '{"type":"x"}', 'say """three""" now', '"""', 'back\\slash \\n', "it's", '"x"::"y"', ' """ ', '']


@pytest.mark.parametrize('text', TEXTS)
def test_a_text_is_read_as_it_was_written_and_the_next_line_is_kept(text):
    written = ddn_source.header('x') + ddn_source.declaration('element', 'a', 'note', {'title': text, 'next': 'kept'})
    assert parse.read_document(written)['records'][0].props == {'id': 'a', 'title': text, 'next': 'kept'}
    assert not any(diagram_edit.Source(written).inside)


@pytest.mark.parametrize('text', [*TEXTS, 'one\ntwo', '"a" b\n  "c"\n"""d"""', 'ends with "\n"'])
def test_the_long_form_of_a_short_text_keeps_every_quotation_mark(text):
    line = 'element "a" as "note"\n    with\n        title %s\n        next "kept"\n' % short_form.quoted(text)
    assert parse.read_document('version sbnd_v1.00\n' + line)['records'][0].props == {'title': text, 'next': 'kept'}


def test_a_text_in_three_quotes_over_several_lines_is_still_read():
    written = 'version sbnd_v1.00\nelement "a" as "note"\n    with\n        definition """\nfirst\n  "two"\n"""\n        next "kept"\n'
    assert parse.read_document(written)['records'][0].props == {'definition': '\nfirst\n  "two"\n', 'next': 'kept'}
    assert diagram_edit.Source(written).inside == [False] * 4 + [True] * 3 + [False] * 2
