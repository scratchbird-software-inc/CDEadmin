DDN consumer patch: build-host portability (narrowed 2026-12-05)
================================================================

Originally (2026-10-28) this patch added native Cartesian, LineString,
MultiLineString and GeometryCollection geometry to the isolated DDN capture,
plus a Cartesian overflow guard, the `fill-rule` paint attribute in SVG
realization and removal of a duplicate `xmlns` attribute.

Retired 2026-12-05: the public Diagram-Design-Notation tree (revision
`373f866e`) releases the equivalent: the `cartesian` method in the schema and
codex, line and collection geometry with a 32-level depth bound, coordinate
scaling before extents, `fill-rule` in SVG realization, and no duplicate
`xmlns`. Per the project rule, the patch is retired when DDN releases the
equivalent. Qualify the native inspector and browser capture tests against the
unpatched upstream behaviour.

Remaining: `ddn_next_native_geometry.py` still selects native `node.exe` on
Windows and normalises path separators in `tooling/workspace/run.mjs`. This is
build-host portability only. It does not claim Windows/macOS qualification;
platform teams own their native evidence.
