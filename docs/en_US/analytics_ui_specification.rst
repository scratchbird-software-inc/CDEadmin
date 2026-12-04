BI module: screens, menus, tabbed icon bars and functions (specification)
========================================================================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked that day: the form reference codes this page cites exist, and the source files and `cde_` table names it names exist in the repository. This page describes the first-pass BI that the Analytics module supersedes (`docs/ANALYTICS_MODULE.md`, AD-15: those surfaces are retired once the owner accepts the conversion report). The behaviour described was not re-run.*

Status
------

**Superseded in structure, 2026-12-02, by** ``docs/ANALYTICS_MODULE.md`` **(the single Analytics module).** Its seven surfaces,
menus and tabs are replaced by that document's sections 4 and 9. This document stays normative for the *identifiers*: donor function
IDs A01 to J14, form IDs FM01 to FM54, permission keys, Data Navigator IDs and the owner answers D1 to D12; the traceability counts
in section 13 are regenerated from the new specification.

Draft for owner review, 2026-11-29. **Nothing here is approved.** This is the "d" step
of the BI UI work. It specifies the BI module's menus, tabbed icon bar (TiB) tabs and groups,
drawers, sections, icons and functions, written in the vocabulary of
:doc:`analytics_ui_design_definition` (the Data Navigator definition) and traced to the normalised donor
functions and forms in :doc:`analytics_ui_donor_review`. Mockups of the main screens are in
``design_assets/analytics/index.html``.

It applies the recorded owner decisions for BI (``AGENTS.md``, 2026-11-08 and 2026-11-10): questions
and dashboards are DDN designs kept in the local Firebird design store (``designs.fdb``) and Git with directed save points and the statuses
Draft, In-progress, In-review and Accepted; accepting makes a version active but switches on no outward
effect; one structured query model is shared with the visual SQL builder; no write-back in the first
release; the optional AI mode only drafts; the dashboard server is a display-only viewer mode; importers
for Superset then Metabase bundles produce Drafts with a loss report. Existing BI backend and the first-pass
UI (:doc:`analytics_dashboard_ui`, :doc:`analytics_query_builder_ui`) are reused where they fit and replaced where this
specification differs.

Identifiers like ``E07``, ``G09`` and ``FM29`` point to rows in :doc:`analytics_ui_donor_review`; ``DN-nn`` points to
:doc:`data_navigator_surfaces`.

1. Module identity
------------------

* **Name** BI. Module id ``cdeadmin.bi`` (existing). Instance tab name "BI #".
* **Launcher** one icon in the Area 2 dock, below ``data-navigator`` (registry ``tool.bi``). The launcher opens a new
  instance on the **Library** surface. Opening an item from anywhere (a Data Navigator context menu, the User
  Dashboard hot button, a link) opens a BI instance on the right surface for that item.
* **Application id for actions** ``bi`` for the library, question, viewer, model, delivery and monitor surfaces;
  ``bi-designer`` for the Dashboard Designer (the project action registry already names ``bi-designer`` as an
  application). Both belong to one module and share drawers and the item library; the designer is a distinct
  surface so that viewer menus and TiB never offer edits (owner rule: viewers are display only, layout and
  binding edits are in the designer).
* **Settings target** BI Application Settings (Area 2 gear): default window, density, default chart colour
  scheme, filter behaviour (FM52), caching (FM51), delivery defaults, left and right drawer widths reset.
* **Permissions** every action has a ``t_actions`` status resolved from the signed-in user's authorization:
  ``bi.view``, ``bi.question.create``, ``bi.question.native`` (SQL), ``bi.dashboard.design``, ``bi.model.edit``,
  ``bi.item.accept``, ``bi.deliver.manage``, ``bi.publish.manage``, ``bi.admin``. A missing permission makes
  the control disabled with its reason, or invisible when nothing in the group is allowed.

2. Surfaces
-----------

.. list-table::
   :header-rows: 1
   :widths: 18 52 30

   * - Surface
     - Purpose
     - Opens from
   * - Library
     - Find, organise and open BI items: collections, questions, dashboards, models, metrics. The landing surface of the module.
     - Launcher, Window menu
   * - Question
     - Build, run, explore and save one question: a query shown as a chart or a table. Replaces the first-pass "BI questions" tool.
     - Library, links, "Open in..." from a card
   * - Dashboard Viewer
     - Display a dashboard: filter bar, tabs, cards, refresh. Display only: no layout or binding edits.
     - Library, links, User Dashboard hot button
   * - Dashboard Designer
     - Design a dashboard on the shared DDN designer libraries: cards, tabs, filters, mappings, interaction. Opened only from an authorised menu item.
     - Viewer "Edit dashboard" (authorised), Library "Edit"
   * - Model
     - Define a reusable source: a table, view or query with curated fields, metrics and saved filters. One concept for the donors' dataset and model.
     - Library, Question "Edit model"
   * - Delivery
     - Manage alerts, subscriptions and publications and review their run logs. Every outward effect is a separate, reviewed switch.
     - Share menu, Library item menu
   * - BI Monitor
     - See what is slow, failing or stale: question runs, cache, refresh jobs. Read only except clearing the cache.
     - Applications > BI Settings, Window menu

Focus rule (DN-02): selecting a surface installs its menus and TiB and removes those of the surface it replaces.
No surface leaves an action behind.

3. Left drawer: the BI Navigator
--------------------------------

The Data Navigator's tree component, with BI content. Header "BI Navigator" with a collapse button, a
breadcrumb line ("Shared > Sales > Q4"), a search box, then the groups below. Curved branch guides, circular
expand and collapse controls, selected-node highlight and active-branch trace are inherited (DN-13). Items
carry a small status mark (Draft, Accepted, Certified, Suspect).

.. list-table::
   :header-rows: 1
   :widths: 18 62 20

   * - Group
     - Contents
     - Group icon
   * - Favourites
     - bookmarked items, reorderable
     - ``bookmark``
   * - Recent
     - last viewed, edited, created
     - ``history``
   * - Collections
     - Shared root (Our analytics) with nested collections; Personal; Official marker
     - ``object.folder``
   * - Models
     - models and their metrics and segments
     - ``object.semantic_model``
   * - Metrics
     - saved aggregations by model
     - ``object.measure``
   * - Data Sources
     - registered connectors from Data Sources, expandable to tables (the Data Explorer tree)
     - ``object.database``
   * - Trash
     - archived items, restore and delete
     - ``record_delete``

Node kinds and icons come from the registry (``object.folder``, ``object.semantic_model``, ``object.measure``,
``object.database``, ``object.table``); question, dashboard and metric nodes use the same family with
status marks, and any new node icon follows section 9.

Context menu for any item follows the fixed category order (create, open, definition and lifecycle,
diagnostics, refresh): Open, Open in new tab, Edit, Rename, Duplicate, Move to..., Tags..., Bookmark,
Properties, Usage, History, Share ▸, Move to trash.

4. Right drawer: inspector views
--------------------------------

Chosen from the TiB (View group) or the View menu; width persists per instance.

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - View
     - Contents
   * - Properties
     - Selected item: description, owners, tags, certification, status, version, cache, source. Edit via FM06 / FM33.
   * - Fields
     - Question and Designer: the model's fields, metrics and segments to drag into the query or onto cards.
   * - History
     - Versions with status (Draft, In-progress, In-review, Accepted), author, note; load as draft, compare.
   * - Usage
     - Where the item is used: dashboards, questions, alerts, publications. Shown before trash or rename.
   * - Checks
     - Designer, Model: errors and warnings with a jump to the cause.
   * - Help
     - Context help for the focused control (same help-below-focus rule as forms).

5. Menu bar
-----------

BI inserts menus by positional index and merges into Applications, Window and Help. A menu appears only
when the focused surface contributes to it; items not valid for the surface are invisible, not disabled,
unless they are valid but currently unavailable (then disabled with the reason).

.. list-table::
   :header-rows: 1
   :widths: 8 14 22 56

   * - Index
     - Menu
     - Shown for
     - Items
   * - 10
     - Library
     - Library, Question, Dashboard, Model, Delivery
     - New > (Question; SQL query; Dashboard; Model; Metric; Collection); Open... (search dialog over the library); Open Recent > (last items); Save (Ctrl+S); Save As...; Move To...; Duplicate; Move to Trash; Import...; Export...; Close (closes the instance)
   * - 20
     - Edit
     - all surfaces
     - Undo / Redo (Ctrl+Z / Ctrl+Y); Cut / Copy / Paste / Select All; Find... (Ctrl+F in the focused area); Properties... (opens FM06 or FM33); Bookmark; Tags...
   * - 30
     - View
     - all surfaces
     - Content > (items depend on the surface (Visualization, Query, Data, SQL, Metadata, Messages)); Presentation > (Grid, Mini-forms, Hybrid, Single form, Chart); Display Areas > (Single; Stacked (first above second)); Navigator (toggles the left drawer); Inspector > (Properties, Fields, History, Usage, Checks, Help); Full Screen; Zoom > (In, Out, Fit); Refresh (F5)
   * - 40
     - Query
     - Question
     - Run (F5 / Ctrl+Enter); Cancel; Refresh (skip cache); Edit Visually / Edit as SQL; Convert SQL to Visual... (reports fidelity: exact, lossy, none); Add Filter... / Summarize... / Join... / Sort... / Limit...; Parameters...; Prepare; Open in SQL Editor
   * - 45
     - Dashboard
     - Dashboard Viewer, Dashboard Designer
     - Edit Dashboard (viewer only, authorised; opens the designer); Add Card > (Question; Text; Heading; Link; Iframe; Divider; Section (designer)); Add Filter > (by type (designer)); Tabs > (Add, Rename, Reorder, Delete (designer)); Auto-refresh...; Interaction > (Cross-filter, Highlight, None); Check (designer); Accept Version... (designer; permission)
   * - 50
     - Share
     - Question, Dashboard Viewer, Delivery
     - Copy Link; Download > (CSV; XLSX; JSON; PNG; PDF); Subscribe...; Alert...; Publish... (public link, embed, dashboard server); Delivery Log
   * - 60
     - Applications (merged)
     - all
     - Data Sources (project); Preferences (project); BI Settings... (Application Settings target)
   * - 70
     - Window (merged)
     - all
     - Toolbars; Open Application List; User Dashboard; Close
   * - 80
     - Help (merged)
     - all
     - BI Reference; Chart Reference; Expression Functions; Keyboard Shortcuts (existing items: SQL Reference, Database Engine Reference, Glossary, Help, About)

Rules: item labels name the action, never the product; an item that opens a dialog ends with an ellipsis; every
item that exists in the TiB has the same icon, caption and hint; each has a shortcut where the action is frequent.

6. Surfaces in detail
---------------------

Each surface lists its display areas, TiB tabs, groups and controls, the status line and the forms it opens.
Controls are: **large** (icon and label), **small** (icon with tooltip), **segment** (mutually exclusive),
**split** (default action plus menu), **toggle**. The **Icon** column names the three-tone catalogue icon;
**new** marks a proposed icon that is not yet in the catalogue (section 9). **Ref** gives donor and decision IDs.

6.1 Library
~~~~~~~~~~~

**Purpose.** Find, organise and open BI items: collections, questions, dashboards, models, metrics. The landing surface of the module.

**Display areas.** One display area: the item list (table or card presentation). A second stacked area may show the selected item's preview.

**Content choices:** Items (list), Preview, Usage (where used), Trash.  **Presentations:** Table, Cards.

*TiB tab "Library"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Create
     - New
     - ``new``
     - split
     - A03 · Question, SQL query, Dashboard, Model, Metric, Collection
   * - 
     - New collection
     - ``cat_create_object``
     - small
     - B03
   * - Open
     - Open
     - ``open_sql``
     - large
     - A06 · opens the item in its surface
   * - 
     - Open in new tab
     - ``new``
     - small
     - A06
   * - Organise
     - Move to...
     - **new** ``move_to``
     - small
     - B06 · FM03
   * - 
     - Duplicate
     - ``record_duplicate``
     - small
     - B06 · FM04
   * - 
     - Pin
     - **new** ``pin``
     - small
     - B05
   * - 
     - Bookmark
     - ``bookmark``
     - small
     - A05
   * - 
     - Tags...
     - **new** ``tag``
     - small
     - B04 · FM07
   * - Trash
     - Move to trash
     - ``record_delete``
     - large
     - B07 · FM05
   * - 
     - Restore
     - ``record_revert``
     - small
     - B07
   * - 
     - Delete permanently
     - ``cat_drop_object``
     - small
     - B07 · typed confirmation
   * - Exchange
     - Import...
     - ``bi_import_bundle``
     - large
     - B15 · FM47: DDN, Superset ZIP, Metabase export
   * - 
     - Export...
     - ``ddn_export``
     - small
     - B15 · FM48

*TiB tab "View"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Presentation
     - Table
     - ``grid``
     - segment
     - B02
   * - 
     - Cards
     - ``mini_forms``
     - segment
     - B02
   * - Find & Filter
     - Search
     - ``quick_find``
     - large
     - A02
   * - 
     - Filters
     - ``filter_builder``
     - small
     - A02 · type, owner, tag, status, certified
   * - 
     - Clear filters
     - ``clear_filters``
     - small
     - A02
   * - 
     - Sort
     - ``sort_local``
     - small
     - B02
   * - Show
     - Properties
     - ``information``
     - small
     - B12 · toggles the inspector
   * - 
     - Trash
     - ``record_delete``
     - toggle
     - B07
   * - 
     - Visible columns
     - ``visible_columns``
     - small
     - B02

**Status line pills:** "BI Library · Shared / Sales"; "24 items · 3 selected"; "Sort: Last edited"; "Filter: Dashboards"; "Trash: 2".

**Forms opened:** FM01, FM02, FM03, FM04, FM05, FM06, FM07, FM08, FM47, FM48.

6.2 Question
~~~~~~~~~~~~

**Purpose.** Build, run, explore and save one question: a query shown as a chart or a table. Replaces the first-pass "BI questions" tool.

**Display areas.** One or two stacked display areas. Default: Visualization above, Query below when editing; one area when viewing.

**Content choices:** Visualization, Query (visual builder), SQL, Data, Metadata, Messages.  **Presentations:** Chart, Grid, Mini-form, Full form, Hybrid.

*TiB tab "Question"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Workspace & Panels
     - Visualization
     - ``bi_chart_profile``
     - segment
     - F01
   * - 
     - Query
     - ``builder``
     - segment
     - E01
   * - 
     - Data
     - ``data``
     - segment
     - E14
   * - 
     - SQL
     - ``sql``
     - segment
     - E07
   * - 
     - Metadata
     - ``metadata``
     - segment
     - C16
   * - 
     - Messages
     - ``messages``
     - segment
     - E11
   * - Source
     - Choose source
     - **new** ``source_pick``
     - large
     - E01 · FM49: model, table, saved question
   * - 
     - Join...
     - **new** ``join``
     - small
     - E04 · FM16
   * - Build
     - Filter
     - ``filter_builder``
     - large
     - E05 · FM13
   * - 
     - Summarize
     - **new** ``summarize``
     - large
     - E06 · FM12
   * - 
     - Custom column
     - **new** ``custom_column``
     - small
     - E03 · FM15
   * - 
     - Sort
     - ``sort_server``
     - small
     - E01
   * - 
     - Limit
     - ``fetch_limits``
     - small
     - E01
   * - 
     - Parameters
     - ``parameters``
     - small
     - E08 · FM23
   * - Run
     - Run
     - ``execute_statement``
     - large
     - E11 · F5 / Ctrl+Enter
   * - 
     - Cancel
     - ``cancel``
     - small
     - E11
   * - 
     - Refresh (skip cache)
     - ``refresh``
     - small
     - C13
   * - 
     - Prepare
     - ``prepare_statement``
     - small
     - E12 · validate without running
   * - Save
     - Save
     - ``save_bi``
     - large
     - E16 · FM01
   * - 
     - Save as...
     - ``save_as``
     - small
     - E16
   * - 
     - Add to dashboard
     - ``bi_add_card``
     - small
     - E16

*TiB tab "Visualize"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Chart Type
     - Gallery...
     - **new** ``chart_gallery``
     - split
     - F01 · FM09
   * - 
     - Table
     - ``grid``
     - segment
     - F02
   * - 
     - Bar
     - **new** ``chart_bar``
     - segment
     - F05
   * - 
     - Line
     - **new** ``chart_line``
     - segment
     - F05
   * - 
     - Pie
     - **new** ``chart_pie``
     - segment
     - F06
   * - 
     - Number
     - **new** ``chart_number``
     - segment
     - F04
   * - Data Mapping
     - Axes & series
     - ``fields``
     - large
     - F05 · FM11
   * - 
     - Breakout
     - **new** ``breakout``
     - small
     - F05
   * - 
     - Time grain
     - ``datetime_tz``
     - small
     - E06
   * - Display
     - Stacking
     - **new** ``stack``
     - small
     - F05
   * - 
     - Labels
     - **new** ``labels``
     - small
     - F12
   * - 
     - Legend
     - **new** ``legend``
     - small
     - F12
   * - 
     - Goal line
     - **new** ``goal_line``
     - small
     - F14
   * - Analysis
     - Compare to period
     - **new** ``compare_period``
     - small
     - E15
   * - 
     - Rolling window
     - **new** ``rolling``
     - small
     - E15
   * - 
     - Trend line
     - **new** ``trend_line``
     - small
     - F14
   * - 
     - Forecast
     - **new** ``forecast``
     - small
     - E15
   * - Colour & Format
     - Colour scheme
     - ``font_colour_selector``
     - small
     - F12
   * - 
     - Number format
     - ``numeric_format``
     - small
     - F12
   * - 
     - Conditional formatting
     - **new** ``cond_format``
     - small
     - F13 · FM17

*TiB tab "Format & Layout"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Display Areas
     - First area
     - ``pane_primary``
     - segment
     - DN-09
   * - 
     - Second area
     - ``pane_secondary``
     - segment
     - DN-09
   * - 
     - Layout
     - ``pane_primary_layout``
     - small
     - DN-09 · single / stacked
   * - Data Presentation
     - Grid
     - ``grid``
     - segment
     - F02
   * - 
     - Mini-forms
     - ``mini_forms``
     - segment
     - F11
   * - 
     - Hybrid
     - ``hybrid``
     - segment
     - F11
   * - 
     - Single form
     - ``single_form``
     - segment
     - F11
   * - Alignment & Size
     - Align left
     - ``align_left``
     - small
     - F02
   * - 
     - Align centre
     - ``align_centre``
     - small
     - F02
   * - 
     - Align right
     - ``align_right``
     - small
     - F02
   * - 
     - Auto-fit
     - ``auto_fit``
     - small
     - F02
   * - 
     - Wrap
     - ``wrap_full``
     - small
     - F02
   * - Layouts
     - Layout template
     - ``layout_template``
     - large
     - DN-15 · shared with Data Navigator
   * - 
     - Inherit layout
     - ``inherit_layout``
     - small
     - DN-16
   * - 
     - Reset layout
     - ``reset_layout``
     - small
     - DN-15

*TiB tab "Share & Export"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Export
     - Export...
     - ``export_data``
     - split
     - H04 · FM40: CSV, XLSX, JSON, PNG, PDF
   * - 
     - Copy as CSV
     - ``copy_csv``
     - small
     - H04
   * - 
     - Copy as JSON
     - ``copy_json``
     - small
     - H04
   * - 
     - Report (PDF)
     - ``pdf_report``
     - small
     - H04
   * - Share
     - Copy link
     - **new** ``share_link``
     - large
     - H01 · FM41
   * - 
     - Publish...
     - ``bi_kiosk_embed``
     - small
     - H02 · FM42, reviewed switch
   * - Notify
     - Alert...
     - ``analytics_alerts``
     - large
     - I01 · FM43
   * - 
     - Subscribe...
     - ``section_reports_bi``
     - small
     - I02 · FM44
   * - Open
     - Open in SQL Editor
     - ``open_sql_editor``
     - large
     - E10
   * - 
     - View query
     - ``sql``
     - small
     - E10 · FM39

**Status line pills:** "Model Sales · PostgreSQL 18.3 on pg-prod / sales"; "Draft v7 (active v6)"; "Rows 1,250 · 0.42 s"; "Cached 4 min ago"; "Chart: Bar"; "Parameters 2"; "Unsaved changes".

**Forms opened:** FM01, FM09, FM10, FM11, FM12, FM13, FM14, FM15, FM16, FM17, FM18, FM23, FM24, FM25, FM35, FM36, FM38, FM39, FM40, FM41, FM42, FM43, FM44, FM49, FM50.

6.3 Dashboard Viewer
~~~~~~~~~~~~~~~~~~~~

**Purpose.** Display a dashboard: filter bar, tabs, cards, refresh. Display only: no layout or binding edits.

**Display areas.** A single display area holding the dashboard canvas. Individual cards open full screen or in a stacked second area.

**Content choices:** Dashboard, Card data, Card query, Info.  **Presentations:** Canvas, Full-screen card.

*TiB tab "Dashboard"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - View
     - Refresh
     - ``refresh``
     - large
     - G11
   * - 
     - Auto-refresh
     - ``autorefresh``
     - small
     - G11 · FM34
   * - 
     - Full screen
     - **new** ``fullscreen``
     - small
     - G12
   * - 
     - Edit dashboard
     - ``record_edit``
     - small
     - G02 · authorised; opens the designer
   * - Filters
     - Filter bar
     - ``filter_builder``
     - toggle
     - G05
   * - 
     - Apply
     - ``record_accept``
     - small
     - G10
   * - 
     - Clear all
     - ``clear_filters``
     - small
     - G10
   * - 
     - Pin my filters
     - **new** ``pin_filters``
     - small
     - G10
   * - Interaction
     - Cross-filter
     - ``bi_cross_filter``
     - toggle
     - G09
   * - 
     - Highlight
     - **new** ``highlight``
     - toggle
     - G09
   * - 
     - Drill to detail
     - **new** ``drill_detail``
     - small
     - F16 · FM37
   * - Dashboard Tabs
     - Previous tab
     - ``nav_prev_page``
     - small
     - G04
   * - 
     - Next tab
     - ``nav_next_page``
     - small
     - G04

*TiB tab "Share & Export"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Export
     - PDF
     - ``pdf_report``
     - large
     - G12
   * - 
     - Image
     - **new** ``export_image``
     - small
     - G12
   * - 
     - Data
     - ``export_data``
     - small
     - H04 · FM40
   * - Share
     - Copy link
     - **new** ``share_link``
     - large
     - H01 · FM41
   * - 
     - Publish...
     - ``bi_kiosk_embed``
     - small
     - H06 · FM42
   * - Notify
     - Subscribe...
     - ``section_reports_bi``
     - large
     - I02 · FM44
   * - 
     - Alert on a card
     - ``analytics_alerts``
     - small
     - I01 · FM43
   * - About
     - History
     - ``history``
     - small
     - B08
   * - 
     - Properties
     - ``information``
     - small
     - B12 · FM33 read only here

**Status line pills:** "Sales overview · v12 Accepted"; "Filters 3 active"; "Updated 09:42 · refresh 5 min"; "Cards 8 · 1 failed"; "Published: kiosk".

**Forms opened:** FM34, FM37, FM38, FM39, FM40, FM41, FM42, FM43, FM44.

6.4 Dashboard Designer
~~~~~~~~~~~~~~~~~~~~~~

**Purpose.** Design a dashboard on the shared DDN designer libraries: cards, tabs, filters, mappings, interaction. Opened only from an authorised menu item.

**Display areas.** Canvas in the first area; an optional second area shows the selected card's query or the DDN text.

**Content choices:** Canvas, Card query, DDN text, Checks.  **Presentations:** Canvas, Outline.

*TiB tab "Design"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Insert
     - Question
     - ``bi_add_card``
     - large
     - G03 · FM26
   * - 
     - Text
     - **new** ``card_text``
     - small
     - G03 · FM27
   * - 
     - Heading
     - **new** ``card_heading``
     - small
     - G03 · FM27
   * - 
     - Link
     - **new** ``card_link``
     - small
     - G03 · FM27
   * - 
     - Iframe
     - **new** ``card_iframe``
     - small
     - G03 · allow-listed domains
   * - 
     - Divider
     - **new** ``card_divider``
     - small
     - G03
   * - 
     - Section
     - **new** ``card_section``
     - small
     - G03 · template
   * - Tabs
     - Add tab
     - **new** ``tab_add``
     - large
     - G04 · FM28
   * - 
     - Rename
     - ``record_edit``
     - small
     - G04
   * - 
     - Delete
     - ``record_delete``
     - small
     - G04
   * - Edit
     - Select
     - ``canvas_pointer``
     - small
     - G02
   * - 
     - Pan
     - ``canvas_pan``
     - small
     - G02
   * - 
     - Marquee
     - ``canvas_marquee``
     - small
     - G02
   * - 
     - Duplicate
     - ``record_duplicate``
     - small
     - G02
   * - 
     - Remove
     - ``record_delete``
     - small
     - G02
   * - 
     - Card settings
     - **new** ``card_settings``
     - small
     - G15 · FM32
   * - Arrange
     - Align
     - ``canvas_align``
     - small
     - G02
   * - 
     - Auto layout
     - ``canvas_autolayout``
     - small
     - G02
   * - 
     - Pin position
     - ``canvas_pin``
     - small
     - G02
   * - 
     - Minimap
     - ``canvas_minimap``
     - toggle
     - G02

*TiB tab "Filters & Interaction"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Filters
     - Add filter
     - ``filter_builder``
     - split
     - G05 · Text, Number, Date, Time grain, Location, Boolean, ID; FM29
   * - 
     - Map to cards
     - **new** ``filter_map``
     - large
     - G06 · FM30
   * - 
     - Scope
     - **new** ``filter_scope``
     - small
     - G08
   * - 
     - Dependencies
     - **new** ``filter_link``
     - small
     - G07
   * - Interaction
     - Click behaviour
     - ``bi_cross_filter``
     - large
     - G09 · FM31
   * - 
     - Drill
     - **new** ``drill_detail``
     - small
     - F16
   * - 
     - Parameter links
     - ``parameters``
     - small
     - E08
   * - Refresh
     - Auto-refresh
     - ``autorefresh``
     - small
     - G11 · FM34
   * - 
     - Applies filters
     - ``record_accept``
     - toggle
     - G10 · auto or on demand

*TiB tab "Layout & Format"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Page
     - Grid density
     - **new** ``grid_density``
     - small
     - G13
   * - 
     - Width
     - **new** ``width_fixed``
     - small
     - G13 · fixed / full
   * - 
     - Zoom in
     - ``zoom_in``
     - small
     - G02
   * - 
     - Zoom out
     - ``zoom_out``
     - small
     - G02
   * - 
     - Fit
     - ``zoom_fit``
     - small
     - G02
   * - Style
     - Palette
     - ``font_colour_selector``
     - small
     - F12
   * - 
     - Card style
     - **new** ``card_style``
     - small
     - G13
   * - 
     - Number format
     - ``numeric_format``
     - small
     - F12
   * - Properties
     - Properties...
     - ``information``
     - large
     - G13 · FM33

*TiB tab "Review & Accept"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Check
     - Check
     - **new** ``check``
     - large
     - G06 · unmapped filters, missing sources
   * - 
     - Suspect bindings
     - ``suspect_bindings``
     - small
     - G06
   * - Compare
     - Diff vs active
     - ``natrev_diff_live``
     - large
     - G14 · base against active version
   * - 
     - Reconcile
     - ``gov_reconcile``
     - small
     - G14 · FM36
   * - Status
     - Draft
     - ``gov_in_progress``
     - segment
     - B08
   * - 
     - In review
     - ``gov_in_review``
     - segment
     - B08
   * - 
     - Accept
     - ``gov_accept_version``
     - large
     - B08 · needs permission; applies, outward effects stay off
   * - Versions
     - History
     - ``history``
     - small
     - B08
   * - 
     - New draft from active
     - ``gov_branch_draft``
     - small
     - B08
   * - 
     - Save to Git
     - ``git_sync``
     - small
     - B15
   * - 
     - Export DDN
     - ``ddn_export``
     - small
     - B15

**Status line pills:** "Sales overview · Draft v13 · base v12 · active v12"; "Cards 12"; "Checks 0 errors · 2 warnings"; "Filters 4 · 1 unmapped"; "Unsaved changes".

**Forms opened:** FM26, FM27, FM28, FM29, FM30, FM31, FM32, FM33, FM34, FM35, FM36.

6.5 Model
~~~~~~~~~

**Purpose.** Define a reusable source: a table, view or query with curated fields, metrics and saved filters. One concept for the donors' dataset and model.

**Display areas.** Editor in the first area; a data preview or the SQL in the second.

**Content choices:** Fields, Metrics, Segments, Data preview, SQL, Usage.  **Presentations:** Grid, Form.

*TiB tab "Model"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Workspace & Panels
     - Fields
     - ``fields``
     - segment
     - C10
   * - 
     - Metrics
     - ``cube_add_measure``
     - segment
     - C07
   * - 
     - Segments
     - **new** ``segment``
     - segment
     - C08
   * - 
     - Data
     - ``data``
     - segment
     - E14
   * - 
     - SQL
     - ``sql``
     - segment
     - C05
   * - 
     - Usage
     - ``where_used``
     - segment
     - B12
   * - Source
     - Choose source
     - **new** ``source_pick``
     - large
     - C05 · FM19
   * - 
     - Sync fields
     - ``refresh``
     - small
     - C03
   * - Save
     - Save
     - ``save_bi``
     - large
     - E16 · FM01
   * - 
     - Save as...
     - ``save_as``
     - small
     - E16

*TiB tab "Fields"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Columns
     - Visible columns
     - ``visible_columns``
     - large
     - C10
   * - 
     - Semantic type
     - **new** ``semantic_type``
     - small
     - C10
   * - 
     - Format
     - ``numeric_format``
     - small
     - C10
   * - 
     - Display values
     - **new** ``display_map``
     - small
     - C10 · FM20
   * - Calculated
     - Calculated column
     - **new** ``custom_column``
     - large
     - C09 · FM15
   * - Governance
     - Certify
     - **new** ``certified``
     - small
     - B09
   * - 
     - Cache
     - **new** ``cache``
     - small
     - C13

*TiB tab "Metrics & Segments"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Metrics
     - New metric
     - ``cube_add_measure``
     - large
     - C07 · FM21
   * - 
     - Default grain
     - ``datetime_tz``
     - small
     - C07
   * - Segments
     - New segment
     - **new** ``segment``
     - large
     - C08 · FM22
   * - Dimensions
     - Dimensions
     - ``cube_add_dimension``
     - small
     - C07

*TiB tab "Review & Accept"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Status
     - Draft
     - ``gov_in_progress``
     - segment
     - B08
   * - 
     - In review
     - ``gov_in_review``
     - segment
     - B08
   * - 
     - Accept
     - ``gov_accept_version``
     - large
     - B08
   * - Compare
     - Diff vs active
     - ``natrev_diff_live``
     - large
     - G14
   * - 
     - Reconcile
     - ``gov_reconcile``
     - small
     - G14
   * - Versions
     - History
     - ``history``
     - small
     - B08
   * - 
     - Where used
     - ``where_used``
     - small
     - B12

**Status line pills:** "Model Sales · orders (PostgreSQL 18.3)"; "Draft v4 (active v3)"; "Fields 31 · Metrics 6 · Segments 3"; "Used by 9 items"; "Unsaved changes".

**Forms opened:** FM19, FM20, FM21, FM22, FM15, FM35, FM36.

6.6 Delivery
~~~~~~~~~~~~

**Purpose.** Manage alerts, subscriptions and publications and review their run logs. Every outward effect is a separate, reviewed switch.

**Display areas.** Item list in the first area; run log or preview in the second.

**Content choices:** Alerts, Subscriptions, Publications, Run log.  **Presentations:** Grid.

*TiB tab "Delivery"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Workspace & Panels
     - Alerts
     - ``analytics_alerts``
     - segment
     - I01
   * - 
     - Subscriptions
     - ``section_reports_bi``
     - segment
     - I02
   * - 
     - Publications
     - ``bi_kiosk_embed``
     - segment
     - H02
   * - 
     - Run log
     - ``history``
     - segment
     - I05
   * - Create
     - New alert
     - ``analytics_alerts``
     - large
     - I01 · FM43
   * - 
     - New subscription
     - ``section_reports_bi``
     - small
     - I02 · FM44
   * - 
     - Publish...
     - ``bi_kiosk_embed``
     - small
     - H03 · FM42
   * - Control
     - Pause / resume
     - **new** ``pause``
     - small
     - I01
   * - 
     - Send now
     - **new** ``send_now``
     - small
     - I02
   * - 
     - Revoke
     - **new** ``revoke``
     - small
     - H02
   * - 
     - Delete
     - ``record_delete``
     - small
     - I07
   * - Owner
     - Change owner
     - ``security_users``
     - small
     - I07
   * - Log
     - Refresh
     - ``refresh``
     - small
     - I05
   * - 
     - Download log
     - ``ops_download_log``
     - small
     - I05

**Status line pills:** "Alerts 4 active"; "Subscriptions 7"; "Publications 2"; "Last failure 09:12 · SMTP refused".

**Forms opened:** FM42, FM43, FM44, FM45, FM46.

6.7 BI Monitor
~~~~~~~~~~~~~~

**Purpose.** See what is slow, failing or stale: question runs, cache, refresh jobs. Read only except clearing the cache.

**Display areas.** Table in the first area; the selected run's detail in the second.

**Content choices:** Runs, Failing, Slow, Cache.  **Presentations:** Grid.

*TiB tab "Monitor"*

.. list-table::
   :header-rows: 1
   :widths: 16 22 24 8 30

   * - Group
     - Control
     - Icon
     - Kind
     - Ref and notes
   * - Workspace & Panels
     - Runs
     - ``history``
     - segment
     - J06
   * - 
     - Failing
     - **new** ``failing``
     - segment
     - J06
   * - 
     - Slow
     - ``explain_plan``
     - segment
     - J06
   * - 
     - Cache
     - **new** ``cache``
     - segment
     - J05
   * - Window
     - Live
     - ``window_live``
     - segment
     - J06
   * - 
     - 1 hour
     - ``window_1h``
     - segment
     - J06
   * - 
     - 24 hours
     - ``window_24h``
     - segment
     - J06
   * - 
     - 30 days
     - ``window_30d``
     - segment
     - J06
   * - Control
     - Refresh
     - ``refresh``
     - large
     - J06
   * - 
     - Clear cache
     - **new** ``cache_clear``
     - small
     - C13
   * - 
     - Open item
     - ``open_sql``
     - small
     - J06

**Status line pills:** "Questions run 1,420 / 24 h"; "Failing 3"; "Median 0.6 s · p95 4.1 s"; "Cache hit 71 %".

**Forms opened:** FM51.

6.8 Work-area sections
~~~~~~~~~~~~~~~~~~~~~~

What the main work area shows, top to bottom, for the three surfaces with the most structure.

**Question.** (1) Title row: editable name, status mark, certified mark, collection breadcrumb. (2) Visualization
area: the chart or table, with an error, empty or running state; a chart-pill row shows rows, time and cache age.
(3) Query area (visual builder): step panels in order Source, Join, Custom column, Filter, Summarize, Sort, Limit,
each with a preview button, a remove control and an add-step control between steps. (4) Data, SQL, Metadata and
Messages are alternative contents for either area (DN-07). (5) The Fields right drawer lists the model's fields
and metrics to drag into steps or axes.

**Dashboard Viewer.** (1) Header: name, version and status, favourite, certified, last-updated, refresh state.
(2) Filter bar (top; the left orientation is a user preference): one widget per filter, applied-count and Clear.
(3) Tab strip. (4) Card grid: each card has a title, an overflow menu (Refresh, Full screen, View as table,
View query, Download, Open question, Subscribe), a filter badge, a cache label and an error state that keeps
the previous result flagged stale. (5) Cross-filter chips under the filter bar with a remove control.

**Dashboard Designer.** (1) Canvas with a 24-column grid, move and resize handles, keyboard move and resize,
and an outline of cards. (2) Tab strip with add, rename and reorder. (3) Selected-card panel (right drawer):
settings, query, click behaviour, filter mapping. (4) Filter list (right drawer): order, type, defaults,
required, scope, dependencies and mapping state. (5) Checks (right drawer). (6) Review and accept in the last
TiB tab; the status line shows the base, draft and active version numbers.

7. Where each form opens
------------------------

.. list-table::
   :header-rows: 1
   :widths: 10 40 50

   * - Form
     - Name
     - Surfaces
   * - FM01
     - Save item
     - Library, Question
   * - FM02
     - New collection / Edit collection
     - Library
   * - FM03
     - Move item
     - Library
   * - FM04
     - Duplicate item
     - Library
   * - FM05
     - Trash confirmation / Delete permanently
     - Library
   * - FM06
     - Item properties
     - Library
   * - FM07
     - Tags editor and bulk tag
     - Library
   * - FM08
     - Collection permissions
     - Library
   * - FM09
     - Chart type gallery
     - Question
   * - FM10
     - Keep settings on type change
     - Question
   * - FM11
     - Chart settings panel
     - Question
   * - FM12
     - Metric/aggregate picker
     - Question
   * - FM13
     - Filter condition editor
     - Question
   * - FM14
     - Time range picker
     - Question
   * - FM15
     - Expression editor
     - Question, Model
   * - FM16
     - Join editor
     - Question
   * - FM17
     - Conditional formatting rule
     - Question
   * - FM18
     - Column format
     - Question
   * - FM19
     - Model editor (tabs: Source, Fields, Metrics, Segments, Folders, Settings, Usage)
     - Model
   * - FM20
     - Field display mapping
     - Model
   * - FM21
     - Metric editor
     - Model
   * - FM22
     - Segment editor
     - Model
   * - FM23
     - Parameter and variable settings
     - Question
   * - FM24
     - Value source
     - Question
   * - FM25
     - Snippet
     - Question
   * - FM26
     - Add card picker
     - Dashboard Designer
   * - FM27
     - Text / heading / link / iframe card editor
     - Dashboard Designer
   * - FM28
     - Tab manager
     - Dashboard Designer
   * - FM29
     - Filter configuration
     - Dashboard Designer
   * - FM30
     - Filter mapping grid
     - Dashboard Designer
   * - FM31
     - Click behaviour
     - Dashboard Designer
   * - FM32
     - Card settings
     - Dashboard Designer
   * - FM33
     - Dashboard properties
     - Dashboard Designer
   * - FM34
     - Refresh interval
     - Dashboard Viewer, Dashboard Designer
   * - FM35
     - Unsaved changes / leave guard
     - Question, Dashboard Designer, Model
   * - FM36
     - Save conflict / overwrite
     - Question, Dashboard Designer, Model
   * - FM37
     - Drill to detail
     - Dashboard Viewer
   * - FM38
     - Drill by
     - Question, Dashboard Viewer
   * - FM39
     - View query
     - Question, Dashboard Viewer
   * - FM40
     - Export / download
     - Question, Dashboard Viewer
   * - FM41
     - Share link
     - Question, Dashboard Viewer
   * - FM42
     - Publish (public link / embed / dashboard server)
     - Question, Dashboard Viewer, Delivery
   * - FM43
     - Alert
     - Question, Dashboard Viewer, Delivery
   * - FM44
     - Subscription / report
     - Question, Dashboard Viewer, Delivery
   * - FM45
     - Schedule editor
     - Delivery
   * - FM46
     - Run log
     - Delivery
   * - FM47
     - Import bundle
     - Library
   * - FM48
     - Export bundle
     - Library
   * - FM49
     - Source picker
     - Question
   * - FM50
     - AI draft assistant (optional)
     - Question
   * - FM51
     - Caching settings
     - BI Monitor
   * - FM52
     - Preferences for BI
     - Application Settings or deferred
   * - FM53
     - Access request / no permission
     - Application Settings or deferred
   * - FM54
     - Event / annotation
     - Application Settings or deferred

8. Registered actions
---------------------

Action ids follow ``<application>.<surface>.<verb>`` (for example ``bi.question.run``, ``bi.viewer.refresh``,
``bi-designer.filter.add``, ``bi.model.save``). Each registers the five attributes of the project registry: icon,
identifier (with ``<id>.text`` and ``<id>.hint`` i18n keys), status, application, and code link (client handler or
server operation, called through ``t_actions.execute``). The TiB, menus, context menus and buttons read the same
entry. A TiB control with no registered action, or an action with no UI entry, fails the descriptor gate
(``ui_unified_design.rst`` rule 10: backend features ship with their UI entry).

9. Icons
--------

94 distinct icons used here already exist in the three-tone catalogue (including the BI icons
``bi_add_card``, ``analytics_alerts``, ``bi_chart_profile``, ``bi_cross_filter``, ``bi_import_bundle``,
``bi_kiosk_embed``, ``section_reports_bi`` and ``save_bi``). 53 proposed icons are not in the catalogue.
Per DN-24 none may be referenced until the owner approves it and its licence and attribution are added to the
project. Where a proposal may be replaced by an existing icon, the review can say so.

.. list-table::
   :header-rows: 1
   :widths: 24 44 32

   * - Proposed icon
     - Used for
     - Family
   * - ``breakout``
     - Breakout
     - actions
   * - ``cache``
     - Cache
     - actions
   * - ``cache_clear``
     - Clear cache
     - actions
   * - ``card_divider``
     - Divider
     - dashboard cards
   * - ``card_heading``
     - Heading
     - dashboard cards
   * - ``card_iframe``
     - Iframe
     - dashboard cards
   * - ``card_link``
     - Link
     - dashboard cards
   * - ``card_section``
     - Section
     - dashboard cards
   * - ``card_settings``
     - Card settings
     - dashboard cards
   * - ``card_style``
     - Card style
     - dashboard cards
   * - ``card_text``
     - Text
     - dashboard cards
   * - ``certified``
     - Certify
     - actions
   * - ``chart_bar``
     - Bar
     - chart types
   * - ``chart_gallery``
     - Gallery...
     - chart types
   * - ``chart_line``
     - Line
     - chart types
   * - ``chart_number``
     - Number
     - chart types
   * - ``chart_pie``
     - Pie
     - chart types
   * - ``check``
     - Check
     - actions
   * - ``compare_period``
     - Compare to period
     - actions
   * - ``cond_format``
     - Conditional formatting
     - actions
   * - ``custom_column``
     - Custom column, Calculated column
     - actions
   * - ``display_map``
     - Display values
     - actions
   * - ``drill_detail``
     - Drill to detail, Drill
     - actions
   * - ``export_image``
     - Image
     - actions
   * - ``failing``
     - Failing
     - actions
   * - ``filter_link``
     - Dependencies
     - dashboard filters
   * - ``filter_map``
     - Map to cards
     - dashboard filters
   * - ``filter_scope``
     - Scope
     - dashboard filters
   * - ``forecast``
     - Forecast
     - actions
   * - ``fullscreen``
     - Full screen
     - actions
   * - ``goal_line``
     - Goal line
     - actions
   * - ``grid_density``
     - Grid density
     - actions
   * - ``highlight``
     - Highlight
     - actions
   * - ``join``
     - Join...
     - actions
   * - ``labels``
     - Labels
     - actions
   * - ``legend``
     - Legend
     - actions
   * - ``move_to``
     - Move to...
     - actions
   * - ``pause``
     - Pause / resume
     - actions
   * - ``pin``
     - Pin
     - actions
   * - ``pin_filters``
     - Pin my filters
     - actions
   * - ``revoke``
     - Revoke
     - actions
   * - ``rolling``
     - Rolling window
     - actions
   * - ``segment``
     - Segments, New segment
     - actions
   * - ``semantic_type``
     - Semantic type
     - actions
   * - ``send_now``
     - Send now
     - actions
   * - ``share_link``
     - Copy link
     - actions
   * - ``source_pick``
     - Choose source
     - actions
   * - ``stack``
     - Stacking
     - actions
   * - ``summarize``
     - Summarize
     - actions
   * - ``tab_add``
     - Add tab
     - actions
   * - ``tag``
     - Tags...
     - actions
   * - ``trend_line``
     - Trend line
     - actions
   * - ``width_fixed``
     - Width
     - actions

Chart-type icons (bar, line, area, pie, number, table, pivot, scatter, combo, funnel, waterfall, gauge,
heatmap, map) form one family and are listed in the chart gallery (FM09); the six above are the ones the TiB needs.

10. Status line
---------------

Pills are state, not buttons, except the alert pill that opens the log. Each has a hover explanation.
Common pills: connection and source, version and status ("Draft v7 (active v6)"), result size and timing, cache
age or "Live", unsaved marker, running progress with cancel. A truncated or sampled result is stated.

11. Honesty rules specific to BI
--------------------------------

* A cached result shows its age and a Refresh control; a stale card shows the previous result flagged stale.
* A limited or sampled result says so, with the limit.
* A chart whose data does not support a presentation is disabled with the reason, not silently changed.
* A filter that is not connected on the current tab is shown as such.
* An engine feature that the connected engine or version lacks is absent or disabled with the version reason;
  it is never emulated (DN-22). SQL produced from the structured query model is translated per engine, with
  workarounds stated when an engine lacks a function.
* Accepting a version applies it; it never starts alerts, subscriptions, publications or embeds. Those are separate
  reviewed switches with their own forms.
* Imported monitoring cards are static snapshots; BI never shows live collector values.
* Imports (Superset, Metabase, DDN) create Drafts and report what could not be converted.

12. Owner decisions
-------------------

Recorded from ``analytics_ui_decision_sheet.rst`` (owner answers, 2026-11-29). Nothing here has been built.

#. **Designer** is a separate surface (``bi-designer``) in the BI module, reached only from an authorised viewer item.
#. **Question mode.** One Question surface with an Edit/Explore toggle.
#. **Menu set.** Library, Edit, View, Query, Dashboard, Share.
#. **Collections and tags.** Both: a collection hierarchy plus cross-cutting tags.
#. **Trash.** Metabase-style trash with a typed permanent delete.
#. **First-release charts.** Table, pivot, number, trend, progress, gauge, bar, line, area, combo, scatter, waterfall,
   pie, donut, funnel, treemap, heatmap, box plot, histogram. Maps, flows, small multiples and annotations are deferred.
#. **New icons.** All 53 proposals are approved for design and licensing review. Per DN-24 none may be referenced
   until its licence and attribution are recorded.
#. **Forecast and advanced analytics** (time comparison, rolling window, trend line, forecast) are in the first
   release. This draft adds a ``forecast`` control to the Analysis group.
#. **Library tree** is a table in the design store, beside the design and version tables.
#. **AI draft assistant** is a TiB group in Question and Designer, hidden unless a key is configured.
#. **BI Monitor** is a surface of the BI module.
#. **Public link** is a reviewed switch under Publish, off by default.

Storage and language (owner clarification, 2026-11-29)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* All local application files are Firebird databases (``.fdb``); SQLite is no longer the local store. The design
  store is ``designs.fdb`` (the earlier ``designs.db`` name is superseded) and holds DDN, versions, save points,
  bindings, assets and the library tree.
* Application configuration stays in the local configuration database (``user_configuration.fdb``).
* Result sets and refresh sets are kept in a further Firebird database, separate from the configuration.
* PSQL (Firebird procedural SQL) is the query language until ScratchBirdSQL replaces it. The shared structured query
  model remains the single abstraction, translated per target; it is not yet expressed in SBsql.
* ``AGENTS.md`` was amended on 2026-11-29 to match (``designs.fdb``, Firebird local files, PSQL). The existing
  SQLite ``designs.db`` data needs a migration.
* Everything created for this project, including these documents, the mockups and the new icons, is under the
  PostgreSQL Licence. A third-party item needs its licence and attribution recorded before it is referenced.

13. Traceability
----------------

Every control above cites a donor function ID or a Data Navigator decision. A control with no reference is a defect.
Verified 2026-12-02 by ``tools/generate_analytics_traceability.py`` against ``spec_data.py``: the surface, tab, group and control counts
below are correct; the 54 forms are 51 assigned to surfaces plus FM52 to FM54 (Application Settings or deferred, now Analytics
Settings). The new counts are generated into ``design_assets/analytics/analytics_traceability.md``.
Counts in this draft:

* Surfaces: 7; TiB tabs: 18; groups: 68; controls: 213.
* Menus: 6 BI menus plus 3 merged project menus.
* Forms and dialogs: 54 (FM01 to FM54).

