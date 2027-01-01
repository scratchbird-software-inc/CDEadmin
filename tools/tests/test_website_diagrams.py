"""The website's diagrams are right for the notation's own verifier, and their drawings are what Studio's renderer makes of them now."""
import importlib.util
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('website_diagrams', ROOT / 'tools/website/diagrams.py')
diagrams = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(diagrams)
SOURCES = sorted(diagrams.FOLDER.glob('*.sbnd'))


def test_every_drawing_is_up_to_date():
    assert SOURCES
    for path in SOURCES:
        assert path.with_suffix('.svg').read_text(encoding='utf-8') == diagrams.drawn(path), path.name


def test_the_notations_own_verifier_accepts_them():
    texts = {p.stem: {'text': p.read_text(encoding='utf-8')} for p in SOURCES}
    texts['broken'] = {'text': texts[SOURCES[0].stem]['text'].replace('title ', 'no_such_property ', 1)}
    done = subprocess.run(['node', str(ROOT / 'tools/status_report/verify.mjs')], input=json.dumps(texts), capture_output=True, text=True, timeout=120, check=True)
    found = {name: answer['diagnostics'] for name, answer in json.loads(done.stdout).items()}
    assert found.pop('broken')
    assert not any(found.values()), found
