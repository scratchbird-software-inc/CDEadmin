# Cube support specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 6 December 2026 (status statements refreshed against the code; see the refresh section below), for Alpha 0.4 (in preparation, not yet released). Specification written 3 December 2026.*

## Refresh, 6 December 2026

Read against the code on 6 December 2026. Evidence key: code = file read; UI = reachable from `CubeDesignerSurface.jsx`; test = named test. Python tests `tools/tests/test_cube_designer.py` and `test_cube_ddn.py` were run: 10 passed. No Jest run. Owner decisions, requirement text and IDs are unchanged.

Rows changed:

* Section 4 "model layer knows semi-additive, translations, security roles": *verify* -> semi-additive and translations are exposed in the designer (UI: measure form `semiAdditiveDimension`, translation dialog `submitTranslation`; test: `test_semi_additive_measures_and_grain_warnings`, `test_perspectives_translations_and_interchange_exports`). Security roles: the designer sets only `visible_roles` on measures and perspectives; no editor for `security.roles` or `row_filters` was found (`semantic_models/models.py` lines 1100 to 1126 validate them; `test_role_security_fails_closed_without_a_matching_role` in `test_cdeadmin_semantic_models.py`).
* Section 4 "Hierarchies, time intelligence, KPIs, parent-child, many-to-many, perspectives": *None* -> split by construct (see CB-MOD rows below).
* Section 4 "SML and Ossie export": *None* -> Built, export only (code `design_store/cube_interchange.py` `export_cube_to_sml`, `export_cube_to_ossie`; route `/cube/export` in `routes.py`; UI `runInterchangeExport`; test `test_perspectives_translations_and_interchange_exports`). Import from other tools: still none (no Mondrian, dbt, Cube.js, ASSL, TMSL or XMLA code found by grep).
* CB-MOD-06 Hierarchies: New -> Partial (level and parent-child hierarchies, ragged flag: `semantic_models/models.py` `HIERARCHY_KINDS`; UI `hierarchyKind` in the dimension form; spec test names "parent-child hierarchies"). Ragged and unbalanced options in the designer are unverified.
* CB-MOD-07 Time intelligence: New -> Partial (model and compiler: `models.py` `_validate_time_intelligence`, fiscal start month, `compiler.py` `time_intelligence`; tests `test_time_intelligence_compiles_declared_range`, `test_fiscal_period_to_date_and_period_comparison_are_normalized`). The designer only sets `time_role: event-time` (`CubeDesignerSurface.jsx` line 930); no calendar or fiscal editor, and per-engine limits are unchecked.
* CB-MOD-08 Calculated measures: Verify -> Partial (structured expression tree in model and compiler: `models.py` `_validate_expression`; test `test_calculated_measure_uses_structured_expression_tree`; SBN shows `Expression` in `cube_ddn.py` line 646). No expression editor in the designer (no `expression` handling in `CubeDesignerSurface.jsx`).
* CB-MOD-10 Parent-child: New -> Built for model, compiler (recursive CTE, `compiler.py` `WITH RECURSIVE`), designer and SBN (test `test_parent_child_recursive_hierarchy_execution_and_ddn`). Per-engine recursion limits (section 9 cells) are not checked.
* CB-MOD-11 Many-to-many: New -> Partial: the usage kind `many_to_many` validates (`models.py` `DIMENSION_USAGE_KINDS`). No bridge handling or allocation rule in `compiler.py`, nothing in the designer.
* CB-MOD-12 Perspectives: New -> Built (UI: `submitPerspective`; `models.py` `CubePerspective`; test `test_perspectives_translations_and_interchange_exports`).
* CB-MOD-13 Translations: Verify -> Built (UI: `submitTranslation`; same test).
* CB-MOD-14 Semi-additive: Verify -> Built in the designer (see section 4); the explorer is not built and per-engine limits are not stated in the product (unverified).
* CB-MOD-15 Security roles: Verify -> Partial (compile-time `filter_model_for_role` and test above; designer exposure limited to `visible_roles`).
* CB-IMP-01 SML export and CB-IMP-02 Ossie export: no state column in that table; code and test exist (see above), including an itemised `loss_report` for Ossie.

Checked, state left unchanged: CB-MOD-09 KPIs (New: no `kpi` match in `semantic_models/` or `design_store/cube*.py`); CB-MOD-01 to 05, 16 to 18 (Built; not re-read in detail); CB-USE-01 to 07 and CB-END (no explorer surface, cube datasource or endpoint code found); CB-IMP-03, 05, 06 (no code found); section 9 limits table (cells are live-check items, none run); section 2 item 3 gate "a cube cannot be accepted until its database changes have been reviewed": `accept_cube` in `cube_ddn.py` returns a `materialization_review_plan` and checks a permission and an optional Git review, but no gate on reviewed database changes was found (unverified, a possible gap against DP-D13).

### Second pass, 6 December 2026

Python test run: `tools/tests/test_cdeadmin_semantic_models.py` (30 passed). No Jest or browser run. No row state changed in this pass; the evidence below confirms the first pass.

* CB-MOD-09 KPIs: stays **New**. `grep -i kpi` over `semantic_models/`, `design_store/cube_ddn.py`, `cube_extensions.py`, `cube_interchange.py` and `CubeDesignerSurface.jsx` finds nothing. The only hits are the BI chart kind `kpi` -> `chart.gauge@1` in `design_store/bi_ddn.py` line 102 (an Analytics display, not a cube construct) and the word "KPIs" in a description string of `test_cube_ddn.py`. No target, status band or trend exists for a cube.
* Section 9 (per-engine limits): the table cells are live-check items and no live check was run, so no cell is changed. What the code declares, read from each provider's `semantic_sql_dialect` (`providers/<engine>/provider.py`): `supports_rollup` is True for PostgreSQL, MySQL (`rollup_style` `with_rollup`, no ORDER BY with rollup), MariaDB (same) and DuckDB (`function`), and False for Firebird and SQLite. Window operations are declared per engine (`window_operations`; Firebird also a `window_input_cast`), and PostgreSQL declares `time_intelligence` operations (`providers/postgresql/provider.py` line 1124); MySQL and MariaDB declare `time_operations`. Tests: `test_mariadb_rollup_uses_native_with_rollup_clause`, `test_firebird_window_types_are_provider_declared`, `test_provider_can_refuse_unadmitted_window_operation`, `test_sql_analytical_window_executes_and_preserves_cellset_output`. So "Rollup totals" is declared **not supported** for Firebird and SQLite in code while the table says `?`; the table is also silent that the limit is shown in the product (not checked: whether the designer shows these limits; `capabilities()` in `semantic_models/service.py` reports `time_intelligence` and `analytical_windows` per provider). Recursive members: the compiler emits `WITH RECURSIVE`; no per-engine flag was found.
* Materialised aggregates row: `preview_cube_materialization_plan` takes `target_engine` (`cube_ddn.py`); the PostgreSQL and DuckDB materialised-view versus table split in the table was not re-read.
* CB-USE-01 to 07: confirmed none. No cube explorer, cube datasource or display kind for a cube in `design_store`, `semantic_models` or the Analytics front end beyond the Models view's try-it and cellset grid (section 4 rows).
* CB-END: confirmed none. No XMLA, REST cube endpoint, token or audit code for a cube query; `cube_extensions.py` `endpoint_id` refers to a provider connection, not a published endpoint.
* Section 2 item 3 (accept gate), exact state, also recorded in `docs/DESIGN_PLANNING.md` (second pass): accept checks the project role `manager`, an optional Git review reference and that the active cube did not change since the draft branched (`CubeDesignSync.accept_cube`, `StoreDDNProcess.accept_with_policy`); it applies the cube to the semantic-model store and **then** returns the materialisation review plan, so "cannot be accepted until database changes have been reviewed" is not met; no dedicated cube-accept permission (DP-D26) exists. The designer shows the plan after accepting.

This document says **where cube support lives and exactly what it covers**. It replaces the open item "the Cube designer itself is a separate specification"
(`docs/ANALYTICS_MODULE.md` section 15, P9) and the earlier cube direction in `AGENTS.md` (2026-11-08 and 2026-11-10), which stays in force for how a cube is stored,
versioned and accepted.

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| CB-D1 | **Placement.** The **cube designer** is a design tool and lives in **Design & Planning** (the Design Navigator), launched from Analytics and keeping the designer's own layout. **Cube use** (the explorer, the cube datasource, pivot and time-intelligence displays) lives in **Analytics**. |
| CB-D2 | **Reporting stays a separate module.** A cube pivot is an Analytics display that a report can embed; Reporting is documents (`docs/REPORTING.md`), not a cube tool. |
| CB-D3 | **Modelling scope for Alpha 0.4**, beyond the first release: hierarchies and time intelligence; calculated measures and KPIs; parent-child and many-to-many; perspectives and translations. |
| CB-D4 | **Interchange in 0.4:** SML export; Ossie export with an explicit loss report; import from other tools into a draft design with a loss report. |
| CB-D6 | **Semi-additive measures are in 0.4** (the model layer already supports them). |
| CB-D7 | **Endpoint protocols: both** an MDX or XMLA-style interface and a REST and JSON interface in 0.4. |
| CB-D8 | **Importers in 0.4:** Mondrian schemas, dbt semantic definitions, Cube.js schemas, and **Microsoft Analysis Services Multidimensional and Tabular** (section 6). |
| CB-D5 | **Cube use in 0.4:** the cube explorer; a cube as a datasource for jobs; time-intelligence displays; and **a query endpoint for other tools** (a new security surface, section 8). |

The first release scope stays included (`AGENTS.md`, 2026-11-10): dimension entities (key, name, sort, attributes), role-playing dimensions with an `active` flag, measure groups and dimension usage, filtered measures, and aggregation and materialisation plans.
Semi-additive measures were deferred in the first release and are not in the list above; see section 11.

## 2. How a cube is stored and accepted (kept from the earlier direction)

1. A cube's design is **SBN** (profile `cube.dimensional@1`, with the usage matrix as `matrix.relations@1` and the aggregation grid as `table.records@1`). It is kept in the design store and in Git; the **semantic-model store** holds the runtime cube.
2. **Versions use save points** (Draft, In progress, In review, Accepted). **Accepted means applied:** accepting makes the version the active cube in the store. Earlier save points change nothing in use. **Drafts are invisible** to Analytics.
3. Who may accept follows the security setup and is flexible. **One permission accepts a cube, held by administrators by default, in addition to the review gate** (owner, 2026-12-03, `docs/DESIGN_PLANNING.md` DP-D26). **To do:** add a screen model here for hierarchies, KPI bands, perspectives, translations and the allocation rule (`docs/DESIGN_PLANNING.md` DP-D25). **A cube cannot be accepted until its database changes have been reviewed** (owner, 2026-12-03; `docs/DESIGN_PLANNING.md` DP-D13).
4. **Database changes** (for example materialised aggregates) are highlighted as changes and executed only through the native-operation review.
5. **Leaving an accepted version** is the user's choice: roll back to an earlier accepted version, or start a new draft with a minor version bump.
6. **No concurrent editing:** changes accepted by someone else are detected on save or accept, and the draft takes them in through an SBN diff.
7. Credentials, users, grants and secrets never appear in the SBN text.

## 3. Principles

1. **Design here, use there.** A person who builds a cube and a person who analyses with one are often different, so the two are separate workflows (Design Navigator; Job Navigator).
2. **One compile path.** Every cube query, from the explorer, a datasource or the endpoint, goes through the same compiler (`semantic_models/compiler.py`) and the same security filter, so all give the same numbers.
3. **Deterministic and reproducible.** A cube query records a reproducibility manifest (model revision, query, dialect, generated SQL).
4. **Native, never lowest common denominator.** Each engine's dialect contract decides what can be compiled; what an engine cannot do is **stated with the reason**, not silently reduced (`docs/DATA_DEVELOPER.md` DD-D9).
5. **Nothing mutates a database without review,** and a cube design never changes a database by itself.
6. **Honest values.** A measure that cannot be computed is shown as unavailable with the reason, never as zero; time-intelligence results say which period they compare.
7. **Roles filter, they do not hide structure by accident.** A role's row filters apply at compile; a role that cannot see a dimension is told it is unavailable.
8. **Descriptor-driven, design-system-only, plain language** (existing UI rules).

## 4. What exists today (from reading the code, not running it)

| Piece | State |
| --- | --- |
| Cube designer: an SBN designer for measures, dimensions, measure groups, usage, aggregations; accept; try-query; check against a connection; materialisation DDL plan per engine; versions | Built (`CubeDesignerSurface.jsx`, `design_store/cube_ddn.py`, `cube/*` routes) |
| A cube made from a table starts on that table's engine (fixed 2026-12-03) | Built |
| Semantic-model service: create, update, clone, history, compare, validate, lineage, `compile`, `cellset`, `capabilities`, reproducibility manifest, security by role | Built (`semantic_models/`) |
| The model layer already knows **semi-additive aggregations**, **translations** and **security roles** | Semi-additive and translations: in the model and exposed in the designer (`CubeDesignerSurface.jsx`), tested. Security roles: in the model and tested; the designer exposes only `visible_roles` (no role or row-filter editor found). Checked 6 December 2026 |
| Models view in Analytics (model, dimensions, measures, parameters, security, materialisations, try it, revisions) | Built; mounted under Analytics > Models |
| Cellset grid with transpose and drill; try-query dialog | Built (basic) |
| **Cube explorer, cube datasource** | **None** (Analytics phase 9, not started) |
| Hierarchies (level, parent-child), perspectives | Built in the model, compiler and designer (6 December 2026). Time intelligence and calculated measures: in the model and compiler only (no designer editor). Many-to-many: usage-kind label only. KPIs: none |
| SML and Ossie export | Built (`design_store/cube_interchange.py`, route `/cube/export`, designer export dialog, test in `test_cube_designer.py`). Not covered by a browser check |
| Import from other tools | **None** (no importer code found, 6 December 2026) |
| Query endpoint | **None** |

## 5. Modelling coverage (CB-MOD)

State: **Built**, **Partial**, **New** (not found), **Verify**.

| ID | Construct | State | Note |
| --- | --- | --- | --- |
| CB-MOD-01 | Dimension entities: key, name, sort, attributes | Built | First release |
| CB-MOD-02 | Role-playing dimensions with an `active` flag | Built | First release |
| CB-MOD-03 | Measure groups and dimension usage (matrix) | Built | First release |
| CB-MOD-04 | Filtered measures | Built | First release |
| CB-MOD-05 | Aggregation and materialisation plans per engine (materialised view where supported, table otherwise) | Built | Reviewed operations; PostgreSQL and DuckDB support materialised views, the others use tables, stated per engine |
| CB-MOD-06 | **Hierarchies** (ordered levels, with the level a member belongs to, ragged and unbalanced options) | Partial | CB-D3; level and parent-child kinds exist in model, compiler and designer; ragged flag in the model (6 December 2026); a Hierarchies form (several per dimension, ordered levels, parent-child, ragged) built 7 December 2026 |
| CB-MOD-07 | **Time intelligence:** a time dimension with calendar and fiscal definitions, year-to-date, quarter-to-date, period-over-period, same period last year, rolling windows | Partial | CB-D3; the compiler needs window or self-join forms per engine. Model and compiler exist and are tested; no designer editor (6 December 2026) |
| CB-MOD-08 | **Calculated measures:** an expression over other measures, with null and zero-division rules | Partial | CB-D3. Structured expression in model and compiler, tested (a division by zero gives no value). Designer form built 7 December 2026 (Calculated Measures: left-to-right chain of measures and numbers; an expression that is not a chain is shown, not edited) |
| CB-MOD-09 | **KPIs:** a value, a target, a status rule and a trend | Partial (form built 7 December 2026) | CB-D3. Built 6 December 2026 in `semantic_models/kpis.py`: declared in the model (`kpis`, validated with the model), evaluated over the numbers a cube query returns (value and target measures, previous period for the trend), status from thresholds on attainment with a direction, null and zero targets give `unknown` with a reason (`tools/tests/test_cube_kpis.py`). **Not built:** a designer form, a display in the explorer, and the SBN carry (a KPI is a general expansion of SBN's dimensional profile to request from the SBN project) |
| CB-MOD-10 | **Parent-child hierarchies** (recursive members, such as an organisation chart) | Built | CB-D3; recursive queries per engine (compiler emits `WITH RECURSIVE`; per-engine limits unchecked; test `test_parent_child_recursive_hierarchy_execution_and_ddn`) |
| CB-MOD-11 | **Many-to-many** relationships through a bridge table, with an allocation rule so totals are not double-counted | Partial | CB-D3. Built 7 December 2026: a bridge (table, fact key, dimension key, optional weight, allocation `split_equally`, `weighted_by_measure` or `flag_double_count`) validated in `models.py`, edited in the designer (Many-to-many Bridges), carried in the SBN. The compiler joins through the model's own joins and **does not allocate**: a query by a bridged dimension compiles with the warning that a total can count a measure more than once, and a split or weighted allocation is refused with that reason (`tools/tests/test_cube_designer_forms.py`) |
| CB-MOD-12 | **Perspectives:** named subsets of a cube for an audience | Built | CB-D3 (designer `submitPerspective`; test `test_perspectives_translations_and_interchange_exports`) |
| CB-MOD-13 | **Translations** of names and captions | Built | CB-D3; designer `submitTranslation`, tested (6 December 2026) |
| CB-MOD-14 | Semi-additive measures (balances over time) | Built | In 0.4 (CB-D6): the model layer has the aggregations; the designer and explorer expose them, with engine limits stated |
| CB-MOD-15 | **Security roles** with row filters and hidden measures or dimensions | Partial | Applied at compile (`filter_model_for_role`); designer exposes only `visible_roles` (checked 6 December 2026). Row, column and domain security beyond this waits for SBsql |
| CB-MOD-16 | Parameters and default filters | Built | In the model |
| CB-MOD-17 | Check a design against a live connection: do the tables, columns and keys exist | Built | |
| CB-MOD-18 | SBN diff between versions and a merge of changes accepted by others | Built | |

## 6. Interchange (CB-IMP, CB-D4)

| ID | Capability | Note |
| --- | --- | --- |
| CB-IMP-01 | **SML export** of an accepted cube | First; the full set of constructs of section 5 that SML can express |
| CB-IMP-02 | **Ossie export** | **Lossy, with an explicit loss report** naming every construct dropped or simplified |
| CB-IMP-03 | **Import** Mondrian schemas, dbt semantic definitions and Cube.js schemas into a **draft** design | Never into an accepted cube; a loss report lists what could not be carried; each importer is clean-room |
| CB-IMP-05 | **Import Microsoft Analysis Services Multidimensional** cube definitions (the XML scripting language, ASSL) and **Tabular** models (JSON as TMSL or `model.bim`, and the TMDL text files) into a draft | From files. MDX calculated members and DAX measures are carried only where simple and are otherwise listed in the loss report. Exact format versions confirmed in phase 1 from Microsoft's published specifications; clean-room |
| CB-IMP-06 | **Read a definition from a running Analysis Services server** over XMLA, read-only | In 0.4 if it shares the XMLA protocol code of the endpoint, otherwise after 0.4 (decision 2 below) |
| CB-IMP-04 | Every export and import records its source, format version and the loss report with the design version | |

Which importers are in 0.4 is open (section 11).

## 7. Cube use in Analytics (CB-USE, CB-D5)

| ID | Capability | Note |
| --- | --- | --- |
| CB-USE-01 | **Cube explorer:** choose measures and dimensions, put them on rows, columns and filters, slice and dice, drill down, up and through, expand and collapse hierarchies | An Analytics view and display |
| CB-USE-02 | Totals, subtotals and rollups where the engine supports them; sort; top-N; non-empty only | Limits stated per engine |
| CB-USE-03 | **Time-intelligence displays:** year-to-date and period comparisons that a plain question cannot express | A display kind that requires a cube (AN-Q-21) |
| CB-USE-04 | **Cube as a datasource:** an accepted cube chosen in a job, with measures and dimensions in place of tables; parameters; the role's security applied | Live or cached; aggregates are used when present |
| CB-USE-05 | Save an explorer view as a display; export through the shared result-export service | |
| CB-USE-06 | **Reporting embeds** a cube pivot as a table or chart block | Through the Analytics display |
| CB-USE-07 | The reproducibility manifest is available from any cube result | |

## 8. The query endpoint for other tools (CB-END)

A new, outward-facing surface; it needs its own design before build. Requirements:

* **Read-only:** compile and run cube queries only; no design, accept or database change.
* **Authenticated** with tokens that can only narrow a role (fixed filters), issued under an explicit publishing identity, as the dashboard server's devices are; tokens revocable; none in the cube files.
* **Switched off by default** and enabled by an administrator, like the other outward features.
* **Limits:** query size, row limits, rate limits and time limits; a refused query says why.
* **Audit:** who, what query, how many rows, when.
* **Protocols: both** (CB-D7): an MDX or XMLA-style interface for existing OLAP tools, and a documented REST and JSON interface. Both use the same compiler, security and limits. This makes the endpoint the largest and riskiest item in the cube plan, so it is built last.
* **Capabilities** are reported, so a client sees which constructs and engines the endpoint supports.
* The master application, when present, may front the endpoint for the organisation (`docs/USER_DASHBOARD.md` section 7).

## 9. Engine coverage and limits

The compiler needs a complete dialect contract per engine. Every cell is **S** (supported), **L** (limited, with reason) or **?** (to establish by live check). Starting position:

| Capability | PostgreSQL | MySQL | MariaDB | Firebird | SQLite | DuckDB |
| --- | --- | --- | --- | --- | --- | --- |
| Basic cube query (group by) | S | S | S | S | S | S |
| Rollup totals | ? | ? | ? | ? | ? | ? |
| Time intelligence (windows or self-joins) | ? | ? | ? | ? | ? | ? |
| Recursive members (parent-child) | ? | ? | ? | ? | ? | ? |
| Materialised aggregates | S (materialised view) | L (table) | L (table) | L (table) | L (table) | S (materialised view) |
| Roles and row filters | S | S | S | S | S | S |

The table is kept in the product and the documentation, and a new engine is added with its states before it is called supported.

## 10. Edges with other modules

| Module | Edge |
| --- | --- |
| Design & Planning | Hosts the cube designer in the Design Navigator, with the other SBN designers; versions, diff and Git are the same as for models |
| Analytics | Hosts cube use; Analytics > Cubes lists accepted cubes and launches the designer; jobs use a cube as a datasource |
| Data & Engine Manager | Native operations for aggregates; the catalogue for "check against connection" |
| Data Developer | Deploying aggregates and keeping them in step through compare and deploy |
| Reporting | Embeds cube displays; scheduled cube reports |
| Project Manager | A cube is a project asset linked to items and releases |
| User dashboard | Cubes awaiting acceptance; pivot tiles (display only) |
| Master | Later: shared cubes and a fronted endpoint |

## 11. Decisions answered, 2026-12-03

1. **Semi-additive measures:** in 0.4 (CB-D6).
2. **Importers:** Mondrian, dbt, Cube.js and Microsoft Multidimensional and Tabular (CB-D8). Reading from a live Analysis Services server (CB-IMP-06) is in 0.4 only if it shares the endpoint's XMLA code. **Exporters:** SML and Ossie (CB-D4).
3. **Endpoint protocol:** both (CB-D7).
4. **Calendars:** Gregorian with the fiscal-year start month configurable; a custom calendar through a mapped date table.
5. **KPI status rules:** a fixed set of threshold bands.
6. **Many-to-many allocation:** split equally, weighted by a measure, or flag the double count.
7. **Hierarchies:** ragged hierarchies are in 0.4.
8. **Scale:** defaults of 1 million members per dimension and 1 million cells per explorer query, with the endpoint lower by default; stated in the product and tested.
9. **Move of the existing cube code:** the designer's routes and store move with the designer; the Models view stays in Analytics unchanged.

## 12. Acceptance (proposed, Alpha 0.4)

1. A cube with a time dimension, a hierarchy, a calculated measure, a KPI, a parent-child dimension, a many-to-many relationship, a perspective and a translation is designed, versioned, accepted and appears in Analytics.
2. The cube explorer shows the same numbers as the compiled SQL run directly, for each of the six engines, and says so when an engine cannot compute a construct.
3. A job uses the cube as a datasource, with the role's row filters applied, and a dashboard shows its measures.
4. Year-to-date and prior-period displays are correct against a hand-calculated reference.
5. SML export of a cube round-trips to an equal definition; Ossie export lists everything it lost; an imported cube (Mondrian, dbt, Cube.js, Microsoft Multidimensional or Tabular) arrives as a draft with its loss report.
6. Both endpoint protocols refuse unauthenticated and over-limit requests, return the same results as the explorer for a permitted query, and record every request; an existing OLAP client connects through the XMLA-style interface.
7. Aggregates are created only through the native-operation review, and the limits table of section 9 is complete.
8. Plain language everywhere; each designer and view installed on entry and removed on exit; fifteen locales without a restart.

## 13. Implementation plan (proposed)

The scope is large: the first release is built, and 0.4 adds six modelling constructs, three kinds of interchange, four kinds of use and an endpoint. Each phase is reviewed by the owner before the next.

1. **Verify and decide:** live check of every **verify**; fill the limits table; settle section 11; move the cube designer to Design & Planning.
2. **Modelling:** hierarchies, calculated measures and KPIs, then time intelligence, then parent-child and many-to-many, then perspectives and translations, each with compiler support per engine.
3. **Use:** the cube explorer, then the cube datasource, then time-intelligence displays.
4. **Interchange:** SML export, Ossie export with the loss report, then importers (Mondrian, dbt, Cube.js, Microsoft Multidimensional and Tabular).
5. **Endpoint:** design, then build, last, because it is a new security surface.
6. **Acceptance** (section 12). Items that cannot be completed for an engine are listed as limited or not viable with the reason, not hidden.
