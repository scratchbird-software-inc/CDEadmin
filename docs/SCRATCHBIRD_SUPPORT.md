# ScratchBird support specification

**Status: draft for owner review, 3 December 2026. Not yet approved.** Written from the planning session of that date. Nothing in this document is implemented by it.
PostgreSQL Licence.

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). This is a new specification, written that day.*

*Owner decision, 31 December 2026: ScratchBird support is no longer part of Alpha 0.4. It is blocked until the ScratchBird Engine is ready, because large parts of it are being rewritten, and it has no date. The requirements below stay as written. Where this document says "in 0.4", read "the first ScratchBird release of Studio"; "after 0.4" means after that. The standalone requirement (SB-D8) is unchanged and stays in 0.4.*

## Refresh, 6 December 2026

Read against the code on 6 December 2026. Nothing is run against a ScratchBird server (the owner's rule: ScratchBird history tests are on hold) and nothing here names a non-public ScratchBird detail; ScratchBird migration is not public before beta and is not covered here. Owner decisions, requirement text and IDs are unchanged. The "last reviewed" line above is not advanced: sections 2, 8 and 9 are owner statements and requests to the ScratchBird project, which code cannot confirm.

Checked and still true:

* **Section 1, "Studio has no ScratchBird Engine support".** True. `web/pgadmin/cdeadmin/ui_descriptors/` has 24 engine folders (apache_ignite, cassandra, clickhouse, cockroachdb, dolt, duckdb, firebird, foundationdb, immudb, influxdb, mariadb, milvus, mongodb, mysql, neo4j, opensearch, postgresql, redis, sqlite, tidb, tikv, vitess, xtdb, yugabytedb) and none for the ScratchBird Engine; `providers/` has no ScratchBird provider module; there is no ScratchBird entry in `language_profiles.json` (27 profiles). The engine id `scratchbird` is a listed but deferred engine: `visual_admin/catalog.py` lists it in `PORTFOLIO_ENGINE_IDS`, and `tools/tests/test_cdeadmin_operational_workspace.py` asserts `deferred_engine_ids == ['scratchbird']`; `tools/cdeadmin_parity_runner.py` `execute_scratchbird_scenario` raises "emulation execution is disabled pending handoff"; `tools/tests/test_cdeadmin_data_studio.py` `test_scratchbird_fixture_cannot_resolve_provider_or_execute` shows the fixture story cannot execute. These are refusal and structural checks, not support.
* **Section 1, "ScratchBird appears only as an optional destination for the monitoring history archive".** Correct for any working code path (`workspace/monitoring_history.py` imports the `scratchbird` driver only when a history destination is configured; `CDEADMIN_MONITORING_HISTORY`; `tools/tests/test_monitoring_history.py`), but incomplete: the name also appears in non-operating places that do not connect to a server: the AI governance connector classes `scratchbird_sbsql` and `scratchbird_compatibility` (`ai_governance/connectors.py`, `authorization.py`; test `test_enforces_connector_scratchbird_and_mcp_boundaries` in `tools/tests/test_cdeadmin_ai_interface_assets.py`), the portfolio requirements table (`visual_admin/requirements.py`), form-reference codes for `native:scratchbird:*` kinds in `cdeadmin_ui/navigation/formReferences.json`, and the brand icons. None of them is an engine connector. Wording not changed: the sentence stays as the owner-approved statement, and this note is the correction of scope.
* **Section 5 "Starting point" column.** The Firebird server and embedded profiles exist (`ui_descriptors/firebird/capabilities.json` lists `firebird-embedded`; provider under `providers/firebird/`, 133 files); `verify_endpoint` is a context-menu action id (`context_menu.py`); `language_profiles.json` exists. Not verified: that the provider tree is generalised for arbitrary-depth schema paths (SB-REQ-04) or that any descriptor carries identity separately from name (SB-REQ-01): the Firebird descriptors were not reviewed for this, and the identity-first review (phase 1 of section 11) has no record.
* **Section 6 limits table:** all cells remain "?" (no live check is possible or intended before the ScratchBird project answers section 8, and history tests are on hold).
* **Sections 3, 4, 7, 9, 10, 11:** owner decisions, requirements, proposals and acceptance. No state is claimed, none changed. Acceptance items 1 to 7 and 9 cannot pass today; item 8 (no non-public detail in any file) was not audited here.

Could not decide (unverified 2026-12-06): whether the SB-REQ-15 and SB-REQ-16 constraints hold for the stores built so far (the Firebird embedded stores `designs.fdb`, `work.fdb` and `activity_journal.fdb` were not reviewed for Firebird-only constructs, and the bundled embedded engine and its installer entry are gate item 12 of `docs/ALPHA04_WORK_ORDER.md`, not checked here).

**What this document is not allowed to contain.** Studio is a public repository. The ScratchBird Engine's detailed specifications are private. This document therefore uses **only** what the owner has stated about the ScratchBird Engine and what is in the ScratchBird Engine's public source and documentation. Internals that are not public, and the names of the ScratchBird Engine's distinctive management facilities, are left out until the owner says what may be named (section 9). Nothing is copied from a private specification.

## 1. Why this exists

Studio is meant to become the native console for the ScratchBird Engine, and to be the tool that tests ScratchBird against the engines it is designed to stand in for.
Today **Studio has no ScratchBird Engine support.** The engine descriptor packages cover 24 other connector groups and none is for the ScratchBird Engine; ScratchBird appears only as an optional destination for the monitoring history archive. The public pages said otherwise and have been corrected (README, website, 3 December 2026).

## 2. What the owner says the ScratchBird Engine is (owner, 2026-12-03; approved for this public document)

* It has **client drivers for many languages and systems**, and an **embedded mode**, like Firebird. It is "effectively FirebirdSQL plus".
* **The parser is separate from the engine,** and the engine runs a bytecode (SBLR) for all calculations.
* It has a **recursive schema structure.**
* **All identities in the engine are UUIDs.** **Names are data** and are **language-linked** for internationalisation, so one object can carry many names.
* It has about **27 parsers:** one or more for each of the **24 core engines**, and one for **SBsql**, its own language. So it is designed as a **drop-in replacement for the core engines**.
* Studio is being built **specifically to test all the original engines**, and to use **the interfaces designed for those engines as the interfaces for the ScratchBird Engine.**
* **FirebirdSQL is the stand-in for now,** because it is the closest to SBsql's design.

Public facts (the ScratchBird Engine's own source tree): client drivers exist for many languages (including Python, Go, Rust, .NET, Java and ODBC); integration adaptors exist for DBeaver, Metabase, Superset, Power BI, Tableau, dbt, SQLAlchemy and others; and the parsers are separate components. DBeaver is therefore already one route to the ScratchBird Engine. Studio is the native, first-class one.

## 3. Owner decisions, 2026-12-03

| # | Decision |
| --- | --- |
| SB-D1 | **Studio supports the ScratchBird Engine as a first-class engine,** with its own descriptor package, built the same way as the other engines (native, never lowest common denominator). |
| SB-D2 | *(No longer in Alpha 0.4: owner, 2026-12-31. This is now the scope of the first release with ScratchBird support.)* **Alpha 0.4 delivers:** the connector (server and embedded), browsing the recursive schema tree by name and by identity, viewing and editing objects with the shared editors, running SBsql with completion, and showing refusals and plans. **Alpha is for basic functionality:** the ScratchBird Engine's distinctive management facilities are neither announced nor supported before beta (owner, 2026-12-03). |
| SB-D3 | *(Timing changed as in SB-D2.)* **Registration in 0.4 is the native SBsql connector only.** Registering a ScratchBird endpoint that presents a reference engine, through that engine's own connector, is left for later. |
| SB-D4 | **Names:** each name is shown in the connection's language, falling back to the database default, with a per-connection override. Properties always show the identity and every known name. Search covers all names Studio has loaded. |
| SB-D5 | *(Timing changed as in SB-D2.)* **The compatibility lab is a user-facing feature** (section 7). Because it needs reference-dialect registration, which is not in 0.4, its build follows 0.4 unless the owner says otherwise (section 9). |
| SB-D6 | **Studio's own stores move to the ScratchBird Engine's embedded engine later** (history, work and design stores; the standing direction in `AGENTS.md`). The embedded engine ships inside Studio as a bundled library. The stores are built so that the move is a change of engine, not a redesign. |
| SB-D8 | **Studio is standalone.** People must be able to use Studio **without installing or running the ScratchBird Engine.** Its local stores use an **embedded engine bundled with Studio: embedded FirebirdSQL now, and the ScratchBird Engine's embedded engine later, as a library inside Studio** (owner, 2026-12-03). Nothing in Studio requires a ScratchBird server, a master application or an external database server to install, run or keep its own data. ScratchBird support adds an engine to manage; the embedded store is a separate, bundled component. |
| SB-D7 | **FirebirdSQL is the template.** The ScratchBird connector and descriptor package start from the Firebird provider (including the embedded profile) and add or change what the ScratchBird Engine does differently; Studio's own local files use Firebird until the move. |

## 4. What this means for Studio's design (SB-REQ)

These are requirements on Studio, written without any non-public detail.

| ID | Requirement |
| --- | --- |
| SB-REQ-01 | **Identity first.** Anywhere Studio could mistake a name for an identity is a defect for the ScratchBird Engine: tree keys, resource ids, design element ids, comparison matching, file names in Git, search, menu arguments and generated SQL. Identity is the engine's identifier; names are data. A review of every such place is phase 1. |
| SB-REQ-02 | **Many names, one object.** The model has a list of names, each with a language; the display policy of SB-D4 picks one; properties show all. A rename changes a name, not the object. |
| SB-REQ-03 | **Rename is a rename.** Compare and deploy, the ERD and the model-to-files link treat a name change as a rename of the same object, never a drop and create, because the identity is known exactly. This removes the guesswork of the mapping review for the ScratchBird Engine. |
| SB-REQ-04 | **Recursive schemas.** The tree and every model of "schema and name" (the catalogue model contract, the ERD, the structure-as-files layout `schema/kind/name.sql`) generalise to an arbitrary-depth path. Where an engine has one level, the path has one segment. |
| SB-REQ-05 | **Files and names.** A structure file carries the object's identity in its header and is named from the default-language name and path, so a rename is a rename in Git and files stay readable. The layout is confirmed in phase 1 (section 9). |
| SB-REQ-06 | **Messages are rendered in the user's language.** Where the engine returns results, plans and diagnostics as structured data that the client renders, Studio renders them in the connection's language and shows the machine-readable code. |
| SB-REQ-07 | **SBsql in any language.** Where the ScratchBird Engine lets SBsql be written in a natural language, the SQL editor follows the connection's language profile for completion and syntax checking. |
| SB-REQ-08 | **Embedded** follows the Firebird Embedded pattern (a registered file). The form states what embedded mode enforces and does not, as ScratchBird documents it. |
| SB-REQ-09 | **Driver.** Studio uses the ScratchBird Engine's own Python driver, packaged as an engine driver pack like the others, with the version pinned and its connection options documented. |
| SB-REQ-10 | **No assumptions about capability.** Studio reads what the server reports and does not infer a feature from a version number. Where the server reports nothing, Studio asks the ScratchBird project (section 8) and shows the feature as *unknown*, not as supported. |
| SB-REQ-11 | **Refusals shown with their reason and code.** A statement the engine or parser refuses is shown as a refusal, never as a failure of Studio. |
| SB-REQ-12 | **Versions.** the ScratchBird Engine is under heavy development. The descriptor package uses version gates; only significant compatibility breaks are tracked (existing direction, `AGENTS.md`). |
| SB-REQ-13 | **Cluster management is not surfaced** in the public builds. |
| SB-REQ-14 | **No lowest common denominator.** The ScratchBird connector exposes the full native surface; a reference-dialect connection (later) exposes only that engine's own surface. |
| SB-REQ-15 | **Stores portable to the embedded ScratchBird Engine, and standalone first.** Studio's own stores use the bundled embedded engine with a portable schema and common SQL, so the move of SB-D6 is a change of engine; store SQL avoids Firebird-only constructs where an equivalent common form exists. Every store works with no separate ScratchBird present. |
| SB-REQ-16 | **No separate ScratchBird dependency.** No install step, driver, feature, default setting or document may assume a ScratchBird server or install is present. Options that use a ScratchBird server (for example an optional history archive) are off by default and degrade to the embedded store. The embedded engine, when it replaces embedded Firebird, is bundled and recorded with its licence. |

## 5. The connector (SB-CON)

| ID | Capability | Starting point |
| --- | --- | --- |
| SB-CON-01 | Register a server (host, port, credentials in the encrypted store) and an embedded file | Firebird server and embedded profiles |
| SB-CON-02 | Verify the endpoint and report what it is (version, capabilities as reported) | `verify_endpoint` |
| SB-CON-03 | Browse the recursive schema tree lazily, showing names by language and identity on request | Provider tree, generalised (SB-REQ-04) |
| SB-CON-04 | Open object editors from the descriptor package: tables, views, routines, triggers, indexes, sequences, domains, roles and grants, and the ScratchBird Engine's own kinds as they are documented | Firebird descriptors as template |
| SB-CON-05 | Run SBsql in the editor: execution, cancel, plans, results, history, snippets, completion and syntax checking from a ScratchBird language profile | SQL Editor surface; `language_profiles.json` |
| SB-CON-06 | Data Viewer with the identified-row editing rules | Data Viewer |
| SB-CON-07 | Metrics and a dashboard from what the server reports | Collector and dashboard framework |
| SB-CON-08 | Backup and restore, import and export as ScratchBird documents them | Data & Engine Manager and Data Developer, per engine |
| SB-CON-09 | Security principals and grants through the Security Manager where the engine supports them | Security Manager |
| SB-CON-10 | ScratchBird Engine's distinctive management facilities | Not before beta (section 9) |

## 6. Limits stated

As for every engine, each feature is **supported**, **supported with limits** (and why) or **not viable** (and why), shown in the product and in the documentation. Starting position, to be established by live check in phase 1:

| Feature | ScratchBird Engine (native SBsql) |
| --- | --- |
| Connect (server, embedded) | ? |
| Recursive tree and names by language | ? |
| Object editors (per kind) | ? |
| SBsql editor, completion and syntax checking | ? |
| Data Viewer and row editing | ? |
| Compare and deploy, structure as files, migrations | ? |
| Backup, restore, import, export | ? |
| Replication, CDC | ? |
| Dashboard and metrics | ? |
| Security Manager | ? |

## 7. The compatibility lab (SB-LAB, SB-D5)

Studio is being built to test the original engines, and the ScratchBird Engine is built to replace them. The lab turns that into a feature people can use.

* **What it does.** For a chosen reference engine, Studio runs its own workflow suite (connect, browse, edit, run SQL, compare, import and export, and so on) against the **real engine** and against **the ScratchBird Engine presenting that engine's dialect**, and shows a plain conformance report: what behaved the same, what differed, and what the ScratchBird Engine declines or does not yet support.
* **Honest dispositions.** The report follows the ScratchBird Engine's own published support status for each dialect and never claims more. A difference is a finding, not a failure of the product; a behaviour with no reference result is reported as unverified.
* **Evidence.** Each result records the engine and version, the dialect, the workflow, the inputs, the outputs and the time, so a result can be repeated.
* **Uses.** The ScratchBird Engine and Studio teams (testing); people evaluating ScratchBird against the engine they run today (what behaves the same); and Studio's own limits tables, which gain a ScratchBird column per dialect.
* **Depends on** registering a ScratchBird endpoint through a reference engine's connector, which is not in 0.4 (SB-D3). Testing Studio against the ScratchBird Engine by that route already works today without a product feature, because an endpoint that presents PostgreSQL can be registered with the PostgreSQL connector.
* **Starting dialect:** Firebird, the closest to SBsql's design (SB-D7).

## 8. What Studio asks of the ScratchBird project

Requests, described as needs, for the owner to pass on. None is assumed to exist.

1. A **version and capability report** a client can read, so Studio does not infer features from a version number.
2. **Documented catalogue views for tools,** so Studio builds the tree and property forms from supported views.
3. **Client guidance for names and languages:** language selection, name lookup and rename behaviour, and whether a cross-language name search exists.
4. **A list of error and refusal codes** with their meaning, for plain-language display.
5. **Guidance on rendering structured results and plans** in a client.
6. **The driver's connection options** and their meaning, including embedded mode.
7. **A published support status per dialect** (which are supported, which are preview), for the compatibility lab to follow.
8. **Which management facilities may be named publicly,** and their documentation, for SB-CON-10.

## 9. Open decisions

1. **The ScratchBird Engine's distinctive management facilities** are not named in Studio's public documents and are not supported before beta (owner, 2026-12-03). At beta the owner decides what may be named and when.
2. **Capability discovery:** the source Studio reads (item 1 of section 8), if the project adds none.
3. **Name search across languages:** whether to search only loaded names (SB-D4), or ask the engine.
4. **Structure-file layout for names** in Git (SB-REQ-05): default-language names with an identity header, or identity-named files with a readable index.
5. **Compatibility lab timing:** after the first ScratchBird release as drafted, or in it together with reference-dialect registration (reworded 2026-12-31).
6. **Driver packaging:** pack contents and how its version is pinned.
7. **Supported ScratchBird versions** for the first release (reworded 2026-12-31), given the pace of change.
8. **Public wording of section 2:** which of the owner's statements may appear in the public README and website.

## 10. Acceptance (proposed, for the first release with ScratchBird support)

1. A person registers a ScratchBird server and an embedded file, connects, and sees the recursive schema tree.
2. Names show in the connection's language, fall back to the default, accept an override, and the properties show the identity and every known name.
3. Renaming an object keeps its identity: compare, the ERD and the structure files show a rename, not a drop and create.
4. The shared editors view and edit each object kind the descriptor package declares, with a plan before every change and a receipt after.
5. SBsql runs with completion and syntax checking; a refused statement shows the reason and code, in the connection's language.
6. Studio never infers a capability from a version; an unreported capability shows as unknown.
7. The limits table of section 6 is complete for the native connector.
8. No non-public ScratchBird detail appears in any Studio file.
9. **Standalone:** with no ScratchBird server or install, Studio installs, runs and keeps all its own data in the bundled embedded stores; every ScratchBird server option is off by default.
10. Plain language everywhere; installed on entry and removed on exit; fifteen locales without a restart.

## 11. Implementation plan (proposed)

1. **Verify and ask:** the identity-first review (SB-REQ-01); fill section 6; send section 8 to the ScratchBird project; decide section 9.
2. **Connector from the Firebird template:** registration, verification, tree generalised for paths, names by language.
3. **Editors and SBsql:** the descriptor package, the shared editors, the SBsql editor and its language profile, refusals and plans.
4. **Data and tools:** the Data Viewer, dashboard and metrics, import and export, security, compare and structure as files with rename handling.
5. **Stores standalone and portable** (SB-REQ-15, SB-REQ-16), then the move to the bundled embedded ScratchBird Engine when it is ready.
6. **After the first ScratchBird release:** reference-dialect registration and the compatibility lab. The distinctive management facilities are not before beta.
