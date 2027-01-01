"""The free resources Studio draws with: fonts, icon outlines and the notation standard's drawing tables.

Each one is fetched from the project that makes it, never from the reference copy of the notation tools in ``static/vendor/ddn``.

    python3 tools/free_resources.py                     check the files in the tree against resources.json (no network)
    python3 tools/free_resources.py --fetch --standard DIR   fetch them again; DIR is the ``standard`` folder of a checkout of the notation project

``web/pgadmin/cdeadmin/ddn_render/resources/resources.json`` records where each file came from, its licence and its SHA-256. To take a newer release, change the
pins below, run ``--fetch`` and review the difference: layout depends on the widths of the letters.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / 'web/pgadmin/cdeadmin/ddn_render/resources'
FONTS = ROOT / 'web/pgadmin/static/fonts/notation'
RECORD = TABLES / 'resources.json'
OFL = 'SIL Open Font License 1.1'
TABLER = ('3.55.0', 'https://registry.npmjs.org/@tabler/icons/-/icons-3.55.0.tgz')

# key used by the notation, family, repository, commit, licence file there, folder here, [(file here, file there, style, weights)]
FAMILIES = [
    ('sans', 'Inter', 'rsms/inter', '353b61b9f4430d5f420d56605a6e7993e0941470', 'LICENSE.txt', 'inter', [
        ('Inter-Variable.woff2', 'docs/font-files/InterVariable.woff2', 'normal', '100 900'),
        ('Inter-VariableItalic.woff2', 'docs/font-files/InterVariable-Italic.woff2', 'italic', '100 900')]),
    ('serif', 'Source Serif 4', 'adobe-fonts/source-serif', '80d3f8894c09c937bebfa9011247d2e1c79fd6f4', 'LICENSE.md', 'source-serif', [
        ('SourceSerif4-Variable.woff2', 'WOFF2/VAR/SourceSerif4Variable-Roman.ttf.woff2', 'normal', '200 900'),
        ('SourceSerif4-VariableItalic.woff2', 'WOFF2/VAR/SourceSerif4Variable-Italic.ttf.woff2', 'italic', '200 900')]),
    ('monospace', 'JetBrains Mono', 'JetBrains/JetBrainsMono', '19371302b95d218af43299bce79ddbddd0bc364d', 'OFL.txt', 'jetbrains-mono', [
        ('JetBrainsMono-Variable.woff2', 'fonts/webfonts/JetBrainsMono%5Bwght%5D.woff2', 'normal', '100 800'),
        ('JetBrainsMono-VariableItalic.woff2', 'fonts/webfonts/JetBrainsMono-Italic%5Bwght%5D.woff2', 'italic', '100 800')]),
    ('handwriting', 'Caveat', 'googlefonts/caveat', '59745e818ef7973e11e70cb1358d0e902b56c5fc', 'OFL.txt', 'caveat', [
        ('Caveat-Variable.woff2', 'fonts/variable/Caveat%5Bwght%5D.ttf', 'normal', '400 700')]),
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'resource-fetch'}), timeout=120) as answer:
        return answer.read()


def woff2(data: bytes) -> bytes:
    """The same font, compressed. Nothing in it is changed."""
    from fontTools.ttLib import TTFont
    font, out = TTFont(io.BytesIO(data), recalcTimestamp=False), io.BytesIO()
    font.flavor = 'woff2'
    font.save(out)
    return out.getvalue()


def as_json(value) -> bytes:
    return (json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + '\n').encode()


def diagram_types(standard: Path) -> dict:
    """What Studio needs to know of every diagram type: its name, where it is filed, what it may hold and its own default values."""
    contracts = json.loads((standard / 'codex/profile-contracts.json').read_bytes())
    names = {row['id']: row.get('name') or row['label'] for group in ('views', 'methods') for row in json.loads((standard / 'codex/view-workarea-application.json').read_bytes())[group]}
    return {name: {'label': about['label'], 'projection': about['projection'], 'method': names[about['lineage'][0]], 'kind': names[about['lineage'][1]],
                   'scope': about['scope'], 'elements': about['primary_palette'] if about['projection'] == 'graph' else [], 'relations': about['relation_roles'],
                   'defaults': {key: value['value'] for key, value in about['defaults'].items() if 'value' in value}}
            for name, about in contracts.items()}


def fetch(standard: Path) -> None:
    record: dict = {}

    def put(path: Path, data: bytes, **about) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        record[path.relative_to(ROOT).as_posix()] = {**about, 'sha256': sha(data)}

    families = []
    for key, family, repository, commit, licence, folder, files in FAMILIES:
        base = 'https://raw.githubusercontent.com/%s/%s/' % (repository, commit)
        put(FONTS / folder / 'OFL.txt', get(base + licence), source=base + licence, licence=OFL)
        entries = []
        for name, there, style, weight in files:
            data = get(base + there)
            about = {'source': base + there, 'licence': OFL}
            if not there.endswith('.woff2'):
                about.update(source_sha256=sha(data), change='compressed to WOFF2; the font itself is unchanged')
                data = woff2(data)
            put(FONTS / folder / name, data, **about)
            entries.append({'path': '%s/%s' % (folder, name), 'sha256': sha(data), 'style': style, 'weight': weight})
        families.append({'category': key, 'family': family, 'files': entries})
    put(FONTS / 'manifest.json', as_json({'families': families}), source='written by tools/free_resources.py', licence='PostgreSQL')

    revision = subprocess.run(['git', '-C', str(standard), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    if subprocess.run(['git', '-C', str(standard), 'status', '--porcelain', '--', '.'], check=True, capture_output=True, text=True).stdout.strip():
        raise SystemExit('the standard has changes that are not committed, so its revision would not name these files')
    where = 'ScratchBird-Notation %s, standard/' % revision
    reference = standard / 'presentation/reference'
    for name in ('roles.json', 'marks.json'):
        put(TABLES / 'standard' / name, (reference / name).read_bytes(), source=where + 'presentation/reference/' + name, licence='PostgreSQL')
    put(TABLES / 'standard/LICENSE', (standard / 'LICENSE').read_bytes(), source=where + 'LICENSE', licence='PostgreSQL')
    shapes = json.loads((reference / 'shapes.json').read_bytes())['roles']
    put(TABLES / 'standard/shape-formulas.json', as_json({role: {k: v for k, v in entry.items() if k != 'drawings'} for role, entry in shapes.items()}),
        source=where + 'presentation/reference/shapes.json', licence='PostgreSQL', change='the sample drawings are left out')

    put(TABLES / 'standard/diagram-types.json', as_json(diagram_types(standard)), source=where + 'codex/profile-contracts.json and codex/view-workarea-application.json',
        licence='PostgreSQL', change='the names, filing, permitted items and default values only')

    version, url = TABLER
    archive = tarfile.open(fileobj=io.BytesIO(get(url)))
    nodes = json.load(archive.extractfile('package/tabler-nodes-outline.json'))
    wanted = {row['icon'] for row in json.loads((reference / 'roles.json').read_bytes())['elements'].values()}
    outlines = {}
    for name in sorted(wanted):
        if any(tag != 'path' for tag, _ in nodes[name]):
            raise SystemExit('the icon %s is not made of paths only' % name)
        outlines[name] = [attributes['d'] for _, attributes in nodes[name]]
    put(TABLES / 'tabler/role-icon-paths.json', as_json(outlines), source=url, licence='MIT', change='the outlines of the %d icons the roles use' % len(outlines))
    put(TABLES / 'tabler/LICENSE', archive.extractfile('package/LICENSE').read(), source=url, licence='MIT')
    RECORD.write_bytes(as_json(record))


def problems() -> list[str]:
    record = json.loads(RECORD.read_bytes())
    found = ['%s is missing' % name if not (ROOT / name).is_file() else '%s is not the recorded file' % name
             for name, about in record.items() if not (ROOT / name).is_file() or sha((ROOT / name).read_bytes()) != about['sha256']]
    here = {p.relative_to(ROOT).as_posix() for folder in (TABLES, FONTS) for p in folder.rglob('*') if p.is_file() and p != RECORD}
    return found + ['%s has no recorded source' % name for name in sorted(here - set(record))]


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    options.add_argument('--fetch', action='store_true')
    options.add_argument('--standard', type=Path)
    chosen = options.parse_args()
    if chosen.fetch:
        if not chosen.standard:
            options.error('--fetch needs --standard')
        fetch(chosen.standard)
    found = problems()
    print('\n'.join(found) or 'Every resource is the recorded file.')
    return 1 if found else 0


if __name__ == '__main__':
    raise SystemExit(main())
