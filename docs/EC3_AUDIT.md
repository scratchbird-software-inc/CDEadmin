# Audit: decision logic still in JavaScript (EC-3)

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). New document. It is a **triage by scan and sampling**, not a line-by-line review: what it says about each file is from its exports, its size, a search for a host counterpart and, for the first item, the code itself. Nothing was changed by it.*

Owner direction, 4 December 2026 (`docs/ENGINEERING_CONSTRAINTS.md` EC-3): **all calculations stay in the host application; JavaScript is only for user interaction and display.** The user dashboard was fixed first (`docs/USER_DASHBOARD.md` section 10d). This audit looks at the rest of the front end.

## Method and its limits

* **Scope:** the JavaScript the application ships, `web/pgadmin/static/js`, about 245,000 lines, leaving out generated bundles, vendored code, translation catalogues and tests.
* **Plain `.js` files** (400 files, about 82,000 lines) are the places logic lives apart from drawing. I listed them by size and exports.
* **`.jsx` files** (449) were ranked by how often they sort, reduce, use `Math`, build dates, switch or compare strings, then the top ones were sampled.
* **For each candidate** I looked for a host counterpart under `web/pgadmin/cdeadmin` and whether the module is registered in the application.
* **Not done:** the largest component, `Dialogs/ProviderWorkspaceContent.jsx` (7,300 lines), the other `Dialogs/*.jsx` and the editors' `.jsx` were not read in depth. A function named like logic may only reshape data for display; a quiet one may hide a rule. Treat the sizes as where to look, not as the amount to move.

## A. Decisions and calculations with no host counterpart (the departures)

| # | Where | What is there | Host counterpart | Why it matters |
| --- | --- | --- | --- | --- |
| A1 | `cdeadmin_ui/modules/*`: 14 engine and adapter files (about 2,800 lines) and 34 service files (about 12,600 lines) for ETL, CDC, Quality, Lineage, Migration, Replication, Schema Compare, Tracing, ML/Vector, Data Contract, API, AI and Discovery | Real algorithms: pipeline topological order and schema propagation (`ETLEngine`); lineage traversal and impact analysis (`LineageEngine`); schema snapshot comparison and change-plan generation (`SchemaCompareEngine`); cutover readiness and rollback state (`MigrationEngine`); replication health, topology graph and failover review (`ReplicationEngine`); CDC run transitions and replay safety (`CDCEngine`); quality thresholds and baselines (`QualityEngine`); contract comparison and compliance (`ContractEngine`); OpenAPI/AsyncAPI import and export (`APIEngine`); OTLP import, critical path and service-map aggregation (`TracingEngine`) | **None found.** No Python module computes any of these (a search for topological order, critical path, cutover and failover in `web/pgadmin/cdeadmin` found nothing relevant). The modules are registered in `platform/bootstrap.js` | The largest block, and every result a user relies on is computed in the browser. **The AI module is a security matter:** `AIEngine` decides `validateApproval`, `validateToolInvocations`, `validatePlanForExecution` and `buildGovernedModelRequest`, so what may run is decided by code the user's browser holds. Authorization-style decisions must be the host's |
| A2 | `integrations/ddn/StudioTiledCanvas.jsx`: `buildLocalFallbackScene` (about 200 lines from line 85) and `serializeRobinSceneToSvg` | Builds a diagram scene from SBN text and serializes it to SVG in the browser, as a "local fallback" | The host's scene engine is `design_store/studio_scene_engine.py` | `AGENTS.md` (2026-11-09) says the server computes, tiles and lays out diagrams and the browser renders. A fallback that recomputes the scene can disagree with the server's and, per the SBN rule, the reference tools are the authority |
| A3 | `editors/sqlBuilderModel.js` (640 lines), `editors/queryExpr.js` (527) | The SQL builder's option model: which options an engine offers (`available`, `unavailableReason`), column and source resolution (`columnResolver`, `outputColumns`, `selectSources`) | The generator and its capability gate are the host's (`sdk/sql_builder.py`; each engine's `capabilities.json`), and the server re-checks every option | The same rules held twice. The host already knows what each engine supports; it should return the options and reasons and the page should draw them. Not checked: how much of these files is only draft state |
| A4 | `editors/duckdbNestedTypes.js` (653), `editors/nativeScopes.js` (339) | Type parsing and completion targets for nested DuckDB types; scoped schema completion | Language services exist host-side (`data_studio/language_tools.py`) | Predictive completion and syntax checking are product requirements (`AGENTS.md`, 2026-10-16); they are knowledge of the engine and belong with it |
| A5 | `modules/bi_jobs/dashboardLayout.js` (128), `modules/bi/dashboardLayout.js` (146) | Card placement, collision, compaction, move and resize with undo history | None for the layout arithmetic | `AGENTS.md` (2026-11-09): designer calculations are server-side. A layout rule the server does not know cannot be enforced, only suggested |
| A6 | `modules/bi/chartData.js` (217), `modules/bi/queryState.js` (493), `modules/bi/models/modelDraft.js` (468), `modules/bi_jobs/jobModel.js` (733) | Turning results into chart settings (`resultTable`, `numericColumns`, `buildChart`); converting between the page's draft state and stored questions, models and datasources; building the navigator tree | The stored documents and their validation are the host's (`bi/`, `bi_jobs/`) | Mostly conversion between two shapes of the same data. The conversions are a second copy of the document's rules; each should be one host function the page calls |
| A7 | `projects/ProjectNavigatorModel.js` (709) | Project hierarchy building and `canAssignProjectParent` (a cycle rule) | A host module `workspace/project_navigator.py` exists; whether it duplicates these functions was not compared | A rule that stops a cycle must be enforced where the data is written |

## B. The same rule held twice (the host also checks; fix by having one source)

These are acceptable as a form's immediate feedback only while the host remains the authority and the two cannot drift.

* `modules/bi/alerts.js` (`validateDraft`, `isValid`, `describeCondition`), `modules/bi/embeds.js` (`validateDraft`, `originProblem`, `warnings`) and `modules/bi/dashboardState.js` (`normalizeFilter`, `parseFilterValue`): validation of drafts the host validates when they are saved.
* `customization/appearance.js` and `customization/profile.js`: normalising appearance presets; the host validates every value by the same rule (`misc/appearance_presets.py`, checked on 4 December).
* `foundations/presentation.js` (826 lines): resolving presentation profiles and repairing colours below the minimum contrast (`contrastRatio`). A display calculation, but the saved settings are host-validated; the two should share one definition of the ranges.
* `objects/descriptors.js` (697 lines): evaluating descriptor rules for a form (`fieldVisible`, `activeFields`, `optionOffered`, `versionSupportNotice`). The rules are declarative data from the host; evaluating them in the form is interaction. The version and capability gates inside (`versionSupportNotice`, `optionOffered`) are host knowledge and should arrive as answers.

## C. Looks like logic, is interaction or display (no action)

* `data/gridSelection.js` (selection state), `surfaces/dataEditSurfaceHelpers.js` (display formatting, column widths), `shell/actionPlacementEngine.js` (where a command sits in the menus), `helpers/Layout`, the icon registry, `shell/tibStandardConfig.js` (configuration data), style files, the dashboard's modes state machine, idle timer and Customise draft, and `modules/bi/executionModel.js` (appending result pages).

## Suggested order

1. **A1, the AI module's decisions first** (`AIEngine`): move approval, tool-invocation and plan validation to the host, because they are authorization decisions. **Update, 4 December 2026:** reading the code showed the decisions are mostly in the newer `ai_interface` module, not `AIEngine` (the precursor); the design for the move, with the owner's decisions recorded, is `docs/AI_HOST_AUTHORITY_DESIGN.md`.
2. **A3 and A4** (SQL builder and completion): the host already holds the knowledge; the page should ask and draw. Smallest rewrite for the clearest gain.
3. **A2** (the SBN fallback scene): **done, 1 January 2027.** The fallback and the browser's own SVG writer are gone. When the host cannot draw a diagram, the browser says so and shows its reason.
4. **A5 and A6** (BI layout and conversions), then **A7**.
5. **The rest of A1** (the data-engineering engines) as each module is built out; they have no host side to move to yet, so each needs its algorithm written in Python first. They are the largest block and the module specifications (`docs/DATA_DEVELOPER.md`, `docs/HEALTH_REPORTER.md` and the module map) are where that work is planned.

Rewriting these is not done by this audit. Each item is a separate piece of work with its own tests.
