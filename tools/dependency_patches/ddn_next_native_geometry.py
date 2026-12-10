"""Reviewed consumer patch, applied only to an isolated standalone DDN capture.

History: this patch once carried native Cartesian/line/collection geometry, a
Cartesian overflow guard, the ``fill-rule`` paint attribute and an ``xmlns``
repair. DDN released all of those (checked against the public tree on
2026-12-05), so they were retired. What remains is build-host portability for
native Windows; the browser API and the language are unchanged. The file name is
kept so the intake manifest's tool hashes stay comparable. The source checkout
is never modified.
"""
from pathlib import Path


def apply(root):
    root = Path(root)
    path = root / 'tooling/workspace/run.mjs'
    text = path.read_text()
    text = text.replace("join(target,'node/bin/node')", "join(target,process.platform==='win32'?'node/node.exe':'node/bin/node')")
    text = text.replace('p.path.includes(`/project/${scope}/`)', 'p.path.replaceAll("\\\\","/").includes(`/project/${scope}/`)')
    text = text.replace("p.path.includes('/project/ddn/')", "p.path.replaceAll('\\\\','/').includes('/project/ddn/')")
    text = text.replace('p.includes(`/tests/${scope}/`)', 'p.replaceAll("\\\\","/").includes(`/tests/${scope}/`)')
    path.write_text(text)
