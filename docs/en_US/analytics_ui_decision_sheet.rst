BI module: owner decision sheet
===============================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked that day: the form reference codes this page cites exist, and the source files and `cde_` table names it names exist in the repository. This page describes the first-pass BI that the Analytics module supersedes (`docs/ANALYTICS_MODULE.md`, AD-15: those surfaces are retired once the owner accepts the conversion report). The behaviour described was not re-run.*

Source: ``analytics_ui_specification.rst`` section 12. Nothing here is approved until
you mark it. For each decision, tick one option (or write your own under
*Answer*). "Draft" is what the specification currently assumes; "Suggest" is my
recommendation. Where they differ, the reason is given.

Mark with ``[x]``. Add notes on the *Answer* line.

.. contents::
   :local:
   :depth: 1

D1. Dashboard Designer: surface or application
----------------------------------------------

Affects: module structure, registered actions, how editing is authorised.

* [X] A. Separate surface (action application ``bi-designer``) inside the BI
  module, reached only from an authorised item on the viewer. *(Draft, Suggest)*
  Keeps the viewer display-only as required by the dashboard separation
  direction.
* [ ] B. Separate launcher in the dock. Easier to find, but weakens the
  "editing is reached from the viewer's authorised menu item" rule.

Answer: ____________________

D2. Question surface: one surface or two
----------------------------------------

Affects: Question TiB layout, permissions (view versus edit).

* [X] A. One Question surface with an Edit/Explore toggle. *(Draft)*
  Fewer surfaces; mirrors Metabase's notebook/explore split.
* [ ] B. Separate read-only Question viewer plus an editor, as for dashboards.
  *(Suggest)* Consistent with the dashboard pattern and lets a view-only user
  never see edit controls.

Answer: ____________________

D3. Menu set
------------

Affects: menu registration and positional indices.

* [X] A. Library, Edit, View, Query, Dashboard, Share (6 BI menus plus 3 merged
  project menus). *(Draft, Suggest)*
* [ ] B. Different names or order: ____________________

Answer: ____________________

D4. Collections versus tags
---------------------------

Affects: library tree, storage (see D9), search and filters.

* [X] A. Both: collection hierarchy plus cross-cutting tags. *(Draft, Suggest)*
* [ ] B. Collections only.
* [ ] C. Tags only.

Answer: ____________________

D5. Deleting items: trash or immediate
--------------------------------------

Affects: Library actions, permissions, typed-confirmation form.

* [X] A. Trash with typed permanent delete (Metabase style). *(Draft, Suggest)*
  Matches the project rule of least-destructive-first.
* [ ] B. Immediate delete after confirmation (Superset style).

Answer: ____________________

D6. First-release chart catalogue
---------------------------------

Affects: viewer profiles, chart-type picker, DDN dialect work.

Proposed set (19): table, pivot, number, trend, progress, gauge, bar, line,
area, combo, scatter, waterfall, pie, donut, funnel, treemap, heatmap, box plot,
histogram. Deferred: maps, flows, small multiples, forecast, annotations.

* [X] A. Accept the proposed set. *(Draft, Suggest)*
* [ ] B. Accept with these changes: add ____________  remove ____________

Answer: ____________________

D7. New icons (52 proposals)
----------------------------

Affects: icon catalogue (255 slugs today), DN-24 icon rule, licensing.
The list is in specification section 9.

* [X] A. Approve all 52 for design and licensing review. *(Suggest)*
* [ ] B. Approve some: ____________________
* [ ] C. Reuse existing icons only (94 already exist) and rework the TiB.

Answer: ____________________

D8. Forecast and advanced analytics
-----------------------------------

Time comparison, rolling window, trend.

* [ ] A. Later release. *(Suggest)* Needs the shared query model settled first.
* [X] B. Release one. (Owner follow-up, 2026-11-29: forecast is in the current release.)

Answer: We are using the local configuration database ie firebirdsql for now.
This would hold configuration in one database, result sets, refresh sets in another while
PSQL will be the language of choice until we switch it out with ScratchBirdSQL

D9. Where the library tree lives
--------------------------------

The design store holds identity and versions; the collection hierarchy needs a
table, so this is part of the storage redesign.

* [X] A. A tree table in ``designs.fdb`` (Firebird; the owner means ``.fdb``, not SQLite) alongside the design tables.
  *(Suggest)* Same portable schema; moves to SBsql with the rest.
* [ ] B. A separate library store.
* [ ] C. Decide during the storage redesign.

Answer: ____________________

D10. AI draft assistant placement
---------------------------------

* [X] A. A TiB group in Question and Designer, hidden unless a key is
  configured. *(Draft, Suggest)*
* [ ] B. A drawer or panel instead of a TiB group.
* [ ] C. Not in the first release.

Answer: ____________________

D11. BI Monitor
---------------

* [X] A. A surface of the BI module. *(Draft)*
* [ ] B. A page of Application Settings. *(Suggest, only if it is purely
  operational)* It tracks alerts, delivery and the dashboard server, which are
  administration rather than analysis.

Answer: ____________________

D12. Public link scope
----------------------

Superset has no anonymous public link; Metabase does.

* [X] A. Keep as a reviewed switch under Publish, off by default. *(Draft,
  Suggest)*
* [ ] B. Omit in the first release.

Answer: ____________________

Summary of Suggest versus Draft
-------------------------------

Where my suggestion differs from the current draft: D2 (separate viewer), D11
(Application Settings). Everything else suggests keeping the draft. These are
recommendations, not decisions; once you answer I will update
``spec_data.py``, the mockups and the specification together.
