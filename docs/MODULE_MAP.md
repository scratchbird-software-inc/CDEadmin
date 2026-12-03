# ScratchRobin module map

Owner direction, 2026-12-02. These are the planned or in-progress modules. Each gets its own new or updated specification; this
page is the one place that says what each contains and where the edges are. PostgreSQL Licence.

| Module | Contents (owner's words) | Specification |
| --- | --- | --- |
| Data & Engine Manager | the data navigator, used for manual direct structure viewing and editing, and metrics | to be written or updated |
| Project Manager | scheduling, sprint management, tasks, asset management, project charting | to be written |
| **Analytics** | BI Questions, Cubes, Dashboards, Library, Jobs | **`docs/ANALYTICS_MODULE.md`** (approved 2026-12-02); jobs part in `docs/BI_JOB_MODEL.md` |
| Design & Planning | ERD, whiteboard, mind maps, DDN, documentation | to be written or updated (ERD and DDN designer decisions are in AGENTS.md) |
| Reporting | report designer and export format setup, including automated reports | to be written |
| Data Developer | data import and export, database Git support, schema diff, screen mesh designer, data migration, CDC developer, replication | to be written or updated |
| Health Reporter | custom hardware and service monitoring in the class of Datadog, Dynatrace, New Relic, Prometheus and Grafana, Zabbix, Nagios Core and XI, Checkmk, PRTG, SolarWinds Observability, Netdata, LogicMonitor and Site24x7 | to be written |

## Edges proposed so far (to be confirmed in each module's specification)

* **Analytics and Reporting.** Analytics owns analysis content (jobs, displays, dashboards) and its delivery (alerts,
  subscriptions, embeds, publication). Reporting owns report documents and export format templates, and may reuse Analytics'
  delivery engine and the one result-export service. (`ANALYTICS_MODULE.md` AD-9.)
* **Analytics and Health Reporter.** Imported monitoring dashboards stay static snapshots in Analytics; live infrastructure
  monitoring belongs to Health Reporter. Analytics keeps its own *Monitor* surface for the health of Analytics itself.
  (AD-10.)
* **Analytics and Data Developer.** Data movement stays outside Analytics (job model Q8). The screen mesh designer is Data
  Developer's and binds to analytics datasources by reference.
* **Analytics and Design & Planning.** Both use the DDN libraries; the cube design is a DDN designer and stays where it is until
  the Cube specification is revised.
* **Cubes.** Listed under Analytics. The Cube designer and the Models view are unchanged and reachable from Analytics; the cube
  explorer and cube datasource are Analytics work after the module is in place (`ANALYTICS_MODULE.md` P9).

## Cross-module rules that already exist

Design system only; descriptors, not code branches; every mutating dialog has a plan or SQL tab; capability governs availability;
credentials never in content; the Data Navigator's tree, toolbar and tabbed-icon-bar patterns are shared; 15 interface locales and
the colour modes switch without a restart.

## User dashboard (owner direction, 2026-12-03)

The user dashboard is shared by every module: it is the page Robin opens on and rests on (locked, minimised or covering the whole
application area), and modules feed it tiles and attention items. Its specification is `docs/USER_DASHBOARD.md` (draft for owner review).
A master coordinator for many Robin instances is a separate product; Robin is its client (section 7 of that document).
