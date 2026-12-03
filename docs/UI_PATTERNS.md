# Module interface patterns

**Status: draft for owner review, 3 December 2026. Not yet approved.** The shared rules for how every module looks and behaves: its Home, its menus, its drawers and its icon bar. Each module's own design (its surfaces, menus, tabs and mockups) follows this and is in its own document. PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new document, written that day.*

This builds on `docs/en_US/ui_unified_design.rst`, `docs/en_US/project_shell_behaviour.rst` and the Analytics mockups (`docs/en_US/design_assets/analytics/`). It does not replace them.

## 1. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| UI-D1 | **Every module has a Home: a real first tab that is always there,** showing live content. Opened items (a job, a model, a pipeline) open as further tabs; Home stays and is where the module starts and returns to. No module opens to an empty area with one button. |
| UI-D2 | **Home is built from standard bands in the same order in every module, plus the module's own tiles,** on the same tile system as the user dashboard (`docs/USER_DASHBOARD.md` section 4), so a user can customise it. |
| UI-D3 | **Left drawers are not all trees.** Data & Engine Manager, Analytics, Project Manager, Design & Planning and **Health Reporter** use a tree. **Reporting** uses a **library** and **Data Developer** a **streams board**. (A health tree is a tree because the estate is a nested hierarchy; see `docs/HEALTH_REPORTER.md` HR-ORG.) |
| UI-D4 | **Designs are HTML mockups plus a spec table per surface,** the method used for Analytics, produced by `tools/ui_mockups/` and kept with the documents. |

## 2. The module frame (unchanged)

* A module is a **complete workflow**. Choosing it installs its menus, tabbed icon bar (TiB), drawers and status line, ready to work; leaving it removes them and restores the next one's.
* A module may open a **specialised surface** as a sub-tab when the workflow differs; a module launched from another keeps its own layout.
* The frame: top menu (≤ 8 menus so it never wraps), dock of modules, the module's TiB (3 to 4 tabs per surface; icon buttons with localised hover text), left drawer, work area, optional right drawer, status line.

## 3. The Home (UI-D1, UI-D2)

### 3.1 The standard bands, in order

| Band | Content | Rules |
| --- | --- | --- |
| **At a glance** | 3 to 6 figures about the module's world (for example connections defined, connected, dropped) | Each is a link to the filtered list; "unknown" is shown as unknown, never as zero |
| **Continue where you left off** | Up to 5 recent items or open work, with their state and time | The user's own; opens the item as a tab |
| **Needs attention** | Up to 5 items the module wants a person to look at, worst first | Fed by the attention feed filtered to this module (`docs/USER_DASHBOARD.md` section 6); each has a plain reason and a link |
| **Start something** | 4 to 8 tiles: wizards, templates, "open a file", "try the sample" | Each tile names what it does in a few words and what it creates; the first tile is the most common task |
| **Module tiles** | The module's own live panels (database health, backup proof, running jobs) | Free-form; same tile contract as the user dashboard |
| **Learn** | The sample data, a short tour, a tip | Collapses to one line after the first week or when the user hides it |

### 3.2 First run and returning

The same bands reorder to fit the person: a **new user** sees *Start something* and *Learn* first with *Continue* and *Needs attention* showing their empty states; a **returning user** sees *At a glance*, *Needs attention* and *Continue* first. The change is by use, not by a setting, and the user can override the order.

### 3.3 Empty states: never blank

A band with nothing in it still says something useful: what would appear here, and one action ("No recent work. Open a table or start a query."). Nothing shows an empty box.

### 3.4 Behaviour

* Home loads without waiting on a slow source; a tile shows "as of <time>" and its last value, marked stale, if its source is slow or down.
* Tiles use the tile contract: scope, source, locked setting, freshness, permission, cost, attention, action.
* **Customise:** the user can hide a band, reorder bands and tiles, add a tile, and reset to the default. Edits happen through Home's own Customise group and the dashboard designer, not inline in a viewer.
* **Resident modes:** when Robin is Resting or Locked, a module Home follows the tiles' *locked* settings (`docs/USER_DASHBOARD.md` section 3).
* Closing every other tab returns to Home. Home cannot be closed.

## 4. Drawers (UI-D3)

| Type | Used by | What it is |
| --- | --- | --- |
| **Navigator (tree)** | Data & Engine Manager (Data Navigator), Analytics (Job Navigator), Project Manager (Work Navigator), Design & Planning (Design Navigator), Health Reporter (Monitor Navigator) | A tree of the module's main things, with the module's own toolbar and breadcrumb |
| **Library** | Reporting | A filterable list: templates, drafts, awaiting sign-off, sent; filters and saved views on top |
| **Board** | Data Developer | A grouped list of comparisons, deployments, pipelines, capture flows and replication links, grouped by state, with counts |

Every drawer is named for its module. The tree conventions are the Data Navigator's (30-pixel rows, circled toggles, full-width active row, icon-only toolbar with hover text). A Health Reporter tree rolls the worst status up to every parent so a single failing service is visible from the top.

## 5. Menus

* Each module has up to **five of its own menus**, one of which is **View** (same meaning everywhere); **Edit** appears where the module edits documents or designs (otherwise editing actions sit in the module's own menus); then the global **Applications**, **Window** and **Help**. That keeps the top menu to eight or fewer.
* Menu items name the action, never the engine. Items that do not apply are absent, not greyed, except where a reason helps and is shown.
* The top menu never wraps (≤ 8 menus).

## 6. The tabbed icon bar

* Surface tabs: 3 to 4, each a set of groups of icon buttons with hover text.
* The Home surface's TiB has a **Home** tab (a *Create or connect* group, a *Start* group, a *Customise* group) and a **View** tab.
* Descriptions of every surface's tabs, groups and controls are kept in the machine-readable form used for Analytics: a tab is `Name: group; group`, a group is `Name (control, control)`, tabs separated by ` // `.

## 7. Right drawer and status line

The right drawer shows the selected item's properties, history or inspector; on Home it shows What's new and tips (and can be closed). The status line shows the module, the current item and counts, and carries no controls.

## 8. Quality rules for every module

1. Plain language everywhere; no raw technical terms or raw JSON as a control.
2. Every module installs on entry and removes on exit with no stale menus or icon buttons.
3. Every string is localised; the fifteen locales switch without a restart.
4. Icon-only buttons have localised hover text and a keyboard path.
5. Light and dark; colour is never the only signal (status has a shape or word).
6. Home and every surface work at 1024 pixels wide and scale to smaller windows.
7. Tests can open any surface from fixture data, and the mockup is the visual reference.

## 9. How the designs are made

`tools/ui_mockups/build_all.py` writes the mockups from small descriptions, using the shell's chrome (`chrome.css`, `chrome.js`) and the Home pieces (`home.css`, `lib.py`). Each mockup is labelled as fixture data and kept in `docs/en_US/design_assets/<module>/`. A module's design document lists its surfaces with the spec table of section 6 and links its mockups.
