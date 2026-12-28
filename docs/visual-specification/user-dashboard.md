# User Dashboard: work areas, icon bars and dialogs

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **User Dashboard** (navigator: none (full width)). The written requirements are in `docs/USER_DASHBOARD.md` and stay the contract: a control tagged `UD-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/USER_DASHBOARD.md; benchmarks: Grafana, Datadog, Google Workspace home, Windows widgets.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Dashboard](#user-dashboard-dashboard) | The first page: what needs attention, what is running, my work. | 2 | 14 | 10 | 1 / 0 |
| [Customise](#user-dashboard-customise) | Choosing and arranging tiles. | 3 | 21 | 13 | 1 / 0 |

## <a id="user-dashboard-dashboard"></a>Dashboard

The first page: what needs attention, what is running, my work.

**State (audit of 2026-12-28): Partly built.** There is no icon bar for this module (nav: none), matching the spec. Nothing seen running in a browser.

Works now: Attention: Open, Acknowledge; Customise link (open mode); From Data Developer attention items (producer dd_attention.py posts to the feed); Tiles: session, connections, attention, database health, quick starts, my work, organisation; Locked, resting and minimised modes; automatic refresh by poll interval.

Specified but not built: Refresh button; Full screen; Compact; Snooze; Filter tab: Only mine, By module, By severity; Tiles in spec: Machines (host says Health Reporter not built), Running jobs (running_now has no source), Landscape tile (no tile); Incidents and On call tiles have data from the host but no band: they draw as "not available".

Window: icon bar above; none (full width) on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-user-dashboard-dashboard.html` of the visual specification.

### Tabbed icon bar

**Dashboard**

* View: Refresh **[NEW]**, Full screen **[NEW]**, Compact **[NEW]**
* Attention: Acknowledge **[NEW]**, Snooze **[NEW]**, Open **[NEW]**, From Data Developer: schedules, capture flows, replication, pipeline runs `DD-D17`
* Customise: Customise **[NEW]**

**Filter**

* Show: Only mine **[NEW]**, By module **[NEW]**, By severity **[NEW]**

### Proposed additions awaiting an owner decision (10)

* Refresh (Dashboard / View)
* Full screen (Dashboard / View)
* Compact (Dashboard / View)
* Acknowledge (Dashboard / Attention)
* Snooze (Dashboard / Attention)
* Open (Dashboard / Attention)
* Customise (Dashboard / Customise)
* Only mine (Filter / Show)
* By module (Filter / Show)
* By severity (Filter / Show)

### Dialogs opened from here

* **Snooze attention item** (Simple input; planned; No snooze method, route or control; only acknowledge.). Fields: Item; Until. Buttons: Cancel, Snooze.

## <a id="user-dashboard-customise"></a>Customise

Choosing and arranging tiles.

**State (audit of 2026-12-28): Partly built.** Customise is a view of the dashboard page, not a designer tab.

Works now: Move (up/down); Show/hide per tile (Remove equivalent); Locked settings (Show everything/Status only/Hide); Save; Cancel; Reset to the standard dashboard; Quiet hours; Mute alert source (connections only); Journal retention.

Specified but not built: Add tile gallery; Resize; Duplicate; Preview locked; Tile settings: Source, Scope, Refresh cost, Colour, Size, Title, Click target, Permission; Save/Load/Export layout as.

Window: icon bar above; none (full width) on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-user-dashboard-customise.html` of the visual specification.

### Tabbed icon bar

**Customise**

* Tiles: Add tile, Remove, Move, Resize **[NEW]**, Duplicate **[NEW]**
* Locked: Locked settings, Preview locked
* Layout: Save, Cancel, Reset

**Tile**

* Source: Source **[NEW]**, Scope **[NEW]**, Refresh cost **[NEW]**
* Look: Colour **[NEW]**, Size **[NEW]**, Title **[NEW]**
* Click: Click target **[NEW]**, Permission **[NEW]**

**Share**

* Layouts: Save layout as **[NEW]**, Load layout **[NEW]**, Export layout **[NEW]**

### Proposed additions awaiting an owner decision (13)

* Resize (Customise / Tiles)
* Duplicate (Customise / Tiles)
* Source (Tile / Source)
* Scope (Tile / Source)
* Refresh cost (Tile / Source)
* Colour (Tile / Look)
* Size (Tile / Look)
* Title (Tile / Look)
* Click target (Tile / Click)
* Permission (Tile / Click)
* Save layout as (Share / Layouts)
* Load layout (Share / Layouts)
* Export layout (Share / Layouts)

### Dialogs opened from here

* **Tile settings** (Simple input; partly built; Per-row Show and While locked only; no Source/Scope/Colour/Size/Click target.). Fields: Source; Scope; Colour; Size; Click target. Buttons: Cancel, OK.

## Audit of 2026-12-28

Code read by four reviewers against the specification data, with a sample of findings re-checked by hand. Nothing was seen running in a browser. A control counts as built only when its handler calls a back-end route that exists.

### Defects found in the code (6)

* **Important.** The host now sends real data for the incidents and on_call tiles (summary.py _work, tiles.py source Project Manager) but UserDashboard.draw has no case for them, so they fall to WaitingBand, which renders "not available" plus view.reason (undefined for state ok). The data is never shown. Their tile action open_project_manager is also not handled by ShellUserDashboard.onAction. (`web/pgadmin/static/js/cdeadmin_ui/user_dashboard/UserDashboard.jsx:380`; Read draw() switch, WaitingBand/Unavailable, summary.py:108-153, tiles.py:131-146 and ShellUserDashboard.jsx:45-53; not run in a browser.)
* **Important.** Attention Open for any item calls onAction(open_attention_item) and the shell opens data-navigator, ignoring item.action. Producers now post actions {open: asset}, {open: health}, data_developer actions (assets.py:619, system_checks.py:107, health_reporter/delivery.py:64), so Open on those items goes to the wrong module. (`web/pgadmin/static/js/cdeadmin_ui/user_dashboard/ShellUserDashboard.jsx:49`; Read ShellUserDashboard.onAction (item argument unused) and the feed.post calls.)
* ALERT_SOURCES lists only connections, but the feed now carries sources assets, systems, data_developer and health_reporter, which therefore cannot be muted from Customise (alerts.py honours muted_sources for any source). (`web/pgadmin/static/js/cdeadmin_ui/user_dashboard/CustomiseDashboard.jsx:36`; Read CustomiseDashboard.jsx and alerts.py:90.)
* Not-built list says On call and Open incidents sources, a second attention producer and per-tile permissions are absent; code has the PM sources (summary.py), producers in assets/systems/data_developer/health_reporter, and a permission on change_in_flight (tiles.py:140). (`docs/USER_DASHBOARD.md:240`; Compared doc line 240 with tiles.py and feed.post callers.)
* UserDashboard.jsx and CustomiseDashboard.jsx import Box and ButtonBase from @mui/material directly (unified-design rule 9, design-system primitives only). (`web/pgadmin/static/js/cdeadmin_ui/user_dashboard/UserDashboard.jsx:19`; grep @mui in the module folders.)
* GET /user_dashboard/attention and POST attention/seen have no client method or caller in the front end (only acknowledge is wired); spec Snooze has no route at all. (`web/pgadmin/cdeadmin/user_dashboard/routes.py:283`; grep in static/js for attention and seen.)

### Built but not in the specification (7)

* Quiet hours and per-source mute for desktop notifications
* Activity journal retention setting
* Modes: open, resting (idle), locked, minimised; idle rest cover
* Tray and desktop notification bridge (Electron)
* Quick starts band, My work (favourites and recent connections), Database health band, Organisation (no master) band
* Last-good (stale) handling and unreachable marking
* Routes with no client: GET /user_dashboard/attention and POST attention/seen

### Not checked

* Nothing was run in a browser
* Electron tray/notification behaviour (docs say only a fake Electron was used)
* Whether the shell shows the Applications menu above the resting cover

## Requirement traceability

No requirement table of this form was found in the module specification.

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `DD-D17` | Dashboard / Dashboard / pipeline runs |
