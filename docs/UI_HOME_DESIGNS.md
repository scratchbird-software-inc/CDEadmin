# Module Home designs

**Status: draft for owner review, 3 December 2026.** One Home mockup per module, built to the pattern in `docs/UI_PATTERNS.md`. All content is fixture data. **Approved by the owner on 3 December 2026:** the Data & Engine Manager Home (the model for the others), the open User dashboard, the Design & Planning Home, the Data Developer Home, the Health Reporter Home, the Project Manager Home and the Analytics Home. **Still proposals:** the locked User dashboard (revised, awaiting review) and Reporting (revised with template design status).

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new document, written that day.*

Each mockup is an HTML file (open it in a browser; the Light / Dark button switches themes) with a light and a dark image beside it. `python3 tools/ui_mockups/build_all.py` rebuilds them.

| Module | Mockup (full path) | Left drawer | Menus (module's own, then Applications, Window, Help) | Home tab groups |
| --- | --- | --- | --- | --- |
| Data & Engine Manager | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/data_engine_manager/00-home.html` | Data Navigator (tree of connectors, connections, databases) | Connection, Object, Query, Tools, View | Connect, Start, Customise |
| User dashboard (open) | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/user_dashboard/01-open.html` | none (full width) | Dashboard, Edit, View | Mode, Customise, Show |
| User dashboard (locked) | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/user_dashboard/02-locked.html`; unlock dialog image `03-unlock-dialog.png` | none; **nothing but the work area, filling the window** | none | none |
| Analytics | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/analytics/00-home.html` | Job Navigator (tree) | Library, Edit, View, Dashboard, Share & Deliver | Create, Import, Customise |
| Project Manager | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/project_manager/00-home.html` | Work Navigator (tree of projects) | Work, Assets, Incidents, Edit, View | Create, Import, Customise |
| Health Reporter | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/health_reporter/00-home.html` | Monitor Navigator (tree: organisation to service, status rolled up, problems first) | Monitor, Configure, Control, Reports, View | Add, Control, Customise |
| Reporting | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/reporting/00-home.html` | Report Library (filters: templates, drafts, awaiting sign-off, scheduled, sent) | Report, Template, Edit, Send, View | Create, Review, Customise |
| Data Developer | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/data_developer/00-home.html` | Streams board (needs action, running, idle) | Source, Compare, Deploy, Data, View | Compare, Move data, Customise |
| Design & Planning | `/home/dcalford/SandBox/CDEadmin/docs/en_US/design_assets/design_planning/00-home.html` | Design Navigator (tree: models, diagrams, landscapes, whiteboards, mind maps, documents, cubes) | Design, Edit, Diagram, Document, View | Create, Document, Customise |

## What each Home emphasises

* **Data & Engine Manager:** connections at a glance, dropped and unverified connections, version currency, backup proof as *unknown* when nothing is recorded, database health, the engine list with ScratchBird marked planned.
* **User dashboard:** who and how long, what needs attention across every module, what is running, database and machine health, the organisation tile (empty state when no master is registered), and a **locked** variant that hides names and values and keeps counts and colours.
* **Analytics:** jobs by status (WIP, DRAFT, PENDING, APPROVED), failing refreshes, jobs awaiting approval, pinned dashboards, the refresh and delivery picture with delivery shown as off until enabled.
* **Project Manager:** open items, due dates, expiring assets, open incidents with an unwritten report, on call now, the asset registry by type, the next 14 days, linked tickets as read-only.
* **Health Reporter:** the estate roll-up, unhandled problems worst first, the status map, the check engine's load, recent notifications, and the first actions (add a host, import a Nagios configuration).
* **Reporting:** report drafts, reports awaiting sign-off, incident reports ready to write, the five standard templates as the way to start, **template design status (WIP, DRAFT, PENDING, APPROVED) with the templates in progress**, scheduled runs and the delivery rule.
* **Data Developer:** failed deployments, capture flows behind, drift, the environment path with each environment's state, source control state, replication lag.
* **Design & Planning:** models that differ from the database, cubes awaiting acceptance, dictionary coverage, a landscape with live status.

## Decisions for the owner on these proposals

0. **User dashboard:** the open version is approved (owner, 2026-12-03). The locked version shows only the work area, filling the window; a click opens the unlock dialog.
1. **Menus.** Are the five proposed menus per module the right ones (table above)?
2. **Home tab groups.** Each Home tab has *Create or connect*, *Start or review*, *Customise*. Are these the right icon groups, and are the buttons right?
3. **Band content per module** (the emphases above): anything missing or wrong?
4. **Drawers:** the Health Reporter tree opens to problems first; the Reporting library and Data Developer board are shown with their filters and groups. Do these read well?
5. **User dashboard:** is the locked variant what you expect, and should *Resting* look different from *Open* (full width, larger figures)?
