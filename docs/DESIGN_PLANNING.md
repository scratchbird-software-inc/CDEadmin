# Design & Planning module specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

Owner words for the module (`docs/MODULE_MAP.md`, 2026-12-02): *"ERD, whiteboard, mind maps, DDN, documentation."* Here "planning" means **visual planning**
(whiteboards, mind maps, landscape diagrams); task and schedule planning belongs to the Project Manager.

**This module depends on the DDN project.** Owner, 2026-12-03: **the notations and features it needs are all in DDN currently**; the DDN team is still working on its own specifications and expansions. I confirmed the profile ids by reading the DDN checkout read-only (revision `13b56068`); section 6 lists them. The ERD gets surface fixes only until the other modules are finished. The DDN
client tools are the **reference display**: where Robin's output differs from them for the same DDN, Robin is corrected, never DDN (`AGENTS.md`, 2026-12-02). Rows that use a DDN profile or feature are marked **DDN** and name it.

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| DP-D1 | **In Alpha 0.4:** landscape diagrams with live status; documentation; the whiteboard; mind maps. Data models with the four levels already exist (section 4). |
| DP-D2 | **Documentation means both:** a data dictionary generated from models and live catalogues, with notes attached to diagram elements (DDNN keeps bulky text out of the diagram file); **and** free-form project documents. |
| DP-D3 | **Free-form documents are Markdown** with a live preview and formatting buttons, stored in the project, linked to diagrams and the dictionary, published through Reporting. |
| DP-D4 | **Source of truth: kept in step both ways.** The model is design intent; the SQL files in Git (`docs/DATA_DEVELOPER.md`) are the deployed desired state. Robin generates files from the model and imports files into the model, and shows the differences. Neither silently overwrites the other. |
| DP-D5 | **Descriptions and owners:** the model holds them. A reviewed plan can write them to the database as native comments where the engine supports it, and read existing comments back. Differences are shown, not overwritten. |
| DP-D6 | **Notations in 0.4:** Crow's foot ERD and the DDN relations graph (existing), **plus Chen ERD, UML class diagram and general diagrams** (flowcharts and architecture, not tied to a database). The profiles are in DDN (owner, 2026-12-03; section 6). The database-linked ones also need a catalogue mapping in Robin. |
| DP-D7 | **Mind-map branches link** to work items and tracker tickets, and to assets and database objects. Export is a Markdown outline and, as well, SVG, PNG and PDF images. |
| DP-D8 | **If the DDN work is not ready at the gate:** ship what works and list the rest as planned, never offered as working (DP-D9 states the rule). |
| DP-D9 | **Honesty rule.** A notation, tool or export is offered only when it works. Anything waiting on the DDN team is shown as planned. |

## 2. Principles

1. **DDN is the reference.** The shared server-side and client-side libraries render DDN; every task-specific designer (ERD, landscape, mind map, whiteboard) uses them and produces DDN. No designer has its own renderer (`AGENTS.md`, 2026-11-09).
2. **Needs DDN cannot meet go to the owner as a data description**, never as a change Robin makes to DDN; until released, a consumer patch carries it (`AGENTS.md`, 2026-12-02).
3. **Design is kept separate from the database.** Nothing applies to a database until a reviewed plan is accepted (`AGENTS.md`, 2026-11-08). Applying goes through Data Developer and the native operation review.
4. **A design is a point-in-time record**, with versions as save points (Draft, In progress, In review, Accepted) in the design store and in Git. Every element keeps a stable identity so renames can be read from history.
5. **No concurrent editing.** Changes by others are detected when saving and shown for the person to resolve.
6. **Notes are not diagram content.** Long text lives in DDNN (or a Markdown document), not in the diagram file, so text can change without disturbing the diagram's layout.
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
* **The screen mesh designer stays in Data Developer** (paused with this module for the DDN team).

## 4. Data models: the ERD designer (DP-ERD)

The owner's direction for the ERD (`AGENTS.md`, 2026-11-08 and 2026-11-10) is already detailed and is **kept, not repeated**: the four roles (whiteboard, conversion, design, modification), the four levels (conceptual, logical, physical, deployment) in one DDN document, versions as save points, engine-to-engine conversion through the neutral logical level with editable type maps and explicit choices for lossy items, change plans reaching a database only through native operation review, three places a design can live (the database, the store, Git), and system diagrams generated or hand-drawn with a drift overlay. TMS Data Modeler is a feature reference only; none of its code is used.

What exists today, from reading the code (`ERDDesignerSurface.jsx`, `design_store/erd_extensions.py`):

| ID | Capability | State |
| --- | --- | --- |
| DP-ERD-01 | Four levels, viewed all together or one at a time (conceptual shown as the whiteboard) | Built |
| DP-ERD-02 | Create a model from a template, from a live catalogue, from SQL DDL or from DBML (clean-room parsers) | Built. The live catalogue import has been run through the interface for PostgreSQL and SQLite only; the "sample four-level" template did not apply in one check (finding 17) |
| DP-ERD-03 | Promote a whiteboard to a design | Built |
| DP-ERD-04 | Add and edit elements at each level with an inspector | Built |
| DP-ERD-05 | Naming standards with waivers | Built |
| DP-ERD-06 | Checkpoints and diff | Built |
| DP-ERD-07 | Alter-review adapter (a change plan for review) | Built; applying is Data Developer's |
| DP-ERD-08 | Server-side layered layout and tiling, fit and zoom, export as SVG | Built. **Known problems:** the four levels stack vertically in one tall picture and text is too small to read (finding 44); layout and routing are to be compared with the DDN reference procedures once the DDN team finishes |
| DP-ERD-09 | Where-used and design-from-database shortcuts | Built |

**Alpha 0.4:** surface fixes only. Full testing against every supported engine happens when the module is returned to.

## 5. New in this module

### 5.1 Landscape diagrams with live status (DP-LAND, DP-D1)

A landscape diagram shows servers, databases, hosts and the links between them.

| ID | Capability | Note |
| --- | --- | --- |
| DP-LAND-01 | **Generate** a landscape from the registered servers, database targets, replication links and Project Manager assets (hosts) | Uses data Robin already holds; layout by the shared libraries |
| DP-LAND-02 | **Hand-drawn landscapes** with elements bound to a connection, host or asset | Owner decision 2026-11-10 (both generated and bound hand-drawn) |
| DP-LAND-03 | **Live status** on each element from Health Reporter (OK, warning, critical, unknown, stale), with "as of" time | Status is an overlay, never saved in the diagram file |
| DP-LAND-04 | **Drift overlay:** what exists but is not drawn, and what is drawn but no longer exists | Never deletes or adds without a person's confirmation |
| DP-LAND-05 | Click an element to open its connection, host, asset or alert | After unlocking if locked |
| DP-LAND-06 | Appears as a tile on the user dashboard | A display-only view; edits happen in this module |
| DP-LAND-07 | Deployment-level ERD elements (machines, racks, cloud locations, instance types) link to the same hosts | **DDN**: candidate profiles `network.basic@1`, `network.rack@1`, `c4.deployment@1`, `uml.deployment@1`; which to use is open (section 9) |

### 5.2 Whiteboard (DP-WB)

Free-form drafting with name-only boxes and links before details are known; nothing touches a database. It is the conceptual level of the ERD and a stand-alone whiteboard for any subject.
A whiteboard element can later be promoted to a typed element (DP-ERD-03).

### 5.3 Mind maps (DP-MM, DP-D7)

| ID | Capability | Note |
| --- | --- | --- |
| DP-MM-01 | Create, edit, collapse and expand branches; reorder by drag | **DDN**: `mindmap.basic@1`; the reference layout algorithms include a mind-map layout |
| DP-MM-02 | A branch **links to a work item or tracker ticket** and shows its status with "as of" | Project Manager |
| DP-MM-03 | A branch **links to an asset, connection, table or diagram element** | Opens the target |
| DP-MM-04 | Notes on a branch (DDNN) | **DDN**: DDNN is in the standard; support in the client tools to be confirmed |
| DP-MM-05 | **Export** as a Markdown outline, and as SVG, PNG and PDF | The outline keeps links as text references |
| DP-MM-06 | Create work items from selected branches | Local items only (read-only trackers) |

### 5.3a Diagram notations (DP-NOT, DP-D6)

| Notation | State today | Needs |
| --- | --- | --- |
| Crow's foot ERD | Available | None |
| DDN relations graph | Available | None |
| **Chen ERD** | Listed, unavailable | **DDN**: `chen.basic@1`, `chen.binary@2`, `chen.nary@3`; needs a catalogue mapping in Robin |
| **UML class diagram** | Listed, unavailable | **DDN**: `uml.structure@1` and `uml.structure@2`; needs a catalogue mapping in Robin |
| **General diagrams** (flowchart, architecture) | Not offered | **DDN** profiles that need no mapping. Present: `flow.basic@1`, `flow.documented@2`, `c4.context@1`, `c4.container@1`, `c4.component@1`, `bpmn.process@1`, `state.flat@1`, `state.composite@1`, `dfd.yourdon@1`, `archimate.basic@1`; which to offer is open (section 9) |
| ORM, Chebotko | Listed, unavailable | After 0.4 (`orm.basic@1` is in DDN) |

### 5.4 Documentation (DP-DOC, DP-D2 to D5)

| ID | Capability | Note |
| --- | --- | --- |
| DP-DOC-01 | **Data dictionary:** tables, columns, types, keys, descriptions, owners, sensitivity labels, generated from a model and from the live catalogue, side by side | Shows where the model and the database differ |
| DP-DOC-02 | **Descriptions and owners held in the model** (DP-D5); import existing database comments; write descriptions back to the database as native comments through a reviewed plan where the engine supports them | Per-engine: PostgreSQL, MySQL, MariaDB and Firebird have comments; SQLite and DuckDB have limits, stated with the reason |
| DP-DOC-03 | **Element notes** attached to diagram elements and stored in DDNN | **DDN** |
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

## 6. What DDN provides, and what remains

Owner, 2026-12-03: **all of the items this module needs are in DDN currently.** I confirmed the following by reading the DDN checkout (revision `13b56068`, read only, nothing changed there). DDN has 147 profile ids; the ones this module uses:

| Need | In DDN |
| --- | --- |
| Mind maps | `mindmap.basic@1` |
| Chen ERD | `chen.basic@1`, `chen.binary@2`, `chen.nary@3` |
| UML class and related | `uml.structure@1`, `uml.structure@2`; `uml.deployment@1`, `uml.object@1/2`, `uml.sequence@1/2`, `uml.activity@1/2` and others |
| General diagrams | `flow.basic@1`, `flow.documented@2`, `c4.context/container/component/deployment@1`, `bpmn.process@1`, `state.flat@1`, `state.composite@1`, `dfd.yourdon@1`, `archimate.basic@1` |
| Landscape and deployment | `network.basic@1`, `network.rack@1`, `c4.deployment@1`, `uml.deployment@1` |
| ERD | `erd.crowfoot@1`, `orm.basic@1` |
| Notes outside the diagram | DDNN, in `standard/codex/CORE.md` and `PROPERTIES.md` |

**What this confirms and what it does not.** A profile id existing shows the notation is defined. It does not show that every behaviour this specification relies on is complete: DDNN support in the client tools, the mind-map layout, the element-identity and ERD-level expansions (still on DDN's own list), and the layout, routing and measurement procedures (still being specified). Those stay to confirm with the DDN team, described as data and behaviour, not code, and in general form (`AGENTS.md`, 2026-12-02).

**What remains on Robin's side:** the catalogue mappings for Chen and UML class diagrams, the designers and editors for each notation on the shared libraries, the links to work items, assets and connections, the landscape generation and status overlay, and the documents and dictionary.

**To confirm with the DDN team:** the `position` and `pinned` appearance properties for layout storage in place of Robin's private annotation; golden measurements so Robin's server-side output can be checked (DP-ERD-08).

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
6. **Notations:** each of Chen, UML and the general diagrams is offered only if it works, and then renders the same as the DDN reference tools for the same input; otherwise it is listed as planned.
7. Plain language everywhere; interface installed on entry and removed on exit; fifteen locales without a restart.

## 9. Decisions answered, 2026-12-03

1. **Landscape default profile:** `network.basic@1` (racks from `network.rack@1` for physical layouts); the user may choose another per diagram. General-diagram profiles offered in 0.4: `flow.basic@1`, `flow.documented@2`, `c4.context@1`, `c4.container@1`, `c4.component@1`, `bpmn.process@1`, `state.flat@1`, `dfd.yourdon@1`, `archimate.basic@1` (confirm with the DDN team that each works in the shared libraries).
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
| DP-WB-P1 | A whiteboard offers a **freehand pen** and **sticky notes** beside name-only boxes and links | **Needs the DDN team to confirm** these exist in the DDN profile used; otherwise removed |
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

Each phase is reviewed by the owner before the next. A phase that depends on a DDN behaviour still to be confirmed (section 6) starts when it is.

1. **Verify and decide:** live check of every **verify**; confirm the behaviours listed in section 6 with the DDN team through the owner; settle section 9.
2. **Models:** the ERD surface fixes (findings 17 and 44), and the layout comparison with the DDN reference when the DDN team finishes.
3. **Documentation:** the data dictionary, descriptions and write-back, Markdown documents, search, publishing through Reporting. These need little from DDN.
4. **Model and files** kept in step, together with Data Developer's source-control work.
5. **Landscape diagrams** with live status and the drift overlay, with Health Reporter.
6. **Whiteboard and mind maps,** on `mindmap.basic@1`.
7. **Notations:** Chen, UML and general diagrams, each when its catalogue mapping and designer exist.
8. **Acceptance** (section 8). After Alpha 0.4: ORM and Chebotko notations, organisation landscapes through the master.
