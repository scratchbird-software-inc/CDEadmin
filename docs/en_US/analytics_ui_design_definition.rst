BI module: UI/UX design definition (derived from the Data Navigator)
====================================================================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked that day: the form reference codes this page cites exist, and the source files and `cde_` table names it names exist in the repository. This page describes the first-pass BI that the Analytics module supersedes (`docs/ANALYTICS_MODULE.md`, AD-15: those surfaces are retired once the owner accepts the conversion report). The behaviour described was not re-run.*

Status
------

Draft for owner review, 2026-11-29. **Nothing here is approved.** It records how
the Data Navigator module is built and looks today, so the BI module can be
specified in the same language. It is the "b" step of the BI UI work; the donor
review (:doc:`analytics_ui_donor_review`), the BI specification
(:doc:`analytics_ui_specification`) and the mockups
(``design_assets/analytics/index.html``) build on it.

Sources, all in this repository: :doc:`data_navigator_surfaces` (DN-01 to DN-24),
:doc:`project_shell_behaviour`, :doc:`compact_forms`, :doc:`ui_unified_design`,
the shell and surface code under ``web/pgadmin/static/js/cdeadmin_ui/``
(``shell/``, ``surfaces/DataEditSurface.jsx``, ``surfaces/SqlEditorSurface.jsx``,
``icons/registry.js``) and the captures in ``design_assets/data_navigator/``.
Where a statement comes from a capture or the code rather than a specification,
the text says so.

The existing first-pass BI documents (:doc:`analytics_dashboard_ui`,
:doc:`analytics_query_builder_ui`, :doc:`analytics_saved_questions`, :doc:`analytics_dashboards`,
:doc:`analytics_alerts`, :doc:`analytics_embedding`, :doc:`analytics_models_view`,
:doc:`analytics_permissions`) were written before this definition. They are inputs to
the BI specification, not replaced by this file.

1. What "same interface design as the Data Navigator" means
------------------------------------------------------------

BI is a **module** like Data Navigator (DN-01). It does not bring its own shell,
chart-page layout, navigation bar or dialog style. It supplies:

* a left drawer (one module-wide navigator), a right drawer (context
  inspector), a status line, a main work area made of **surfaces**, menus, a
  tabbed-icon-bar (TiB) contribution and a module-instance tab;
* its actions, registered once in the ``t_actions`` registry, so that menus, TiB
  controls, context menus and buttons read one status (enabled, disabled,
  invisible);
* its forms and dialogs from the shared design system (``cdeadmin_ui``), driven
  by declarative descriptors, with no engine- or product-specific branches in
  shared UI code (``ui_unified_design.rst`` rules 3, 4, 9, 12).

Everything below the module level (shell frame, rounded islands, colour
tokens, dock, top menu, language and tone controls) is inherited unchanged.

2. The application frame (inherited)
------------------------------------

From ``project_shell_behaviour.rst`` and ``ProjectShellStyles.js``:

.. list-table::
   :header-rows: 1
   :widths: 14 40 46

   * - Area
     - Contents
     - Notes
   * - 1 Top menu
     - System icon (index 0); application menus merged by positional index;
       Applications (60), Window (70), Help (80); right-aligned language and
       tone controls (captures also show Settings).
     - Menus carry an unsigned integer ``index``; empty indices collapse. A
       focused module inserts its menus and removes them when it loses focus.
   * - 2 Side menu
     - A 52 px vertical dock: left-drawer toggle on top, ``data-navigator``
       first, authorised application launchers, settings gear at the bottom.
     - A stateless launcher: no running indicators. BI is one launcher.
   * - 3 Application area
     - ``3b`` tabbed-icon-bar island, ``3a`` optional left drawer, ``3e`` main
       work area, ``3c`` optional right drawer, ``3d`` status bar.
     - One docked instance fills the area with no tab strip; two or more show
       a tab strip. An instance can float in its own window (work area and
       status only) and re-dock.

Rules that matter to BI:

* Every sub-surface is a rounded **island**: 1 px border, 12 px radius, 6 px
  default gap on the recessed backdrop colour.
* Drawer widths persist per instance and are resettable in Application
  Settings. The left drawer toggle in Area 2 is disabled when the focused
  module has no left drawer.
* **Teardown before activate.** On a focus change the outgoing instance's menus
  and scoped actions are removed, its drawer state is saved, and only then does
  the incoming instance install its own. BI must leave no stale menu or TiB
  entry behind when focus moves to another module.
* Per-instance isolation: each BI instance keeps its own drawers, selection,
  status readouts and unsaved work.
* Everything respects per-area zoom (70 to 160 %), ``panel_gap`` (0 to 24 px),
  colour scheme, custom palettes, typography and language.

3. Module anatomy
-----------------

.. code:: text

   +------------------------------------------------------------------------+
   | Top menu: [icon] Module menus ... Applications Window Help   EN  Tone  |
   +----+-------------------------------------------------------------------+
   |    | [quick strip] [ instance tab ]                          [panel][x] |
   | D  |  Tab | Tab | Tab                       (TiB tab strip)             |
   | O  |  [ group ][ group ][ group ][ group ]  (TiB groups, labelled)     |
   | C  +--------------+------------------------------------+---------------+
   | K  | Left drawer  |   Main work area (surface)         | Right drawer  |
   |    | (navigator)  |   one or two stacked display areas | (inspector)   |
   |    |              |                                    |               |
   |    |              +------------------------------------+---------------+
   |    |              |   Status line (pills)                              |
   +----+--------------+----------------------------------------------------+

Roles (DN-01 to DN-03):

* **Module**: owns drawers, status line, menus, TiB, instance tab. Default name
  pattern "Data Navigator #"; BI follows it ("BI #").
* **Surface**: a task workspace inside the module. Selecting a surface installs
  its work-area content, TiB and menus; losing focus removes them.
* **Display area**: one or two (stacked, first above second) inside a surface.
  Moving focus between them does not change surface, menus or TiB ownership; the
  focused area supplies context.

4. Visual language
------------------------------------------------------------------------

Observed in ``ProjectShellStyles.js`` (light scheme values; the dark scheme has
its own set, and users can load custom palettes):

.. list-table::
   :header-rows: 1
   :widths: 30 24 46

   * - Token
     - Light value
     - Use
   * - ``--sr-backdrop-a``
     - ``#dce6f2``
     - recessed backdrop behind all islands
   * - ``--sr-island-bg`` / ``--sr-island-border``
     - ``#ffffff`` / ``#b8c7dc``
     - island surface and 1 px border
   * - ``--sr-island-drawer-bg``
     - ``#f8fafc``
     - drawer surface
   * - ``--sr-island-radius``
     - ``12px``
     - island corners
   * - ``--sr-control-radius``
     - ``7px``
     - buttons, inputs, pills
   * - ``--sr-nav-accent`` / soft
     - ``#0f62fe`` / 10 % tint
     - selection, active tab, primary action
   * - ``--sr-nav-active-bg`` / hover
     - ``#e8eef6`` / ``#f1f5f9``
     - selected and hovered rows
   * - ``--sr-danger``
     - ``#dc2626``
     - destructive and error
   * - ``--sr-focus-ring``
     - 3 px, 28 % accent
     - keyboard focus (always visible)
   * - ``--sr-font-ui`` / ``--sr-font-mono``
     - user selected
     - text and code; field-type font defaults apply to data cells

BI uses these tokens and the semantic scheme variables. Chart colour series are
**new** material (see the BI specification) and must be derived from the active
colour scheme so they survive scheme changes and dark mode; they never hard code
the light values above.

Icons: semantic keys resolved through ``icons/registry.js`` (the tabbed icon bar
uses the three-tone catalogue). Rule DN-24 applies unchanged: choose from the
registry; an icon not yet registered needs an approved, licensed addition
before it is referenced. Captions and hints come from i18n keys
``<action id>.text`` and ``<action id>.hint``.

5. Tabbed-icon-bar (TiB)
------------------------

Structure (``project_shell_behaviour.rst`` §1, captures):

* ``3b1`` quick-access strip: New, Save, Undo, Redo.
* ``3b2`` tab strip; ``3b3`` the active folder tab, visually open into the body;
  ``3b4`` the ``[x]`` close for the active module.
* Body: **groups**, each a row of controls with a small caption under the group
  (for example "Navigate", "Record", "Transaction", "Clipboard", "Fetch & Sort").
  Groups are separated by thin dividers.
* The TiB reflects the focused module instance, docked or floating, and is
  optional (Settings, Window > Toolbars). The User Dashboard has none.

Control kinds seen in the Data Navigator:

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Control
     - Behaviour
   * - Large icon + label
     - Primary action of a group (Edit, Commit, Copy, Refresh).
   * - Small icon button
     - Secondary actions stacked two or three high beside a large one; a tooltip
       names it.
   * - Segmented icon strip
     - Mutually exclusive choice (workspace panel; data presentation). The
       selected segment uses the accent fill.
   * - Split button / dropdown
     - Default action plus a caret menu (Copy as TSV/CSV/JSON/SQL, export
       formats, statement terminator choices).
   * - Toggle
     - A state the user switches (autocommit, edit mode).
   * - Counter badge
     - A small count on an icon (messages).

Existing tab and group inventory (code, 2026-11-29):

* **Data Viewer**: Data (Workspace & Panels, Data Presentation, Navigate,
  Record, Transaction, Clipboard, Fetch & Sort); Format & Layout (Display Areas,
  Alignment, and sizing/wrap groups); Transfer & SQL.
* **SQL Editor**: Query (Workspace & Panels, Execute, Transaction, Navigate,
  Edit Rows, Snippets & Saved); Format & Layout (Display Areas, Data
  Presentation, SQL & Values, Builder & Session); Export & Files (SQL & Snippets,
  Result Export).

Rules inherited for BI:

* Three to four tabs per surface, ordered by task flow; the first tab is the
  one the user lives in.
* A control is either enabled, disabled or invisible according to
  ``t_actions``. Disabled controls show the reason on hover (no connection,
  permission, version, no selection). A group whose controls are all invisible
  collapses.
* An action that opens a dialog ends with an ellipsis in menus; a control that
  acts at once does not.
* The same action has the same icon, caption and semantics in the TiB, the menu
  and the context menu.

6. Menus
--------

* The module installs its menus by ``index`` and merges into Applications (60),
  Window (70) and Help (80) where it has items; it adds its own top-level menus
  below index 60. Data Navigator contributes **Data, Edit, View**; BI proposes
  its own set (specification section).
* Item card: leading icon, localised title, secondary description, shortcut,
  checkmark for toggles.
* Fixed category order for object menus (``ui_unified_design.rst``): Create,
  Open, Definition and lifecycle, Maintenance, Backup and restore, Replication,
  Security, Diagnostics, Refresh. A module omits a category it has nothing for
  and never invents one. Labels name the action, never the engine or product.
  A single-item submenu is flattened.
* Context menus (right-click on a tree node, a grid header, a card) draw from the
  same registry and categories.

7. Left drawer: the navigator
-----------------------------

The Data Navigator's drawer is the **Data Explorer** tree: header with a
collapse button, breadcrumb line ("Connectors > Firebird > localhost"), then
the tree with curved branch joins, continuation lines, circular expand and
collapse controls, selected-node highlight and active-branch trace (DN-13;
``FileTreeItem`` and ``TreeBranchGuides``; do not substitute a simpler tree).

BI's drawer is the same component showing BI content: a tree of collections,
dashboards, questions, models and data sources (specification section). Lazy
loading, virtualised long groups, keyboard navigation, context menus and the
breadcrumb are inherited.

8. Right drawer: the inspector
------------------------------

Contents depend on the selected object or current activity: properties,
dependencies, statistics, help, or a specialised control panel. It shows the
Properties inspector (``ObjectPropertiesInspector``) for the selected object and
is toggled, and its view chosen, from the TiB or menus. Width persists.

9. Main work area: surfaces and display areas
----------------------------------------------

Content, presentation and placement are independent choices (DN-07 to DN-09):

* **What to show** (content): for data, SQL, visual designer, data, metrics,
  metadata, information.
* **How to show it** (presentation): grid, mini-form, full-form, hybrid. Applied
  only where the content supports it.
* **Where to show it** (placement): single area, or two stacked areas, each with
  its own content and presentation.

BI reuses this model with BI content (for example: Chart, Table, Query,
Filters, Metadata) and the same presentation rules where tabular data appears,
plus chart presentations that are new. A content choice must not silently
change presentation or placement.

Shared data components (grid with record gutter, bookmark and staging markers,
pinned and resizable columns, header chooser, sort and filter indicators,
adaptive record forms) are reused for every tabular result in BI. Adaptive form
placement (width from data and type, wrap against available width, aligned grid
positions, reflow on resize) is preserved; no equal-width stretching.

10. Dialogs and forms
---------------------

From captures and ``compact_forms.rst``:

* A modal over a blurred, dimmed workbench. Title at the top left, a close
  ``x`` at the top right, body, then a footer with **Cancel** (secondary) and
  one primary action on the right. The primary action names what happens
  ("Apply & Reload", "Save"), not "OK".
* Labels sit above fields (compact forms keep a label to the left of a field only
  on single-line toolbars). Single choices use selects or short radio groups;
  multiple choices use checkboxes or multi-selects; repeated navigation choices
  use selects, not walls of buttons. Action buttons are content-sized and never
  stretch.
* Labels and errors wrap; focus is always visible; enlarged text never clips;
  scrollbars appear when content exceeds the viewport.
* Help text appears directly below the **focused** field and disappears when
  focus leaves; no empty help block is reserved. New settings need
  localisable descriptive help (DN-12).
* No raw JSON controls and no free-text "native action" boxes. Structured
  controls: text, number, select, checkbox, grid, key/value, code (code only for
  text the user authors as SQL or an expression).
* Every mutating dialog has a **SQL** (or native command) tab showing exactly
  what will run, read only. For BI, "what will run" is the generated query or
  the change plan reviewed through native-operation review.
* Typed-name confirmation for destructive actions; destructive and
  not-reversible effects are stated before confirmation.
* Wording follows the thing, not its provenance. Each form has a stable
  reference number (``SR-F-nnnnnn``).
* Unsaved work: navigation, presentation and focus changes never silently
  commit, roll back or discard. Close guards name what would be lost.

11. Status line
---------------

A row of rounded pills at the bottom of the main island. The Data Viewer shows,
left to right: connection and object ("Firebird 5.0 on localhost / db · TABLE"),
editability ("Editable (PK)"), position ("Row 1/6 · Page 1/1 · Limit 1000"),
sort, fetch and total timing, staged count and autocommit, current row, and an
alert pill that opens the log. Rules for BI:

* Pills describe state and activity of the focused instance; they are not
  buttons except the alert pill.
* A long-running operation shows progress here and is cancellable from its
  surface.
* Each pill has a hover explanation. Truncation is flagged, never hidden.

12. Behavioural rules to carry over
------------------------------------

#. **Capability governs availability.** A control the connected engine, version
   or permission does not support is absent, or disabled with the reason;
   nothing is emulated and nothing falsely advertised (DN-22).
#. **Honest data.** Truncated buffers, sampled data, cached results and
   unknown outcomes are stated. A cached result shows its age.
#. **Read only by default.** Display surfaces are display only. Layout and
   binding edits belong to a separate designer opened from an authorised menu
   item (``AGENTS.md``, dashboard viewer separation).
#. **Preferences are per user; templates are shared.** Layouts, field-type
   defaults and view settings follow the precedence: current explicit choice,
   saved object setting, field-type default, application default, property by
   property (DN-15, DN-16).
#. **Saved item = query + layout.** A named saved item holds its query and its
   display preferences together and can be pinned to the user's home
   dashboard (2026-11-18 decisions).
#. **Multi-object queries are read only.**
#. **Sessions stay in their owners.** Presentation sharing never merges
   database sessions, transactions, drafts or result identity.
#. **Keyboard.** Every TiB and menu action has the same keyboard path; the grid
   and forms keep their existing keyboard movement.
#. **Accessibility and localisation.** ``aria-label`` on icon buttons; all
   strings through i18n; database identifiers, stored values and stored
   comments are never translated.
#. **Design system only.** ``cdeadmin_ui`` components; no direct ``@mui/*``
   imports in module code; no new files under ``static/js/Dialogs/``.

13. What BI reuses and what is new
-----------------------------------

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Reused as is
     - Shell, dock, islands, top menu, TiB, drawers, status line, dialog
       frame, form renderer and adaptive placement, grid and record forms,
       Data Explorer tree, properties inspector, SQL editor and visual SQL
       designer, export dialog, layout templates, field-type defaults,
       connection pickers, i18n, colour schemes, saved queries and snippets.
   * - New for BI
     - Chart canvas and chart presentations with their settings panels;
       dashboard canvas (grid layout, cards, tabs, filters, cross-filtering);
       collection model and its permissions; model/metric/segment editors;
       schedules, alerts and subscriptions; embedding and publishing controls;
       import wizards for donor-format bundles; BI-specific status pills.

Anything new is built from the shared primitives (``cdeadmin_ui``), is
registered in ``t_actions``, and gets descriptor-driven forms; nothing new may
bring its own theme, dialog chrome or navigation.
