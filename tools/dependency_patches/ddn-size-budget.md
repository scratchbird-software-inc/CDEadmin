SBN size budget consumer patch (2026-12-25)
===========================================

Owner direction, 2026-12-25: raise the limit for ScratchRobin's own SBN
implementation code. Only client-side code is size-limited; ScratchRobin's
server-side work (layout, tiling, rendering on the host) has no limit.

Why
---

SBN's build fails when the native verifier's gzip size is over 200 KiB
(204,800 bytes). Measured 2026-12-25 on SBN `cf7b3c9f4` with the pinned
toolchain (Node 24.22.1, TypeScript 5.9.3, esbuild 0.28.2, terser 5.51.2):

| Patches applied                              | Verifier gzip |
|----------------------------------------------|---------------|
| none (matches the SBN team's clean build)    | 204,619       |
| native geometry                              | 204,619       |
| geometry + registry pack cache               | 204,757       |
| geometry + cube and BI profile expansions    | 204,675       |
| all four                                     | 204,812 (fails by 12) |

The clean build has 181 bytes of headroom, so any consumer patch tips it. A
tighter rewrite of the cache patch saved nothing (the minifier already
normalizes it).

What changes
------------

One number in the capture's `tooling/workspace/ddn-distribution.mjs`: the
verifier's gzip ceiling goes from 200 KiB to 208 KiB, about 8 KB of room for
the patches and later profile work. The raw ceiling (1 MiB) and the viewer,
designer and converter ceilings are unchanged. The other gates still apply.

Scope
-----

Applied only to the isolated capture; the SBN checkout and SBN's own gate on
SBN's own builds are not touched. The manifest records it under
`consumer_patches.size_budget`. Retire it if SBN raises its own ceiling or
the patches shrink enough to fit under 200 KiB.


Update, 2026-12-26: SBN raised its own verifier gate from 200 to 201 KiB (SBN `59b177b77`). The patch now expects that line and still sets 208 KiB; the earlier measurements above were taken against the 200 KiB line.

Update, 28 December 2026
------------------------

SBN raised its own verifier ceiling to 205 KiB (wave 11). With ScratchRobin's reviewed client patches added, the viewer then measured 346,310 gzip bytes
against SBN's 338 KiB (346,112) ceiling, 198 bytes over, so the patch now also raises the viewer ceiling, to 344 KiB, in the isolated capture only. The
verifier ceiling stays at 208 KiB (measured 208,651 of 212,992). Same direction as above; client code only.

Update, 31 December 2026
------------------------

Measured on SBN `2e05e7e25`. SBN raised its own viewer ceiling to 340 KiB; the patch now expects that line and still sets 344 KiB (measured 348,109 of
352,256). SBN's modular browser build has separate ceilings, in `tooling/workspace/ddn-modular.mjs`: with the reviewed client patches the verifier's
startup files measure 282,190 gzip bytes against 282,000, 190 over, so that one number becomes 286,000 in the isolated capture. The other five modes fit
SBN's own ceilings and are unchanged. Same direction as above; client code only.
