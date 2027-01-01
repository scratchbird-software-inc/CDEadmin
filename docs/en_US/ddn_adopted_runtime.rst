Adopted standalone SBN integration
*********************************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 59 of 67 labels and names this page puts in emphasis or literal text are present in the application's source; not found: "BI analytics & lineage profile (2026-11-10", "Designer.save", "Dimensional cube profile (2026-11-10", "Screen Mesh wireframe profile expansion (2026-11-10", "consumer_patches.bi_analytics", "consumer_patches.cube_dimensional" and 2 more. A label's presence in the source does not show that the screen is as described; the page was not compared with the running interface.*

Source and release boundary
===========================

Owner direction, 2026-10-28: generation, dashboards and SBN-to-native-metadata
exchange use the standalone open SBN foundation, published as the public repository
``scratchbird-software-inc/ScratchBird-Notation`` (named Diagram-Design-Notation until
31 December 2026). The adopted language is
``sbnd_v1.00`` and the public utility API is 1.0. Its package version 0.0.0 is
not the old SBN 0.8 release. The old grammar, runtime and editor are incompatible.
The owner authorized publication of this standalone SBN integration on
2026-10-28. Commercial Weaver is a separate product and is not an integration
dependency. Source acquisition still requires an explicitly configured, reviewed
location for the matching new foundation.

.. note::

   Owner direction, 2026-11-03: SBN now comes only from the public
   ``ScratchBird-Notation`` repository; ScratchWeaver's copy is diverging on
   purpose and is no longer a source. ``tools/refresh_ddn.py`` defaults to the
   sibling ``../ScratchBird-Notation`` checkout, and CI clones the public
   repository.

``tools/refresh_ddn.py`` captures only standalone sources, maintained SBN tests,
public contract inputs and required build tools. It builds an isolated capture,
checks the compiler's resolved dependency boundary, and ships the viewer,
designer, verifier, declarations, worker/profile modules, fonts, licences and
notices together. ``resource-manifest.json`` records the source revision and
working state, compiler hashes, reviewed consumer patches and every artifact
hash. The modular loader checks its release hash against the host bundle.
A failed refresh fails the build and preserves the last admitted distribution.

Run the refresh before every build and qualification run. It uses the source's
pinned local tools when available, or provisions exact native Node/TypeScript
versions in consumer-owned work. Downloads use checked SHA-512 archives;
explicit ``SCRATCHROBIN_DDN_NODE`` and ``SCRATCHROBIN_DDN_TYPESCRIPT`` paths are
also supported and their versions are checked. No build writes into the active
sister checkout. Windows/macOS qualification remains with the platform teams;
portable intake code is not a substitute for their native receipts.

Consumer contracts
==================

A ScratchBird Studio source workspace has exactly ``format``, ``entry``, ``view`` and
``files``. Its format is ``ddn-source-workspace@1``; ``files`` maps relative SBN
paths to UTF-8 source text. It is distinct from SBN's native ``ModelSnapshot``
and ``SourceSet`` APIs. Generated source begins with ``version sbnd_v1.00``.
Quoted strings double embedded quotation marks; backslashes are literal.
Parsing, semantic verification and source patches use SBN's public APIs.

Generated multi-file catalogs and data exports explicitly link their files with
``include``. Every generated view remains reachable after selecting another
page and reopening the saved workspace. Supplied but unreferenced source is
still checked before native interpretation. Includes resolve only the supplied
file set, never arbitrary host files or remote URLs.

Catalog records use SBN record definitions with namespaced
``metadata.x_record`` facts. Exact native JSON, resource identities and paths
remain the native adapter contract. ``name_json`` retains the original name
independently of diagram labels. Exceptional control-containing strings retain
checked exact-text mappings; display escaping and shortened labels do not
change native names. Data records retain exact typed JSON and, where supplied,
the native Arrow payload. Duplicate result labels remain positional.

Native relational tables, fields and references use real SBN definitions.
Companion record definitions retain the native facts and UIDs that restricted
field/reference roles cannot carry themselves. Type, nullability and comment
edits enter the existing native review path. New PostgreSQL fields receive
stable parent-scoped draft identities and native creation validation. Graphical
MySQL/MariaDB additions
receive stable design identities and still require explicit new-column
admission and native type validation. Foreign keys require explicit native
intent. Missing or hidden objects never imply deletion. Three-way refresh
preserves authored source or reports conflicts; it does not discard edits.

Viewer, editor and monitoring
=============================

The shared viewer uses the public runtime, navigation and capture APIs. The
standalone designer owns its palette, inspector, layout and command history.
ScratchBird Studio owns asset permissions and versioned persistence. Source capture
awaits ``Designer.save()`` to flush pending forms and obtain coherent artifacts
before native handoff or host persistence. Newer edits during a save remain
dirty; asset-version conflicts retain the source. Unchanged BOM/CRLF source is
retained. Local model editing/verification does not grant lifecycle acceptance
or database execution authority. Native design storage retains its baseline
as a checked storage attachment; it is removed before opening the source
workspace in SBN.

Dashboards declare one trusted host source and a keyed observations dataset.
Publication validates engine/scope binding identities and removes sampled
telemetry. Live values enter through ``Runtime.ingest`` as provider data;
authored labels, layout and source are retained. Missing, stale or unauthorized
observations are not represented as a current successful value. Viewing does
not start collectors, create query sessions or enable editing.

The reviewed isolated consumer patch is documented in
``tools/dependency_patches/ddn-next-native-geometry.md``. Since 2026-12-05 it
only normalizes build-host paths: native Cartesian, line and collection
inspection, polygon holes and SVG namespace serialization are released by SBN
itself, so those parts of the patch were retired. It adds no commercial code,
remote geography, routing or geocoding.

.. note:: Added 2026-11-07 (owner direction). SBN is a proof of concept, and
   ScratchBird Studio may extend its own SBN capture without pushing changes back to
   the SBN repository. A second reviewed consumer patch,
   ``tools/dependency_patches/ddn-registry-pack-cache.md``, lets SBN runtimes
   share one frozen copy of the profile packs and their descriptors, instead of
   copying about 480 KB of profile data again for each runtime and its verifier.
   Verification results are unchanged.

.. note:: Added 2026-11-10 (owner decision). ``pgadmin.cdeadmin.design_store``
   provides the shared SQLite design store (``designs.db`` in ``DATA_DIR``) for
   SBN-based tools (ERD, cube, BI questions/dashboards, screen mesh and
   monitoring dashboards). Design, element, binding and resource-identity rows
   use time-ordered UUIDv7 identifiers written into SBN text as ``id``. Layout
   remains inside ``ddn_text``; binary attachments live in ``asset_blob``
   (content-addressed by SHA-256, 16 MiB cap). Versions use directed save
   points (``draft``, ``in_progress``, ``in_review``, ``accepted``) with
   immutable ``design_version`` history and ``acceptance`` records. The
   ``binding`` table tracks ``valid``, ``suspect`` and ``unknown`` link states
   and marks bindings ``suspect`` when a bound catalog target is renamed or
   dropped until a user confirms. Physical-schema workspaces
   (``scratchrobin.<engine>.relations`` / ``scratchrobin.physical-schema@1``)
   bridge directly into ``erd`` designs with ``resource_identity`` and
   ``binding`` rows.

.. note:: Added 2026-11-10 (owner decision). The shared server-side and
   client-side SBN libraries (``pgadmin.cdeadmin.design_store.shared_ddn``,
   ``pgadmin.cdeadmin.design_store.routes`` and
   ``cdeadmin_ui/integrations/ddn/sharedDesignLibrary.js``) connect
   ``DesignStore`` to the common SBN viewer. The server computes deterministic
   layered layout, incremental placement (honoring pinned nodes) and spatial
   tile partitions with content-addressed tile caching for large diagrams;
   clients render vectors through ``DDNViewerSurface``. Accepting a version
   requires a ScratchBird Studio permission (with optional Git review recorded on
   ``acceptance``), and design dependencies pin a target version by default
   with an opt-in to follow the latest accepted version. ERD designs support
   four modelling levels (``conceptual``, ``logical``, ``physical``,
   ``deployment``), neutral-logical engine-to-engine type conversion with
   user-editable type maps and explicit loss choices, and system-diagram drift
   overlays that route proposed changes through native operation review.
5. **Dimensional cube profile (2026-11-10)**: ``tools/dependency_patches/ddn_cube_dimensional.py``
   (reviewed in ``tools/dependency_patches/ddn-cube-dimensional.md`` and
   recorded in ``resource-manifest.json`` under ``consumer_patches.cube_dimensional``)
   adds the ``cube.dimensional@1`` graph profile for star/snowflake cube models,
   role-playing dimensions, measure groups and materialized aggregate nodes,
   rendered alongside ``matrix.relations@1`` and ``table.records@1`` in the
   shared ``DDNViewerSurface``.
6. **BI analytics & lineage profile (2026-11-10)**:
   ``tools/dependency_patches/ddn_bi_analytics.py`` (reviewed in
   ``tools/dependency_patches/ddn-bi-analytics.md`` and recorded in
   ``resource-manifest.json`` under ``consumer_patches.bi_analytics``) adds the
   ``bi.analytics@1`` graph profile for BI question lineage and dashboard
   filter/card wiring alongside ``chart.*@1``, ``timeline.basic@1``,
   ``table.records@1`` and ``panels.composed@1`` in ``DDNViewerSurface``.
7. **Screen Mesh profile expansion retired (2026-12-09)**: the consumer patch
   ``ddn_screen_mesh.py`` was removed because SBN released the same capability.
   Screens and controls use ``wireframe.ui@2`` (``ui.grid``, ``ui.dropdown``,
   ``ui.radio``, ``ui.tabs``, ``ui.region``), the derived ``screen_flow`` view
   uses ``wireframe.flow@1`` with ``navigation`` relations, and catalog bindings
   (``binds`` / ``bindfield``) are shown in a ``sbn@1`` ``screen_bindings`` view.
   Control bounds are written as fractions of their screen. Properties SBN does
   not yet hold (``form_reference``, the screenshot asset, ``access_mode``, a
   column's ``binding_id``) are kept only in the lossless companion envelope and
   are reported to the owner as needed SBN expansions.

Legacy source and evidence
==========================

Old ``ddn-workspace@1``, live snapshots and transient appearance/layout state are
not relabeled. Imports report that an explicit conversion is required and
retain the original source. No legacy parser is bundled as a compatibility
mode. The local review application had no saved SBN project assets or revisions
when inventoried for this migration. External legacy files need a separately
reviewed, loss-reported conversion before native use.

Headless native checks prove source/metadata admission and exact round trips.
``tools/ddn_render.mjs`` uses the public viewer/capture API with a DOM test host
and fallback text measurements. ``tools/tests/check_ddn_browser.cjs`` separately
qualifies actual Chromium loading, workers, fonts, SVG XML, source saves and
undo/redo; supplied fixtures can assert that all generated views are reachable.
Keep logs and native/browser receipts outside the repository. ScratchBird
persistent-history qualification remains owner-deferred.
