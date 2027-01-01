# Who ScratchBird Studio is for: audiences and targeting goals

**Status: working list, 3 December 2026. Not yet approved; priorities not yet decided by the owner.**

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new document, written that day from the planning sessions for the module specifications.*

## 1. What this list is for

1. **A targeting-goals list:** which roles Studio should serve, in what order, and what each needs that does not exist yet.
2. **The basis for rewriting the website, wiki and README:** each audience gets plain-language wording about what it can do, built from this list. The existing "who is it for" page and the front page should be rewritten from section 4.
3. **A check on the module specifications:** a role that needs something no module provides is a gap in a specification.

**Honesty rule for all rewriting.** Alpha 0.4 is not released and promises nothing. A role may be named on the website **only for what exists**; anything marked "planned" below must be described as planned, never as available. Column "Depends on" says what has to be built first.

## 2. The planned modules these roles rely on

Data & Engine Manager, Analytics, Design & Planning, Data Developer, Project Manager, Reporting, Health Reporter, the user dashboard, and a separate master application for many Studio instances. See `docs/MODULE_MAP.md`.

## 3. Priority audiences (owner direction)

| Role | Status | What they use | Specification |
| --- | --- | --- | --- |
| **Development manager** | First (owner, 2026-12-03) | Tasks and releases linked to the team's tracker; which database changes belong to which ticket | `docs/PROJECT_MANAGER.md` |
| **Support manager** | In Alpha 0.4 scope | Incidents, the automated incident report, runbook on the alert, handover log, recurring causes | `docs/PROJECT_MANAGER.md` section 8.4 |
| **Systems manager** | In Alpha 0.4 scope | Asset registry (replacing spreadsheets), version currency, backup and restore proof, access review, capacity | `docs/PROJECT_MANAGER.md` section 8.5 |
| **Database administrator, database engineer** | Core user | The whole Data & Engine Manager | `docs/DATA_ENGINE_MANAGER.md` |
| **ScratchBird users and evaluators** | Strategic (owner, 2026-12-03) | The native console for the ScratchBird Engine, and a compatibility lab for evaluating ScratchBird against the engine they run today. **Not built yet.** | `docs/SCRATCHBIRD_SUPPORT.md` |

## 4. The wider list (suggested 2026-12-03)

"Minor work" is what must be added beyond what is already built or specified.

| Role | What they would use | Minor work needed | Depends on |
| --- | --- | --- | --- |
| **Security and compliance officer, auditor** | Access review, grants, activity journal, credential and certificate expiry | A read-only "evidence pack" export (dated access reports, change receipts, backup proof) and a view-only auditor role | Access review (PM-SYS-03), activity journal (PM-D12), operation receipts |
| **Disaster-recovery or business-continuity manager** | Backup and restore proof, restore drills, recovery objectives | Recovery objectives (how much loss, how long down) as asset fields; a "drill due" reminder | Backup and restore proof (PM-SYS-02, DM-OPS-06) |
| **IT director or CIO** | Portfolio view of the estate: version currency, expiring support, open incidents, recurring causes | A one-page summary report | The master's organisation dashboard; the user dashboard |
| **Platform engineer, SRE, DevOps** | Monitoring, incidents, runbooks, on-call, schema drift between environments | A schema-drift report across environments | Health Reporter; schema comparison |
| **Release manager** | Migration plans, schema comparison, deployments tied to tickets | A release record grouping linked tickets and applied changes with receipts | Tracker links (read only); Data Developer |
| **Data engineer** | ETL, CDC, replication, lineage | Run status on the user dashboard and in the attention feed | Data Developer; attention feed |
| **Data steward, governance lead** | Data quality, lineage, data contracts | An owner field on assets and datasets; a "who owns this" view | Asset registry |
| **Analyst, BI developer** | Analytics jobs, dashboards, the tracker as a data source | None beyond the Analytics specification | Analytics |
| **QA or test engineer** | Test-data generation, schema comparison, quality checks | A front-end surface for test data (a known gap, DM-OPS-03) | Data & Engine Manager |
| **Architect, data modeller** | ERD, design versions, documentation | None beyond the specified work | Design & Planning; the ERD return after Analytics |
| **Service desk lead** | Runbooks, handover log, recurring causes, ticket queues | Queues and SLAs read from ServiceNow, Jira Service Management and Zendesk | After Alpha 0.4 |
| **Vendor or contract manager** | Contract and licence assets with renewal dates | None; the starter asset types cover it | Asset registry |
| **Managed-service provider, consultant with many customers** | Many estates from one place | Customer separation and per-customer permissions in the master. **Real design work, not minor** | The master application |
| **Application owner, support analyst** | Read-only views of data and dashboards | A read-only role limited to chosen connections and tiles | Roles and permissions; user dashboard |
| **Trainer, student** | A sandbox with sample databases | The demo estate packaged as a training mode | The demo tooling |

## 5. Best fit for the smallest effort (suggested order to specify next)

1. **Auditor and security officer:** an evidence export and a view-only role, built from features already chosen (access review, journal, receipts).
2. **Disaster-recovery manager:** two asset fields and a reminder on top of backup and restore proof.
3. **IT director:** follows from the master and the user dashboard with no new module.

Biggest opportunity needing real design: **managed-service providers** (customer separation in the master).

## 6. Fields to add as the list is developed

For each role, to be filled in during the website and documentation rewrite:

* The role's main problem today, in their own words (for example "assets in a spreadsheet", "a 4 a.m. failure and a report written afterwards").
* The one feature that gets them started (the "first ten minutes").
* The proof they need before they trust it (for example a dated report an auditor accepts).
* What Studio does **not** do for them, stated plainly.
* The module and specification that serves them, and whether it is built, specified or only suggested.

## 7. Using it for the website and documentation rewrite

* Write one short section per audience in plain language, leading with the problem and the first thing they can do.
* Mark each claim **available**, **in Alpha 0.4**, or **planned**, following the honesty rule in section 1, and update the marking with every release.
* Use the roles in section 3 on the front page; use the wider list on the "who is it for" page.
* Keep the wording human and specific, as for the earlier website rewrite; avoid generic claims.
* Re-check the list against the module specifications each time one changes.
