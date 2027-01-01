Data Navigator: Data Viewer and SQL Editor specification
========================================================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 24 of 37 labels and names this page puts in emphasis or literal text are present in the application's source. **13 were not found**: "%(name)s", "74a6da838", "Not established as complete by that commit", "SELECT  FROM <table", "Statement preparation", "Transaction preparation", "Visual designer", "a0a26c621cc1d52572701f73854d1c3cb6aeaa82" and 5 more. They may be renamed, ordinary emphasis, or features that have changed or gone, so treat this page as **unverified** until someone compares it with the interface.*

Authority and scope
-------------------

This document records the owner's approved design and corrections from the
Data Navigator planning conversation, consolidated on 2026-11-17. It is the
persistent specification for subsequent implementation and handoff, including
after conversation context compaction. Read it before changing either surface.
The owner's later instruction to implement supersedes historical "planning
only" notes in the temporary review material; it does not turn every mockup
proposal into an approved decision.

The final agreed architecture is **two surfaces sharing components**: Data
Viewer and SQL Editor. Earlier discussion of combining them into one form is
superseded. Preserve existing UX and native backend functionality while sharing
presentation and controls. These requirements supplement :doc:`ui_unified_design`,
:doc:`compact_forms` and :doc:`project_shell_behaviour`. Engine capabilities
remain native and version-specific; shared presentation must not reduce the
product to the lowest common denominator.

Approval, implementation and human acceptance are separate. Requirements below
are approved unless explicitly marked open. The implementation ledger records
only verified work, not an assertion that this whole specification is complete.
Mockups show fixture content and do not establish native engine qualification.

Module, surface and display-area vocabulary
-------------------------------------------

DN-01. Data Navigator is a module, like BI or Projects. A module owns:

* The left drawer, containing one common set of module-wide contents; Data
  Navigator uses the Data Explorer.
* The right drawer, whose contents depend on the selected object or current
  activity: properties, inspection or specialised controls.
* The status line, describing current activity and state.
* The main work area and its surfaces.
* Its menus, tabbed-icon-bar (TiB) contribution and module-instance tab.

DN-02. Launching/focusing a module installs its menus and TiB, creates or focuses
its instance tab (default Data Navigator name: "Data Navigator #"), and presents
its default surface. Data Navigator starts with database connectors. Selecting
a surface installs that surface's work-area content, TiB and menus. Losing
surface focus removes its contributions, leaving the shell ready for the next
surface. Do not leave stale actions or menus from a previous focus.

DN-03. A surface is a task workspace. A single or dual display area is contained
inside that surface. Moving focus between its two areas does not switch modules
or surfaces or replace their menu/TiB ownership. The area's selection supplies
context for applicable actions.

Two surfaces, shared components
-------------------------------

DN-04. Data Viewer displays an identified table/view through its baseline query
(for example ``SELECT * FROM <table>``). Grid selections, filters, sorting and
display choices update its Information representation. It has **no visual
designer**, including no Visual SQL launch entry. Opening its query in the SQL
Editor remains available.

DN-05. SQL Editor accepts any valid statement supported by the connected engine,
including DDL, DML and PSQL. It supports the visual SQL designer, query execution,
results, metrics and plans. Preserve existing parameters, scripts, result-set
selection, saved queries/snippets, messages and native session operations.
Designer conversion must preserve its existing fidelity reporting; do not
silently replace SQL that cannot be represented by a visual model.

DN-06. Share the grid, record forms, column visibility/order, formatting, field
editors and applicable navigation controls. The Data Viewer's existing grid and
form layout are the visual authority. Keep provider calls, permissions, native
sessions, transactions, drafts and result identity in the owning controllers;
sharing presentation does not share or merge database sessions.

Content, presentation and placement
-----------------------------------

DN-07. Treat these as independent choices: **what to show**, **how to show it**,
and **where to show it**. A content choice must not silently change presentation
or placement. Apply presentations only where the content supports them.

The content choices are:

* **SQL:** the statement text; in SQL Editor this includes any supported
  DDL/DML/PSQL. Data Viewer remains based on its object query.
* **Visual designer:** visual query editing, SQL Editor only.
* **Data:** query results, when the statement returns data.
* **Metrics:** execution metrics and plan, preserving current functionality.
* **Metadata:** available when an SQL object such as a table, view, procedure
  or function is in context. It has four areas, in order: create statement,
  **object comment**, objects depending on it, and objects it depends on.
  The comment is not a comment on the create statement.
* **Information:** for an SQL object, a grid of its descriptive/catalog data.
  Users choose columns and order, and copy the chosen information as CSV, TSV
  or plain text to the clipboard. In query context without an SQL object, it
  shows the generated SELECT with the grid's filters/sorts so users can save
  the query they configured. Preserve parameter values/bindings when handing
  a query to another tool.

DN-08. The four agreed data presentations are:

* **Grid:** the existing Data Viewer grid.
* **Mini-form:** compact adaptive record forms as in the existing Data Viewer.
* **Full-form:** the current record uses the full available form area.
* **Hybrid:** the grid with its current record shown in a mini-form.

DN-09. Support a single display area or two display areas within the surface.
Each area selects its content and applicable presentation independently.
Dual display is stacked: the first area is above the second, as in the
owner-provided SQL/editor and data-grid example. Display area content and
applicable presentation controls belong on Format & Layout and in the View
menu. Both stacked areas are reserved for the selected content. A SQL + Data split is not proof that
arbitrary independent dual-area content has been implemented.

Grid, adaptive forms and preservation
-------------------------------------

DN-10. Retain the current grid's record gutter, row number/current-record and
bookmark/staging markers, pinned/resizable columns, header chooser, sorting and
filter indicators, cell/row selection, scrolling and keyboard movement. Keep
column visibility and order configurable for grid and form contexts.

DN-11. Keep automatic field placement: compute each field's width from its
actual data/type and any explicit width, then place and wrap fields against the
available form width in aligned grid positions. Reflow on viewport/drawer size
changes. Do not replace it with equal-width stretching or a fixed column count.
Mini-form, full-form and hybrid must use the common placement logic. A saved
explicit width remains a user preference.

DN-12. Show available help/object-field comment immediately below the focused
field; remove it when that field loses focus. Do not reserve a blank help block
when no help exists. New settings need meaningful localizable descriptive help;
existing record-comment behaviour alone does not qualify those new settings.

DN-13. Preserve the existing Data Explorer appearance using PgTree's
``FileTreeItem`` and ``TreeBranchGuides``: curved joins and continuation lines,
circular expand/collapse controls, spacing, selected node and active branch
trace. Do not substitute the simplified tree from rejected mockups.

DN-14. Preserve global colour schemes, custom palettes, typography and language
selection. Shared views, menus, drawers and dialogs inherit existing semantic
style tokens and translation mechanisms. Localize new labels/help. Do not
translate database identifiers, stored values or stored object comments.

Formatting and persistent layouts
---------------------------------

DN-15. Allow font and alignment defaults by field type. A user can save and
reload a layout for a particular connection/server + database + optional schema
+ table/view. Do not collide identically named objects on different endpoints.
Schema is optional according to the engine's naming model.

DN-16. The owner explicitly approved **property-by-property precedence**, highest
priority first:

1. Current explicit field choice.
2. Saved field setting in the object's layout.
3. Field-type default.
4. Application default.

Changing alignment must not discard an inherited font or other properties.
Saving a layout retains the user's selected properties for later visits.
Persisted layout changes do not themselves mutate database data or commit a
transaction. Preferences are saved by users. Templates can be saved and
shared between users. The precise storage schema remains an implementation task.

Specialised editors and reversible display conversion
-----------------------------------------------------

DN-17. Provide specialised editors appropriate to the value, including Markdown
(for comments) and JSON. Use the common field components in both surfaces.
This approval concerns editing actual structured/text data; it does not reverse
the prohibition on raw JSON substitutes for native administration forms.

DN-18. Support an explicitly configured forward display function and reverse
edit function. Example: display binary UUID bytes using the native binary-to-text
UUID function, and attempt the corresponding text-to-binary function on edits
before updating the underlying value. A binary field's length of 16 does not
establish UUID semantics. Conversion failure is visible to the user and retains
the original value; never overwrite it with an invalid or silently substituted
value. Native function availability, argument typing and version capabilities
must be respected. Configure the editor and conversion choice per field in the
saved object layout. Available forward/reverse function pairs come from engine
capabilities, and the user selects a pair. The invocation contract must preserve
native authorization and types.

Navigation, editing and database controls
-----------------------------------------

DN-19. The required primary navigation order is: first record, previous page,
previous record, bookmark current record, next record, next page, last record.
Preserve existing previous/next bookmark and jump functionality; their final
placement is open. Keyboard and TiB/menu actions must address the same current
record and page, and bookmarks must refer to the correct result/window identity.

DN-20. Provide edit mode and preserve applicable insert, duplicate, delete,
set-NULL, accept/revert and staged-work inspection controls. Honour read-only
results/fields and native identity requirements. Accepting a local row draft,
staging a mutation and committing a native transaction are distinct. Retain
unsaved-work/transaction close guards; navigation, presentation and focus changes
must not silently commit, roll back or discard work.

DN-21. Start Transaction opens a dialog for non-default native transaction
parameters. Commit and Rollback remain separate native operations. The two
prepare controls require separate icons, labels and semantics:

* **Transaction preparation:** native transaction prepare/two-phase support,
  only where supported. Normal single-phase commit must not be presented as a
  fictitious native PREPARE operation. The owner's single/two-phase distinction
  is retained; exact dialog wording is still open.
* **Statement preparation:** obtain statement structure, columns/datatypes and
  available plan without executing the statement. Do not substitute execution
  or EXPLAIN ANALYZE that performs work.

DN-22. Backend capability and connected engine/version govern availability.
Unsupported operations must not be emulated or falsely advertised. Missing
backend hooks are recorded implementation gaps. Preserve native errors and
outcomes, and document the hook required by each UI action.

TiB, menus, icons and review status
-----------------------------------

DN-23. Applicable TiB and menu actions must have consistent availability and
semantics and follow surface focus ownership. Inventory existing functionality
before removing or relocating it. Review includes existing column order, sort,
filter, format/profile, staged SQL, fetch/page limits, jump, layout/template,
import/export, parameters, connection, history, query and snippet controls.

DN-24. Select icons for each module action from the application's existing
registry. Any additional approved icon must be included in the project with its
required licence and attribution before it is referenced or used. Transaction
prepare and statement prepare must have distinct icons. Individual icon choices
have not all been approved. The current implementation reuses the registered
information, dependency and column glyphs for the three distinct content views.
Statement preparation uses the preview eye. Transaction preparation uses the
lock glyph. The first and second display-area controls use window glyphs marked
at the top and bottom respectively.

Preserve the current three TiB subtabs and existing action placement initially;
add required controls where they fit and return the completed arrangement for
visual review:

* Data Viewer: Data; Format & Layout; Transfer & SQL.
* SQL Editor: Query; Format & Layout; Export & Files.

Their exact grouping, dropdowns and menu contents still need final agreement.
The rejected generic five/six-tab redesign is not a specification. V2 mockups
must follow the real Data Viewer grid, existing form controls and native tree.
Each TiB submenu and menu requires its own review image. Images of current
components are references; proposal images are not automatic acceptance.

Additional owner decisions, 2026-11-18
--------------------------------------

* A query and its layout/display preferences can be saved together under a name,
  treated like a saved SQL snippet, and made available as a hot button on the
  user's home dashboard. Preserve the query and layout as a single named item.
* The existing automatic switch to a form while editing remains an additional
  preference alongside the four presentation modes.
* A query involving multiple objects is read-only. Do not infer that its rows
  may be edited because a particular column resembles a key.
* Users save their preferences; templates support sharing preferences between
  users. Field-type font and alignment defaults are shared across modules.
* For an identifiable table or view, both surfaces automatically load the same
  saved object layout.
* For a multi-object query, the user can select a referenced object to review
  its metadata. When no object is selected, Information shows the effective
  query, including its filters and sorting.

Macros and Scratch Pad (owner direction, 2026-12-15)
----------------------------------------------------

The SQL Editor has both, as in the inherited Query Tool, built on the stores the
Editor already has (``docs/QUERY_TOOL_FEATURE_DIFF.md`` gaps 5 and 6). They are
not new surfaces: each is a right-drawer view of the SQL Editor.

MAC-01. A **macro** is a saved SQL item that runs from a key chord. It is a
Tagged Snippet with a ``macro`` object, ``{chord, run}``, so it has a title, tags,
description, engine, scope (personal or project) and favourite like any
snippet, and it appears in the Snippets drawer with a chord badge. There is no
second store.

MAC-02. **Chords.** ``Alt+<key>`` or ``Ctrl+Shift+<key>`` where ``<key>`` is
``0``-``9`` or ``A``-``Z``. Function keys and Ctrl-only chords are not offered,
because F5, F9 and the browser and editor Ctrl shortcuts already have meanings.
A chord is unique among a person's macros for one engine; saving a duplicate is
refused with the name of the macro that holds it.

MAC-03. **Running.** Pressing the chord in the editor runs the macro through the
same path as Execute Statement: same parameter prompt, transaction handling,
history entry, cancellation and messages. A macro with ``run: false`` inserts its
SQL at the cursor instead. The placeholder ``$SELECTION$`` is replaced by the
selected text (empty when nothing is selected), by literal substitution: the
selection is never interpreted as a replacement pattern. The macro's SQL does not
replace the editor's text.

MAC-04. **Manage macros** is the Macros drawer view: list with chord, title and
run/insert mode; New from the editor (selection or whole text, offered a chord
that is free); Edit; Delete; Run. The Edit menu has "Macros" to open it, and the
editor context menu offers "Add to macros" for a selection.

MAC-05. **Migration.** A person's rows in the inherited ``user_macros`` table are
imported once as personal snippets with ``run: true``, keeping their name and SQL.
The inherited key (control or alt plus a key) maps to ``Ctrl+Shift+<key>`` or
``Alt+<key>``; a key outside MAC-02 imports without a chord and is listed as
needing one. Import is idempotent (keyed by the inherited id) and never deletes
the inherited rows.

SCR-01. The **Scratch Pad** is a free-text note area in the SQL Editor's right
drawer, for text that is not part of the query: pasted values, notes, fragments.
It is not executed and not sent anywhere, including to the AI assistant unless
the person copies text out of it.

SCR-02. Its text belongs to the open SQL Editor tab. It survives switching drawer
views and re-rendering, is held only in the browser session for that tab, and is
discarded when the tab is closed. Closing a tab with scratch text does not prompt.
The drawer says this once, in the pad.

SCR-03. Actions: Insert at cursor, Replace query (the same two actions the
History and AI views offer), Save as snippet, Clear. Copying uses the editor's
normal text controls.

Status, 2026-12-15: MAC-01 to MAC-05 and SCR-01 to SCR-03 are implemented
(``sql_surface_host.py`` snippet ``macro`` field, chord rule and uniqueness,
legacy import with a once-only marker; ``SqlMacrosPanel.jsx``, ``sqlMacros.js``,
``SqlScratchPad.jsx``; ribbon buttons in Snippets & Saved, Edit-menu entries,
drawer tabs, and "Add to Macros" in the editor context menu, which opens the
Macros view where New from editor takes the selection). Not done: a check on
the real demo (no click-through yet). Tests:
``test_sql_surface_host.py`` (macro, chord and legacy import cases),
``SqlMacrosAndScratch.spec.jsx``, and two cases in ``SqlEditorSurface.spec.jsx``
that run a macro from the drawer and keep Scratch Pad text.

Editor surface declarations (owner direction, 2026-12-15; gate G-3)
--------------------------------------------------------------------

SRF-01. The SQL Editor surface holds no engine test. What a profile adds to it is
declared in ``ui_descriptors/language_profiles.json``: a profile names a
``surface`` entry, and the entry lists Query-menu ``commands`` (generic ids
``analyze_plan``, ``session_diagnostics``, ``query_attributes``,
``profile_statement``, ``session_tools``, ``collect_statistics``), ``capabilities``
(``attachment_statistics``, ``client_sql_dialect``, ``query_attributes``,
``parameter_scan_blocks_run``), a ``plan_format`` (``json-graph`` or ``text-tree``,
PLN-01) and a ``save_tag``. A profile's ``editor_language`` selects the code
editor language. The schema is ``schema/surfaces.schema.json``; the validator
(``validate_language_surfaces``) rejects an unknown command or capability, a
dangling reference, an engine name in a label and a shortcut in a label.

SRF-02. The profile or the engine id selects the entry, with or without a
``-native`` or ``-sql`` suffix. The dialogs behind the commands live in
``surfaces/sqlSurfaceExtensions.jsx``, keyed by the declared entry; the editor
only asks for the menu items, the dialogs, the plan view and the fetch-limits
extras. A new engine adds a descriptor entry and, only if it has its own dialogs,
a registry entry in that module; it never adds a branch to the editor.

SRF-03. Labels name the action, never the engine; the native keyword goes in the
dialog itself. A shortcut is shown beside the label, never inside it: the Query
menu and the editor's context menu show ``Execute Statement`` with ``F9``,
``Execute Script`` with ``F5``, and the Window menu ``Rename Tab`` with ``F2``
(ui_standard I4).

Status, 2026-12-15: SRF-01 to SRF-03 implemented (``sqlSurfaceExtensions.jsx``,
``sqlSurfaceDeclaration`` in ``sqlLanguageProfiles.js``); the editor no longer has
the ``isMySQL``, ``isMariaDB``, ``isPostgres``, ``isSQLite``, ``isDuckDB`` or
``isFirebird`` flags. Tests: ``SqlSurfaceExtension.spec.jsx``,
``tools/tests/test_ui_surface_declarations.py`` and the engine surface specs.
Changes of behaviour: the fetch-limits dialog says "Client SQL Dialect" and
"Capture attachment query statistics ..." (the engine name and ``MON$`` are gone
from the labels), and the Firebird-only translation of the old label exists for
French only. Not done: the dialog titles inside the per-engine diagnostics
modules still name their engine (they are separate files, outside this gate item).

Plans and Explain options (owner direction, 2026-12-15)
-------------------------------------------------------

PLN-01. There is one plan view for every engine (``SqlPlanGraph.jsx``). It shows
the operator tree, the selected operator's native facts, the plan's totals
(for PostgreSQL planning and execution time) and, when the plan was run, the
operators with the greatest exclusive time. An engine contributes only a parser
that turns its native plan into the shared graph (nodes with label, path,
parent, children and facts; roots; metadata). A second plan component for an
engine is a defect.

PLN-02. The PostgreSQL parser reads ``EXPLAIN (FORMAT JSON)``. Exclusive time of
an operator is its inclusive time over all loops less that of its children. A
plan that is not JSON, not a PostgreSQL plan, or beyond the graph limits (4 MiB,
500 nodes, 64 levels) is shown as text with the reason; it is never guessed.

PLN-03. The PostgreSQL Explain dialog offers ANALYZE-based options BUFFERS, WAL,
TIMING, SERIALIZE (off, text, binary), and VERBOSE, COSTS, SUMMARY, SETTINGS,
MEMORY, and GENERIC_PLAN. A generic plan does not run the statement, so the
options that need ANALYZE (BUFFERS, WAL, TIMING, SERIALIZE) are not sent with
it. The host builds the option list (``build_pg_explain_options``); the server's
own refusal of an option it lacks (MEMORY and SERIALIZE need 17, GENERIC_PLAN
16, WAL 13, SETTINGS 12) reaches the user unchanged. Running ANALYZE needs the
confirmation already required.

PLN-04. The Explain options a person sets in the dialog are remembered per
person and per declared surface (the PostgreSQL option set under ``postgresql``),
in the person's preference store (domain ``sql_surface``, key
``explain_settings:<surface>``), not in the browser, so they follow the person to
another machine. The remembered set is the dialog's switches (BUFFERS, WAL,
SETTINGS, VERBOSE, COSTS, TIMING, SUMMARY, MEMORY, GENERIC_PLAN) and SERIALIZE
(off, text, binary), kept as the person left them, not as sent (a generic plan
sends fewer). The host reads them when the dialog opens (``explain_settings_read``)
and saves them when the person runs the plan (``explain_settings_save``); unknown
keys are dropped, a value of another type is ignored, and a failed read leaves the
dialog on its defaults. The confirmation that ANALYZE executes the statement is
never remembered: it is asked on every run.

Status, 2026-12-15: PLN-01 to PLN-03 implemented (``sqlPostgresPlan.js``,
``SqlPlanGraph.jsx``). PLN-04 implemented (``SqlSnippetsStore.read_explain_settings``
and ``save_explain_settings`` in ``sql_surface_host.py``; the dialog applies and
reports the settings; ``test_sql_surface_host.py``, ``SqlPostgresPlan.spec.jsx``).
The inherited ``Dialogs/MySQLQueryPlan.jsx`` is deleted: the provider workspace's
Explain tab and the MySQL workload view use ``SqlMySQLPlanResult`` (the notes, the
shared graph and the native text), so the shared view is the only plan component.
Not done: reading the server version to hide options it lacks, and a plan read
against a real server (the tests use a plan document, not a live ``EXPLAIN``; the
live browser gates ``cdeadmin_mysql_query_plans_qualification.py`` and
``cdeadmin_mysql_workload_qualification.py`` were updated for the shared view's
labels and not run).

SQL history (owner direction, 2026-12-15)
-----------------------------------------

There is one SQL history: the scoped store in ``workspace/query_history.py``
(per person, server, database target and, for Firebird, client SQL dialect). The
earlier Firebird-scoped panel and the editor's own list were merged into it.

HIS-01. The host records each statement the editor sends, once, where the
request is made. When the editor sees how it ended it reports the outcome
(``ok``, ``error`` or ``cancelled``), elapsed milliseconds, rows returned and
statement count; these hold no SQL text, parameters or results. Entries survive a
restart.

HIS-02. Privacy rules are those of the store and apply to everything the drawer
shows: history is **opt-in** (default off; the drawer says so and offers the
switch); retention days (1 to 365) and most entries kept (1 to 1000) are set per
database; credential-bearing SQL (PASSWORD, SECRET, TOKEN, CREATE/ALTER USER,
CONNECT, IDENTIFIED BY, credential URIs, ATTACH where the engine makes it a
credential or file path) is recorded as an entry with no text and the reason; SQL
over 64 KiB is not kept. A run marked sensitive keeps no text.

HIS-03. The drawer lists entries newest first, grouped by day, with outcome,
time taken and rows. It filters by SQL text and outcome. Replace Editor and
Insert load an entry that has SQL; Remove deletes one entry; Remove all history
deletes every entry of that database after a confirmation. Only the person's own
entries on that database can be seen, changed or removed.

HIS-04. The inherited "show internal queries" toggle has no counterpart: the
editor records only what a person runs.

HIS-05. **Rows affected.** A statement that returns no rows (INSERT, UPDATE,
DELETE and other row-count statements) reports the count the driver gives. The
host keeps it as ``rows_affected``, never mixed with ``rows`` (rows returned): it
is in the statement's summary row (the Rows column shows it when nothing was
returned), in the Messages text ("Statement completed (N row(s) affected)", and
zero is shown as zero), and in the history entry's outcome, which the drawer shows
as "N rows affected". A driver that gives no count, or a negative one (the
DB-API's "unknown"), leaves ``rows_affected`` absent; the editor never infers it.
It is a number only: no SQL text or values. A script records one count per
statement entry.

Status, 2026-12-15: HIS-01 to HIS-05 implemented (``QueryHistory.finish`` and
``remove``; ``ProviderWorkspaceService.query_history_finish`` and
``query_history_remove``; host actions ``list_history``, ``delete_history``,
``clear_history`` and ``configure_history``; ``SqlHistoryPanel.jsx`` with the
settings). ``SqlPersistentHistoryPanel`` and the host's own history writes are
removed. Defaults: the existing opt-in default is kept, so nothing is recorded
until a person turns history on (change ``DEFAULT_POLICY`` only on owner
direction). The provider-workspace SQL console is not retired: it is the SQL
panel whenever no project shell is present (``Dialogs/index.jsx``,
``isDedicatedSqlSurface``) and its tests drive it. Its own history control
(``Dialogs/FirebirdQueryHistory.jsx``) is deleted; the console's Engine options
tab now shows ``surfaces/SqlStoredHistory.jsx``, which is ``SqlHistoryPanel`` over
the same ``query_history_*`` actions (one history, one panel; the console adds a
Refresh button because it does not report outcomes back). Dropped with it, for
the owner to confirm: the console's Previous/Next history entry stepping (the
editor never had it). No check on the real demo yet.

Rows affected (HIS-05): ``_execute_single_statement`` records the driver's count; ``QueryHistory.finish`` takes ``rows_affected``; tests in ``test_sql_surface_host.py`` and ``test_query_history.py`` and ``SqlHistoryPanel.spec.jsx``. Not checked against a live server for each engine's driver count.

Editor commands and session options (owner direction, 2026-12-15)
------------------------------------------------------------------

EDC-01. The shared code editor already has find, replace, go to line and column,
toggle comment and format, on keyboard shortcuts set in preferences. The SQL
Editor also offers them in its Edit menu (Find, Replace, Go to Line, Toggle
Comment, Uppercase Selection, Lowercase Selection), so they can be found without
knowing the shortcut. Both routes run the same commands (``commandsRef`` of
``ReactCodeMirror``). Case changes act on the selection only.

EDC-02. **Roll Back on Error** (Query menu, off by default, per editor): when a
statement fails while a transaction is open (auto-commit off), the host rolls it
back and says so in Messages. It never acts in auto-commit, and never after a
success. It is offered for the engines that have an editor transaction.

EDC-03. **Rows per fetch** in the fetch-limits dialog offers 100, 500, 1000,
5000 and 10000 as quick choices beside the free entry; it sets the maximum rows
buffered.

EDC-04. Decided, 2026-12-15, by the owner. *Use server cursor*: dropped. The host
already pages a bounded buffer (page size, maximum rows), so a cursor option would
be a second way to bound the same fetch. *Connection bar* (switch server or
database in the open editor): confirmed not to be built; the unified design opens
an editor from an object in the browser tree, so a different database is a
different editor. *Notifications* (LISTEN/NOTIFY): to be specified separately and
built from that specification: see ``sql_editor_notifications.rst`` (implemented
2026-12-18 and verified on PostgreSQL 18.3; its status note lists what is not
proven live). *End-of-line indicator*: not built; the editor holds text with
``\n`` and does not preserve a file's line endings, so there is nothing true to
show.

Status, 2026-12-15: EDC-01 to EDC-03 implemented and tested; EDC-04 decided (notifications specified, not built). The
status bar already shows endpoint, transaction state, terminator, result and row
counts, elapsed time and line and column.

Result charts, geometry and small editor commands (owner direction, 2026-12-17; gate G-3)
-----------------------------------------------------------------------------------------

The inherited Query Tool had a Graph Visualiser and a Geometry viewer. Both are
carried into the SQL Editor as shared components; neither adds a chart library, a
map library or a network request.

GRV-01. **Graph** is a right-drawer view of the active result set (View/Results
menu item *Graph*, the Graph control of the result toolbar). It is a hand-off of
the result's rows to the shared DDN chart path (``DDNViewerSurface`` over the
host scene engine, the path Analytics displays and reports use). The editor owns
no chart component and does not use Chart.js. Rows are not sent back to the host:
the host reads the active result set's own view (after the result's filters and
sorts) and writes the DDN document there (``report_templates.display_ddn.report_ddn``,
the one-shot chart writer reports already use).

GRV-02. **Capabilities kept from the Graph Visualiser.** Chart type: line, stacked
line, bar, stacked bar, pie. X axis (a label for a pie): any column that is not an
array, or the row number. Y axis (the value for a pie): one or more numeric
columns; several Y columns are several series. The chart is made when the person
presses Generate, it is redrawn from the current result when the result changes
(the choices that still name a column are kept), and the controls collapse. Stacked
line is a stacked area (DDN ``area`` with ``stack``) because DDN draws a stacked
line as filled. Zoom to original is the viewer's Fit; Download is the viewer's SVG
export (the Query Tool saved PNG; SVG is the form the shared viewer produces).

GRV-03. **Bounds and honesty.** A chart draws at most 500 rows (the report chart
limit); the panel says how many rows the result has and how many were drawn, and a
pie of more than 500 slices is refused with that reason. The Query Tool preference
set for graphs (show data points, different point styles, mouse tracking, line
width) is not carried: the shared viewer draws marks with DDN's own defaults, and a
display option that DDN does not state is not applied (see ``display_ddn``). A
column the chart cannot use (no numeric Y, a non-numeric Y chosen) is refused with
the reason, never drawn as something else. Values reach the host as stored in the
result buffer; numbers are read as numbers, other values as text.

GRV-04. **Host action.** ``result_chart`` (SQL surface action) takes ``chart_type``
(``line``, ``stacked_line``, ``bar``, ``stacked_bar``, ``pie``), ``x`` (a column
name or ``<Row Number>``) and ``y`` (list of column names) and returns the DDN
workspace (``files``, ``entry``, ``view``), the number of rows in the view and the
number drawn. It never modifies the result, session or history. A request that
names an unknown column, no Y column, or a non-numeric Y column is a refusal with
the reason.

GEO-01. **Geometry** is a right-drawer view (Result menu *Show Geometry*, and the
cell menu item *Show Geometry* on a geometry cell). It shows the geometry values
of one geometry column of the active result as outlines, through DDN
``geo.outline@1`` over the shared viewer (the same view the MySQL spatial staging
dialog uses). The cell menu item draws the selected cell's value alone; the Result
menu item draws the column. There is no tile layer, no network request and no
third-party map library: the Query Tool's base maps and custom tile providers are
not carried, because a tile fetch is an outward request the host does not make for
a cell; the outline is drawn on the unit plane (``cartesian``) for any SRID but
4326 and as ``equirectangular`` for 4326.

GEO-02. **What is a geometry column.** A language profile of
``ui_descriptors/language_profiles.json`` (the entry ``sqlLanguageProfile`` returns,
beside ``field_conversion_pairs``) declares ``result_geometry`` with
``native_types`` (type names compared case-insensitively against the column's
native type, ignoring modifiers such as ``(Point,4326)``). Declared: PostgreSQL
(``geometry``, ``geography``), MySQL and MariaDB (the spatial type names), on both
the ``-sql`` profile and the plain engine key. A profile with no
``result_geometry`` offers no Geometry control (ribbon, View menu and cell menu).
The editor code does not name an engine.

GEO-03. **Accepted cell forms.** The provider may return a geometry as: EWKB or
WKB hexadecimal text (what PostGIS returns for an unconverted value), EWKT or WKT
text (optionally ``SRID=n;``), GeoJSON text or object, or a binary value
(``encoding`` ``base64``) holding WKB. All are decoded by shared code
(``resultGeometry.js``) into GeoJSON; WKB/EWKB covers point, line string, polygon,
the multi-forms and collections, two, three (Z) and four (ZM) coordinates, either
byte order and the EWKB SRID flag; only the first two ordinates are drawn. A value
that is none of these, or is truncated, is listed with its row number and the
reason, and the others are still drawn. At most 1000 values are drawn per view and
the panel says when more exist. Curved and other types WKB can hold but GeoJSON
cannot (circular strings, TIN) are refused with the reason. A MySQL internal
geometry value (four-byte SRID then WKB) is accepted by the binary form when the
provider returns it without conversion.

GEO-04. **Not carried.** Layer switching of base maps; EPSG projection selection
(coordinates are drawn as stored; a geography value is drawn as longitude and
latitude); per-feature popups of the Query Tool (a row's other columns are listed
under the drawing instead).

EDC-05. **Toggle case.** Edit menu item *Toggle Case*: when the selection equals
its upper-case form it becomes lower case, otherwise upper case (the Query Tool
rule). It acts on the selection only and is a command of the shared editor like
Uppercase and Lowercase.

EDC-06. **Filter by Selection and Exclude by Selection** are items of the result
grid's cell menu. They add a result filter on the right-clicked cell's column:
equal to the cell's value (exact, case-sensitive; new filter operators
``eq_exact`` and ``neq_exact``, a number sent back as text still matches the same
number, a boolean matches its text), or not equal (a NULL cell never matches
``neq_exact``, as in SQL). A NULL cell gives
*is null* / *is not null*. They add to the filters already applied (an identical
filter is not added twice) and are removed with Clear Filters. A cell whose value
is a structure (JSON object or array) offers neither. The filter is on the result
buffer's view, like every result filter; it does not re-run the statement.

EDC-07. **Keyboard shortcut preferences: open, not built.** The Query Tool had
about 73 shortcut preferences. The shared editor's find, replace, go to line,
comment and format shortcuts are preference-driven already (``editor`` module);
the run, explain, transaction and result shortcuts of the SQL Editor are fixed
(F5, F9, Ctrl+B and the others shown in menus). A configurable set for the
remaining shortcuts depends on the shortcut-key rule for the provider menu
(``ui_standard.rst`` I4, report D3), which the owner has not decided. Recorded as
an open decision, not dropped.

Status, 2026-12-17: GRV-01 to GRV-04, GEO-01 to GEO-03, EDC-05 and EDC-06
implemented and Jest/pytest tested (see ``progress_reports/audit-2026-12-17/g3-viewers.md``
for counts); EDC-07 open. The PostgreSQL container used for live checks has no
PostGIS, so geometry decoding was checked on EWKB/WKT literals and a live text
round trip, not on a PostGIS column.

Open details and required follow-up
-----------------------------------

* Exact TiB control placement, icons and final menu ordering require visual review.
* Exact native conversion invocation and transaction dialog options, prepare
  labels and engine-specific capabilities require implementation review.
* Review the remaining existing actions before changing them.

Implementation ledger and verification
--------------------------------------

Baseline for this ledger: commit ``74a6da838`` (2026-11-17). The sections after
it ("Working tree changes after the baseline" and the audit) were added later;
this file last changed on 2026-12-18 (commit ``1f1629444``). The surface sources
changed after that date (to 2026-12-27: key table, icons, drawer tab bar,
Generate SQL for the MySQL family), and this ledger was not updated for those
changes. Reconciled against the source on 2026-12-28 in the note after the list
below.

Implemented in that commit:

* ``RecordDataView.jsx`` supplies shared grid, mini-form, full-form and hybrid
  rendering to ``DataEditSurface.jsx`` and ``SqlEditorSurface.jsx``.
* ``RecordForm.jsx`` holds the existing adaptive record form, default layout
  and ordering helpers; ``RecordColumnOrderDialog.jsx`` shares the chooser.
* Surface controllers retain their separate session and transaction ownership.
* Data Viewer no longer exposes its Visual SQL action; Open in SQL Editor stays.
* SQL integration handles shared paging action names and read-only metadata;
  draft conversion preserves unset insert values and avoids staging unchanged
  values merely because their converted representation differs.

Recorded verification: 16 targeted JavaScript tests passed across Data Viewer,
SQL Editor and record editing. Tests include adaptive sizing, bookmarks,
keyboard navigation/page movement and focused help. The descriptor gate passed:
159 tests passed and 66 skipped. DDN refresh verified source revision
``a0a26c621cc1d52572701f73854d1c3cb6aeaa82``. Existing lint errors remain; the
recorded changed-file count decreased from 12 to 9 errors (two warnings remain).
This is not a clean full-project lint claim.

The explorer, global colour and language mechanisms were left intact. Earlier
fixture-browser preservation checks exercised existing focused help, dark scheme
and French selection, but did not qualify every palette, locale or translation.
Human presentation acceptance and Windows/macOS qualification are not complete
by virtue of the Linux/JavaScript checks. No new desktop binary was built for
this commit.

**Not established as complete by that commit:** independent arbitrary dual-area
content, the new Metadata/Information contract, type-default persistence and the
full precedence resolver, specialised editors/conversion workflow, custom start
transaction and the two prepare workflows, or final TiB/menu/icon approval.
Existing partial facilities must be audited against this document before being
marked complete. Update this ledger with evidence as each requirement lands.

Reconciliation of that list, 2026-12-28 (read from the source and the git log;
no test was run for this note, and nothing here is human or Windows/macOS
acceptance):

* Independent dual-area content (DN-07, DN-09): **present, tested in Jest**.
  ``SurfaceDisplayAreas.jsx`` is used by both surfaces; ``DataEditSurface.spec.jsx``
  ("Second Display Area" menu item) and ``SqlEditorSurface.spec.jsx``
  (choosing Messages, Data or Off for each area) cover it. Visual acceptance open.
* Metadata/Information contract (DN-07): **present**. ``SurfaceInformation.jsx``
  and ``SurfaceMetadata.jsx`` are rendered by ``DataEditSurface.jsx``; the SQL
  Editor builds its Information SELECT through the host. Native-SQL limits stay as
  recorded above.
* Type-default persistence (DN-15): **present** (``FieldTypeDefaultsDialog.jsx``,
  encrypted configuration database, ``ColumnDisplayPreferencesAndTemplates.spec.jsx``).
  The full precedence resolver (DN-16) is **still not established**: the
  specification asks for four levels (current explicit choice, saved layout
  setting, field-type default, application default), but
  ``resolveEffectiveColumnPrefs`` in ``dataEditSurfaceHelpers.js`` documents and
  applies three, with no separate "current explicit field choice" level.
* Specialised editors and conversion (DN-17, DN-18): **partly built**. Inline JSON
  editing with validation and a saved Markdown mode exist in ``RecordForm.jsx``;
  UUID conversion is built for the engines listed above. No JSON tree view and no
  further specialised editors are in the source, and forward/reverse function
  pairs beyond UUID are not.
* Custom Start Transaction and the two prepare workflows (DN-21): **present** for
  the engines listed in the ledger text above, exercised by host tests in
  ``tools/tests/test_sql_surface_host.py`` (``start_transaction``,
  ``prepare_statement``); end-to-end UI checks and the open wording decision for
  transaction preparation remain.
* Final TiB, menu and icon approval: **still open**. Controls have changed since
  (2026-12-25 to 2026-12-27 key table and icon commits), and the visual
  specification lists controls that are not on either bar (see
  ``docs/DATA_ENGINE_MANAGER.md`` section 6.5, "Specification controls not built").

Working tree changes after the baseline
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* DN-07 and DN-09: both surfaces can stack distinct content using the shared
  display-area component. SQL Editor saves pane choices, result filters and
  sorting with a named query. Saved result adjustments apply when the matching
  statement runs again. Both stacked areas can display the same data in
  different presentations. Data Viewer uses the TiB presentation for the
  upper area and offers a lower-area override. SQL Editor offers overrides for
  both areas. The selected result, current row and draft remain surface-owned.
* DN-07: Information exposes reorderable catalog columns and clipboard export.
  SQL Editor can inspect catalog-matched references from a parsed result through
  the existing resource inspection service. Query Information generates a
  SELECT over the selected result with the current grid filters and sorting.
  Saving it keeps the original result's parameter defaults and presentation.
* DN-15 and DN-16: both surfaces use the same user-specific object-layout store
  for identified results and the same user-specific field-type defaults.
  Result identity still depends on the SQL host's supported catalog matching.
* DN-17: record forms offer inline JSON editing with validation at staging and
  a saved per-field multiline Markdown mode.
* DN-19: both surfaces put the bookmark action between Previous Record and Next
  Record in the main navigation group and menu.
* Saved Quick Queries can be pinned to the User Dashboard. Each shortcut opens
  the saved item through its original registered database connection. Query
  text and parameter values stay in the server-side saved query store. Pinning
  is a browser preference for the current user.
* DN-21: SQL Editor exposes native Firebird Start Transaction options and
  Prepare Statement. The prepare operation uses the provider's prepare-only
  path and returns native input/output descriptors and plan text. Both operations
  require explicit provider receipts. The prepare path can start an implicit
  transaction on an idle attachment, as recorded in its native receipt.
* DN-21: Firebird Prepare Transaction invokes the native prepare operation on
  the active retained transaction. Once preparation is confirmed or its outcome
  is uncertain, the provider restricts the attachment to observation and explicit
  resolution. A failed commit, rollback or close keeps the surface open.
* DN-18: Firebird exposes UUID conversion for OCTETS fields. Users explicitly
  opt in per field and can save the choice with the layout. The provider uses
  bound parameters with UUID_TO_CHAR and CHAR_TO_UUID on a separate attachment.
  Conversion failure leaves the row draft and original value intact. Both
  directions passed a native embedded Firebird 3.0 round trip.
* Still open: native preparation and conversion support where additional
  providers expose relevant capabilities, host-only adjustments that have no
  native SQL representation, and six-engine live surface and visual acceptance.

The live surface smoke test exercised Browse Data, filter and layout save,
and read-only SQL result retrieval on SQLite 3.53.0, DuckDB 1.5.2,
MySQL 9.7.0, MariaDB 12.2.2 and Firebird 5.0.4 in network and embedded
modes. Both Firebird modes also passed native transaction start, statement
description, prepare/commit and UUID conversion through the surface APIs.
DuckDB's streamed result pages are retained when the terminal frame
contains no rows. PostgreSQL 18.3 passed a live provider-tree Data Viewer
check with multiple native cursor pages, an intentional buffer cap, filtering
and layout save, and a native SQL Editor query. Its cursor resolves a catalog
relation by OID on the retained session and expires at the transaction boundary,
completion or explicit cancellation. For a PostgreSQL base table with a
primary key, Data Viewer can stage native modifications on the retained
session. Each update or delete checks an opaque, session-owned identity
with the primary key and row version. A stale row aborts the entire batch.
The SQL Editor uses the same native row path for a single schema-qualified
SELECT * on an identified table. It restores the same object layout and
refreshes row identities after a commit. Other queries and relations without
qualifying identities remain read-only. The live PostgreSQL check verified
insert, update, delete, a shared SQL Editor layout and edit, and refusal of a
stale edit after a separate session changed the row. Visual acceptance
remains open.

Functional audit of the desktop test build
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The build snapshot passed 22 targeted UI tests and 401 host and provider tests,
plus 25 subtests. The desktop smoke check confirmed startup and the Data
Explorer. The live checks above exercised selected workflows through the
surface APIs. Individual actions still need end-to-end UI checks.

The audit found these functional gaps before placement review:

* SQL Editor Cancel targets the active workspace execution occurrence. The
  final outcome comes from the provider poll, and a cancellation request
  prevents further script statements from being submitted. PostgreSQL also
  sends native cancellation to an active SQL Editor editable-row read,
  drops the interrupted row identity snapshot and skips ordinary SQL
  fallback. Roll back if PostgreSQL reports a failed manual transaction.
  Firebird network and embedded SQL Editor reads use the native attachment
  interrupt. Cancellation invalidates row identities for the interrupted
  session, without committing or rolling back the transaction.
  SQLite interrupts the retained connection and restores any pre-existing
  progress handler. Its cancelled read discards the row identities and
  preserves pending manual transaction changes.
  DuckDB interrupts the retained connection while it owns the editable-row
  read. The editor discards the interrupted row identities and skips SQL
  fallback. Roll back before continuing if DuckDB reports a failed transaction.
  MySQL and MariaDB cancel an active editable-row read using the connection's
  registered native identity. The cancelled read drops its row identities
  without committing or rolling back the transaction.
* Resolved after the test build: Firebird execution now forwards the selected
  client dialect for every statement. Dialects 1 and 2 use the ordinary native
  query path because the editable row reader has no client dialect option.
* Format SQL uses the retained session's native dialect for PostgreSQL,
  MySQL, MariaDB, SQLite and DuckDB and the Firebird token-preserving formatter
  for Firebird. It replaces the editor text only after native validation
  confirms the formatted source. It preserves Firebird client directives and
  refuses to rewrite whole MySQL or MariaDB scripts with DELIMITER. MariaDB's
  native validation observes the original session and can refresh its diagnostics.
* Information generates a native SELECT for supported result adjustments,
  preserving duplicate output labels by position and retaining the original
  parameter defaults when saved. The database applies its own collation and
  conversions, and evaluates the complete source query. Information flags a
  truncated grid buffer and explains when it cannot translate an adjustment.
  Unsupported cases include non-SELECT results, locking statements, staged
  row edits, some complex types, host numeric ordering of text, and wrapping
  a Firebird query run in dialect 1 or 2.
* MySQL SQL Editor runs accept authored ``:name`` markers and native
  ``%(name)s`` markers. Parameter detection uses the retained session's
  SQL mode and ignores markers inside quoted text, identifiers and ordinary
  comments. Repeated names use the same value. Information keeps the
  authored markers and their defaults when the effective query is saved.
* MySQL SQL Editor scripts consume positional ``?`` and ``%s`` values
  in statement order. The editor checks the total count before submitting
  the first statement. Each result retains the defaults for its own
  statement so its effective query can be replayed independently.
* SQL Editor Start Transaction offers native isolation and access settings
  for PostgreSQL, MySQL and MariaDB, and deferred, immediate and exclusive
  modes for SQLite. It verifies that a new transaction was started on the
  retained connection. Firebird retains its access, isolation and wait
  controls. DuckDB's retained-session driver manages transaction initiation
  and exposes no additional start options.
* PostgreSQL Prepare Statement uses native Parse/Describe. DuckDB uses
  native PREPARE and releases the temporary prepared statement before
  returning. It flags parameter types and result labels the native catalog
  did not supply. Neither operation executes the selected statement.
* Both record surfaces offer opt-in UUID conversion for PostgreSQL BYTEA,
  SQLite and DuckDB BLOB, and declared 16-byte MySQL and MariaDB binary
  columns. Each provider validates that the stored value contains exactly
  16 bytes and uses a separate connection for conversion. Firebird retains
  its existing UUID pair.
* MySQL and MariaDB Prepare Statement use COM_STMT_PREPARE on the retained
  session, including its temporary tables and SQL mode. The patched C
  connectors expose result column names, type codes, flags, character set,
  lengths and decimal counts. They report native parameter slots, while
  the dialog marks parameter types unavailable because both C libraries
  omit them. MySQL's pure connector continues to expose the parameter
  metadata it receives from the server. Older unpatched C connectors use
  their existing incomplete receipts. Explicit MariaDB preparation
  refreshes session diagnostics. Both providers release the native
  statement without executing it.
* SQLite Prepare Statement uses the native configuration bridge on the
  retained connection. It reports result names, types declared by SQLite,
  and parameter slots, then finalizes without stepping the statement.
  SQLite supplies no declared type for parameters or computed result columns.
  The connection's authorizer stays in force and prepare-time PRAGMA effects
  are suppressed. Without the native bridge, the EXPLAIN compilation path
  can verify unparameterized SQL and reports metadata as incomplete.
* PostgreSQL Prepare Transaction requires an active transaction and checks
  the instance's ``max_prepared_transactions`` setting before preparing.
  SQL Editor applies Auto-Commit to its retained PostgreSQL connection.
  Turning it off lets ordinary statements open a native transaction.
  Start Transaction can set its isolation and access before a statement
  starts one. Changing Auto-Commit requires an idle connection and no
  staged edits. With Auto-Commit on, PostgreSQL handles statement
  boundaries, including explicit transaction blocks. The status line
  shows the generated transaction ID after preparation. Commit
  and Rollback resolve that ID with native prepared-transaction commands.
  A lost outcome keeps the ID visible and blocks retry from that session.
  After a connection loss or application restart, use Recover Prepared
  Transaction in the Query menu. It lists up to 200 ScratchBird Studio prepared
  transactions visible to the current role in the selected database.
  The selected ID is verified again on a dedicated connection before
  native Commit or Rollback.
* MySQL and MariaDB Start Transaction offer Start XA Transaction as a separate choice.
  Start XA before issuing SQL against a transactional table. Prepare
  Transaction ends and prepares the branch. Commit and Rollback resolve
  that branch. Commit before Prepare uses native one-phase resolution.
  Managed XA uses editor SQL for writes. Grid row staging is unavailable
  during the branch. The status line displays the generated XA identifier.
  Detached prepared branches use the existing server-level XA inspection
  and resolution workflows.
* The Data Viewer and SQL Editor refresh their TiB, menus and visible surface
  labels when the interface language changes. The bundled catalogs cover the
  principal surface controls, shared TiB action hints, segmented-control
  tooltips, and the SQL Editor transaction, parameter-binding, Save and
  Quick Queries, fetch limits and connection details dialogs in all supported
  locales. Some secondary controls still fall back to English.
* Shareable layout templates are managed in Data Viewer and SQL Editor and can
  be saved or applied in both surfaces. Applying a template changes the current
  result presentation. Use the existing save commands or the Column Display
  Settings dialog to keep the applied layout for an object or named query.
* DN-15 and DN-16: ``ColumnDisplaySettingsDialog.jsx``, ``RecordDataView.jsx``,
  ``RecordForm.jsx``, and ``UnifiedDataGrid.jsx`` expose per-column font
  (family and size), text and cell background colour, horizontal and vertical
  alignment, text wrap mode, maximum displayed lines in wrap, minimum width and
  maximum width (enforced across rendering, auto-fit and column drag-resize).
  Object display layouts, shareable templates, field-type defaults, user
  preferences, connection parameters and query/server metrics and history are
  persisted in the AES-256-GCM encrypted ``UserConfigurationDatabase`` backed
  by FirebirdSQL 5.0.4 Embedded (``user_configuration.fdb``), unlocked on both
  the Electron splash screen and web sign-in form with ``User name``,
  ``User password`` and ``Database key``.

Resume and acceptance checklist
-------------------------------

See :doc:`data_navigator_outstanding_work` for the current handoff checklist.

On resuming work, read this document, inspect the current source and ledger, and
continue outstanding requirements without treating the mockups as implemented.
Preserve uncommitted files. Refresh DDN before build/commit-validation tests as
required by ``AGENTS.md``. Keep disposable files in the designated work area.

Live acceptance for these two surfaces covers PostgreSQL, MySQL, MariaDB,
Firebird (network and embedded), SQLite and DuckDB. Verify shared workflows
on all six engines. Verify each native operation on the engines and versions
that expose it, and verify its control is unavailable on the others.

For each completed requirement, record its DN identifier, shared component and
backend hooks, capability/read-only behaviour, focused regression evidence and
remaining human/platform acceptance. Exercise both surfaces and all applicable
presentations, including narrow/wide work areas, draft guards, focus help,
colour/typography and language preservation. A menu entry or fixture screenshot
alone does not prove a native operation works.

Project-contained review assets
-------------------------------

The historical fixture review gallery and all images it uses are included in
``design_assets/data_navigator/`` alongside these documentation sources. Open
`the review gallery <design_assets/data_navigator/index.html>`_ or read
`its asset notes <design_assets/data_navigator/README.md>`_. The local
``assets.json`` records project-relative filenames and SHA-256 hashes.

Captures describe the pre-implementation source revision stated in the asset
notes. Current/proposed captions refer to that historical snapshot; proposals
are not blanket approval. This specification and its implementation ledger take
precedence over historical review findings. No external planning files, image
galleries or icon maps are dependencies. Future required assets must also be
included in the project and referenced by project-relative paths.
