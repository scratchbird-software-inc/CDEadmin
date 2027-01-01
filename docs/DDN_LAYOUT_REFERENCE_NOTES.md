# DDN reference viewer: placement, routing and measurement (review notes)

Reviewed 2026-12-03 from `/home/dcalford/Sandbox/Diagram-Design-Notation/project/ddn/packages` (read only; nothing was copied or changed there). By owner direction (AGENTS.md, 2026-12-02) the DDN client-side tools are the **reference display**: where ScratchBird Studio's server-side layout (`studio_scene_engine.py`, tiling) draws something different for the same DDN, ScratchBird Studio's code is corrected, never DDN's.

**Status of these notes:** a first-pass survey by a reviewing agent, with the exact files and line numbers below. It has **not** yet been compared with ScratchBird Studio's code, and some points are marked unverified by the reviewer. The DDN project is writing formal specifications of this math; these notes are not a substitute for them. Paths are relative to the packages root unless they begin with `standard/` or `docs/`.

## Pipeline, in the order it runs

1. **Measurement and node sizing**: `presentation/src/project-core.ts` (~325-420). Text width comes from an injected `measure(text, size, font)`. The viewer's canvas measure is `viewer/src/core.ts:790-797`; the server-style path is `presentation/src/pack.ts:47-50` (a table keyed by `metricId(text,size,fontKey)`, falling back to `length * size * 0.58`; stale evidence is rejected at `pack.ts:40`).
2. **Layout**: `layoutNative` (`presentation/src/graph-common.ts:457`) calls `graphLayout` (`presentation/src/graph-layouts.ts:7-151`), invoked from `projectNativeGraph` (`graph-native.ts:209`).
3. **Routing and labels**: `decorateEdge` (`graph-common.ts:338`), called per edge from `graph-native.ts:212`.
4. **Drawing**: `graphAdornments` (`graph-common.ts:480`, regions and package frames); crow's-foot marks chosen at `graph-common.ts:410-415`.
5. The ERD profile (`profiles/src/shards/graphs-erd.ts`) has **no ERD-specific layout**; it uses the generic native path.

## Sizing (default geometry)

- Native card width = `max(248, min(360, measure(title, fontSize, font) + roleWidth + 48))`; `roleWidth` = `min(96, max(30, measure(code, 10.5))) + 12` for native profiles. Authored `size.width` wins and is clamped by `min_size`/`max_size`/`text.max_width` (default 4000). Default font size 16.
- Title wrapping `wrapCell` (`presentation/src/table.ts:61-90`); header height `max(48 + 13 * typeLines | 60 | 40, 18 + titleLines * fontSize * 1.25)`.
- Attribute rows (`layoutTable`, `table.ts` ~96-113): cell padding 8 each side, column width `width * pct / 100` (unspecified columns share the remainder), character unit = `measure('0')`, row height `maxLines * lineHeight + 8` with `lineHeight = fontSize * 1.3`. Table width `max(boxWidth, columns * 95)`.
- Natural height `max(100 (native) | 60, headerHeight + bodyHeight + (badges ? 28 : 8))`. Field decorations: `⚿` key, `?` nullable, `↳` nested.
- Not traced: how the Chebotko logical card (`graph-profiles.ts` ~36-45) is sized.

## Auto-placement (`graph-layouts.ts`)

- `layout.algorithm = 'auto'` is `layered` if the view has edges, else `grid` (`graph-common.ts:470`). Defaults: `gap = 64`, `row_gap = 64`, `columns = 3`, `direction = right`. Steps use the **maximum** node size: `stepX = maxW + gap`, `stepY = maxH + rowGap`. Results are shifted so min x = 32 and min y = 64.
- `layered` (lines 52-83): strongly connected components by iterative DFS; rank the condensation by longest path; sort rank 0 by out-degree then first member index; **4 barycentric sweeps** (down, up) with the previous order as tie-break; centre each rank in its span.
- Others: `grid`, `fit_grid` (ring search, cost `dist + 0.7 * drift + 0.12 * neighbours`, tie-break declaration order then `localeCompare(id)`), `ladder`, `tree`/`spanning_tree`/`mindmap`/`radial`, `circular`, `grouped`, `organic` (48 iterations, step clamp `stepX/10`, 128-neighbour cap). Direction `left`/`up` mirrors the result.
- **Pins:** a node with an appearance `position` and `pinned !== false` keeps its bounds exactly; unpinned nodes overlapping a pin are shifted in alternating steps (up to `2n` attempts); `fit_grid` seeds from pins.
- Regions: bounds are the member union plus margin 30 horizontally and 40/30 vertically unless `bounds` is authored; the frame grows 32 beyond content unless `layout.frame_overflow = 'confine'`.

## Ports and routing (`graph-common.ts`)

- Ports/anchors (55-94): authored `route.source_side`/`target_side` plus fraction (default 0.5) wins; else member port by index `(i + 1) / (ports + 1)`; else compare `|dx|/w >= |dy|/h` between centres to choose east/west vs north/south at 0.5.
- `route.via` (authored waypoints) bypasses auto-routing. Modes: `orthogonal` (default), `curved`, `straight`.
- Orthogonal routing `portRoute` (303-336): `port_clearance 28`, `object_clearance 16`, `curve_radius 32`. Each end escapes the node, then candidate middles (between escapes; vertical/horizontal lanes at the midpoint and outsides; parallel-edge lanes at `±48 * parallel`) are **sorted by** body collisions, backward stems, margin hits, shared-collinear overlap with earlier routes, then polyline length; the first wins (ties break by candidate order).
- `orthogonalRoute` (159-179): fixed clearance 18; L, mirrored L, Z and bypass lanes plus up to 12 nearby-obstacle lanes; sort by obstacle crossings then Manhattan length. `cleanRoute` removes duplicate/collinear points and doublebacks.
- Crossings (`crossingRoute`, 262-288): `layout.crossings` default `gap`; also `bridge` and `square_bridge`; half-gap 6, bridge height 9, dedupe 14, endpoint margin 7. Routing does **not** minimise crossings; the only reduction is the layered layout's 4 sweeps.
- Labels (`graphLabelBounds` 180, `placeGraphLabel` 184): width = sum of per-character factors (1.0 non-Latin, 0.9 for `MW@#%`, 0.4 for ``il.,' :;``, else 0.65) times size, plus 8; wrapped at 180; candidate anchors at route fractions .5/.4/.6/.25/.75 and on the 16 longest segments; offsets 8..160 on both sides; first non-overlapping candidate (4 px pad); a leader line past 18.
- Crow's foot (410-415): max `many` gives `zeromany` when min is 0, else `many`; otherwise `zeroone` or `one`; authored `source_mark`/`target_mark` override.

## Determinism and what the spec says

- `graph-layouts.ts:5-6`: "Deterministic client-side layouts. Every loop is bounded... authored pins always win." Ordering relies on declaration order and JavaScript `localeCompare` (locale dependent); there is no explicit rounding, so coordinates are raw floats.
- Documented in `docs/DDN/IMPLEMENTATION-DECISIONS.md` (~48, ~83, ~162-168) and `standard/codex/PROPERTIES.md` (603-621 layout defaults; 152 `pinned`; 344-372 `text.fit`/`text.metrics`; 577-588 `table.measurement = default-font`).
- **No spec text yet says another implementation's output must equal this code's output** (the DDN project is writing it). Exact parity also needs the same text-measurement table and fonts (`project/ddn/assets/fonts`).

## Not found or only documented

- `edge_clearance`, `grid_step`, `layout.optimize`, `endpoint_ordering` and `auto_place` appear as property defaults but no reader was found.
- Not read: `metricId` itself, `mindmap.ts`/`mindmapEdges`, `decorateEdge` lines ~372-402 beyond the pieces above, and the tests in `project/tests/ddn` for golden coordinates.

## What this means for ScratchBird Studio (to do, not yet done)

- Compare `studio_scene_engine.py` and the shared ERD surface with the above (sizing constants, `layered` ranking and sweeps, port selection, route candidate sort, label placement) on the same DDN input, and correct our code where they differ.
- Our ERD canvas stacks the four modelling levels vertically in one tall diagram and draws text too small to read (see `ALPHA400_FINDINGS.md` 44); the reference lays a view out as one graph with `layered` placement, regions for grouping and a fit that respects both dimensions.
- Ask the DDN project for the golden measurements and the specification of the measurement table so server-side output can be checked byte for byte.
