/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Design & Planning surfaces that are not built, as the specification states them (docs/DESIGN_PLANNING.md sections 5 and 10, DP-D9 honesty rule): each one says what it will
// do (the requirement ids), what exists today that is related, and what it waits on, so choosing one in the Design Navigator never shows an empty area and nothing is offered as
// working that is not. The state words are Built, Partly, Not built; a row is only "Partly" when code for part of it exists and is named.

export const STATE = Object.freeze({built: 'Built', partly: 'Partly', not_built: 'Not built'});

export const PLANNED_SURFACES = Object.freeze([
  {
    id: 'landscapes', label: 'Landscapes', summary: 'System diagrams of servers, databases, hosts and the links between them, with live status.',
    waits: ['Health Reporter (the status overlay; the Health Reporter status views exist, no link to a drawn element yet)', 'SBN profiles network.basic@1 and network.rack@1 (confirm they work in the shared libraries)'],
    rows: [
      ['DP-LAND-01', 'Generate a landscape from the registered servers, database targets, replication links and hosts', 'not_built', 'The estate data exists (connections, assets); no generator or surface.'],
      ['DP-LAND-02', 'Hand-drawn landscapes with elements bound to a connection, host or asset', 'not_built', ''],
      ['DP-LAND-03', 'Live status on each element with an "as of" time (shape plus word, DP-D14)', 'not_built', 'Waits on Health Reporter.'],
      ['DP-LAND-04', 'Drift overlay: drawn but gone, existing but not drawn; Ignore, Keep as planned', 'partly', 'ERD deployment-level diagrams only: compute_system_diagram_drift and the drift dialog in the model designer.'],
      ['DP-LAND-05', 'Click an element to open its connection, host, asset or alert', 'not_built', ''],
      ['DP-LAND-06', 'A display-only landscape tile on the user dashboard', 'not_built', ''],
    ],
  },
  {
    id: 'whiteboards', label: 'Whiteboards', summary: 'Free-form drafting with name-only boxes and links, before the details are known. Nothing touches a database.',
    waits: ['SBN: confirm the profile offers a freehand pen and sticky notes (DP-WB-P1), otherwise they are removed'],
    rows: [
      ['DP-WB', 'A stand-alone whiteboard for any subject (decision 2)', 'not_built', 'The conceptual level of a data model is a whiteboard and can be promoted to a typed design (DP-ERD-03, built).'],
      ['DP-WB-P1', 'Freehand pen and sticky notes', 'not_built', 'Proposal; needs SBN confirmation.'],
    ],
  },
  {
    id: 'mindmaps', label: 'Mind maps', summary: 'Branches that link to work items, tickets, assets and database objects, exported as an outline or an image.',
    waits: ['SBN: mindmap.basic@1 and its layout (named in the workspace allow-list only)', 'Project Manager work items (built; no link from a branch yet) for branch status'],
    rows: [
      ['DP-MM-01', 'Create, edit, collapse and expand branches; reorder by drag', 'not_built', ''],
      ['DP-MM-02', 'A branch links to a work item or ticket and shows its status with "as of"', 'not_built', 'Waits on Project Manager work items.'],
      ['DP-MM-03', 'A branch links to an asset, connection, table or diagram element', 'not_built', 'Assets exist in the Project Manager.'],
      ['DP-MM-04', 'Notes on a branch (DDNN)', 'not_built', 'Waits on DDNN support in the SBN tools.'],
      ['DP-MM-05', 'Export as a Markdown outline, SVG, PNG and PDF', 'not_built', ''],
      ['DP-MM-06', 'Create local work items from selected branches', 'not_built', ''],
    ],
  },
  {
    id: 'documents', label: 'Documents', summary: 'Markdown documents in the project with a live preview, linked to diagrams, models and dictionary entries, kept in Git.',
    waits: [],
    rows: [
      ['DP-DOC-04', 'Markdown documents: edit with preview, link to diagrams and models, keep in Git', 'partly', 'Built 28 December 2026: documents are project assets (versioned, shared with the project) written with a live preview and links to models, cubes, screens, documents and dictionary entries. Keeping them in Git waits on the project\'s repository (Project Manager); diagrams are not linkable yet.'],
      ['DP-DOC-P1', 'A link written in the text, [[kind:name]]; a broken link is marked broken (DP-D23)', 'built', 'A link that does not resolve shows the word broken and the reason; a name that matches more than one thing is broken, never a guess.'],
      ['DP-DOC-05', 'Publish through Reporting (PDF, Word, ODT, HTML, Markdown)', 'partly', 'A document and a model\'s data dictionary are written in those five formats by the Reporting writers; there is no Reporting template for them yet and nothing is sent.'],
      ['DP-DOC-07', 'Search across documents, descriptions and notes', 'partly', 'Documents and data dictionary descriptions, owners and names are searched; element notes (DDNN) do not exist yet.'],
    ],
  },
  {
    id: 'dictionary', label: 'Data dictionary', summary: 'Tables, columns, types, keys, descriptions, owners and sensitivity labels, from a model and from the live catalogue, side by side.',
    waits: [],
    rows: [
      ['DP-DOC-01', 'A data dictionary generated from a model and from the live catalogue, with the differences shown', 'partly', 'Built 28 December 2026: the dictionary of a chosen model with types, keys and references, and the differences in tables, columns, types and nullability with a connected database; the database\'s own comments are not read yet.'],
      ['DP-DOC-02', 'Descriptions and owners held in the model; read database comments; write them back through a reviewed plan', 'partly', 'Built: descriptions, owners and sensitivity held in the model; a plan of native comments for PostgreSQL, Firebird, DuckDB and MySQL or MariaDB tables, sent to review (MySQL and MariaDB columns and SQLite are refused with the reason). Reading the database\'s existing comments is not built.'],
      ['DP-DOC-03', 'Element notes on diagram elements, stored in DDNN', 'not_built', 'Waits on DDNN support.'],
      ['DP-DOC-06', 'A change history of a description (who, when)', 'built', 'Read from the design\'s own saved versions: who, when, before and after.'],
      ['DP-D15', 'Describe once: a shared domain element, with suggestions and never an automatic join', 'not_built', ''],
    ],
  },
  {
    id: 'notations', label: 'More notations', summary: 'Chen ERD, UML class diagrams and general diagrams (flowchart, architecture), offered only when each works.',
    waits: ['SBN profiles (chen.*, uml.structure.*, flow.*, c4.*, bpmn.process@1, state.*, dfd.yourdon@1, archimate.basic@1) and a catalogue mapping in Studio for the database-linked ones'],
    rows: [
      ['DP-NOT', 'Crow\'s foot ERD and the SBN relations graph', 'built', 'Available.'],
      ['DP-NOT', 'Chen ERD', 'not_built', 'Listed as planned, not offered (DP-D11).'],
      ['DP-NOT', 'UML class diagram', 'not_built', 'Listed as planned, not offered (DP-D11).'],
      ['DP-NOT', 'General diagrams (flowchart, architecture)', 'not_built', 'Not offered until confirmed to render like the SBN reference.'],
    ],
  },
  {
    id: 'modelfiles', label: 'Model and files', summary: 'The model and the SQL files in Git kept in step, with every difference shown and decided by a person.',
    waits: ['Data Developer source control (DD-GIT-01), partly built'],
    rows: [
      ['DP-SRC-01', 'Generate SQL files from the physical level', 'partly', 'Migration scripts for an alter plan (plain SQL, Flyway, Liquibase, Atlas) are generated; nothing writes them to a repository.'],
      ['DP-SRC-02', 'Import files into the model', 'partly', 'DDL text imports into a model; reading files from a repository does not exist.'],
      ['DP-SRC-03', 'Differences between model, files and live database; the person decides the direction (DP-D17)', 'partly', 'Model against live catalogue exists (alter plan, drift); model against files does not; there is no Compare tab (DP-D12).'],
      ['DP-SRC-05', 'A change plan reaches a database only through Data Developer compare and deploy', 'partly', 'The plan is a reviewed operation; Data Developer\'s compare and deploy is partly built (Source control surface); the ERD does not yet hand a plan to it.'],
    ],
  },
]);

export const plannedSurface = (id) => PLANNED_SURFACES.find((s) => s.id === id) || null;
