# Design & Planning module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 6 December 2026 (sections 4, 5.1 and 5.3a status statements refreshed against the code; the rest of the sections have no code to compare), for Alpha 0.4 (in preparation, not yet released). Specification written 3 December 2026.*

## Module assembled, 7 December 2026

Design & Planning is now **one module** (`web/pgadmin/static/js/cdeadmin_ui/modules/design_planning/`), not a Home page beside two separate applications:

* **Frame (UI-D1, section 3).** The Home is the first tab and is always there (`DesignPlanningHome.jsx`, from the design store: models, cubes, designs in review, status bar, what is still planned, new-person and returning-person ordering). A model or a cube chosen anywhere opens **its existing designer** (`ERDDesignerSurface`, `CubeDesignerSurface`) as a second, closable tab on the same design store; a planned surface opens its **status page** (`PlannedSurface.jsx`, data in `plannedSurfaces.js`).
* **Design Navigator (left drawer, `DesignNavigator.jsx`),** in the mockup's order: Models, Diagrams, Landscapes, Whiteboards, Mind maps, Documents, Cubes, Data dictionary, then More notations and Model and files. Models, Diagrams and Cubes hold the existing navigators with their create, import and open flows; the rest are marked PLANNED (shape and word, DP-D14) and open their status page (DP-D9: never hidden, never offered as working).
* **Frame (7 December 2026, second step).** Icon bar, menus (Design, Edit, Diagram, View), right drawer and Customise: see the first rows of the table below. A Document menu arrives with documents.
* **Tests.** Jest `DesignPlanning.spec.jsx` (6): navigator order and planned marks, open a model and a cube, Home figures, planned page, never blank. The designers are mocked there; they keep their own specs.
* **Fixed on the way:** the Home read `status` where the design store returns `head_status`; the Home and the work area now agree with the store.

### Data dictionary, 28 December 2026 (DP-DOC-01, 02, 06, DP-D5, in part)

The **Data dictionary** is a tab of the module (Design Navigator row, Document group of the icon bar). Code: `design_store/data_dictionary.py`, route `POST .../designs/<id>/erd/dictionary` (actions `read`, `save`, `history`, `compare`, `plan`, `submit_review`), screen `modules/design_planning/DataDictionary.jsx` with `dictionaryModel.js`.

* **Generated from the model:** every physical table and column, then every logical entity and attribute, with the type, nullability, keys and references the model holds; a tables-and-columns coverage line (described, owned, labelled).
* **Held in the model (DP-D5):** a description (up to 2,000 characters), an owner (one line) and a sensitivity label (public, internal, confidential, restricted, personal) per element, kept under `extensions.dictionary` keyed by the element's stable id, so a rename keeps them and every save is a new save point of the design. A stale element id, a bad label or a save made from an old head is refused in words. Entries of elements the model no longer has go with them.
* **History (DP-DOC-06):** who changed an element's description, owner or sensitivity, when, before and after, read from the design's own saved versions (the last 50).
* **Differences with a database:** the person picks a connected database; Studio reads its catalogue through the provider (the ERD import's `catalog_model` read) and shows tables and columns missing on either side, differing types and differing nullability. A description that differs from a database comment is shown on both sides when the snapshot carries comments; **the catalogue read carries none yet, so descriptions are not compared and the screen says so**. Nothing is overwritten in either direction.
* **Comment plan:** statements giving the database the model's descriptions as native comments, never run here and queued on the native-operation review (`awaiting_approval`, the ERD alter-review adapter): `COMMENT ON TABLE/COLUMN` for PostgreSQL, Firebird and DuckDB (the DuckDB statements were run against DuckDB 1.5.2 in the tests); `ALTER TABLE ... COMMENT` for MySQL and MariaDB tables, with backslashes doubled; **MySQL and MariaDB column comments are refused with the reason** (a column comment is part of the column's whole definition, and Studio does not restate a live column from the model); SQLite is refused with the reason (no comments). What the engine cannot take is listed, never dropped.
* **Not built, said plainly:** reading the database's existing comments back (DP-DOC-01 side by side and DP-DOC-02's import need each engine's catalogue read to carry comments), shared domain elements (DP-D15), element notes (DP-DOC-03, waits on SBNN), publication through Reporting (DP-DOC-05) and search (DP-DOC-07). Comment statements were not run against live PostgreSQL, MySQL, MariaDB or Firebird servers (only DuckDB), and the screen was not seen in a browser.
* **Tests:** `tools/tests/test_data_dictionary.py` (9: real embedded Firebird design store, the routes, a real DuckDB), Jest `DataDictionary.spec.jsx` (4) and the updated `DesignPlanning*.spec.jsx`.

### Markdown documents, 28 December 2026 (DP-DOC-04, 05, 07, DP-D3, DP-D23, in part)

The **Documents** tab (Design Navigator row, Home tile "New document", Document group of the icon bar). Code: `workspace/markdown_documents.py` (the asset type), `design_store/documents.py` (reading, links, publish, search), routes `POST /cdeadmin/api/projects/<project>/documents/preview|publish|search`, front end `DocumentsPanel.jsx` and `documentsModel.js`.

* **A document is a project asset** of type `cdeadmin.markdown-document.v1` with content `{format, text}` only (512 KiB; text with a credential-looking string, a private key or a null character is refused). It is versioned with `expected_version`, listed with the project's other assets and shared with the project.
* **Reading is safe:** the host reads the text into blocks (headings, paragraphs, lists with depth, quotes, code, tables, rules, bold, italic, code, web links) and the screen draws elements, never markup. Raw HTML is text; a link is kept only for http, https and mailto; an image is shown as its address.
* **Links written in the text (DP-D23):** `[[model:Name]]`, `cube`, `screen`, `question`, `dashboard`, `document` and `dictionary` (`[[dictionary:Model/table.column]]`). A link that does not resolve, matches more than one thing or names a kind that is not built (landscape, whiteboard, mind map) is drawn struck through with the word "broken" and the reason.
* **Publish (DP-DOC-05):** a document, or a model's data dictionary (a section per table with a column table), is written by the Reporting writers as PDF, Word, ODT, HTML or Markdown and downloaded. Nothing is sent; a broken link is published as "(broken link)".
* **Search (DP-DOC-07):** documents (text and name) and data dictionary descriptions, owners and names, case ignored.
* **Not built, said plainly:** keeping a document in Git (waits on the project's repository, Project Manager), links to diagrams, landscapes, whiteboards and mind maps, a Reporting template for them, element notes (SBNN) in the search, formatting shortcuts and images.
* **Tests:** `tools/tests/test_markdown_documents.py` (6: the reading, links, the asset check, every format opened as that format, search, the routes over the real embedded Firebird design store), Jest `DocumentsPanel.spec.jsx` (4).

### What still needs to be finished (the unified list)

Built and reachable now: models (four levels, import from SQL, DBML and catalogue, standards, checkpoints, alter plan, drift for deployment diagrams), cubes (model, usage, accept, perspectives, translations, export), diagrams (Crow's foot and the relations graph).

| Area | Requirement ids | State | What it needs | Waits on |
| --- | --- | --- | --- | --- |
| Data dictionary | DP-DOC-01, 02, 06, DP-D15 | **Partly (28 December 2026): the dictionary, descriptions, owners and sensitivity in the model, the history, the differences with a connected database and the comment plan built; reading the database's own comments and shared domains (DP-D15) not** | Reading existing database comments back (per engine; the catalogue model carries none yet); shared domain elements (DP-D15); element notes in SBNN (DP-DOC-03) | Nothing external for the first two |
| Markdown documents | DP-DOC-04, 05, 07, DP-D23 | Partly | Git (Project Manager), links to diagrams and the planned surfaces, a Reporting template, notes in search | Project Manager, SBN notes |
| Model and files | DP-SRC-01 to 05, DP-D12, DP-D17 | Partly | A Compare tab; write generated SQL to a repository; read files back; per-difference Carry, Direction, Effect | Data Developer source control (DD-GIT-01) |
| Landscapes | DP-LAND-01 to 07, DP-D19 to D21 | Not built (ERD drift only) | Generator from the registered estate, bound hand-drawn elements, drift overlay with Ignore and Keep as planned, rack view as its own screen | SBN `network.*` profiles; Health Reporter for status |
| Whiteboards (stand-alone) | DP-WB, DP-WB-P1 | Not built | A stand-alone asset on the shared libraries | SBN confirmation of pen and sticky notes |
| Mind maps | DP-MM-01 to 06, DP-D22 | Not built | Designer, links to work items and assets, Markdown outline and image export | SBN `mindmap.basic@1` and its layout; Project Manager work items |
| More notations | DP-NOT, DP-D6, DP-D11 | Not built | Catalogue mappings and designers for Chen, UML class and general diagrams | SBN profiles confirmed to match the SBN reference |
| Models: surface fixes | DP-ERD-08, findings 17 and 44 | Open | Legible text in the stacked view; the sample template; layout stored in SBN `position` and `pinned` instead of the private `scratchrobin.layout` annotation | SBN layout procedures and golden measurements |
| Cubes: designer forms | CB-MOD-06 to 09, 11, DP-D13, DP-D26 | **Built 7 December 2026** (not seen in a browser) | Dialogs for calculated measures, KPIs, hierarchies (several per dimension, ordered levels, parent-child, ragged) and many-to-many bridges (`CubeAdvancedDialogs.jsx`, `cubeAdvancedModel.js`); KPIs and bridges carried in the cube's SBN and surviving the round trip; the accept now waits for the plan of database changes and the person's confirmation (`accept-preview` route, 409 without it); one permission `design.cube.accept` (administrators by default, the one user in desktop mode) | **Still open:** the compiler does not allocate a measure across a bridge (a query by a bridged dimension compiles with the "may count more than once" warning; splitting equally or by weight is stored and a query that needs it is refused); KPIs have a form and an evaluator but no display (the explorer); the KPI carry in SBN is Studio's own record block until SBN expands its dimensional profile; time-intelligence editor |
| Frame details | UI-D1, DP-D16 | **Built 7 December 2026** (not seen in a browser) | Icon bar Home, the open design's tab (Model or Cube), View, with Create, Document and Customise groups (planned controls disabled with their reason); menus Design, Edit, Diagram, View (Edit and Diagram only when a design is open; no Document menu until documents exist); right drawer (properties, save-point history, notes marked planned; what is new on Home); Customise on every module Home (hide, reorder, reset, kept in the browser) | The designers keep their own internal toolbars; Edit and Diagram reach the open designer through its tool events (cut, copy, paste, select, area, align, layers, checkpoints) and have not been run in a browser; Undo and Redo are not offered in the menu |
| Browser acceptance | section 8 | Not done | A browser run against the mockups (`docs/en_US/design_assets/design_planning/`), light and dark, 1024 pixels, fifteen locales | An SBN-gated frontend build |

## Refresh, 6 December 2026

Read against the code on 6 December 2026. Python tests run: `tools/tests/test_erd_extensions.py` and `test_shared_ddn_and_erd.py` (10 passed). No Jest or browser run, so nothing below is a UI or browser acceptance. Owner decisions, requirement text and IDs are unchanged. The sections 5.x tables have no state column; rows there are reported here instead.

Reachability: the module Home page (`shell/moduleCatalog.js`, `design-planning`) lists only **ERD & Data Modelling** and **Cube Designer** (`docs/MODULE_INTEGRATION_NOTES.md` section 1). A **Diagrams** activity exists in the SBN module (`integrations/ddn/module.js`, `DiagramsNavigator.jsx`). No landscape, whiteboard (stand-alone), mind map, document or dictionary surface is registered.

Rows changed (evidence added; no state value changed unless shown):

* DP-ERD-01: Built, kept. Evidence: `ERDDesignerSurface.jsx` `getLevelOptions` offers `all`, conceptual, logical, physical and deployment, so both views exist (DP-D27 level switch exists as a selector). Whether the stacked "all" view is still unreadable (finding 44) is unverified.
* DP-ERD-02: Built, kept; evidence added. SQL, DBML and catalog import: `ERDModelsNavigator.jsx` import modal, `erd_extensions.py` `parse_sql_ddl_cleanroom`, `parse_dbml_cleanroom`, `import_erd_external`; test `test_import_erd_sql_dbml_and_live_sqlite_catalog` (live catalog: SQLite only). The "Sample Four-Level Operations Schema" template is still an option at `ERDModelsNavigator.jsx` line 681; finding 17 unverified (needs a browser).
* DP-ERD-03: Built, kept; evidence: `promote_whiteboard_to_design`, route `erd/promote-whiteboard`, test `test_four_level_crud_sketch_look_and_whiteboard_promotion`.
* DP-ERD-04: Built, kept; evidence: `mutate_erd_elements`, `inspect_erd_elements`, same test.
* DP-ERD-05: Built, kept; evidence: `evaluate_or_apply_erd_standards`, test `test_naming_standards_check_waivers_and_auto_fix`.
* DP-ERD-06: Built, kept; evidence: checkpoint history drawer and diff in `ERDDesignerSurface.jsx` (`DesignCheckpointHistoryDrawer`); test `test_acceptance_policy_a9_and_design_inclusion_pinning_a10` covers versions and acceptance only. Diff test coverage unverified.
* DP-ERD-07: Built, kept; evidence: `_ensure_erd_review_adapter`, `plan_or_submit_erd_deployment`, route `erd/alter-plan`, test `test_alter_plan_risks_migrations_operation_bus_and_env_matrix`.
* DP-ERD-08: Built, kept; evidence: server layout and tiling test `test_server_layered_layout_pinned_nodes_and_tiling`; the surface shows a tile count (`ERDDesignerSurface.jsx` line 2504). Finding 44 and the SBN reference comparison are unverified.
* DP-ERD-09: Built, kept; evidence: `WhereUsedDialog`, `design_shortcut` event handling in `ERDDesignerSurface.jsx`; `where_used.py`. Test coverage by `ERDDesignerSurface.spec.jsx` ("handles cdeadmin:design-shortcut events").
* DP-LAND-04 (drift overlay): New (not built as a landscape), but partly present for ERD deployment-level diagrams: `shared_ddn.py` `compute_system_diagram_drift` (matched, missing_in_live, property_drift, unmodeled_live) and `propose_system_diagram_change`, route `erd/drift`, drift dialog in `ERDDesignerSurface.jsx`, test `test_four_level_erd_ddn_conversion_d4_and_system_drift_d1`. Live nodes are supplied by the caller; no generation from the registered estate and no Ignore or Keep as planned actions were found.
* Section 5.3a notation table: "State today" confirmed correct against `integrations/ddn/diagrams.js` (`DIAGRAM_NOTATIONS`: Crow's foot and SBN relations graph available; Chen, UML class, ORM and Chebotko listed unavailable; no general-diagram notations offered). No change.
* DP-SRC-02 and DP-SRC-03 (no state column): partly present. Import of DDL into a model exists (`import_erd_external`); model-to-live-catalogue difference exists (`erd_extensions.py` `_diff_against_live_catalog`, alter plan). Model-to-files difference and the per-difference Carry/Direction choice (DP-D17) and a Compare tab (DP-D12) were not found. DP-SRC-01 (generate SQL files in Data Developer's layout): `_format_migration_scripts` produces migration scripts; the Data Developer layout (`DD-GIT-01`) link is unverified.

### Second pass, 6 December 2026

Read: `design_store/cube_ddn.py` `accept_cube`, `design_store/routes.py` (`version_accept`, `cube_leave_accepted`), `design_store/service.py` (git functions), `design_store/shared_ddn.py`, `studio_scene_engine.py`, `ERDDesignerSurface.jsx`. Python only; no new test run.

* DP-ERD-06: Built, kept; the diff now has a named test (see the row). The drawer has no Jest coverage that was found (`ERDDesignerSurface.spec.jsx` mentions no checkpoint diff).
* DP-D13 (cube accept gate), exact state. **Checked before acceptance in code:** (1) the caller must hold the project role `manager` (`routes.py` `version_accept`, passed to `accept_with_policy` as `has_scratchrobin_permission`); (2) if `require_git_review` is set, a review reference is required (policy check inside `accept_with_policy`); (3) the draft is refused with a conflict if the active version changed since the draft branched (`accept_cube` calls `diff_cube_ddn` and raises `DesignStoreConflict` when `has_active_changes`); the dialog message appears in `CubeDesignerSurface.jsx`. **Not checked:** that database changes (for example materialized aggregates) were reviewed. `accept_cube` applies the cube to the semantic-model store first and then returns `materialization_review_plan`; the dialog (`submitAccept`) shows the plan afterwards and states that DDL is never executed automatically. So the plan is shown after acceptance, and the requirement "accept stays disabled until reviewed" is **not met**. The permission is the existing project role, not a dedicated cube-accept permission (DP-D26): no such permission id was found. The Git review is optional per accept, not a standing gate. Both are gaps against DP-D13 and DP-D26, not changed here (decisions).
* Layout storage question: the ERD scene reads and writes layout in the **private** annotation namespace `scratchrobin.layout` (fields `layout_x`, `layout_y`, `layout_pinned`; written by `shared_ddn.py` around line 507, read by `studio_scene_engine.py` lines 1650 to 1662 and the placement parser in `shared_ddn.py` lines 340 to 375). No code in `design_store/` or `DDNDesignerSurface.jsx` reads or writes the SBN `position` and `pinned` appearance properties for ERD layout (the `position` hits are BI dashboards and CSS). The "To confirm with the SBN team" item in section 6 therefore stands, and the current storage is the private annotation the owner asked to move away from once the property is confirmed. Covered by `test_server_layered_layout_pinned_nodes_and_tiling`.
* DP-SRC-01: no code writes **structure-as-SQL files** from the physical level into a repository. What exists: `erd_extensions.py` `_format_migration_scripts` returns plain SQL, Flyway, Liquibase and Atlas text for an alter plan (route `erd/alter-plan`; the surface offers a migration format and shows the text; no write to a file or repository). Design SBN text can be written to and read from a linked Git worktree: `service.py` `link_git`, `export_to_git`, `import_from_git`, `check_git_drift`, routes in `routes.py` (lines 942 to 977), "Git Sync" modal in `ERDDesignerSurface.jsx`, test `test_asset_blob_cap_git_sync_dependencies_deployments_and_fts` (exercised with a question design). That is SBN in Git (DP-D4's model side), not SQL files.
* DP-SRC-02: import of DDL text into a model exists (`import_erd_external`); reading SQL **files from a repository** back into a model: not found. DP-SRC-03: model-versus-live-catalogue difference exists; model-versus-files: not found. DP-SRC-04: design-only levels are stored in the same SBN, and `import_erd_external` creates a model; whether a re-import preserves non-physical levels was not tested. DP-SRC-05: the plan is a review adapter (DP-ERD-07); it does not call Data Developer's compare and deploy, which is itself not built as a module (`docs/DATA_DEVELOPER.md`).
* Section 5.x tables: they carry a Note column, not a state. The notes already hold the state where it is known (DP-LAND-04). First pass evidence stands for the others; nothing more added because no further evidence was found (sections 5.1 to 5.5 have no code beyond what is listed above).

Checked, nothing found in code, so rows stay as proposed or planned: DP-LAND-01 to 03, 05 to 07; DP-WB (stand-alone whiteboard; only the ERD conceptual level and promotion exist); DP-MM-01 to 06 (`mindmap.basic@1` appears only in the `workspace/ddn/workspace_admission.mjs` allow-list); DP-DOC-01 to 07 (no data dictionary code found by grep; Markdown notebooks and project assets exist outside this module, unverified for documents); DP-D13 gate and DP-D26 permission for cube accept (see `docs/CUBES.md` refresh).

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"ERD, whiteboard, mind maps, SBN, documentation."* Here "planning" means **visual planning**
(whiteboards, mind maps, landscape diagrams); task and schedule planning belongs to the Project Manager.

**This module depends on the SBN project.** Owner, 2026-12-03: **the notations and features it needs are all in SBN currently**; the SBN team is still working on its own specifications and expansions. I confirmed the profile ids by reading the SBN checkout read-only (revision `13b56068`); section 6 lists them. The ERD gets surface fixes only until the other modules are finished. The SBN
client tools are the **reference display**: where Studio's output differs from them for the same SBN, Studio is corrected, never SBN (`AGENTS.md`, 2026-12-02). Rows that use an SBN profile or feature are marked **SBN** and name it.

### Screens against the mockups (moved here from the generated `UI_DESIGN_PLANNING_SCREENS.md`, which a generator rewrites)

This is a mockup specification, not a status document: it has no state column, and it is generated (a hand edit here is lost when `tools/ui_mockups/build_design_planning.py` runs, so the generator needs the same note). No row changed. What the code shows today for its screens:

* **Built as screens:** Model designer (`integrations/ddn/ERDDesignerSurface.jsx`), Cube designer model, usage and accept (`CubeDesignerSurface.jsx`), and a Diagrams navigator (`DiagramsNavigator.jsx`). Reachable from the Design & Planning Home page: only ERD & Data Modelling and Cube Designer (`shell/moduleCatalog.js`).
* **Partly:** Compare and change plan (alter-plan and drift dialogs inside the model designer; no separate Compare tab, DP-D12); Landscape (ERD drift only).
* **Not found in code:** Landscape surface, rack view, Whiteboard (stand-alone), Mind map, Document, Data dictionary.
* **Cube screens versus code:** the mockup lists Calculated, KPI and Bridge controls and Import in the icon bars. The designer has no calculated-measure, KPI or bridge editor and no import (`CubeDesignerSurface.jsx`); it has export (SML, Ossie), perspectives and translations dialogs. Cube Accept being blocked until database changes are reviewed (decision 4) was not found in `accept_cube`. See `docs/CUBES.md` refresh.
* Unverified: whether the built screens match the mockup icon-bar groups (no browser run).

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| DP-D1 | **In Alpha 0.4:** landscape diagrams with live status; documentation; the whiteboard; mind maps. Data models with the four levels already exist (section 4). |
| DP-D2 | **Documentation means both:** a data dictionary generated from models and live catalogues, with notes attached to diagram elements (SBNN keeps bulky text out of the diagram file); **and** free-form project documents. |
| DP-D3 | **Free-form documents are Markdown** with a live preview and formatting buttons, stored in the project, linked to diagrams and the dictionary, published through Reporting. |
| DP-D4 | **Source of truth: kept in step both ways.** The model is design intent; the SQL files in Git (`docs/DATA_DEVELOPER.md`) are the deployed desired state. Studio generates files from the model and imports files into the model, and shows the differences. Neither silently overwrites the other. |
| DP-D5 | **Descriptions and owners:** the model holds them. A reviewed plan can write them to the database as native comments where the engine supports it, and read existing comments back. Differences are shown, not overwritten. |
| DP-D6 | **Notations in 0.4:** Crow's foot ERD and the SBN relations graph (existing), **plus Chen ERD, UML class diagram and general diagrams** (flowcharts and architecture, not tied to a database). The profiles are in SBN (owner, 2026-12-03; section 6). The database-linked ones also need a catalogue mapping in Studio. |
| DP-D7 | **Mind-map branches link** to work items and tracker tickets, and to assets and database objects. Export is a Markdown outline and, as well, SVG, PNG and PDF images. |
| DP-D8 | **If the SBN work is not ready at the gate:** ship what works and list the rest as planned, never offered as working (DP-D9 states the rule). |
| DP-D9 | **Honesty rule.** A notation, tool or export is offered only when it works. Anything waiting on the SBN team is shown as planned. |

## 2. Principles

1. **SBN is the reference.** The shared server-side and client-side libraries render SBN; every task-specific designer (ERD, landscape, mind map, whiteboard) uses them and produces SBN. No designer has its own renderer (`AGENTS.md`, 2026-11-09).
2. **Needs SBN cannot meet go to the owner as a data description**, never as a change Studio makes to SBN; until released, a consumer patch carries it (`AGENTS.md`, 2026-12-02).
3. **Design is kept separate from the database.** Nothing applies to a database until a reviewed plan is accepted (`AGENTS.md`, 2026-11-08). Applying goes through Data Developer and the native operation review.
4. **A design is a point-in-time record**, with versions as save points (Draft, In progress, In review, Accepted) in the design store and in Git. Every element keeps a stable identity so renames can be read from history.
5. **No concurrent editing.** Changes by others are detected when saving and shown for the person to resolve.
6. **Notes are not diagram content.** Long text lives in SBNN (or a Markdown document), not in the diagram file, so text can change without disturbing the diagram's layout.
7. **Limits are stated** (as in `docs/DATA_DEVELOPER.md` DD-D9): what a notation or engine cannot represent is shown with the reason, and lossy conversions list what is lost.
8. **Descriptor-driven, design-system-only, plain language;** the Design Navigator names the drawer for the module.

## 3. Structure of the module

* **Left drawer: the Design Navigator** (already so named for design surfaces): projects, then models, diagrams, landscapes, whiteboards, mind maps and documents.
* **Surfaces** (sub-tabs of one module, each with its own tabbed icon bar):
  1. **Models:** the ERD and data modelling designer (four levels).
  2. **Diagrams:** named diagrams in the available notations.
  3. **Landscape:** system diagrams with live status.
  4. **Whiteboard.**
  5. **Mind maps.**
  6. **Documents:** the data dictionary, element notes and Markdown documents.
  7. **Cubes:** the cube designer (`docs/CUBES.md`).
* **Right drawer:** properties, notes and history of the selected element.
* **The cube designer is hosted here** (owner, 2026-12-03; `docs/CUBES.md`): it appears in this module's Design Navigator and is launched from Analytics > Cubes. Cube *use* (explorer, datasource, displays) stays in Analytics.
* **The screen mesh designer stays in Data Developer** (paused with this module for the SBN team).

## 4. Data models: the ERD designer (DP-ERD)

The owner's direction for the ERD (`AGENTS.md`, 2026-11-08 and 2026-11-10) is already detailed and is **kept, not repeated**: the four roles (whiteboard, conversion, design, modification), the four levels (conceptual, logical, physical, deployment) in one SBN document, versions as save points, engine-to-engine conversion through the neutral logical level with editable type maps and explicit choices for lossy items, change plans reaching a database only through native operation review, three places a design can live (the database, the store, Git), and system diagrams generated or hand-drawn with a drift overlay. TMS Data Modeler is a feature reference only; none of its code is used.

What exists today, from reading the code (`ERDDesignerSurface.jsx`, `design_store/erd_extensions.py`):

| ID | Capability | State |
| --- | --- | --- |
| DP-ERD-01 | Four levels, viewed all together or one at a time (conceptual shown as the whiteboard) | Built (code and UI: `getLevelOptions` in `ERDDesignerSurface.jsx`; spec `ERDDesignerSurface.spec.jsx`) |
| DP-ERD-02 | Create a model from a template, from a live catalogue, from SQL DDL or from DBML (clean-room parsers) | Built. The live catalogue import has been run through the interface for PostgreSQL and SQLite only; the "sample four-level" template did not apply in one check (finding 17) |
| DP-ERD-03 | Promote a whiteboard to a design | Built (`promote_whiteboard_to_design`; Python test) |
| DP-ERD-04 | Add and edit elements at each level with an inspector | Built |
| DP-ERD-05 | Naming standards with waivers | Built (`evaluate_or_apply_erd_standards`; Python test) |
| DP-ERD-06 | Checkpoints and diff | Built (code and UI: `DesignCheckpointHistoryDrawer`; diff covered by Python test `test_checkpoint_diff_tracks_added_modified_and_removed_ddn_elements` in `tools/tests/test_where_used_and_diff.py`; no Jest spec for the drawer's diff view found) |
| DP-ERD-07 | Alter-review adapter (a change plan for review) | Built; applying is Data Developer's |
| DP-ERD-08 | Server-side layered layout and tiling, fit and zoom, export as SVG | Built. **Known problems:** the four levels stack vertically in one tall picture and text is too small to read (finding 44); layout and routing are to be compared with the SBN reference procedures once the SBN team finishes |
| DP-ERD-09 | Where-used and design-from-database shortcuts | Built |

**Alpha 0.4:** surface fixes only. Full testing against every supported engine happens when the module is returned to.

## 5. New in this module

### 5.1 Landscape diagrams with live status (DP-LAND, DP-D1)

A landscape diagram shows servers, databases, hosts and the links between them.

| ID | Capability | Note |
| --- | --- | --- |
| DP-LAND-01 | **Generate** a landscape from the registered servers, database targets, replication links and Project Manager assets (hosts) | Uses data Studio already holds; layout by the shared libraries |
| DP-LAND-02 | **Hand-drawn landscapes** with elements bound to a connection, host or asset | Owner decision 2026-11-10 (both generated and bound hand-drawn) |
| DP-LAND-03 | **Live status** on each element from Health Reporter (OK, warning, critical, unknown, stale), with "as of" time | Status is an overlay, never saved in the diagram file |
| DP-LAND-04 | **Drift overlay:** what exists but is not drawn, and what is drawn but no longer exists | Never deletes or adds without a person's confirmation. Partly present for ERD deployment diagrams only (`compute_system_diagram_drift`, route `erd/drift`, Python test); no landscape surface (6 December 2026) |
| DP-LAND-05 | Click an element to open its connection, host, asset or alert | After unlocking if locked |
| DP-LAND-06 | Appears as a tile on the user dashboard | A display-only view; edits happen in this module |
| DP-LAND-07 | Deployment-level ERD elements (machines, racks, cloud locations, instance types) link to the same hosts | **SBN**: candidate profiles `network.basic@1`, `network.rack@1`, `c4.deployment@1`, `uml.deployment@1`; which to use is open (section 9) |

### 5.2 Whiteboard (DP-WB)

Free-form drafting with name-only boxes and links before details are known; nothing touches a database. It is the conceptual level of the ERD and a stand-alone whiteboard for any subject.
A whiteboard element can later be promoted to a typed element (DP-ERD-03).

### 5.3 Mind maps (DP-MM, DP-D7)

| ID | Capability | Note |
| --- | --- | --- |
| DP-MM-01 | Create, edit, collapse and expand branches; reorder by drag | **SBN**: `mindmap.basic@1`; the reference layout algorithms include a mind-map layout |
| DP-MM-02 | A branch **links to a work item or tracker ticket** and shows its status with "as of" | Project Manager |
| DP-MM-03 | A branch **links to an asset, connection, table or diagram element** | Opens the target |
| DP-MM-04 | Notes on a branch (SBNN) | **SBN**: SBNN is in the standard; support in the client tools to be confirmed |
| DP-MM-05 | **Export** as a Markdown outline, and as SVG, PNG and PDF | The outline keeps links as text references |
| DP-MM-06 | Create work items from selected branches | Local items only (read-only trackers) |

### 5.3a Diagram notations (DP-NOT, DP-D6)

| Notation | State today | Needs |
| --- | --- | --- |
| Crow's foot ERD | Available | None |
| SBN relations graph | Available | None |
| **Chen ERD** | Listed, unavailable | **SBN**: `chen.basic@1`, `chen.binary@2`, `chen.nary@3`; needs a catalogue mapping in Studio |
| **UML class diagram** | Listed, unavailable | **SBN**: `uml.structure@1` and `uml.structure@2`; needs a catalogue mapping in Studio |
| **General diagrams** (flowchart, architecture) | Not offered | **SBN** profiles that need no mapping. Present: `flow.basic@1`, `flow.documented@2`, `c4.context@1`, `c4.container@1`, `c4.component@1`, `bpmn.process@1`, `state.flat@1`, `state.composite@1`, `dfd.yourdon@1`, `archimate.basic@1`; which to offer is open (section 9) |
| ORM, Chebotko | Listed, unavailable | After 0.4 (`orm.basic@1` is in SBN) |

### 5.4 Documentation (DP-DOC, DP-D2 to D5)

| ID | Capability | Note |
| --- | --- | --- |
| DP-DOC-01 | **Data dictionary:** tables, columns, types, keys, descriptions, owners, sensitivity labels, generated from a model and from the live catalogue, side by side | Shows where the model and the database differ |
| DP-DOC-02 | **Descriptions and owners held in the model** (DP-D5); import existing database comments; write descriptions back to the database as native comments through a reviewed plan where the engine supports them | Per-engine: PostgreSQL, MySQL, MariaDB and Firebird have comments; SQLite and DuckDB have limits, stated with the reason |
| DP-DOC-03 | **Element notes** attached to diagram elements and stored in SBNN | **SBN** |
| DP-DOC-04 | **Markdown documents** in the project: edit with preview, link to diagrams, models and dictionary entries, keep in Git | Stored as project assets (`ProjectAssetClient`, notebooks already are) |
| DP-DOC-05 | **Publish** the dictionary and documents through Reporting (PDF, Word, ODT, HTML, Markdown) | Reporting template "data dictionary" |
| DP-DOC-06 | A **change history** of a description (who, when) | Through design versions |
| DP-DOC-07 | **Search** across documents, descriptions and notes | |

### 5.5 Model and files kept in step (DP-SRC, DP-D4)

| ID | Capability | Note |
| --- | --- | --- |
| DP-SRC-01 | **Generate SQL files** (Data Developer's layout, `DD-GIT-01`) from the physical level of a model | Per engine; limits stated |
| DP-SRC-02 | **Import files into the model**, creating or updating physical elements | Uses the clean-room DDL parsers |
| DP-SRC-03 | **Show the differences** between the model and the files, and between the model and the live database; the person decides which way each difference goes | Neither silently overwrites the other |
| DP-SRC-04 | **Design-only levels** (conceptual, logical, deployment) are kept in the model and never overwritten by files | |
| DP-SRC-05 | A **change plan** from the model reaches a database only through Data Developer's compare and deploy | |

## 6. What SBN provides, and what remains

Owner, 2026-12-03: **all of the items this module needs are in SBN currently.** I confirmed the following by reading the SBN checkout (revision `13b56068`, read only, nothing changed there). SBN has 147 profile ids; the ones this module uses:

| Need | In SBN |
| --- | --- |
| Mind maps | `mindmap.basic@1` |
| Chen ERD | `chen.basic@1`, `chen.binary@2`, `chen.nary@3` |
| UML class and related | `uml.structure@1`, `uml.structure@2`; `uml.deployment@1`, `uml.object@1/2`, `uml.sequence@1/2`, `uml.activity@1/2` and others |
| General diagrams | `flow.basic@1`, `flow.documented@2`, `c4.context/container/component/deployment@1`, `bpmn.process@1`, `state.flat@1`, `state.composite@1`, `dfd.yourdon@1`, `archimate.basic@1` |
| Landscape and deployment | `network.basic@1`, `network.rack@1`, `c4.deployment@1`, `uml.deployment@1` |
| ERD | `erd.crowfoot@1`, `orm.basic@1` |
| Notes outside the diagram | SBNN, in `standard/codex/CORE.md` and `PROPERTIES.md` |

**What this confirms and what it does not.** A profile id existing shows the notation is defined. It does not show that every behaviour this specification relies on is complete: SBNN support in the client tools, the mind-map layout, the element-identity and ERD-level expansions (still on SBN's own list), and the layout, routing and measurement procedures (still being specified). Those stay to confirm with the SBN team, described as data and behaviour, not code, and in general form (`AGENTS.md`, 2026-12-02).

**What remains on Studio's side:** the catalogue mappings for Chen and UML class diagrams, the designers and editors for each notation on the shared libraries, the links to work items, assets and connections, the landscape generation and status overlay, and the documents and dictionary.

**To confirm with the SBN team:** the `position` and `pinned` appearance properties for layout storage in place of Studio's private annotation; golden measurements so Studio's server-side output can be checked (DP-ERD-08).

## 7. Edges with other modules

| Module | Edge |
| --- | --- |
| Data Developer | Files and the ordered migrations are generated from and compared with the model; compare and deploy apply change plans; the screen mesh designer waits with this module |
| Data & Engine Manager | "Design from this database", add to diagram, where used; live catalogue as a source |
| Project Manager | Mind-map branches link to items and assets; landscape elements bind to assets (hosts); runbooks and documents are project assets |
| Health Reporter | Status overlay on landscape elements; hosts |
| Reporting | Publishes the dictionary and documents; a data dictionary template |
| Analytics | Hosts cube *use* only; this module hosts the cube designer (`docs/CUBES.md`); models and datasources share the catalogue |
| User dashboard | A landscape tile (display only) |
| Master | Later: organisation landscapes and shared documents |

## 8. Acceptance (proposed, Alpha 0.4)

1. **Models:** the surface fixes in finding 44 and the template of finding 17 are done; a model made from each supported engine's live catalogue opens, lays out legibly, and saves a checkpoint.
2. **Landscape:** a diagram generates from the registered estate, shows Health Reporter status with an "as of" time, marks drift, and a hand-drawn element bound to a connection opens it.
3. **Whiteboard and mind map:** each is created, edited and saved; a mind-map branch linked to a ticket shows its status; the map exports as a Markdown outline and as SVG, PNG and PDF.
4. **Documentation:** a data dictionary generates and shows model and database differences; a description written to a database as a comment appears in the native catalogue, through a reviewed plan; a Markdown document with a link to a diagram opens that diagram; the dictionary publishes as PDF.
5. **Model and files:** files generate from a physical model and import back; differences between model, files and a live database are shown and resolved by the person.
6. **Notations:** each of Chen, UML and the general diagrams is offered only if it works, and then renders the same as the SBN reference tools for the same input; otherwise it is listed as planned.
7. Plain language everywhere; interface installed on entry and removed on exit; fifteen locales without a restart.

## 9. Decisions answered, 2026-12-03

1. **Landscape default profile:** `network.basic@1` (racks from `network.rack@1` for physical layouts); the user may choose another per diagram. General-diagram profiles offered in 0.4: `flow.basic@1`, `flow.documented@2`, `c4.context@1`, `c4.container@1`, `c4.component@1`, `bpmn.process@1`, `state.flat@1`, `dfd.yourdon@1`, `archimate.basic@1` (confirm with the SBN team that each works in the shared libraries).
2. **Whiteboard:** both the ERD's conceptual level and a stand-alone asset.
3. **Sensitivity labels:** a default list (Public, Internal, Confidential, Restricted, Personal), which the user can extend.
4. **Comment write-back:** native comments where the engine has them (PostgreSQL, MySQL, MariaDB, Firebird; DuckDB if its version supports comments); SQLite has none, so descriptions stay in the model and the limit is stated. Confirmed per engine in phase 1.
5. **Landscape refresh:** colours update on a status change; the diagram redraws only when the topology changes.
6. **Maximum diagram size:** a stated node limit before tiling, fixed in phase 1 by measurement.
7. **Documents in Git:** in the project's repository by default, with an exclude option per document.

## 9b. Decisions from the screen review, 3 December 2026

Owner answers on the working screens (`docs/UI_DESIGN_PLANNING_SCREENS.md`):

* **DP-D10 The rack view is a separate screen** from the landscape (it uses `network.rack@1`).
* **DP-D11 Notations that are not yet available** (Chen, UML class) are listed greyed as *planned, not offered* (DP-D9), never hidden.
* **DP-D12 Compare is its own surface tab,** not a dialog. Applying never happens there: the plan goes to the native-operation review.
* **DP-D13 A cube cannot be accepted until its database changes have been reviewed** (accept stays disabled until then; `docs/CUBES.md` section 2).
* **DP-D14 Status on diagrams is shape plus word,** never colour alone.
* **DP-D15 Describe once:** a description is shared through an **explicit shared domain** element (for example "Email address"); columns with the same name and type are *suggested* for the domain, never joined automatically.
* **DP-D16 Icon-bar tabs:** Home, the surface of the open item, View (3 to 4 tabs).

### Proposed requirements the mockups added (kept; to be confirmed)

| ID | Requirement | Note |
| --- | --- | --- |
| DP-WB-P1 | A whiteboard offers a **freehand pen** and **sticky notes** beside name-only boxes and links | **Needs the SBN team to confirm** these exist in the SBN profile used; otherwise removed |
| DP-DOC-P1 | A document links to a diagram, model, landscape or dictionary entry with a **link written in the text** (the mockup uses `[[landscape:name]]`); a broken link is shown as broken, not hidden | Syntax is a proposal |
| DP-LAND-P1 | The drift overlay offers **Ignore** (do not show this difference again) and **Keep as planned** (drawn on purpose, not yet real) beside add and delete, each needing a person's confirmation (DP-LAND-04) | |

## 9c. Decisions from the gap review, second round, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md` (each as written there):

* **DP-D17 Compare model** (GAP-DP-01). Compare shows per difference a Carry state (yes, no or skip), a Direction (model to files, files to model, model to database) and an Effect in words; "skip" keeps it for later; an object in the files that the database lacks is a "files only" row.
* **DP-D18 Destructive-change check** (GAP-DP-02). The affected-row count comes from a read-only count query the person starts with "Check now"; it shows "not checked yet" until run, and a destructive step keeps its warning either way.
* **DP-D19 Rack device** (GAP-DP-03). A rack device has a U position, height in U, power feed link and spare capacity; the host asset in Project Manager owns name, model and serial, and the diagram owns only position and size.
* **DP-D20 Drift actions** (GAP-DP-04). Confirm DP-LAND-P1: Ignore and Keep as planned beside add and delete, each needing a person's confirmation.
* **DP-D21 Landscape link status** (GAP-DP-05). A link shows replication lag and last backup result from the replication and backup records, drawn as shape plus word (DP-D14) with an "as of" time.
* **DP-D22 Mind map offline** (GAP-DP-07). When the tracker is offline the branch shows the last known status as "unknown, as of <time>"; the branch types ticket, table, diagram, document and cube are accepted as the list.
* **DP-D23 Document links** (GAP-DP-08). Confirm the DP-DOC-P1 proposal of a `[[kind:name]]` link written in the text; a broken link shows a broken-link marker and the word "broken".
* **DP-D24 Describe once and sensitivity** (GAP-DP-09). Where columns already hold different descriptions the suggestion shows both and the person picks; sensitivity labels live in the model per column, and are written as native comments only where the engine has them (decision 4).
* **DP-D25 Cube screen model** (GAP-DP-10). Add a screen model to CUBES.md for hierarchies, KPI bands (the fixed set of decision 5), the perspective editor, translations and the allocation rule (a choice of the three options of decision 6), and draw them in the next mockup round.
* **DP-D26 Cube accept permission** (GAP-DP-11). One permission to accept a cube, held by administrators by default, with the authenticator left to the security setup as CUBES.md says is "flexible"; the DP-D13 gate (database changes reviewed first) applies in addition.
* **DP-D27 Model levels** (GAP-DP-12). Adopt the level switch (one level at a time) as the fix for the unreadable stacked view; a side-by-side level comparison can follow later.

## 10. Implementation plan (proposed)

Each phase is reviewed by the owner before the next. A phase that depends on an SBN behaviour still to be confirmed (section 6) starts when it is.

1. **Verify and decide:** live check of every **verify**; confirm the behaviours listed in section 6 with the SBN team through the owner; settle section 9.
2. **Models:** the ERD surface fixes (findings 17 and 44), and the layout comparison with the SBN reference when the SBN team finishes.
3. **Documentation:** the data dictionary, descriptions and write-back, Markdown documents, search, publishing through Reporting. These need little from SBN.
4. **Model and files** kept in step, together with Data Developer's source-control work.
5. **Landscape diagrams** with live status and the drift overlay, with Health Reporter.
6. **Whiteboard and mind maps,** on `mindmap.basic@1`.
7. **Notations:** Chen, UML and general diagrams, each when its catalogue mapping and designer exist.
8. **Acceptance** (section 8). After Alpha 0.4: ORM and Chebotko notations, organisation landscapes through the master.

## Visual specification (27 December 2026)

Every work area of Design & Planning, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/design-planning.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `design-planning.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.
