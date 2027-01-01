.. _ui_standard:

***********************************************************
ScratchBird Studio UI naming, interface and coding standard
***********************************************************

*Owner direction, 2026-12-15. Status: first issue. It consolidates what
``ui_unified_design.rst`` and ``compact_forms.rst`` already decide, adds the
rulings below, and says for every rule whether a check enforces it today.
Where it disagrees with those two documents, they are to be amended to match;
until then the earlier text stands. The analysis behind it is
``docs/UI_NORMALIZATION_REPORT.md``.*

Owner rulings (2026-12-15)
**************************

1. The provider tree is the one interface for every engine, PostgreSQL
   included. It becomes the default for PostgreSQL once it does everything the
   inherited interface does (the removal gate below), not before.
2. When the provider tree does everything the inherited interface does, the
   inherited interface is removed. Nothing is kept as a second implementation.
3. There is one naming, interface and coding standard (this document). An
   engine differs from another only where the engine itself differs, and the
   difference is declared in its descriptors, not coded into a shared surface.

Removal gate for the inherited PostgreSQL interface
***************************************************

The inherited tree, its menus, its Query Tool and its node dialogs are removed
in one revertible commit, with a dated note, when all of these hold and each
has recorded evidence:

G-1  Every inherited node type is classified in
     ``tools/tests/test_postgresql_provider_tree_parity_matrix.py`` and every
     mapped kind has an editor, with its recorded ``gaps`` either fixed or
     owner-accepted one by one. **Met 2026-12-25** (owner decision, in chat).
     *Evidence (2026-12-24):* every mapped kind opens a family editor
     (clicked through for every kind the fixture produces; G-5). Of the 30
     recorded PostgreSQL form gaps, the owner accepted 19 one by one (register:
     ``progress_reports/audit-2026-12-17/g1-gap-register.md``); the MAINTAIN
     version gate, clear-when-hidden and fields-by-kind gaps are fixed (the
     last two through two new generic field properties, ``clear_when_hidden``
     and ``resource_kinds``). Owner decisions 2026-12-24: NULL ordering follows
     each engine's own standard (the index column's NULLs choice now defaults
     to "Engine default" and writes no clause), and date-time and colour
     controls are required (``datetime`` and ``color``, used by the role's
     expiry and the server's colours). All 30 recorded gaps are now fixed or
     owner-accepted. Checked in the rebuilt app on 2026-12-25 (PostgreSQL 18.7
     demo, provider tree): the server Properties dialog shows the two colour
     controls (picker follows a valid ``#336699``; ``red`` shows "Use a colour
     such as #1a73e8."), and the role editor's Account expires input produces
     ``ALTER ROLE ... WITH VALID UNTIL '2031-02-03 04:05:06'`` in Preview SQL;
     both drafts were discarded and the role is unchanged. The rebuilt bundle
     serves the popover layer above the dialog layer (2400 over 2100); a select
     opened inside a dialog was not looked at.
G-2  Every inherited menu action and tool entry point has a provider
     equivalent (including Count Rows, Truncate, Reset Statistics, Refresh,
     Scripts and the shortcut keys), checked by a test that lists the inherited
     actions. *Evidence (2026-12-15):*
     ``tools/tests/test_postgresql_inherited_actions_parity.py`` classifies
     every inherited menu action and has no open gap. The three server
     registration actions (Change password, Copy registration, Clear SSH tunnel
     password) are declared in the PostgreSQL ``tools.json`` and act on the
     registration behind the endpoint node; the foreign-table TRUNCATE and
     trigger toggles are provider operations (``foreign-table`` kind), valid on
     PostgreSQL 14+ with a wrapper that implements TRUNCATE. Round-tripped live on PostgreSQL 18.3
     (postgres_fdw loopback, 2026-12-16); still excluded from the 18.3 dialect
     contract (``UNQUALIFIED_TASKS``) until its proof run covers them.
     *Shortcut keys (2026-12-25):* the 57 inherited keys each have a recorded decision in
     ``ui_descriptors/keybindings.json`` (test ``test_keyboard_shortcut_parity.py``); the shell dispatches the
     application and tree keys (object tree focus, menus, tabs, palette, create, properties, drop, refresh, query,
     browse data, debug) from the selected node's own actions, with a stated reason where one does not apply. The
     SQL-editor and results-grid keys (explain, explain with execution, cancel, commit, rollback, open, save, execution
     options, clear, toggle case, apply, export, delete row, paste, filter, quick find) run the action the focused
     surface registered under the same command name, with the binding's stated reason when it is disabled. The
     debugger keys (start, stop, step into, step over, toggle and clear breakpoints, next panel, edit parameter values) run
     the commands the open debugger registers, from this table instead of the debugger's own preferences. The form-grid add row,
     the SQL-editor edit options and switch panel press the open form's grid Add button, open the Edit menu, and move
     focus between the editor panes. Search objects runs the
     Search Objects action the selected node declares (database, schema, table), and the tree toolbar button follows the
     same action instead of the inherited menu item, which opened an empty "Search Objects - undefined" tab on provider
     nodes.
     *G-2 is met (owner direction, 2026-12-26).* Browser evidence with real key presses now exists for the inherited
     keys (``progress_reports/audit-2026-12-17/g2-manual-key-checklist.md``, which also lists the defects the presses found
     and fixed: Search Objects, debugger keys and panels, Data Viewer filter keys, Ctrl+O). Users change keys in
     Settings > Keyboard Shortcuts (kept per user on the server); ribbon and menu labels come from the same table, so they follow a
     user's own keys, and every label and refusal is translated in the 14 non-English catalogs (unreviewed translations).
     Labels for keys nothing handles were removed. Recorded exceptions, none blocking: Ctrl+V into an editable result cell works once the browser allows clipboard access
     (checked 2026-12-26 with real presses; when the browser refuses, the paste now stops with a message instead of
     blanking the cell, covered by a unit test only); the
     menus and ribbon were checked with real presses on 2026-12-26 (SQL editor and Data Viewer, demo, SQLite): Alt+Shift+1, 2, 7, L and H open Edit, View, Window, Applications and Help; Alt+Shift+5 opens Data in the Data Viewer; Alt+Shift+O and 6 say the window has no such menu; Alt+Shift+V opens the Data Viewer, Alt+Shift+Q the SQL editor, Alt+Shift+I Quick Find, F8 Export and F9 runs the statement, and the labels read from the menus and the ribbon match the table. That pass found the Edit menu showing "Ready" for Redo (a Swedish translation of Ready is the word Redo, and the retranslation lookup mapped it back); fixed and seen fixed. Alt+Shift+4 (the Run key) opens the Query menu in the SQL editor, whose menu has that name (owner direction, 2026-12-26, checked with a real press; the menu holds only engine entries, Execute and Explain are in the ribbon). Not covered by a real press: Alt+Shift+3 and F, and the keys that change data in the Data Viewer (Commit, Rollback, Delete Row, Bookmark). Ctrl+C inside the SQL code
     editor was tried on 2026-12-26 with a real press: it copies the selected text and the grid's Ctrl+C binding does not take it. With nothing selected it used to replace the clipboard with an empty string (the inherited pgAdmin clipboard filter in ``ReactCodeMirror/components/Editor.jsx`` kept only the selection); on the owner's direction it now copies the line the cursor is on, as CodeMirror does by itself. Ctrl+C in a SQL result-grid cell that was clicked copies the cell (checked 2026-12-26 with real presses), and with a grid cell still selected while the code editor has focus and text selected in it, Ctrl+C copies the editor's text, or its current line when nothing is selected, and the grid binding does not take the key (real clicks and presses, 2026-12-26). Keys are stored per user on the server (the ``keybindings`` user preference,
     ``/cdeadmin/api/shell/preferences``, bounded and validated there), with a copy in the browser that works before the server answers; the
     server's copy wins, and keys made in a browser before this existed are uploaded once (checked in the browser on 2026-12-26: see the checklist).
     Settings >
     Keyboard Shortcuts now puts a key on any registered command (a filter narrows the 1,263 commands) and removes a
     table key without a replacement (checked 2026-12-26: a removed key does nothing with a real press, the default
     returns with Reset, and a user key opened About ScratchBird Studio; the filter boxes were checked with synthetic input
     events because typed text was not delivered); Ctrl+A, Shift+Space, Ctrl+Space, Ctrl+Shift+C, Esc and F2 (Edit Row) are fixed grid keys
     outside the table.
G-3  Every Query Tool capability is present in the Data Navigator SQL Editor or
     is recorded as dropped by the owner (Query History, Scratch Pad, Macros,
     Explain options, Notifications, Messages, Data Output, file open/save,
     cancel, commit and rollback). The first-cut diff is
     ``docs/QUERY_TOOL_FEATURE_DIFF.md`` (static; needs live verification).
     *Evidence (2026-12-19):* clicked through on the PostgreSQL 18.7 demo
     (provider tree, local dev app). Confirmed live: the editor opens and runs
     statements; Edit menu (Notifications, Macros, Scratch Pad, Ask AI, Toggle
     Case, Format SQL); Notifications end to end (listen, send, commit,
     receive); Explain Plan (after the fix below); the Graph panel for a line
     and a bar chart; the history drawer (opt-in, off by default). Defects
     found and fixed: the interface-locale list was loaded through a module
     requirejs cannot read (the renderer hung on typing); Explain Plan sent
     the bare statement and the host refused it (HTTP 400); the Graph panel
     drew nothing because the scene engine does not draw a plain chart
     document. Not yet checked live: Geometry (the demo image has no PostGIS),
     History with rows affected, Macros, Scratch Pad, Ask AI, and the Graph
     for stacked line, stacked bar and pie (checked host-side only). G-3 stays
     open until those are clicked through and the owner rules on the items
     listed in section 12 of the feature diff. Report:
     ``progress_reports/audit-2026-12-17/g3-surface.md``.
G-4  The tools (Backup, Restore, Import/Export, Maintenance, Grant Wizard,
     Search Objects, Schema Diff, Debugger, PSQL) run as operation dialogs or
     registered tools without a vendor binary, per the 2026-12-12 native
     replacement decision.
     *Evidence (2026-12-16):* Backup (databases, schemas, tables, the server
     and the global objects), Restore and Import/Export now run natively, as do
     Maintenance, Grant Wizard, Search Objects and Schema Diff. The server and
     global-object backups are the native cluster dump (roles with password
     hashes, memberships, role and database settings, tablespaces, CREATE
     DATABASE with owner, privileges and comment, then ``\connect`` and the
     native dump of each database); the native script runner replays it,
     ``\connect`` included. Not supported, and refused by name: choosing
     sections, ``--encoding``, ``--inserts``, no-publications,
     no-subscriptions, no-unlogged-table-data, no-toast-compression and
     no-table-access-method. Objects in a non-default tablespace are dumped
     without their tablespace (the native dump never selects one). The PSQL
     tool is a native terminal (``pg_native_psql.py``): statements and
     backslash commands run through psycopg and print the way psql prints
     them (aligned, unaligned, CSV and expanded layouts, command tags,
     notices, ``\\timing``, ``\\x``, ``\\pset``, variables, the ``\\d`` family,
     ``\\copy`` and ``\\watch``). Not supported, and said so when tried:
     ``\\!`` shell escapes, the pager, ``\\e`` editors, large objects,
     ``\\crosstabview`` and ``\\h`` help; local-file commands (``\\i``,
     ``\\o``, ``\\copy``) are refused unless a desktop session sets
     ``CDEADMIN_PSQL_LOCAL_FILES=1``. The tool no longer needs the psql program. The Debugger needs the ``pldbgapi`` extension on the server (an extension,
     not a client binary).
G-5  A click-through of every node kind on the provider tree, recorded per
     kind. Met 2026-12-24 for every kind the PostgreSQL 18.3 fixture
     produces (record: ``progress_reports/audit-2026-12-17/g5-click-through.md``);
     the debugger, Set breakpoint (indirect mode) and Search Objects were
     exercised in the browser too. Not exercised, because the fixture cannot
     produce them: a pgAgent job, replica nodes and a custom tablespace.
G-6  The PostgreSQL security descriptor is complete, so the legacy host no
     longer needs to refuse PostgreSQL registrations.
     Met 2026-12-22: the descriptor is ``complete`` and the Security manager,
     role membership and object Grant/Revoke dialogs were clicked through on
     the provider tree.
G-7  ``verify_all.sh`` passes with the inherited tree switched off.
     Met 2026-12-24 (run ``20261224T141556Z``: 25742 passed, 37 skipped, gates
     and jest exit 0, with ``CDEADMIN_PROVIDER_TREE_ONLY=1``).
     "Off" means ``CDEADMIN_PROVIDER_TREE_ONLY=1``: every preserved PostgreSQL
     registration is browsed through the provider tree whatever its per-server
     choice (2026-12-22). Run the suite with it set and record the result.

Until then the per-server opt-in stays and the inherited tree remains the
default; flipping the default is the same commit that closes G-1 to G-7.

Naming standard
***************

N1  **One word per function.** A function has one label on every engine. The
    label is chosen once, in the shared vocabulary, and engines reuse it.
    Fixed vocabulary today: Browse data, Edit, Drop, To Diagram, Dashboard,
    Edit dashboard, Search objects, Generate test data, Configure monitoring,
    Import data, Export data, Backup, Restore, Maintenance, Manage privileges.
    A new function proposes its label for the vocabulary before it ships.
N2  **Sentence case**, imperative verb first, no trailing full stop. A trailing
    ellipsis (``...``) means the action opens a dialog that needs more input.
    "Search objects", not "Search Objects"; "Generate test data", not
    "Generate PostgreSQL Test Data".
N3  **Labels name the action, never the engine.** No engine name in a menu
    label, tab title, dialog title or button. The engine is shown by where the
    node is, not by repeating it. A native keyword that matters goes in help
    text or in the dialog body ("Character set" with the keyword in help).
    *Enforced:* two lint counts may not grow (``tools/ui_lint_maximums.json``):
    ``engine_names_in_menu_labels`` (``tools.json`` labels and ``operations.json``
    titles; **0 since 2026-12-15**, from 65, so it can never rise again) and
    ``engine_names_in_ui_labels`` (every ``gettext('...')`` literal in UI code;
    431 on 2026-12-15, 389 after the shared surfaces were cleaned). The second
    count is blunt: it also counts sentences and messages, where naming the
    engine is accurate and allowed. What remains (2026-12-15) is, by kind:
    messages and help sentences (kept); the engine pickers and per-engine client
    directory preferences (the engine is the value, kept); native names used as
    identifiers such as ``sqlite3_blob_open`` (kept); and titles and buttons
    inside per-engine panels (``Dialogs/``, the ``*_admin`` workspaces,
    ``ProviderWorkspaceContent.jsx``, ``server.js``). Those panels are
    scheduled for removal under G-1 to G-7, so their labels are cleaned by
    deleting them, not by renaming. Dashboard document names (for example
    "Engine dashboard") are saved data, not labels, and are not renamed. Each
    cleaned label lowers the maximum in the same commit.
N4  **Menu categories** are exactly the fixed list in ``ui_unified_design.rst``
    Section 7 (Create, Open, Definition and lifecycle, Maintenance, Backup and
    restore, Replication and availability, Security, Diagnostics, Refresh).
    Names such as "Object workspace", "Generate SQL", "Object operations" and
    "Information" that shipped menus use today are either added to Section 7 by
    an owner decision or folded into the nine. *Not enforced yet*: open
    decision D4 in the report.
N5  **Tab names** come from the canonical list per object family (General,
    Columns, Constraints, Partitions, Options, Security, Statistics, SQL and
    the family's own). "Engine" is the holding tab for a native option that
    fits no canonical tab and is never a place to collect more than a screen of
    fields. A tab used by one engine and no family is proposed in the design's
    open decisions. *Partly enforced* by the descriptor validator.
N6  **Identifiers.** ``kind``, ``operation_id``, ``field_id`` and
    ``command_id`` are lower-case snake or dotted ids; the same concept uses
    the same id on every engine (``comment``, ``owner``, ``schema``,
    ``tablespace``). Form files are ``<family>.form.json`` named by family, not
    by engine. A user-visible string is never an id.
N7  **Surfaces and tabs in open panels.** A data tab is titled with the
    object's name, never its numeric id. A panel title is "<kind>: <name>".
    (The PostgreSQL data tab shows the OID today; defect in the report.)
N8  **Engine vocabulary in help only.** Engine-specific words ("TOAST", "ODS",
    "VDBE") appear where the user is configuring that native feature, with a
    plain-language label first.

Interface standard
******************

I1  **Two data surfaces, one chrome.** Browse data is the Data Viewer. SQL is
    the SQL Editor. Both come from the Data Navigator design
    (``data_navigator_surfaces.rst``) and look the same on every engine: same
    ribbon groups, same order, same drawers. An engine adds controls only
    through declared engine tools (I6), in a fixed slot.
I2  **Unsupported means absent, not disabled-by-default.** A control the engine
    cannot do is not drawn. A control the engine can do but cannot do right now
    is shown disabled with the reason on hover (not connected, version too
    old, permission missing, utility not installed).
I3  **Every feature the engine has is reachable.** Each native object kind,
    option and operation has a typed control or a grid, a place in a family
    tab or a menu, and a descriptor entry. A backend operation without a
    ``ui_descriptors`` entry is not counted as surfaced
    (``firebird_functional_completion.rst``). No raw JSON or free-text "native
    action" controls.
I4  **Menus.** One structure for every node on every engine: the quick actions
    at the top (Edit, Drop, Browse data, and the object's common quick actions),
    then the fixed categories (N4). Every action that has a shortcut shows it,
    and the same action has the same shortcut on every engine. A submenu with
    one item is flattened. Items an engine omits are not drawn.
I5  **Forms.** An object is opened from the one tree and edited in its family
    editor: the same tabs in the same order. Every mutating form has a SQL tab
    showing the provider plan, and Apply and Cancel in the same place. No kind
    pickers, operation pickers, in-panel trees or workspace tabs as a way to
    reach an object. Density and geometry follow ``compact_forms.rst``.
I6  **Engine tools.** A native capability that is more than a form (BLOB
    stream reader, spatial staging, PRAGMA tuning, EDS pool) is a tool opened
    from the Tools slot of the node's menu, declared in ``tools.json``, and
    built from shared controls. It is not a separate surface and not a new
    file under ``static/js/Dialogs/``.
I7  **Large categories are grouped.** A menu category over about twelve
    entries is grouped by object kind or function, or becomes a searchable
    operations list. (SQLite Maintenance has 185 entries today.)
I8  **Shared notices.** A notice appears only when it helps the user decide
    something. Developer-facing text such as "the editor is intentionally
    empty" is not shown on a working grid.
I9  **Design system only.** UI code imports from ``cdeadmin_ui`` primitives,
    not from ``@mui/*`` directly (lint: ``mui_imports_in_ui_code``). Colour,
    language and scheme switch without a restart; every user-facing string is
    translatable.
I10 **Wording of problems.** An error says what failed, on what object, and
    what the user can do. It never shows an internal exception name or an HTTP
    status alone (the Browse data crash showed "status code 502").

Coding standard
***************

C1  **Declarative first.** Forms, tree layout, operations, menu placement and
    capability live in ``web/pgadmin/cdeadmin/ui_descriptors/<engine>/``. No
    branches in ``relational_admin.py``, ``ProviderWorkspaceContent.jsx``,
    ``server.js``, ``navigator.py``, ``context_menu.py`` or any shared
    renderer. If a feature cannot be expressed in the descriptor, stop and
    record an open decision naming the missing field or behaviour.
C2  **No engine branches in UI code.** ``engine_id ===``, ``profile_id ===``
    and ``languageProfile ===`` are forbidden outside the descriptor loader and
    the provider backends. Behaviour differences are options declared by the
    descriptors that any engine can use. *Enforced by lint counts*
    (``engine_literal_branches_in_ui_code``, ``engine_prop_branches_in_ui_code``,
    ``engine_branches_in_context_menu``, ``security_ui_engine_branches``);
    each may only go down.
C3  **No new panels.** No new files under ``static/js/Dialogs/``. A form is an
    operation dialog or an editor tab; a tool is registered under Tools.
    *Enforced:* ``engine_panels_in_dialogs`` may only go down.
C4  **Ship the whole feature.** A provider operation lands with its
    ``operations.json`` entry, its form, and its family test, or it is
    recorded as unsurfaced in the engine's status page.
C5  **Delete as you migrate.** When an engine's descriptor for a family
    lands, the legacy branch, form or panel it replaces is removed in the same
    change. The same applies to the inherited PostgreSQL interface at the
    removal gate. Two implementations of one thing do not coexist.
C6  **Rows and cursors.** Provider code that receives a connection from the
    inherited driver must not assume tuple rows: that driver's cursors return
    dict rows and ignore a requested row factory. Use plain ``psycopg``
    cursors with an explicit row factory (finding G17).
C7  **Inherited-node bridge.** Code that reads tree ancestors uses
    ``getTreeNodeHierarchy`` and ``legacyNodeData``; provider folders are not
    ancestors (finding G17). Dialogs that branch on a node type receive the
    bridged node, never the raw provider item.
C8  **Tests are the evidence.** A defect fix lands with a test that fails
    without the fix. A UI change is complete when the descriptor validator, the
    lint rules and the family render tests pass, and the change summary reports
    the lint counts before and after. A test against a live server skips when
    the server is absent and is named as such.
C9  **Comments and files.** Comments say why, not what. Python follows the
    inherited ``coding_standards.rst`` for indentation and line length; new
    files carry the PostgreSQL Licence header. Third-party code needs its
    licence recorded before it is referenced.
C10 **Quality gate.** ``make ui-descriptors-check`` runs the descriptor
    validator and the lint counts; ``tools/ui_lint_maximums.json`` holds the
    ceilings. A ceiling is lowered in the same commit that removes the
    violations and is never raised.

Open items this standard does not yet settle
********************************************

* Section 7 category list versus shipped menu names (N4, report D4).
* The shared vocabulary in N1 needs an owner pass; it is seeded from the
  labels in use.
* The shortcut-key set for the provider menu (I4, report D3).
* The Query Tool feature diff (G-3, report D1).
* Which engine tools stay as tools and which dissolve into shared controls
  (I6, report D8).
