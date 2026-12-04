# Cube support specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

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

1. A cube's design is **DDN** (profile `cube.dimensional@1`, with the usage matrix as `matrix.relations@1` and the aggregation grid as `table.records@1`). It is kept in the design store and in Git; the **semantic-model store** holds the runtime cube.
2. **Versions use save points** (Draft, In progress, In review, Accepted). **Accepted means applied:** accepting makes the version the active cube in the store. Earlier save points change nothing in use. **Drafts are invisible** to Analytics.
3. Who may accept follows the security setup and is flexible. **One permission accepts a cube, held by administrators by default, in addition to the review gate** (owner, 2026-12-03, `docs/DESIGN_PLANNING.md` DP-D26). **To do:** add a screen model here for hierarchies, KPI bands, perspectives, translations and the allocation rule (`docs/DESIGN_PLANNING.md` DP-D25). **A cube cannot be accepted until its database changes have been reviewed** (owner, 2026-12-03; `docs/DESIGN_PLANNING.md` DP-D13).
4. **Database changes** (for example materialised aggregates) are highlighted as changes and executed only through the native-operation review.
5. **Leaving an accepted version** is the user's choice: roll back to an earlier accepted version, or start a new draft with a minor version bump.
6. **No concurrent editing:** changes accepted by someone else are detected on save or accept, and the draft takes them in through a DDN diff.
7. Credentials, users, grants and secrets never appear in the DDN text.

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
| Cube designer: a DDN designer for measures, dimensions, measure groups, usage, aggregations; accept; try-query; check against a connection; materialisation DDL plan per engine; versions | Built (`CubeDesignerSurface.jsx`, `design_store/cube_ddn.py`, `cube/*` routes) |
| A cube made from a table starts on that table's engine (fixed 2026-12-03) | Built |
| Semantic-model service: create, update, clone, history, compare, validate, lineage, `compile`, `cellset`, `capabilities`, reproducibility manifest, security by role | Built (`semantic_models/`) |
| The model layer already knows **semi-additive aggregations**, **translations** and **security roles** | Present in the model; whether the designer exposes them: **verify** |
| Models view in Analytics (model, dimensions, measures, parameters, security, materialisations, try it, revisions) | Built; mounted under Analytics > Models |
| Cellset grid with transpose and drill; try-query dialog | Built (basic) |
| **Cube explorer, cube datasource** | **None** (Analytics phase 9, not started) |
| Hierarchies, time intelligence, KPIs, parent-child, many-to-many, perspectives | **None** in the designer (to verify in the model) |
| SML and Ossie export; import from other tools | **None** (deferred in the first release) |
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
| CB-MOD-06 | **Hierarchies** (ordered levels, with the level a member belongs to, ragged and unbalanced options) | New | CB-D3 |
| CB-MOD-07 | **Time intelligence:** a time dimension with calendar and fiscal definitions, year-to-date, quarter-to-date, period-over-period, same period last year, rolling windows | New | CB-D3; the compiler needs window or self-join forms per engine |
| CB-MOD-08 | **Calculated measures:** an expression over other measures, with null and zero-division rules | Verify | CB-D3 |
| CB-MOD-09 | **KPIs:** a value, a target, a status rule and a trend | New | CB-D3 |
| CB-MOD-10 | **Parent-child hierarchies** (recursive members, such as an organisation chart) | New | CB-D3; recursive queries per engine |
| CB-MOD-11 | **Many-to-many** relationships through a bridge table, with an allocation rule so totals are not double-counted | New | CB-D3 |
| CB-MOD-12 | **Perspectives:** named subsets of a cube for an audience | New | CB-D3 |
| CB-MOD-13 | **Translations** of names and captions | Verify | CB-D3; model layer has a translations key |
| CB-MOD-14 | Semi-additive measures (balances over time) | Verify | In 0.4 (CB-D6): the model layer has the aggregations; the designer and explorer expose them, with engine limits stated |
| CB-MOD-15 | **Security roles** with row filters and hidden measures or dimensions | Verify | Applied at compile (`filter_model_for_role`); designer exposure to confirm. Row, column and domain security beyond this waits for SBsql |
| CB-MOD-16 | Parameters and default filters | Built | In the model |
| CB-MOD-17 | Check a design against a live connection: do the tables, columns and keys exist | Built | |
| CB-MOD-18 | DDN diff between versions and a merge of changes accepted by others | Built | |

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
| Design & Planning | Hosts the cube designer in the Design Navigator, with the other DDN designers; versions, diff and Git are the same as for models |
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
