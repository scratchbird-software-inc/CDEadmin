"""Studio's reader beside the notation project's own tools, which are the reference (AGENTS.md, 2 December 2026).

Small damage is done to known files, always the same for a seed. Studio must refuse nothing the reference takes, must read the same facts from whatever both take, and
may take more only where a rule of one kind of diagram is broken: those rules are not in the reader (NT-VER-3)."""
import json
import random
import shutil
import subprocess

import pytest

from notation_reference import node as reference
from pgadmin.cdeadmin.workspace import sbn_facts
from test_sbn_reader import CASES, answer

pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node is required')
PROGRAMS = {'catalog': 'read_catalog.mjs', 'firebird_data': 'read_data.mjs', 'result_data': 'read_mysql_data.mjs', 'relations': 'read_relations.mjs', 'merge': 'merge_design_runner.mjs'}
PIECES = ('    ', '  ', '\t', '"', "'", '::', ':', 'é', '😀', 'as', '0', 'null', 'item', '// x')


def damaged(text, dice):
    lines = text.split('\n')
    at, turn = dice.randrange(len(lines)), dice.random()
    if turn < .35:                                          # another word inside quotes: mostly still sound
        quoted = [n for n, line in enumerate(lines) if line.count('"') > 1]
        at = dice.choice(quoted)
        end = lines[at].rindex('"')
        lines[at] = lines[at][:end] + dice.choice(('é', 'z', '😀', ' ')) + lines[at][end:]
    elif turn < .5:
        lines.insert(len(lines), 'element "extra" as "object"\n    with\n        id "extra"')
    elif turn < .65:
        del lines[at]
    elif turn < .8:
        lines.insert(at, lines[dice.randrange(len(lines))])
    else:
        cut = dice.randrange(len(lines[at]) + 1)
        lines[at] = lines[at][:cut] + dice.choice(PIECES) + lines[at][cut:]
    return '\n'.join(lines)


@pytest.mark.parametrize('seed', range(24))
def test_damaged_files_are_judged_alike(seed):
    dice = random.Random(seed)
    case = json.loads(json.dumps(dice.choice([c for c in CASES if not c['refused'] and len(json.dumps(c['input'])) < 12000])))
    workspace = case['input'][dice.choice(('draft', 'incoming'))] if case['job'] == 'merge' else case['input']
    name = dice.choice(sorted(workspace['files']))
    workspace['files'][name] = damaged(workspace['files'][name], dice)
    ran = subprocess.run([reference.node_executable(), reference.NODE_HEAP_OPTION, str(reference.HERE / PROGRAMS[case['job']]), *([case['engine']] if case['engine'] else [])],
                         input=json.dumps(case['input']), text=True, capture_output=True, env=reference.runner_environment(), timeout=60)
    assert ran.returncode in (0, 1), ran.stderr
    try:
        mine = json.loads(json.dumps(answer(case)))
    except sbn_facts.Refused as refused:
        assert ran.returncode == 1, f'Studio refuses what the reference takes: {refused.diagnostics}'
        return
    if ran.returncode:
        given = [workspace] if case['job'] != 'merge' else list(case['input'].values())
        assert all(code.startswith('SBN-') or code.startswith('property.') for code in verdicts(given)), 'Studio takes unsound text'
    else:
        assert mine == json.loads(ran.stdout)


def verdicts(workspaces):
    script = ('const {admitWorkspace} = await import(process.argv[1]); let text = ""; for await (const part of process.stdin) text += part; const found = [];'
              'for (const w of JSON.parse(text)) try { await admitWorkspace(w); } catch (e) { found.push(...(e.diagnostics || [{code: e.message}]).map(d => d.code)); }'
              'process.stdout.write(JSON.stringify(found));')
    ran = subprocess.run([reference.node_executable(), '--input-type=module', '-e', script, reference.ADMISSION.as_uri()], input=json.dumps(workspaces), text=True,
                         capture_output=True, env=reference.runner_environment(), timeout=60, check=True)
    return json.loads(ran.stdout) or ['nothing the reader of the notation complains about']
