"""The former name stays out of the documents people read and out of the program."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('name_check', ROOT / 'tools/name_check.py')
name_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(name_check)


def test_nothing_uses_the_former_name():
    assert name_check.main() == 0


def test_a_use_is_found_and_code_and_history_are_not():
    assert name_check.leftovers('a.md', 'Start ScratchRobin.\n') == ['a.md:1: Start ScratchRobin.']
    assert not name_check.leftovers('a.md', 'Set `SCRATCHROBIN_PYTHON` and `ScratchRobin`.\nIt was called ScratchRobin.\n')


def test_program_text_is_looked_at_and_stored_names_are_kept():
    left = lambda line: bool(name_check.FORMER.search(name_check.KEPT.sub('', line)))  # noqa: E731
    assert left("title = 'ScratchRobin'") and left('class RobinCanvas') and left('// the Robin canvas') and left('useRobinTiles()')
    assert not left("os.environ['SCRATCHROBIN_PYTHON']") and not left('DCAwareRoundRobinPolicy()') and not left('scratchrobin.erd.model@1')


def test_short_names_are_found_unless_the_text_explains_them():
    assert name_check.leftovers('a.md', 'Start SBStudio.\n') and name_check.leftovers('a.md', 'See Weaver.\n')
    assert not name_check.leftovers('a.md', 'SBStudio is the name of the program file.\n') and not name_check.leftovers('a.md', 'It was called Weaver.\n')
