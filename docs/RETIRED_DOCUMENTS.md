# Retired documents

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released).*

Pages taken out of the manual because they describe something that is not part of the current version's work. Each is
still in Git: restore one with `git checkout ebb0f77b6 -- <path>` (the last commit that has them), or revert the commit that
retired them. Nothing here was rewritten before it was removed.

## 4 December 2026: EDB-only pages

Owner direction, 4 December 2026: retire the legacy items that no longer apply to the current version's work. These ten
pages describe **EDB Postgres Advanced Server (EPAS)** and **EDB Postgres Distributed** objects. Closed-source Enterprise
functionality is post beta and the EDB items stay post beta (`AGENTS.md`, 2026-10-20 and 2026-11-08); none of these objects
has an entry in the current `ui_descriptors`. The 34 screenshots only they used were removed with them, and the three
manual sections that listed them (`managing_database_objects`, `managing_cluster_objects`, `modifying_tables`) no longer do.

| Page (`docs/en_US/`) | Described |
| --- | --- |
| `dbms_job.rst` | DBMS Job dialog (EDB Postgres Advanced Server) |
| `dbms_program.rst` | DBMS Program dialog (EPAS) |
| `dbms_schedule.rst` | DBMS Schedule dialog (EPAS) |
| `dbms_job_scheduler.rst` | EDB Job Scheduler (EPAS) |
| `package_dialog.rst` | Package dialog (EPAS) |
| `synonym_dialog.rst` | Synonym dialog (EPAS) |
| `compound_trigger_dialog.rst` | Compound trigger dialog (EPAS) |
| `resource_group_dialog.rst` | Resource group dialog (EPAS) |
| `pgd_replication_group_dialog.rst` | PGD replication group node dialog (EDB Postgres Distributed) |
| `pgd_replication_server_dialog.rst` | PGD replication server node dialog (EDB Postgres Distributed) |

**The code was not removed.** The inherited modules these pages documented are still in the tree and still build:
`web/pgadmin/browser/server_groups/servers/databases/dbms_job_scheduler/`, `.../schemas/packages/`, `.../schemas/synonyms/`,
`.../tables/compound_triggers/`, `.../servers/pgd_replication_groups/`, the `web/webpack.shim.js` and `web/webpack.config.js`
entries for them, the architecture policy entries in `tools/cdeadmin_architecture_policy.json`, and the EPAS test workflow
`.github/workflows/run-python-tests-epas.yml`. Removing them touches the build, the tests and the CI, and the PostgreSQL
provider-tree plan keeps the inherited tree until its replacement is verified (`AGENTS.md`, 2026-11-08), so it is a
separate step that needs its own go-ahead.

## Candidates not retired

Inherited pgAdmin pages that may no longer apply but were **not** removed because the evidence is not clear: the cloud
deployment pages (`cloud_deployment`, `cloud_aws_rds`, `cloud_azure_database`, `cloud_google_cloud_sql`; the wizard code is
still in `web/pgadmin/misc/cloud/` and nothing in the current plan says whether it stays) and the deployment and sign-in pages
(`server_deployment`, `container_deployment`, `webserver`, `ldap`, `kerberos`, `oauth2`, `mfa`, `master_password`), which describe features
of the web-server mode that the demo still runs in.
