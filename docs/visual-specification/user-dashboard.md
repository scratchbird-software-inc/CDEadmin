# User Dashboard: work areas, icon bars and dialogs

*Documentation last reviewed: 27 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **User Dashboard** (navigator: none (full width)). The written requirements are in `docs/USER_DASHBOARD.md` and stay the contract: a control tagged `UD-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/USER_DASHBOARD.md; benchmarks: Grafana, Datadog, Google Workspace home, Windows widgets.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Dashboard](#user-dashboard-dashboard) | The first page: what needs attention, what is running, my work. | 2 | 14 | 10 | 1 / 0 |
| [Customise](#user-dashboard-customise) | Choosing and arranging tiles. | 3 | 21 | 13 | 1 / 0 |

## <a id="user-dashboard-dashboard"></a>Dashboard

The first page: what needs attention, what is running, my work.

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

* **Snooze attention item** (Simple input; planned). Fields: Item; Until. Buttons: Cancel, Snooze.

## <a id="user-dashboard-customise"></a>Customise

Choosing and arranging tiles.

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

* **Tile settings** (Simple input; planned). Fields: Source; Scope; Colour; Size; Click target. Buttons: Cancel, OK.

## Requirement traceability

No requirement table of this form was found in the module specification.

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `DD-D17` | Dashboard / Dashboard / pipeline runs |
