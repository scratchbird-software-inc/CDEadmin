"""Reviewed consumer patch, applied only to an isolated standalone DDN capture.

DDN's build refuses a native verifier above a gzip ceiling of 200 KiB. That
ceiling measures the client JavaScript DDN ships. ScratchRobin's capture adds
client code for its own reviewed consumer patches (the registry pack cache and
the cube and BI profile expansions, about 250 gzip bytes together), which puts
the verifier a few bytes over a ceiling that the clean DDN build meets with
181 bytes to spare. Owner direction, 2026-12-25: raise the limit for
ScratchRobin's own DDN implementation code.

This patch changes only the gzip ceilings listed below, in the capture's build script, from
DDN's current 201 KiB (DDN raised its own gate from 200 to 201 KiB on 2026-12-26) to 208 KiB (DDN's own earlier step was 192 to 200 KiB). The raw ceilings
and every other tool's ceiling are unchanged. The source checkout, and DDN's
gate on DDN's own builds, are never modified. See ddn-size-budget.md.
"""
from pathlib import Path

# (old line, new line): the verifier ceiling and, since DDN's 2026-12-28 wave, the viewer ceiling (DDN's viewer is 198 gzip bytes over its own 338, now 340, KiB
# ceiling once ScratchRobin's reviewed client-side patches are added). Same owner direction, 2026-12-25: raise the limit for ScratchRobin's own DDN code.
EDITS = [
    ("['ddn-verifier', 'verifier-entry', 'verifier', 1024 * 1024, 205 * 1024],",
     "['ddn-verifier', 'verifier-entry', 'verifier', 1024 * 1024, 208 * 1024], // ScratchRobin consumer patch (size budget)"),
    ("['ddn-viewer', 'viewer-entry', 'viewer', 2 * 1024 * 1024, 340 * 1024],",
     "['ddn-viewer', 'viewer-entry', 'viewer', 2 * 1024 * 1024, 344 * 1024], // ScratchRobin consumer patch (size budget)"),
]
# The browser delivery has its own ceilings. Measured 2026-12-31 on DDN 2e05e7e25 with the patches applied: the verifier's startup files are 282,190
# gzip bytes against DDN's 282,000; the other five modes fit, so only this number is raised.
MODULAR = [
    ('verifier:[1250000,282000]', 'verifier:[1250000,286000]'),
]


def apply(root):
    for name, edits in (('ddn-distribution.mjs', EDITS), ('ddn-modular.mjs', MODULAR)):
        path = Path(root) / 'tooling/workspace' / name
        text = path.read_text(encoding='utf-8')
        for old, new in edits:
            if text.count(old) != 1:
                raise RuntimeError('DDN build script changed; review the size budget patch: '
                                   'a ceiling line was not found exactly once')
            text = text.replace(old, new)
        path.write_text(text, encoding='utf-8')
