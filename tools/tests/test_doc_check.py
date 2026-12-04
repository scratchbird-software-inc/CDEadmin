"""tools/doc_check.py: what a program can check about a document's references."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('doc_check', ROOT / 'tools' / 'doc_check.py')
doc_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doc_check)


def tree(tmp_path, monkeypatch):
    monkeypatch.setattr(doc_check, 'ROOT', tmp_path)
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'tools').mkdir()
    (tmp_path / 'tools' / 'real.py').write_text('')
    (tmp_path / 'docs' / 'other.md').write_text('')
    (tmp_path / 'docs' / 'pic.png').write_bytes(b'')
    (tmp_path / 'wiki').mkdir()
    (tmp_path / 'wiki' / 'Home.md').write_text('')


def test_a_markdown_document_with_a_missing_link_image_or_path_is_reported(tmp_path, monkeypatch):
    tree(tmp_path, monkeypatch)
    page = tmp_path / 'docs' / 'a.md'
    page.write_text('[ok](other.md) [bad](gone.md) ![ok](pic.png) ![bad](missing.png) [web](https://example.org/x) '
                    '`tools/real.py` `tools/gone.py` `tools/real.py:12` `web/x/*.js` `tools/real.py::fn`\n'
                    '```\n[in a fence](nothing.md) `tools/also_gone.py`\n```\n')
    found = {(p['kind'], p['ref']) for p in doc_check.check(page)}
    assert found == {('link', 'gone.md'), ('link', 'missing.png'), ('path', 'tools/gone.py')}


def test_a_github_wiki_links_a_page_by_name_without_the_extension(tmp_path, monkeypatch):
    tree(tmp_path, monkeypatch)
    page = tmp_path / 'wiki' / 'Other.md'
    page.write_text('[home](Home) [missing](Nowhere)')
    assert [(p['kind'], p['ref']) for p in doc_check.check(page)] == [('link', 'Nowhere')]


def test_a_restructuredtext_image_and_doc_reference_and_an_html_link_are_checked(tmp_path, monkeypatch):
    tree(tmp_path, monkeypatch)
    (tmp_path / 'docs' / 'en_US').mkdir()
    (tmp_path / 'docs' / 'en_US' / 'known.rst').write_text('')
    rst = tmp_path / 'docs' / 'en_US' / 'p.rst'
    rst.write_text('.. image:: ../pic.png\n.. image:: ../nope.png\n:doc:`known` :doc:`unknown`\n')
    assert {(p['kind'], p['ref']) for p in doc_check.check(rst)} == {('include', '../nope.png'), ('doc', 'unknown.rst')}
    html = tmp_path / 'docs' / 'p.html'
    html.write_text('<a href="other.md">x</a><img src="gone.png"><a href="#top">t</a><a href="https://e.org">e</a>')
    assert [(p['kind'], p['ref']) for p in doc_check.check(html)] == [('link', 'gone.png')]


def test_the_repository_documents_resolve_everything_they_point_to():
    assert doc_check.main([]) == 0
