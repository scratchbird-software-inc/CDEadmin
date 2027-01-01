"""Markdown and HTML report writers (foundation F5; REPORTING.md section 7)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))

from pgadmin.cdeadmin.report_engine import (  # noqa: E402
    ChartUnavailable, Document, DocumentError, Gap, Heading, Image, Meta,
    PageBreak, Paragraph, Prompt, Run, SignOff, SignOffEntry, Table,
    TableOfContents, write_html, write_markdown,
)

GOLDEN = ROOT / 'tools' / 'tests' / 'fixtures' / 'report_writers'
PNG = (b'\x89PNG\r\n\x1a\n' + b'\x00' * 16)


def incident_report():
    return Document(
        Meta('Incident report INC-14', template_name='Incident report',
             template_version=4, generated_at='2026-12-03 09:40',
             as_of='2026-12-03 09:30', author='J. Okafor',
             classification='Internal'),
        [
            TableOfContents(2),
            Heading(1, 'Summary'),
            Paragraph([Run('On '), Run('2 Dec', bold=True),
                       Run(' the '), Run('nightly-backup', code=True),
                       Run(' service on db-host-3 failed; it was '),
                       Run('resolved', italic=True), Run(' after 4 h.')]),
            Heading(2, 'Timeline'),
            Table(('Time', 'Event', 'Source'),
                  [('02:00', 'Backup started', 'Job run'),
                   ('02:41', 'Backup failed | disk full', 'Alert')],
                  caption='What Studio saw', right_align=(0,)),
            Heading(1, 'Impact'),
            Prompt('Who or what was affected, and for how long?'),
            Heading(1, 'Root cause'),
            Prompt('Root cause, in plain words.', 'The /data volume filled.'),
            Gap(),
            Heading(1, 'Evidence', ),
            Image(PNG, 'image/png', 'Rack R12 front', caption='Rack R12'),
            ChartUnavailable('The display is not available', 'Backup duration'),
            PageBreak(),
            Heading(1, 'Sign-off'),
            SignOff([SignOffEntry('A. Chen', 'DBA lead', 'approved',
                                  '2026-12-03 10:02', 4),
                     SignOffEntry('M. Diaz', 'Head of IT', 'pending')]),
        ])


class GoldenTests(unittest.TestCase):
    """The text for a fixed document is exactly the stored file."""

    def check(self, name, text):
        path = GOLDEN / name
        if not path.exists():           # first run writes it; then it is kept
            path.write_text(text)
        self.assertEqual(path.read_text(), text)

    def test_markdown(self):
        result = write_markdown(incident_report())
        self.check('incident.md', result.text)
        self.assertEqual({'image-1.png': PNG}, result.assets)

    def test_html(self):
        self.check('incident.html', write_html(incident_report()))

    def test_the_same_document_gives_the_same_text(self):
        self.assertEqual(write_markdown(incident_report()).text,
                         write_markdown(incident_report()).text)
        self.assertEqual(write_html(incident_report()),
                         write_html(incident_report()))


class MarkdownTests(unittest.TestCase):
    def md(self, *blocks, **meta):
        return write_markdown(Document(Meta('T', **meta), blocks)).text

    def test_special_characters_are_shown_as_written(self):
        text = self.md(Paragraph('a*b_c [x] <t> # | ~ `q` \\'))
        self.assertIn('a\\*b\\_c \\[x\\] \\<t\\> # \\| \\~ \\`q\\` \\\\', text)

    def test_a_line_that_looks_like_markdown_is_escaped(self):
        for line, want in (('# not a heading', '\\# not a heading'),
                           ('- not a list', '\\- not a list'),
                           ('1. not a list', '\\1. not a list'),
                           ('> not a quote', '\\> not a quote')):
            self.assertIn(want, self.md(Paragraph(line)).split('\n'))

    def test_table_cells_escape_pipes_and_newlines(self):
        text = self.md(Table(('A|B',), [('x|y\nz',)]))
        self.assertIn('| A\\|B |', text)
        self.assertIn('| x\\|y<br>z |', text)

    def test_links_are_web_or_mail_only(self):
        good = self.md(Paragraph([Run('site', link='https://example.com/a b')]))
        self.assertNotIn('](https://example.com/a b)', good)   # not safe: space
        self.assertIn('site', good)
        ok = self.md(Paragraph([Run('site', link='https://example.com/x(1)')]))
        self.assertIn('[site](https://example.com/x%281%29)', ok)
        for bad in ('javascript:alert(1)', 'data:text/html,x',
                    'file:///etc/passwd', '//evil.example'):
            text = self.md(Paragraph([Run('click', link=bad)]))
            self.assertNotIn('](', text)
            self.assertIn('click', text)

    def test_code_span_survives_backticks(self):
        self.assertIn('``a`b``', self.md(Paragraph([Run('a`b', code=True)])))
        self.assertIn('`` `x ``', self.md(Paragraph([Run('`x', code=True)])))

    def test_formatting_keeps_spaces_outside_the_marks(self):
        text = self.md(Paragraph([Run(' bold ', bold=True)]))
        self.assertIn(' **bold** ', text)

    def test_sensitive_blocks_are_omitted_unless_chosen(self):
        doc = Document(Meta('T'), [Heading(1, 'Names', sensitive=True),
                                   Paragraph('secret', sensitive=True),
                                   Paragraph('public')])
        text = write_markdown(doc).text
        self.assertNotIn('secret', text)
        self.assertNotIn('Names', text)
        self.assertEqual(2, text.count('Sensitive content omitted'))
        self.assertIn('public', text)
        full = write_markdown(doc, include_sensitive=True).text
        self.assertIn('secret', full)
        self.assertIn('Names', full)

    def test_unfilled_prompt_shows_its_guidance_and_gap_is_visible(self):
        text = self.md(Prompt('Say what happened'), Gap('No access to this data'))
        self.assertIn('> **To be written:** Say what happened', text)
        self.assertIn('> *No access to this data*', text)

    def test_table_of_contents_links_match_heading_numbering(self):
        text = self.md(TableOfContents(2), Heading(1, 'Summary'),
                       Heading(2, 'Detail'), Heading(1, 'Summary'),
                       Heading(3, 'Too deep'))
        self.assertIn('- [Summary](#summary)', text)
        self.assertIn('  - [Detail](#detail)', text)
        self.assertIn('- [Summary](#summary-1)', text)
        self.assertNotIn('Too deep](', text)

    def test_images_are_returned_beside_the_text(self):
        result = write_markdown(Document(Meta('T'), [
            Image(PNG, 'image/png', 'A'), Image(PNG, 'image/png', 'B')]))
        self.assertIn('![A](image-1.png)', result.text)
        self.assertIn('![B](image-2.png)', result.text)
        self.assertEqual({'image-1.png', 'image-2.png'}, set(result.assets))

    def test_classification_marks_the_top_and_the_foot(self):
        text = self.md(Paragraph('x'), classification='Confidential')
        self.assertTrue(text.startswith('> **Classification: Confidential**'))
        self.assertTrue(text.rstrip().endswith(
            '**Classification: Confidential**'))


class HtmlTests(unittest.TestCase):
    def html(self, *blocks, **meta):
        return write_html(Document(Meta(meta.pop('title', 'T'), **meta),
                                   blocks))

    def test_all_text_is_escaped(self):
        page = self.html(Paragraph('<script>alert(1)</script> & "q"'),
                         Heading(1, '<b>x</b>'), title='<i>t</i>',
                         author='<u>me</u>')
        self.assertNotIn('<script>', page)
        self.assertNotIn('<b>x</b>', page)
        self.assertNotIn('<i>t</i>', page)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;q&quot;',
                      page)
        # the writer's own markup is the only markup
        self.assertEqual(0, len(re.findall(r'<script', page)))

    def test_no_script_or_event_handler_is_ever_written(self):
        page = write_html(incident_report())
        self.assertNotIn('<script', page.lower())
        self.assertNotRegex(page, r'\son\w+\s*=')

    def test_links_are_web_or_mail_only(self):
        page = self.html(Paragraph([
            Run('ok', link='https://example.com/?a=1&b=2'),
            Run('bad', link='javascript:alert(1)')]))
        self.assertIn('<a href="https://example.com/?a=1&amp;b=2"', page)
        self.assertNotIn('javascript:', page)

    def test_alternative_text_and_data_address_for_images(self):
        page = self.html(Image(PNG, 'image/png', 'Rack "front"',
                               caption='Cap'))
        self.assertIn('alt="Rack &quot;front&quot;"', page)
        self.assertIn('src="data:image/png;base64,', page)
        self.assertIn('<figcaption>Cap</figcaption>', page)

    def test_table_is_a_real_table_with_right_alignment(self):
        page = self.html(Table(('N', 'Name'), [('1', 'a')], right_align=(0,)))
        self.assertIn('<th class="num">N</th>', page)
        self.assertIn('<td class="num">1</td>', page)
        self.assertIn('<td>a</td>', page)

    def test_language_and_title(self):
        page = write_html(Document(Meta('Rapport', language='fr'), []))
        self.assertIn('<html lang="fr">', page)
        self.assertIn('<title>Rapport</title>', page)

    def test_sensitive_blocks_are_omitted_unless_chosen(self):
        doc = Document(Meta('T'), [Paragraph('secret', sensitive=True)])
        self.assertNotIn('secret', write_html(doc))
        self.assertIn('Sensitive content omitted', write_html(doc))
        self.assertIn('secret', write_html(doc, include_sensitive=True))

    def test_table_of_contents_points_at_heading_ids(self):
        page = self.html(TableOfContents(2), Heading(1, 'Summary'),
                         Heading(1, 'Summary'))
        self.assertIn('href="#h-summary"', page)
        self.assertIn('href="#h-summary-1"', page)
        self.assertIn('id="h-summary"', page)
        self.assertIn('id="h-summary-1"', page)

    def test_sign_off_is_a_table_in_order(self):
        page = self.html(SignOff([SignOffEntry('A', 'r', 'approved', 't', 2),
                                  SignOffEntry('B', 'r', 'changes_requested')]))
        self.assertLess(page.index('>A<'), page.index('>B<'))
        self.assertIn('Approved', page)
        self.assertIn('Changes requested', page)


class ModelTests(unittest.TestCase):
    def test_a_malformed_document_is_refused_not_guessed(self):
        bad = (
            lambda: Heading(0, 'x'), lambda: Heading(5, 'x'),
            lambda: Heading(1, ' '),
            lambda: Table((), []),
            lambda: Table(('a',), [('1', '2')]),
            lambda: Table(('a',), [('1',)], right_align=(3,)),
            lambda: Image(PNG, 'image/svg+xml', 'x'),
            lambda: Image(b'', 'image/png', 'x'),
            lambda: Image(PNG, 'image/png', ''),
            lambda: ChartUnavailable('why', ''),
            lambda: TableOfContents(9),
            lambda: SignOffEntry('A', 'r', 'maybe'),
            lambda: Document(Meta('T'), ['text']),
            lambda: Meta(' '),
        )
        for make in bad:
            with self.assertRaises(DocumentError):
                make()

    def test_writers_take_documents_only(self):
        with self.assertRaises(TypeError):
            write_markdown('text')
        with self.assertRaises(TypeError):
            write_html('text')


if __name__ == '__main__':
    unittest.main()
