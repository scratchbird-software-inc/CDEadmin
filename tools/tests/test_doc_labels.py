"""tools/doc_labels.py: which names a page puts in emphasis, and how the freshness report grades a review note."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


doc_labels = load('doc_labels')
doc_freshness = load('doc_freshness')


def test_emphasis_bold_and_literal_text_are_collected_and_menu_paths_are_split():
    text = ('Use *Create Table* and **Save notebook revision**, run ``cde_example_table`` from '
            '*View > Appearance and Accessibility…*. Not a label: *a*, ``x``, ``a/b/c``, ``1234``.')
    found = doc_labels.labels(text)
    assert 'Create Table' in found and 'Save notebook revision' in found and 'cde_example_table' in found
    assert 'View' not in found                       # shorter than five characters
    assert 'Appearance and Accessibility' in found   # the path is split at the arrow
    assert 'a/b/c' not in found and '1234' not in found and 'x' not in found


def test_a_label_is_looked_up_as_a_whole_string_after_normalising_case_and_ellipsis(monkeypatch):
    monkeypatch.setattr(doc_labels, '_corpus', ({'create table'}, {'cde_example_table', 'engine_versions.json'}))
    page = ROOT / 'tools' / 'tests' / '_label_page.rst'
    page.write_text('*Create Table…* and ``cde_example_table`` and *Missing Label* and ``engine_versions.json``.')
    try:
        result = doc_labels.scan(page)
    finally:
        page.unlink()
    assert result['missing'] == ['Missing Label'] and result['found'] == 3


def test_the_freshness_report_grades_a_review_by_what_its_own_note_says(tmp_path):
    def graded(text):
        path = tmp_path / 'p.rst'
        path.write_text(text)
        return doc_freshness.depth(path)
    mark = '*Documentation last reviewed: 4 December 2026. '
    assert graded(mark + 'Checked against the code that day: the pins match. Nothing was run.*') == 'code'
    assert graded(mark + 'Checked by a program that day: 90 of 100 labels found. The page was not compared with the interface.*') == 'program'
    assert graded(mark + 'Checked by a program that day. They may be renamed, so treat this page as **unverified**.*') == 'unverified'
    assert graded(mark + '**Out of date.** The dialog it describes was retired.*') == 'unverified'
