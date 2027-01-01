# User dashboard

**Status: draft for owner review, 3 December 2026.** Not yet approved. The frame, the attention feed, Customise and the tray are built (section 10d; refreshed against the code on 6 December 2026, see the next section); the sources of six tiles and the master are not. PostgreSQL Licence.

*Documentation last reviewed: 6 December 2026, for Alpha 0.4 (in preparation, not yet released). Written 3 December 2026; the status statements (sections 5 and 10d) were checked against the code on 6 December 2026.*

## Refresh, 6 December 2026

Status statements were re-read against `web/pgadmin/cdeadmin/user_dashboard/` (`tiles.py`, `summary.py`, `attention.py`, `layout.py`, `routes.py`, `alerts.py`, `view.py`) and `web/pgadmin/static/js/cdeadmin_ui/user_dashboard/`. Owner decisions and requirement text are unchanged. Test runs on 6 December 2026: `test_user_dashboard_layout_attention.py` 28 passed, `test_user_dashboard_view.py` 33, `test_user_dashboard_summary.py` 7, `test_session_reports_state.py` 5, `UserDashboard.spec.jsx` and `UserDashboardLayout.spec.jsx` 49 together, `attentionTray.test.js` 7 (`node --test`); the counts in section 10d hold.

**Changed (id: old -> new, evidence):**

* Status line: "nothing built except the empty page" -> frame, attention feed, Customise and tray built (code reachable from the page, tested). Evidence: `tiles.py` `CATALOG` (12 tiles), `routes.py` (`/cdeadmin/user_dashboard/summary`, `layout`, `attention`), `UserDashboard.spec.jsx`.
* Section 5, Connections "Needs: a live connected count independent of an open tree": needed -> built (code, tested). Evidence: `connection_state/service.py` `summary`, `data_studio/studio.py` reports sessions (`report_session`), `test_session_reports_state.py`.
* Section 5, Needs attention "Needs: one attention feed": needed -> built, one producer (connection state). Evidence: `attention.py` (`AttentionFeed`, `attention_listener`), `test_user_dashboard_layout_attention.py`. A second producer: not built (no other module calls the feed; `grep AttentionFeed` outside `user_dashboard/` is empty).
* Section 5, My work "Needs: none known": -> partly built: favourites and recent connections only. Evidence: `routes.py` `my_work`. Recent SQL, jobs, diagrams, projects: not built (see "Not built").
* Section 5, Quick starts: -> built. Evidence: `summary.py` `QUICK_STARTS`.
* Section 5, Organisation: -> empty state only ("No master registered"). Evidence: `summary.py` (`registered: False`), `UserDashboard.jsx`.
* Section 10d "Not built", Session sign-in (first pass wording corrected in the second pass): the route reads `last_login_at` and `current_login_at` from the signed-in user (`routes.py` lines 173-174) with `getattr(..., None)`, but **nothing in the product defines or sets them**: the `User` model (`web/pgadmin/model/__init__.py`) has no such column (it has `login_attempts` and `locked` only), no Flask-Security trackable setting is configured, and no other code writes a login time (`grep` over `web/pgadmin` finds the two names only in `user_dashboard/routes.py`). So in the product the route passes `None`, `summary.py` `_session` returns no time signed in, no session length and no last sign-in, and the Session tile shows the dashes (`UserDashboard.jsx` `SessionBand`). Only the tile's formatting is covered, by `test_user_dashboard_summary.py` with injected datetimes. This is a gap against the Session row of section 5; the source is absent, not merely unverified.

**Checked and confirmed unchanged:**

* Activity journal retention (6 December 2026): Customise dashboard has a row "Keep my activity journal for (days)" (1 to 365) that reads and sets the user's own retention through `GET/PUT /cdeadmin/activity/retention`; it saves on its own, not with the layout. The row is hidden when the client has no journal methods. Tests: `UserDashboardLayout.spec.jsx`, `test_activity_producers.py`.
* Per-tile permissions (6 December 2026): **the mechanism is built and one tile names a permission.** `user_dashboard/routes.py` `held_tile_permissions` asks the signed-in user (`has_permission`, so an Administrator holds all) for each permission a tile names and passes the set to the view and to the layout answer, so a tile the user may not see is absent from the dashboard and listed in Customise as "hidden: permission needed", and it returns with the permission (before this the routes passed none, so a tile that named a permission would have been hidden from everyone). `change_in_flight` names `tools_schema_diff`, the Schema Comparison permission the product already enforces. **The other tiles name none**: the modules they read (Analytics runs, the monitoring collectors, Health Reporter, Project Manager, the master) have no view permission in code yet; the proposed keys are in `docs/PERMISSION_REGISTER.md`. Tests: `tools/tests/test_user_dashboard_view.py`.
* Database health has a source since 11 December 2026 (`health.py`: the collections each user has switched on; not run live; trends still wait for the shared history store). Five tiles without a source (Running now, Machines and processes, On call and due soon, Open incidents, Change in flight): still `WAITING` in `summary.py`; each answers `unavailable` with its reason, never zero.
* 15-language catalogue: only `menu.window.user_dashboard.text` and `.hint` are in `ui_catalogs.json` (15 locales). The page's own text uses `gettext('...')` in `UserDashboard.jsx` and `CustomiseDashboard.jsx`; none of those strings (for example "No master registered", "You are editing your dashboard") is in the shell catalogue (132 keys per locale) or the 14-locale gettext section (705 keys), so the page is English only.
* Activity journal writers: the journal has `query_run`, `operation_applied` and `job_run` methods, but the only caller outside its tests is the connection state listener (`journal_listener`, attached in `routes.py`). No query or job writer is attached.
* Tray: `runtime/src/js/attentionTray.js` exists with 7 passing fake-Electron tests; not run in a real Electron window (unverified 2026-12-06, nothing new looked at). Windows and macOS: not qualified.
* Browser-check statements (3 and 4 December): not repeated on 6 December; they stand as dated records.

**Could not decide:** (Session's last sign-in is now decided: not populated, see above;) the Customise-as-designer-tab owner question (a decision, not a status); anything in a running Electron window.

### Second pass, 6 December 2026

* Session last sign-in: decided, not populated (see the corrected bullet above; `routes.py`, `summary.py`, `UserDashboard.jsx` `SessionBand`, the `User` model). No test run in this pass.
* Sections 1 to 10c: factual statements re-read; no further change. Section 6 (tray, notifications): matches the first-pass check, "Linux is built and checked here" unchanged and Windows and macOS not qualified. Section 8 "A locked dashboard never shows a value its tile marks hidden" and section 7 (master) are design rules, not status; not tested here. Section 9 "Trend history ... is in memory today": **could not decide**; no database dashboard or collector history store was found under `web/pgadmin/cdeadmin/` by file name, and the provider monitoring code (`providers/postgresql/monitoring.py`) was not read. Section 10d "The route ... returns that view" and the decisions moved to the host: confirmed by the module list in the refresh above (`view.py`, `alerts.py`, `tiles.py`).
* The review of the 3 and 4 December browser notes is unchanged (not repeated).

### Build status of the dashboard screens (moved here from the generated `UI_USER_DASHBOARD_SCREENS.md`, which a generator rewrites)

Read from `web/pgadmin/static/js/cdeadmin_ui/user_dashboard/CustomiseDashboard.jsx`, `layout.js` and `web/pgadmin/cdeadmin/user_dashboard/layout.py`, `routes.py`. The mock-ups are the design; this table says what the code does. Tests: `UserDashboardLayout.spec.jsx`, `tools/tests/test_user_dashboard_layout_attention.py` (both pass, 6 December 2026). Not seen in a browser on 6 December 2026.

| Screen | Code | What is built | What is not built |
| --- | --- | --- | --- |
| Customise (`10-edit-tiles`) | Exists, reachable from the dashboard page in the open mode, tested | Banner ("You are editing your dashboard"), move up and down, show or hide, per-tile locked view (full, status only, hide), alert quiet hours and per-source mute, Save, Cancel, Reset to the standard dashboard (whole dashboard); server-validated layout (`GET`, `PUT`, `DELETE /cdeadmin/user_dashboard/layout`); "hidden: permission needed" listing | Opened as a **view of the dashboard page, not a designer tab** (owner decision 2 is not yet met; owner to confirm); no Tile settings right drawer, no Preview locked, no per-tile refresh, permission, source or click-target fields, no per-tile reset (decision 4, open) |
| Add a tile (`11-add-tile`) | None | Nothing | The whole gallery (tiles removed earlier, Analytics dashboards and charts, other modules' tiles); a hidden standard tile is shown again with Show in Customise instead |

## 1. What it is

The user dashboard is the page Studio opens on and the page it rests on. It has three jobs, and one tile set serves all of them.

| Use (owner, 2026-12-03) | What the dashboard is | What it must be good at |
| --- | --- | --- |
| **(a) Periodic tool**, started and stopped when needed | A launchpad | What needs my attention since I was last here; recent work; quick starts |
| **(b) Resident application**, minimised or locked, running for weeks | A locked wallboard that grows to cover the whole application area and hides everything else; a password unlocks it | Calm, readable at a distance, cheap to run, tells me when something breaks |
| **(c) Linked to a master**, one of many Studio instances across a company | The same dashboard with a wider scope: this instance, and what the master serves | Showing the organisation's databases and machines without making a local Studio depend on the master |

Rules that already exist and apply here (from `AGENTS.md`): dashboards are **display-only**; layout and binding edits happen only in the separate dashboard designer,
opened from an authorised menu item; collectors run on their own connections, **independent of viewers and user sessions**; collector access is not viewer
authorisation; a measure that cannot be taken says so and is **never shown as zero**; credentials never appear in a design.

## 2. Owner decisions, 2026-12-03

1. **What a locked dashboard shows by default:** a **default standard dashboard** that the user can configure and customise. There is no separate "locked view": the locked dashboard is the user's dashboard, with a per-tile setting for what stays visible while locked (section 5).
2. **Monitoring continues while locked.** Collectors keep running and alerts keep firing when the application is locked or minimised.
3. **The master is a separate product:** effectively a headless, or limited-interface, Studio with an expanded API. Studio is a client of it, never the other way round, and a local Studio works fully without one.
4. **Tray and notification alerts are in scope for Alpha 0.4.** Examples given: the Data & Engine Manager reporting that a connection has dropped; the monitoring module reporting that a process has failed on a machine being monitored.

## 3. Modes

| Mode | Shown when | Behaviour |
| --- | --- | --- |
| **Open** | The user signs in, or chooses "User Dashboard" | A page in the shell among the other tabs; every control available that the user's permissions allow |
| **Resting** | The user chooses "Rest on dashboard", or the idle timeout expires | The dashboard covers the entire application area (side menu, drawers, tab bar and menus are hidden). Tiles keep refreshing. Nothing can be edited |
| **Locked** | The user locks the session, or the lock timeout expires | **Only the work area, filling the whole window** (owner, 2026-12-03): no menu, icon bar, module launcher, drawers or status line. Tiles show only what their locked setting allows, drawn larger to fill the space. **Any click or key press opens the unlock dialog** (user name and password). Collectors and alert delivery continue |
| **Minimised** | The window is minimised | The tray or taskbar item shows the worst current status colour and an unread count; refresh slows to the minimised rate; alerts still raise notifications |

Leaving Resting or Locked returns to the tabs the user had open. After a crash or a restart Studio comes back **Locked** on the dashboard, not to an empty window.

## 4. The tile contract

Every tile declares the following, so a tile can serve all modes and both scopes.

| Field | Meaning |
| --- | --- |
| `scope` | `local` (this Studio) or `master` (served by the master). A tile may offer both and let the user choose |
| `source` | The existing store or service the tile reads. A tile never runs a query against a user database on its own initiative; live checks of databases happen only through collectors the user has enabled |
| `locked` | What shows while locked: `full`, `status` (a status colour and a count, no names or values) or `hidden`. The standard dashboard sets a default per tile; the user can change it per tile |
| `freshness` | Every tile shows "as of <time>". If its source is unreachable it says so and keeps showing the last value marked stale; it does not show zero |
| `permission` | The permission needed to see it; a tile the user may not see is absent, not blank |
| `cost` | A refresh interval for Open, a slower one for Resting and Locked, the slowest for Minimised |
| `attention` | Whether the tile can raise an attention item (section 6), and at what severity |
| `action` | Where a click goes (the connection, job, alert or module the tile is about). Opening a tile while locked first needs the password |

## 5. The default standard dashboard

Proposed tiles for the owner to accept, cut or reorder. "Source today" is what I believe exists and **must be checked before build**; "needs" is new work.

| Tile | Shows | `locked` (proposed) | Source today | Needs |
| --- | --- | --- | --- | --- |
| **Session** | Signed-in user, time signed in, last sign-in, lock state | `hidden` | Session service, shell lock state | A stored last-sign-in time per user (the route reads `last_login_at` and `current_login_at`, but no code or model field provides them, so the tile shows dashes: checked 2026-12-06) |
| **Connections** | Defined connections; connected now; failed or needing verification; by database type | `status` | Endpoint registrations and verification state | A live "connected" count that is independent of an open tree (built 4 Dec: session layer reports; `connection_state/`) |
| **Needs attention** | Alerts that fired, dropped connections, failed runs, approvals waiting for me, unread notifications | `status` | Analytics alerts and subscriptions (off by default), shell notifications | One attention feed that every module writes to (section 6) (feed built, `attention.py`; only the connection producer writes to it, 6 Dec) |
| **Running now** | Running or just-finished refreshes, ETL and CDC runs, quality checks; state and duration | `status` | Analytics job runs; ETL, CDC and quality runs in their own stores | A common run-state summary read model |
| **Database health** | One status tile per monitored connection with the engine's own headline measure; links to that database's own dashboard | `status` | Existing per-engine dashboards and collectors | Persistent history (today the trend history is in memory only) |
| **Machines and processes** | Hosts and processes being monitored and which have failed | `status` | Nothing yet (`health_reporter/` has only the Nagios configuration parser and resolver, 6 Dec) | The Health Reporter module and its collectors |
| **My work** | Recent SQL, recent jobs, diagrams and projects; uncommitted project changes | `hidden` | SQL history, project store, job library | Connections built (favourites, recents via the activity journal); the other sources not built, 6 Dec |
| **On call and due soon** | Who is on call now, my work items due soon, renewals and expiries coming | `hidden` | Project Manager (`PM-SCH`, `PM-WI`, `PM-AST-08`) | Project Manager built; **owner, 2026-12-03** |
| **Open incidents** | Open incidents with state and whether the report is written | `hidden` | Project Manager (`PM-INC`) | Project Manager built; **owner, 2026-12-03** |
| **Change in flight** | Open schema-comparison or diagram plans awaiting review | `hidden` | Schema Comparison sessions | A list of open plans |
| **Quick starts** | New query, new job, connect, open last project | not shown | Commands exist | None (built, `QUICK_STARTS` in `summary.py`) |
| **Organisation** (only with a master) | Fleet status, machines, shared alerts, as served by the master | `status` | Nothing yet (empty state only, 6 Dec) | The master (section 7) |

A user can add Analytics dashboards and charts as tiles, because those are displays. A user can remove tiles, move them, and set each tile's `locked`
value. The standard dashboard is a normal dashboard design: it is edited in the dashboard designer, kept in the user's store, and can be reset to the default.

## 6. Attention and tray alerts (in scope for Alpha 0.4)

One **attention feed** receives items from every module. An item has: source module, severity (`info`, `warning`, `critical`), a one-line plain-language message,
the object it is about, the time, whether it has been seen, whether it has been acknowledged, and where to go.

Examples the owner gave, as the first two producers:

* **Data & Engine Manager:** "Connection *Orders (PostgreSQL)* dropped." Cleared when the connection is re-established, with the clear shown in the feed.
* **Monitoring (Health Reporter):** "Process *nightly-backup* failed on *db-host-3*." Needs the monitoring module; until it exists the example cannot be produced.

Delivery:

* The **tray or taskbar item** shows the worst unacknowledged severity as a colour and the unread count, in every mode.
* A **desktop notification** is raised for `warning` and `critical` items while minimised or locked, with a quiet-hours setting and a per-source mute. While locked, the notification text follows the tile's `locked` setting (`status` shows "Studio: a connection dropped", not its name).
* Items are **not removed** by being seen; acknowledging is a separate act and is recorded.
* The mechanism differs on Linux, Windows and macOS. Linux is built and checked here; the platform teams must supply and qualify the others.

## 7. The master

Per owner decision 3 the master is a **separate product**, not a mode of Studio. This specification covers only what Studio needs from it.

* **Studio is the client.** It registers with a master by an explicit user or administrator action, with a named identity for the instance. Nothing about a local Studio requires a master, and a master that is unreachable only makes the `master` tiles stale.
* **Policy comes down, data goes up.** The master may set which connections and machines a Studio monitors, thresholds, who may unlock, and the locked defaults. Studio sends status and alert data the user's permissions and the master's policy allow, never credentials, queries or result data.
* **One alert, not two.** An alert raised locally and centrally is one item with a shared identity, and acknowledgements are synchronised.
* **Identity** is the organisation's, not a second password store: single sign-on where the master offers it, and the instance identity is revocable by the master.
* The **expanded API** the master offers is the master product's to specify. Studio should list what it needs from it here, and the master team then answers: registration, policy fetch, status and alert push, acknowledgement, and the organisation views (fleet, machines, shared alerts). Dashboard clients across the organisation are served by the master, using the display-only viewer rules in `docs/ANALYTICS_JOB_MODEL.md`.
* **Machines.** Monitoring machines and processes belongs to the Health Reporter module (`docs/MODULE_MAP.md`), which has no specification yet. The Organisation scope depends on it.

## 8. Security

* **Locked means locked.** Leaving Resting or Locked needs the password. Locking does not discard work in progress; a tab with unsaved changes is kept, not closed.
* Collectors keep their own connections while locked (owner decision 2). That means credentials needed for monitoring stay available to the collector process while the user interface is locked. Only connections the user has marked for monitoring while locked are monitored while locked (owner, 2026-12-03). The collector identity is never shown on the dashboard.
* A locked dashboard never shows a value its tile marks `hidden`, in the window, the tray tooltip or a notification.
* The dashboard never offers an administrative action. Actions open the relevant module, after unlocking.
* No tile sends data anywhere by itself. Alerts, e-mail and the dashboard server remain separately switched, as already specified.
* Row, column and domain security still waits for SBsql (`AGENTS.md`, 2026-12-02): no application-level stand-in here either.

## 9. Resident-use requirements

* **Cost.** Refresh intervals drop in Resting, Locked and Minimised; the dashboard stops redrawing when the window is hidden. A budget (processor and memory over seven days) is to be set and tested before the release gate.
* **History.** Trend history must survive a restart. It is in memory today. Until the ScratchBird history work resumes, one **shared local store with rollups** serves the database dashboards and Health Reporter (owner, 2026-12-03).
* **Long running.** A week of continuous running without growth in memory is a release-gate test.
* **Restart.** Come back Locked on the dashboard (section 3).

## 10. Decisions answered, 2026-12-03

1. **Locked defaults per tile:** as proposed in section 5.
2. **Timeouts:** rest after 10 minutes, lock after 30 minutes by default; an administrator or the master can set a maximum.
3. **Monitoring while locked:** only the connections the user has marked for it (opt-in per connection).
4. **Quiet hours** are off by default; a *critical* item always notifies.
5. **Master registration:** an administrator registers a Studio explicitly; until then the Organisation tile shows "No master registered" and how to register.
6. **Tiles in Alpha 0.4:** every tile of section 5, including Database health, Machines and processes, persistent trends and Organisation. Risks to carry: Machines and processes depends on the Health Reporter engine being built; persistent trends depend on the shared history store (`docs/DATA_ENGINE_MANAGER.md` DM-MON-04); the Organisation tile depends on the master application's API, which does not exist yet, so in 0.4 Studio can only show its registration and empty states unless the master team defines the API in time.
7. **Two tiles from Project Manager** (owner, 2026-12-03): *On call and due soon* and *Open incidents*, added to the standard dashboard (hidden when locked).
8. **Customise is a designer tab** with an explicit "you are editing" banner and a Save; the dashboard itself stays display-only (owner, 2026-12-03).

## 10b. Decisions from the gap review, 3 December 2026

Owner approved these proposed defaults from `docs/SPEC_GAP_REGISTER.md`:

9. **Resting and Minimised** (GAP-UD-01). In **Resting** every tile visible in Open mode is shown and refreshes, nothing is editable, and `locked` applies only to Locked mode. **Minimised** shows status only.
10. **Tile permissions** (GAP-UD-02). Each tile's `permission` is the **existing view permission of the module it reads**, named in the tile list and in the permission review (`docs/PERMISSION_REGISTER.md`).

## 10c. Decisions from the gap review, second round, 3 December 2026

11. **No tile resizing in 0.4** (GAP-UD-03). No resizing in 0.4: each tile type has a fixed size and the user can only move, hide and remove tiles.
12. **A tile the user may no longer see** (GAP-UD-04). A tile the user may no longer see is absent on the dashboard and shown in the designer list as "hidden: permission needed", so it returns if the permission does.

## 10d. What is built (3 December 2026)

The **frame** (phase 1 in part): the dashboard page, the four modes' rules, the tile contract and four tiles. Code: `web/pgadmin/static/js/cdeadmin_ui/user_dashboard/` (page, host, modes, tile contract) and `web/pgadmin/cdeadmin/user_dashboard/` (the tiles' data and the route `GET /cdeadmin/user_dashboard/summary`). Tests: `UserDashboard.spec.jsx`, `tools/tests/test_user_dashboard_summary.py`.

* **The page** replaces the shell's placeholder ("Select an application…") as the user dashboard (`BrowserComponent` passes it to the shell provider). It shows **You** (Session), **Connections at a glance** with **Needs attention** (the dropped and failed connections from the connection state service, each with a word and a glyph), **Start something** (Quick starts: new query, new job, connect, open last project, each opening the application the shell registers) and **My work**.
* **The tile contract** is code in the host (`user_dashboard/tiles.py`, moved there from `tileContract.js` on 4 December 2026): a tile that does not declare its scope, source, locked view and refresh cost is refused when registered. A tile the user may not see is absent, not blank. Every tile shows "as of"; a source that cannot be read shows its **last value marked stale**, or "not available" with the reason, **never zero**.
* **Locked** shows only what each tile's locked setting allows: Session, Quick starts and My work are hidden, Connections shows counts and a colour (no names, no errors), drawn larger, with any click or key asking to unlock; the user can override a tile's locked view. The shell's existing session lock decides when the page is locked.
* **Modes:** open, resting, locked and minimised are a small state machine (`reduceMode`): only open rests; activity ends resting but never unlocks; minimising remembers what to return to, and locking while minimised returns to locked. After a restart the dashboard comes back locked (`startMode`). Only the open mode allows editing and shows the shell's chrome; locked and minimised do not allow a tile's action.
* **Refresh** follows the mode: the connections tile every 10 s open and 30 s resting or locked, 120 s minimised. These factors (x1, x3, x3, x12) are placeholders until the owner confirms the defaults (UD decision 3).

**Resting** (built 3 December 2026): the dashboard covers the whole application area (a fixed cover above the shell; the user's tabs underneath are untouched), tiles keep refreshing, nothing runs and nothing can be edited, and **any press or key returns the user to their work**. It starts from **Session > Rest on dashboard** or after **10 minutes without a press, key, wheel turn or touch** (`global.idle_rest_minutes` in the shell settings; 0 turns it off). Locking ends resting. In code: `idleRest.js` (idle detection), `ProjectShell.jsx` (state, cover, context `resting`, `restOnDashboard`, `leaveRest`), `ProjectShellDialogs.jsx` (the button).

**My work (3 December 2026):** the tile lists the user's favourite connections, then the connections they used recently (read from the activity journal: a connection counts as used when a session on it opened, each once, newest first, up to 8). Choosing one opens the Data Navigator; a resting page lists them without links. The connection state service now writes its session events into the journal (attached once when the app starts). **Seen in the demo:** adding and removing a favourite from the menu, the chip, favourites listing first in the tree, and My work showing Favourites and Recently used. **Found by the check and fixed:** a star placed in the connection's label broke the tree's name disambiguation and its ordering, so the label is untouched and the star is a chip. Not yet listed: recent SQL, jobs, diagrams and projects, which wait on their stores.

**Session reporting (3 December 2026):** the Data Studio service (the owner of query sessions) now reports to the connection state service: a session opening is "connected"; closing the last session on a connection is "not connected"; a provider result that says the attachment was lost (`reconnect_required`, or `TRANSACTION_CONNECTION_LOST`) is "dropped" with the error kept; a successful session reconnect is "recovered". Reporting never raises and ignores a connection the service does not know. Until a session event has been seen the dashboard still says "not tracked yet". **Not yet reporting:** collectors and monitoring connections, and a drop that no query touches (nothing notices an idle socket closing until the next use). Tests: `tools/tests/test_session_reports_state.py`. **Seen in the running demo (3 December 2026):** after a query ran in the SQL editor on the demo SQLite connection, Connected showed 1; closing the editor returned it to 0. **Found by the check and fixed:** a session event that arrives before the dashboard has defined the connection was lost; it is now kept and replayed when the dashboard is read (`apply_pending`). A real drop was not induced in the demo (SQLite has no socket to cut); it is covered by tests only. A session opens when the first query runs, not when the editor opens.

**Found in the browser and fixed (3 December 2026):** the first check against the running demo showed **"Connected 0"** while the session layer reports nothing, which is not zero but not known. The service now says whether any session event has ever been reported (`sessions_reported`), and until one has, **Connected, Dropped and Failed show "—" and "not tracked yet"** instead of zero. Making them true needs the session layer to report (still to do). The same check showed the Session tile has no session length or last sign-in in the desktop demo (no login times are recorded there), and it shows dashes.

**Checked in a browser (3 December 2026, the demo estate, Chrome 151):**

* **Open page:** 27 defined connections, 20 needing verification, 25 engines in use; Connected, Dropped and Failed show "—" and "not tracked yet"; the quick starts and My work ("not connected") show as designed.
* **Quick start:** "Connect" opened the Data Navigator application.
* **Resting:** **Session > Rest on dashboard** covers the whole window (1280 by 1024, from the top left), with the menus and drawers hidden, larger figures, quick starts disabled and the hint "Click or press a key to return to your work". With an application open underneath, the **same instance** is still mounted during the rest and after leaving. A key press and a click each return to the work, and resting again works.
* **A defect found and fixed by this check:** the first resting build showed a cover of **zero size** (it never covered anything, and a click could not leave it). The shell's own `Box` ignores `inset`, `zIndex` and the theme colour; the cover now uses the themed (MUI) `Box`, and a test guards it. The rendered tests could not see this: layout is only checked in a browser.
* **Not seen:** the idle timer (the 10 minutes were not waited out; it is tested with an injected clock), the locked view in the running application, and the Session tile's length and last sign-in (the desktop demo records no login times).

The frontend was built with the vendored DDN copy, because the DDN refresh fails (our native-geometry consumer patch no longer applies to the DDN team's current code); this was done on the owner's instruction (3 December 2026).

**Customise, the attention feed, the tray and the remaining tiles (4 December 2026):**

* **Customise.** The dashboard shows a **Customise** link in the open mode only. It opens a separate view with a banner ("You are editing your dashboard. Nothing changes until you save."), where each tile can be moved up or down, shown or hidden, and given its locked view (show everything, status only, hide); alerts have quiet hours and a per-source mute. **Save** keeps the layout, **Cancel** discards it, and **Reset to the standard dashboard** deletes the stored layout. Tiles cannot be resized (decision 11). A tile whose permission the user lacks is listed as "hidden: permission needed" (decision 12); no tile declares a permission yet, so none shows it today. The layout is kept per user in the shell's key-value store (`GET`, `PUT` and `DELETE /cdeadmin/user_dashboard/layout`), is validated on the server (unknown tiles, a tile named twice, a locked view that is not full, status or hidden, bad quiet-hours times, and bad source names are refused and store nothing), and a stored layout that no longer validates falls back to the standard dashboard. Code: `layout.py`, `layout.js`, `CustomiseDashboard.jsx`.
* **Customise is a view of the dashboard page, not a designer tab.** The owner's decision 8 asks for a designer tab. The shell's designer tabs belong to DDN dashboard designs, and the standard dashboard is not yet one, so Customise edits the layout record directly. Moving it into the dashboard designer is a later step and does not change what is stored. **Owner to confirm.**
* **The attention feed** (`attention.py`; `GET /cdeadmin/user_dashboard/attention`, `POST .../attention/seen`, `POST .../attention/<id>/acknowledge`). One feed per user. An item has its source module, severity (info, warning, critical), one plain line, what it is about, when, seen, acknowledged and where to go. **Seeing an item removes nothing**; acknowledging is a separate recorded act (who and when). A condition that ends is **cleared**, and the clear stays in the feed with its own line ("Orders is connected again"). One open item per condition, so a repeat updates it, and a new episode is a new item. The feed keeps the newest 200 items, dropping cleared, then acknowledged, items first. **First producer:** the connection state service, through a listener; a dropped or failed connection raises an item and its recovery clears it. A feed that cannot be read is shown as "not available", never as "nothing needs attention".
* **The tiles.** **Needs attention** shows the feed (an item opens the Data Navigator; Acknowledge only in the open mode). **Organisation** shows "No master registered" and how to register (decision 5), which is not an error. **Running now, Machines and processes, On call and due soon, Open incidents and Change in flight** have no source yet; each says what it waits on and is never drawn as zero. The server's reason for each is in `summary.py` (`WAITING`).
* **Minimised.** A hidden window (the page visibility of the Electron window or browser tab) puts the dashboard in the minimised mode, which refreshes at the slowest rate and shows only what each tile's locked setting allows (decision 9). A locked dashboard stays locked.
* **Tray and desktop notifications** (Electron, `runtime/src/js/attentionTray.js`, which only shows what the host returns; the host decides in `user_dashboard/alerts.py`). The tray item shows the worst open unacknowledged severity as a colour (grey when nothing is open) and the unread count, in every mode. A notification is raised for a **warning or critical** item, **only while minimised or locked**, once per item, never for a muted source, and not in quiet hours except a **critical** item (a mute is a mute: it silences critical too). Items already present when Studio starts are not announced. While locked the wording follows the Needs attention tile's locked view: *full* names the item, *status* says "Something needs attention", and *hidden* says nothing at all (no notification, a neutral tray and tooltip), because a locked dashboard never shows a value its tile marks hidden. More than three new items in one go become one notification. The shell accepts only a plain status and a plain notification (known severity, bounded one-line text) and carries on without a tray where the desktop has none. **A browser has no tray:** the dashboard does nothing extra there.
* **Tests:** `tools/tests/test_user_dashboard_layout_attention.py` (28), `tools/tests/test_user_dashboard_view.py` (33; see below), `web/regression/javascript/cdeadmin/UserDashboardLayout.spec.jsx` and `UserDashboard.spec.jsx` (49 together), and `runtime/src/js/attentionTray.test.js` (7, run with `node --test`).

**Checked in a browser (4 December 2026, the demo estate, Chrome):**

* **Customise** opened, a tile was moved three places, one was hidden and a locked view changed; **Save** stored the layout, and after a full reload the dashboard showed the same order with the hidden tile absent.
* **The attention feed** showed three items seeded through the real store (a warning, a critical item and a cleared one with its clearing line). **Acknowledge** changed the item to "acknowledged" and removed its Acknowledge link; Billing, the critical one, stayed open.
* **Locked.** A defect found and fixed: the shell's lock screen replaced the whole page with only the unlock dialog on a grey cover, so the locked dashboard the specification describes was **never shown**. The shell now shows the dashboard in the locked mode when there is one (`ProjectShell.jsx`, `ProjectShellDialogs.jsx`): only the work area, filling the window, with counts and "1 need attention" (no names, no messages), the tiles the user hid absent, and "Locked. Click anywhere to unlock." Any **press or key** opens the password dialog over the dimmed dashboard, whose focus is in the password field; **Cancel** puts the locked dashboard back; a wrong password stays locked with the shell's own message. After a restart the dashboard **came back locked**, as section 3 requires. Rendered test: `ProjectShell.spec.jsx`.
* **Not seen:** a successful unlock in the browser (the demo's unlock password is not the seeded one, and was not guessed; the path is tested with a rendered test), the tray and desktop notifications in a real Electron window, and the minimised mode.
* **Unlock (6 December 2026):** the desktop unlock route accepted an empty password. It cannot ask for the account password in desktop mode (that password is random and never shown), so it now verifies the **master password when one is set** and stays a screen lock with no password when none is set; server mode still requires the account password (`shell_authority._verify_unlock_credentials`, tests in `tools/tests/test_shell_authority.py`). The dashboard's "a password unlocks it" therefore means the master password in desktop mode.
* **The browser tool's screenshots timed out several times** on the Customise view, though the page answered scripts and used almost no processor; later screenshots of the same view worked. It is treated as a tool fault, not a page fault.

**The decisions moved to the host (4 December 2026; work queue "item 20", `docs/ENGINEERING_CONSTRAINTS.md` EC-3).** Everything the page used to compute in JavaScript is now Python, so the page only draws and sends what the user did:

* `user_dashboard/tiles.py`: the tile contract and the twelve standard tiles; what each tile shows in each mode (absent, loading, ok, stale, unavailable; the locked and minimised "status" views of Connections and Needs attention, which keep counts and a colour and no names; the connections colour word); and how often each refreshes (and so how often the page asks again).
* `user_dashboard/alerts.py`: the tray status (worst severity, unread count, tooltip) and the notification plan (only while minimised or locked, once per item, quiet hours with a critical item always notifying, per-source mutes, the locked view's wording, bursts folded into one), with the record of what each user's desktop has been told, kept under a lock.
* `user_dashboard/view.py`: puts them together for one user and mode: the ordered tiles with the user's hidden tiles left out and their locked views applied, the last good value of each tile (so a source that stops answering shows its last value marked stale, per user), the tray and the notifications.
* **The route** `GET /cdeadmin/user_dashboard/summary?mode=<mode>&notify=1&tz_offset=<minutes>` now returns that view (`tiles` is an ordered list, not a map). `notify` says a desktop shell is there; `tz_offset` is the browser's offset from UTC so quiet hours are read in the user's local time. **Seeing the feed marks it seen** is also decided there: only in the open mode with the Needs attention tile shown. `GET`, `PUT` and `DELETE .../layout` return `{layout, catalog}`, the catalog being the tiles that exist with their default locked view and whether the user may see them.
* **What the page still holds** is interaction only: the modes' state machine, the idle-rest timer, whether Customise is open and the draft being edited, and the names (words) of the tiles. If the host cannot be reached at all, the page keeps what it showed, marked stale.
* **Not moved:** the Electron shell's checks that the status and notification it is given are plain (`attentionTray.js`), which is the shell protecting itself rather than deciding.

**Not built:** the **My work** sources other than connections (SQL history, project store and job library do not report, and the activity journal has no writer for queries or jobs yet); a source for **Running now**, **Database health trends** (the shared history store), **Machines and processes** (the Health Reporter), **Change in flight**; a band in `UserDashboard.jsx` for the **On call** and **Open incidents** tiles (the Project Manager produces their data in `summary.py`, but the page shows them as not available); a **monitoring** attention producer (producers exist for assets, systems checks, Data Developer and Health Reporter); the **master** scope and registration; per-tile permissions (only `change_in_flight` declares one, `tools_schema_diff`; the other tiles have `permission: None` in `tiles.py`); the 15-language catalog entries for the dashboard's text (they are English only today, as the earlier tiles were; confirmed 6 December 2026, only the menu label and hint are in the catalogue); and **Windows and macOS** tray and notification behaviour, which the platform teams must qualify. The tray and notification code is checked against a fake Electron only: it has **not been run in a real Electron window**.

## 11. Phases

1. **Frame:** the dashboard as a mode (Open, Resting, Locked, Minimised), the tile contract, the standard dashboard with Session, Connections, My work, Quick starts, and the designer edit path.
2. **Attention:** the attention feed, the tray or taskbar item and desktop notifications, with the connection-dropped producer; Needs attention and Running now tiles.
3. **Health:** Database health tiles on the existing collectors; persistent trends when the store exists.
4. **Machines and the master:** Machines and processes with the Health Reporter; Organisation tiles and master registration when the master's API is specified.

Each phase is reviewed by the owner before the next starts.

## Visual specification (27 December 2026)

Every work area of User dashboard, its tabbed icon bar, the shared sections it reuses and the dialogs it opens are written out in `docs/visual-specification/user-dashboard.md` (the same content, with pictures, is the visual specification's HTML pages for non-technical review). How the two relate:

* **This document owns the requirements and their ids.** A control in the visual specification tagged with an id of this document implements that requirement; the traceability section at the end of `user-dashboard.md` lists each id with its control and every id that has no control yet.
* **A control marked [NEW] is a proposal, not a requirement.** It is listed under *Proposed additions awaiting an owner decision* in its work area. When the owner accepts one, write it into this document with its own id, then tag the control with that id; it stops being [NEW] on the next regeneration.
* **Dialogs and sections** are specified once, in `docs/visual-specification/dialogs.md` and `sections.md`, and referred to by name from here. A behaviour change to a shared section is made there and applies in every module that uses it.
* **Keep both in step:** change a requirement here first, then the visual specification data, then regenerate (see `docs/visual-specification/README.md`). A change that leaves a requirement with no control, or a control that contradicts a requirement, is a defect in one of the two.
