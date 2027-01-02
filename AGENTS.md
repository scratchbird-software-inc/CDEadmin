# ScratchRobin project instructions

## Shared development branch

Owner direction, 2026-10-15: `master` is the shared development branch. Review
and integrate published development branches, preserving their commits and the
current UX and backend functionality. Temporary integration branches/worktrees
may be used for conflict resolution and verification; synchronize completed work
back to `master` and advance the development branches to the same commit. Keep
deployment output such as `gh-pages` separate from application source.

Preserve uncommitted files and staged changes in existing checkouts. Refresh DDN
and run affected regression checks before publishing integrations. Report native
qualification that is still running separately from completed verification.

## Disposable build and verification artifacts

Owner direction, 2026-10-21: remove superseded builds, detached verification
snapshots, temporary database fixtures, browser profiles and test output when
they are no longer needed. Git retains source history; do not accumulate a
parallel history of build directories or artifacts. Keep only the current build,
required runtime dependencies, active verification inputs and concise current
verification evidence. Bound the number of snapshots used during verification
and remove superseded copies after publication. Preserve other teams' working
files, occupied branch checkouts and database data that is not a disposable
fixture owned by this task.

### Work area, never `/tmp` (owner direction, 2027-01-01)

Put all notes, builds, test output, logs and temporary files for this project
in its own work area, the `temp-workarea` directory beside this checkout
(`../temp-workarea`). **Do not use `/tmp`**, including an agent's default
scratch directory when that is under `/tmp`. This keeps the project's work
separate from other agents running in parallel.

Many tools use `/tmp` by default, so before running builds, tests, `mktemp` or
browsers, set `TMPDIR` to the absolute path of your own subdirectory of the
work area. If a tool ignores `TMPDIR`, use its own option for the temporary
location.

## Firebird feature completion

Owner direction, 2026-10-10: all functionality identified in the FlameRobin
comparison is required. The owning requirements and acceptance checklist are
`docs/en_US/firebird_functional_completion.rst`. Preserve current edits and
implement engine-specific behavior; generic forms or placeholders do not prove
native support, and (owner direction 2026-10-25) a native backend operation
without a `ui_descriptors` entry does not count as surfaced. Do not introduce unsupported features on an engine/version.

## Diagram-Design-Notation integration and freshness

Owner-designated sister project (historical):
`/home/dcalford/Sandbox/ScratchWeaver/project/ddn/`.
Superseded by owner direction 2026-11-03 (below): the DDN source is the public
`Diagram-Design-Notation` repository
(`/home/dcalford/Sandbox/Diagram-Design-Notation/`). ScratchWeaver's copy is not a
source; never copy code from it.
Use its tools for ERD and dashboard display and editing. ScratchRobin owns
provider metadata/data adapters, authorization, persistence and native-operation
execution; DDN owns diagram/dashboard rendering and visual editing. Do not build
another ERD or dashboard editor in ScratchRobin.

Owner direction, 2026-12-02 (supersedes the 2026-11-07 paragraph below where they
differ). DDN is a family of file formats: DDN (diagrams and graphs, minimal
animation, mostly SVG effects), DDNA (an optional extension that animates DDN
elements) and DDNN (keeps bulky notes and text out of the core file, with embedded
formatting such as a newline symbol, so text can change without disturbing the DDN
file's formatting).
- The DDN viewer, designer and verifier are standalone, client-rendered, client-only
  proof-of-concept tools. **They are the reference display tools.** If
  ScratchRobin's implementation (host-computed layout, tiling, SVG output or any
  other rendering) shows something different from the client-side tools for the
  same DDN/DDNA/DDNN input, ScratchRobin's code is wrong and must be corrected;
  never "correct" the DDN code to match ScratchRobin. The DDN project is
  documenting its layout, routing, measurement and drawing procedures and math;
  follow them, and treat a difference you cannot explain from them as a finding to
  report to the owner. Default geometry is exact and device-independent; files hold
  only what is displayed and any deviation from the defaults. A DDN file is a
  point-in-time record of its creation or last modification.
- ScratchRobin may do things its own way, including host-computed layout and a
  paged/tiled surface. That code never goes into the DDN repository: no server,
  host-side rendering, tiling, design-store, adapter or authorization code.
- Where ScratchRobin needs data the DDN format cannot hold, that is a format
  expansion the DDN project adds to DDN itself, in general form, with no
  ScratchRobin-, SBsql- or ScratchBird-specific names, rules or policies.
  ScratchRobin follows the format; it does not reshape it. Until DDN releases an
  expansion, carry it as a reviewed consumer patch; retire the patch when DDN
  releases the equivalent, refresh as usual and record the change in the vendored
  provenance manifest. Report needed expansions to the owner (describe the data to
  be held, not the code); do not open DDN changes yourself.
- Not a format change, so kept as a ScratchRobin consumer patch:
  `ddn-registry-pack-cache`.
- Layout storage: public DDN already has `position` and `pinned` appearance
  properties; prefer them to the private `scratchrobin.layout` annotation so files
  stay readable by other DDN software. Move data held in private annotation
  namespaces (`scratchrobin.erd.model`, `scratchrobin.bi.*`,
  `scratchrobin.cube.dimensional@1`, `scratchrobin.screen.mesh@1`) into the standard
  format once DDN releases the matching expansions.
- Production readiness is judged per connection, query, display or dashboard, not
  per element.

Owner direction, 2026-11-07 (superseded by 2026-12-02 where they differ): the DDN
software is a proof of concept. ScratchRobin
is the concern; what it needs from DDN is either a rewrite or an expansion of its
own DDN capture, with nothing pushed back to the DDN repository. The projects that
use DDN are open source, so the changes remain source-available there. Make such
changes as reviewed consumer patches in `tools/dependency_patches/`, applied by the
intake to the isolated capture and recorded in the vendored manifest. The refresh
and provenance rules below still apply.

Before EVERY build, and before every test run intended to validate a commit:
1. Read the current sister-project revision, working-tree status, public API and
   distribution/build instructions. Preserve the other team's working files.
2. Refresh ScratchRobin's consumed DDN copy from that current project. Refresh
   runtime and editor/tool together, with declarations, required assets, license
   and notices. Do not silently reuse an older copy when refresh fails.
3. Record the exact revision and hashes of consumed artifacts and any uncommitted
   source state in the vendored provenance manifest. Confirm distributions match
   source; if rebuilding is required, use an isolated snapshot in the designated
   temporary work area, not the other team's active checkout.
4. Reconcile public API changes and run affected adapter/consumer checks. A file
   copy is not compatibility proof. Do not relabel old libraries as current.
5. Build/test one immutable refreshed snapshot. If the sister project changes
   during capture, retry capture; later changes are consumed on the next run.
   Review and retain the refreshed dependency and manifest with the commit.

This gate is automated on both development paths. On Linux,
`bash tools/development/dev.sh ddn` runs `tools/refresh_ddn.py`, and the
`frontend` stage runs the refresh before building. On native Windows/macOS,
`native.py` runs the same refresh before its build and test stages. Direct
webpack, pytest or Jest invocations bypass those entry points: run
`bash tools/development/dev.sh ddn` (or `tools/refresh_ddn.py`) explicitly
first and record it.

Owner direction, 2026-10-28 (historical; see 2026-11-03 for the current source): migrate generation, dashboard generation and
DDN-to-native-metadata exchange to ScratchWeaver's standalone open DDN
`ddn-next-1` utility API 1.0. The old dialect is incompatible. Consume only
`project/ddn` and its public build dependencies; never consume commercial Weaver.
Publication of this standalone DDN integration is authorized by the owner
(2026-10-28); commercial Weaver remains excluded. Source
workspaces use `ddn-source-workspace@1`; native DDN ModelSnapshot is a different
contract. Legacy saved designs require an explicit, loss-reported conversion,
never a format relabel. Refresh with `tools/refresh_ddn.py`; review the exact
source revision and artifact hashes in the provenance manifest.

Owner direction, 2026-11-03: Weaver is starting its intended divergence from
the public DDN sources. Consume DDN only from the public Diagram-Design-Notation
repository (`/home/dcalford/Sandbox/Diagram-Design-Notation`, subtree
`project/ddn`); Weaver maintains its own copy and is no longer a source.
`tools/refresh_ddn.py` and `native.py` default to that checkout, and CI clones
the public repository. The 2026-10-28 direction above is otherwise unchanged.

## Bidirectional native metadata and DDN

Owner direction, 2026-10-10: DDN is also the database-design exchange format.
Follow `docs/en_US/ddn_database_roundtrip.rst`: discover object/database/server
metadata and selected data into one or more DDN views; read DDN to generate
engine-native metadata; compare desired/live/baseline metadata to produce native
migration statements. Preserve exact types, identities, names and dependencies.
A view filter is never deletion intent. Current DDN illustrative SQL export and
visual diff views do not constitute deployable native schema generation/diff.

## Shared DDN designer and viewer libraries (owner direction, 2026-11-09)

Unlike the standard DDN tools, ScratchRobin's DDN work is done mostly on the
server: server-side code, not client-side JavaScript, performs the
calculations, tiles larger diagrams and does the designer work. There is one
shared set of libraries, a server-side set and a client-side set, for the
designer and the viewer. Each task-specific tool (the cube designer, the ERD
and data modelling designer, the BI designer, the screen mesh designer) uses
those libraries differently: their appearance, interaction and behaviour
differ, but all of them produce DDN and all display it through the same
underlying viewer. Build task behaviour on the common libraries; do not give
a tool its own rendering or its own DDN handling.

Owner decisions, 2026-11-09:
- The planning for the cube, ERD, BI and screen mesh designers found areas
  where the DDN dialect cannot hold all the data those tasks need (annotated
  2026-12-03: these gaps are now format expansions that the DDN project adds to DDN
  itself; consumer patches carry them only until DDN releases them). Expand
  the dialect to hold it, as part of ScratchRobin's own DDN capture (the
  consumer-patch rule above), rather than keeping task data outside DDN.
  Known gaps so far: wireframe controls beyond the seven-control stencil
  (grid, dropdown, radio, tabs), control-to-data bindings, regions on an
  image, screen-to-screen navigation, dimensional (cube) elements, and
  BI question and dashboard content.
- For the initial uses, the local server-side store is Firebird (see the
  2026-11-29 amendment below), not JSON documents, with DDN import and
  export. The planned move to SBsql comes later.
- A full storage redesign is needed across all of these items: BI
  questions and dashboards, ERD and data models, the screen mesh designer
  and the cube designer. Today each keeps JSON documents in the
  configuration database; the redesign gives them one store (Firebird first)
  holding the DDN current state, its versions and save points, bindings by
  element identity, and DDN import and export. The redesign is planned
  before any of the four designers is implemented.

Owner amendment, 2026-11-29 (local storage, query language, licence): all
local application files are Firebird databases (`.fdb`); SQLite is no longer
the local application store, so the design store is `designs.fdb`. The
application configuration stays in the local configuration database
(`user_configuration.fdb`); BI result sets and refresh sets are kept in a
further Firebird database, separate from configuration. PSQL (Firebird
procedural SQL) is the query language until ScratchBirdSQL replaces it. The
SQLite engine remains a supported target engine for users' own databases;
this concerns ScratchRobin's own store only. Existing SQLite `designs.db`
data needs a migration to `designs.fdb`. Everything created for this project
(code, documents, designs, icons and other assets) is under the PostgreSQL
Licence; material that cannot be offered under it is not used, and any third
party item needs its licence and attribution recorded before it is referenced.

Owner decisions, 2026-11-10 (design store and physical ERD):
- Design, element, binding and resource-identity identifiers in the new
  design store use UUIDv7 (time-ordered, written into DDN text as `id`);
  legacy tables keep uuid4.
- The local design store lives in a separate `designs.fdb` Firebird file in
  `DATA_DIR` (amended 2026-11-29; was a SQLite `designs.db`), with a portable schema so an external database or SBsql can
  host it later.
- Visual layout stays inside the main `ddn_text` document rather than a
  separate layout column or sidecar file.
- Binary attachments (such as screen-mesh screenshots) are stored in an
  `asset_blob` table in `designs.fdb`, content-addressed by SHA-256 with a
  16 MiB per-blob cap.
- The `binding` table in `designs.fdb` is authoritative for binding validity
  state (`valid`, `suspect`, `unknown`), while the DDN text carries the
  target reference; when a bound catalog target is renamed or dropped,
  affected bindings are marked `suspect` until confirmed by a user.
- Every saved design version is retained (no automatic draft pruning).
- BI alerts and embeds remain runtime tables without design-version history
  (outward effects are reviewed at accept time).
- The ERD physical level starts from the existing `ddn_database_roundtrip`
  / `scratchrobin.physical-schema@1` vocabulary and bridges into the design
  store's element model.
- Initial live checks run against SQLite, DuckDB, Firebird 5 (network and
  embedded) and MariaDB/MySQL.
- Accepting a design version requires a ScratchRobin permission, with an
  optional per-project Git review gate recorded in `acceptance`; included
  designs pin the referenced version by default with an opt-in to follow
  the latest accepted version.
- DDN dialect expansion order: bindings and element IDs first, then
  ERD/modelling levels, BI content, cube dimensional elements, and screen
  mesh wireframe controls, image regions and screen navigation.
- Server-side rendering boundary and layout: the server computes
  deterministic layered layout, incremental placement (preserving pinned
  nodes) and tiling metadata with server-side tile caching for large
  diagrams, while the client renders crisp vectors through the shared DDN
  viewer; no new unverified third-party layout library dependencies.
- System diagrams support both generated topology and bound hand-drawn
  landscapes with a drift overlay, and diagram-initiated changes go through
  native operation review; legacy PostgreSQL Schema Diff stays for
  inherited registrations until PG M7 while the cross-engine tool uses
  "Schema Comparison"; ORM/application mapping fields are omitted (opaque
  extension metadata is allowed); engine-to-engine conversion routes
  through the neutral logical level with user-editable per-engine type maps
  and explicit choices for lossy items.

## Cube design through DDN (owner direction, 2026-11-08)

Planning only: implementation waits until the PostgreSQL provider-tree
migration is further along. Cube (semantic model) design uses a specialised
DDN designer, as ERD design does and BI dashboard design will; do not build
a separate cube canvas in ScratchRobin.
- DDN is the design and transfer layer: the cube's metadata and SQL editor.
  The ScratchRobin semantic-model store holds the data structures that
  implement the cube, so the data is ready when people use it.
- A store-to-DDN process connects them. The designer reads the store into
  DDN to edit an existing cube, or starts a new one, and saves design
  changes back. The round trip must not lose design content.
- Like stored procedure source, a cube's DDN, with its comments and other
  elements, can be kept in the ScratchRobin store. Git keeps the DDN, not
  the values in the store. Operations include new cube, save a draft
  locally (in the ScratchRobin store), save to Git, load from local and
  load from Git.
- A cube's DDN is versioned with directed save points, using DDN's user-set
  statuses (Draft, In-progress, In-review, Accepted). Accepted means
  applied: accepting a version makes it the active cube in the store;
  earlier save points change nothing in use.
- Who may accept follows the security setup and is flexible: the user
  specifies who or what authenticates and authorizes an approval.
- Database changes (for example materialized aggregates) are highlighted as
  changes in the DDN generated from, and compared with, the store. They are
  executed only through ScratchRobin's native-operation review.
- Leaving an accepted version is the user's decision: roll back to an
  earlier accepted version, or force a new draft version with a minor
  version bump.
- ScratchRobin assumes no changes by others while a draft is edited.
  Changes someone else accepted are detected when saving or accepting, and
  the draft takes them in through a DDN diff (its base version against the
  active version) before it can be accepted. ScratchRobin does not provide
  concurrent editing.

Owner decisions, 2026-11-10 (cube designer):
- Proceed with implementing the ERD, cube, BI and screen mesh designers in
  order on the unified design store and shared DDN libraries, superseding
  the 2026-11-08 planning-only hold while leaving the separate PostgreSQL
  provider-tree migration stream untouched.
- Use a full dimensional DDN profile (`cube.dimensional@1`), expanded in
  ScratchRobin's reviewed consumer capture, while the ScratchRobin
  semantic-model store holds the active runtime implementation.
- Render the dimension usage matrix and aggregation grid as DDN views
  (`matrix.relations@1` and `table.records@1`) through the shared DDN
  libraries and viewer; edit measures, dimensions and aggregation rules
  through ScratchRobin forms.
- First-release cube store scope covers dimension entities (key, name, sort
  and attribute fields), role-playing dimensions with an `active`
  relationship flag, measure groups and dimension usage, filtered measures,
  and aggregation/materialization plans; defer parent-child hierarchies,
  perspectives, translations and semi-additive measures.
- Defer external SML and Ossie export until after the first cube designer
  release (when added later: SML first, Ossie as a lossy export with an
  explicit loss report).

## ERD and data modelling design (owner direction, 2026-11-08)

The ERD designer is a data modelling design tool, not only a diagram tool,
and it goes beyond what most ERD tools support. As with cube design, the
design is kept separate from the database and its current implementation:
nothing applies to a database immediately. The tool combines four roles:
- Whiteboard: free-form drafting before all information is known, with
  name-only entities and relationships; nothing touches a database.
- Conversion: a sketch becomes a typed design for a chosen engine; a design
  converts from one engine to another through data type conversion maps
  the user can edit; designs come in from a live catalog, a DDL script or
  an exchange format.
- Design: the full modelling surface, with versions saved as checkpoints.
- Modification: an existing database is loaded into a design and changed;
  versions, the live database or a script are compared, the user chooses
  which differences to carry, and the result is a generated change plan
  that reaches a database only through ScratchRobin's native-operation
  review.
TMS Data Modeler is a feature specification and interface reference only.
It is a Delphi/Pascal code base, incompatible with ScratchRobin, and
source-available rather than open source: never copy its code.
Planning only until the PostgreSQL provider-tree migration is further
along.

Owner decisions, 2026-11-08:
- A design's DDN is a text document holding the current state. It is kept
  in the ScratchRobin store and in Git; earlier versions and history live
  in the store and Git history, not in the DDN. Because renames are read
  from that history, every element keeps a stable stored identity.
- A model has four levels: conceptual (the whiteboard), logical, physical
  and deployment. All levels are in the DDN document, linked by DDN's own
  relations, and each can be viewed or edited as elements of the model at
  a given state. A design may cross database engines, platforms, databases
  and schemas, and may describe machines, racks, cloud locations and
  instance types, and reporting.
- Deployment details may be entered by hand (the usual case), taken from
  ScratchRobin's registered servers, or imported from outside sources;
  which outside sources to support is researched during implementation.
- An accepted design produces alter scripts. A change to metadata may lose
  data, so ScratchRobin warns that it may be destructive and not
  reversible: the metadata can be recreated, but the data it referred to
  cannot, unless the database keeps versions (for example ScratchBird).
- ScratchRobin assumes no changes by others while a design is edited.
  Changes are tested when the design is saved: possible conflicts are
  shown and can be recorded in the DDN's notes, or the change can be
  reversed or cancelled. ScratchRobin does not provide concurrent editing.
- An ERD exists in one of three places: the physical database (the
  metadata of what exists), the ScratchRobin store (tables holding the
  design), or Git (a DDN text file under version control).
- System diagrams are limited by the hooks each environment offers. For
  example, monitoring clients such as Nagios can supply information from
  the network; such tools differ widely in what they support, and some
  environments allow automated updates. What is possible is investigated
  at implementation.
- Task-specific viewers and designers are used rather than the
  proof-of-concept DDN viewer and designer, which stay off the menus for
  now.

## BI questions and dashboards (owner direction, 2026-11-08)

BI design (questions, dashboards and their alerts) follows the same process
as cube and ERD design: it is a specialised DDN task, and the patterns in
those two sections apply. The DDN holds the current state and is kept in
the ScratchRobin store and in Git; the store holds the implementation;
versions use directed save points; approval follows the user's security
setup; changes are tested at save. BI tools may use, and be called from,
other ScratchRobin tools such as the visual SQL builder. The existing BI
module was a first pass built without firm design specifications; it is
early work, reused where it fits as the planned elements are implemented.
Mock-ups and a full specification come first; they are a to-do item.

Owner decisions, 2026-11-08 (BI):
- Plan a single query model shared by BI questions and the visual SQL
  builder, possibly expressed in SBsql and translated to each target
  engine, with workarounds for that engine's limits.
- BI designs are DDN, so their text form is kept in Git.
- ScratchRobin's local store is planned to use SBsql (ScratchBird); it
  tracks version details and freshness. The open-source ScratchBird
  edition has fewer features but supports this to a point.
- Metabase and Apache Superset are references only. Rewrite rather than
  bring in code built on different assumptions or with licence questions;
  ScratchRobin is under the PostgreSQL Licence.
- Importing Metabase and Superset content and converting it to DDN is a
  key feature. DDN can define dashboards, graphs, diagrams and dynamic
  data sources.
- ScratchRobin includes a dashboard server for displaying dashboards on
  remote devices, and can also display dashboards itself.
- ScratchRobin has the option of using AI.

Owner decisions, 2026-11-10 (BI questions and dashboards):
- Shared DDN libraries and `DDNViewerSurface` render BI charts and composed
  dashboards across all supported chart profiles; Chart.js stays only during
  transition.
- Merge BI questions and the visual SQL builder onto one SBsql-shaped
  structured query model (with multi-table joins and fan-out warnings),
  retiring the separate ad-hoc builder model while keeping `sql_to_question`
  fidelity reporting (`exact`, `lossy`, `none`) and keeping filter values as
  bound parameters when viewing or opening dialect SQL.
- Store both questions and dashboards in DDN (`designs.fdb` and Git), with
  dashboards referencing questions by design ID; exclude users, grants,
  recipients and secrets from DDN text, and flag saved filter values for
  review.
- Accepting a question or dashboard version makes it active without
  switching on outward effects; subscriptions/alerts, embeds and
  publication to the dashboard server remain separate, reviewed switches.
- Dashboard interaction defaults: card click cross-filters by default with a
  per-card override (`cross_filter`, `highlight`, `none`), filters
  auto-apply, filter state is personal unless pinned by the author, and
  drill-through carries the full active filter context.
- Omit BI write-back in the first release (defer action buttons routed
  through native-operation review).
- Imported monitoring `metric_panel` cards hold static snapshots in BI (do
  not claim live collector values, and never reuse BI questions for
  monitoring; read-only collector bindings are deferred).
- Optional AI mode uses bring-your-own-key drafting that searches existing
  questions first and produces only a draft question or diff for a person to
  review; agents never accept, merge or publish.
- The remote dashboard server runs as a display-only viewer mode of the
  ScratchRobin process under an explicit publishing identity chosen at
  publication, with device tokens that can only narrow via fixed filters.
- Import Apache Superset UUID-keyed YAML ZIP bundles into Draft DDN with an
  explicit loss report first, followed by Metabase serialization/export
  bundles into Draft DDN with an explicit loss report (clean-room
  PostgreSQL-licensed implementations only).

## BI jobs, datasources and displays (owner direction, approved 2026-12-01)

The owning specification is `docs/ANALYTICS_JOB_MODEL.md` (approved), with the mockups in
`docs/en_US/design_assets/analytics/` (pages 01 to 23, English and French) and the donor review and screen specifications
`docs/en_US/bi_ui_*.rst`. This supersedes the earlier BI decisions that conflict with it: questions and dashboards are
no longer separate designs; everything is in a **job**. Read the specification before changing BI. Summary:

- Hierarchy: User, Type (private local, private common, private shared, public common), Job, Connections, DataSources,
  Displays. Connections are chosen from the connections open in the Data Navigator and saved in the configuration store.
- A datasource is a table, view or selectable procedure, and is **live**, **cached** (pulled with remote pushdown into the
  local Firebird Analytics database; cross-connection joins always run locally on the cache, written as FirebirdSQL) or **local**
  (cache-only, editable). Cache options: sharing, refresh by interval, schedule, server event, Kafka or manual,
  retention, size, history, failure policy, protection. Kafka forms exist in the alpha; ingestion is beta.
- **Write-back goes to the local Analytics database only, never to the originating remote database.** Writes to a cache that has a
  remote source need keyed refresh and are kept as an overlay.
- Job status WIP, DRAFT, PENDING, APPROVED (stored as DDN Draft, In-progress, In-review, Accepted). An approved job is frozen:
  a new revision starts at WIP. DEPRECATED, with its pointer to a replacement or Archive, lives in the project, not in the DDN.
  The DDN holds only the current display status; git holds history; a project keeps all its components in one repository.
- Credentials never appear in DDN text, git or the Common Store: a job runs as the current user or, once approved and attached
  to an approved project, as a registered service account. Row, column and domain security is policy held outside the job file.
- The alpha supports everything Metabase and Superset support (import and export both ways are tested in the alpha), except
  their enterprise-only features and free CSS or HTML. The Common Store (shared jobs) and replication into the cache are beta.
- The BI navigator is the Data Navigator's tree component and the BI tabbed icon bars follow the Data Navigator (icon-only
  buttons with localised hover text). Everything follows the colour modes, schemes and the 15 interface locales, switchable
  without a restart. A job's own text is single-language.
- New DDN needs are written as change requests **outside** this repository and the DDN directories (owner passes them on);
  the current one is `/home/dcalford/ddn-change-requests/BI_DDN_CHANGE_REQUEST.md`.

## Analytics module (owner direction, 2026-12-02)

BI Questions & Dashboards (the design-store designer), the BI Library and BI Jobs become **one Analytics module** with one
application id, one launcher icon and one set of controls. The owning specification is `docs/ANALYTICS_MODULE.md` (approved 2026-12-02): read it, and `docs/MODULE_MAP.md`, before changing anything BI. Its section 5 is the parity matrix: every
feature of the earlier BI surfaces has a row with a disposition, and a feature with no row is a defect in the specification.

- The job model (`docs/ANALYTICS_JOB_MODEL.md`) is the Jobs part of it and stays approved. Questions and dashboards are displays and
  layouts inside a job; the designer's Draft/In progress/In review/Accepted names give way to WIP/DRAFT/PENDING/APPROVED.
- The SQL builders must cover CTEs (including recursive) and window functions (frames, named windows, lag/lead, filtering on
  window results). One query model, one generator, one builder component for the SQL Editor and for Analytics query
  datasources (section 8, SQ-01 to SQ-24). Do not add features to the second, hand-written generator in `bi_ddn.py`.
- Implement the specification in full once approved, in the phases of its section 15. **Leave the Cube designer, the Models view
  and the other modules as they are**; they are only connected (section 10).
- Row, column and domain security still waits for SBsql (2026-12-02): no application-level stand-in.
- Module map (owner, 2026-12-02): Data & Engine Manager; Project Manager; Analytics (BI Questions, Cubes, Dashboards, Library,
  Jobs); Design & Planning; Reporting; Data Developer; Health Reporter. Each gets its own specification.

## Screen and form design (owner direction, 2026-11-08)

Screen mock-ups and forms are designed with a specialised DDN designer:
forms are designed, linked to the underlying data, and shared across
applications. The process is the same as for cube, ERD and BI design. This
is the last planning element of the current design stage; its research,
specification and mock-ups are to-do items.

Owner clarification, 2026-11-08 (later): ScratchRobin's part is limited to
the screen mesh (a wireframe of a form) or a screenshot, linked into the
rest of the diagrams, for example to the data a form shows. A full form
designer that builds working forms is outside ScratchRobin's scope.

Owner decisions, 2026-11-10 (screen mesh designer):
- Expand `wireframe.ui@1` in ScratchRobin's reviewed consumer capture with a
  first-class `ui.region` element carrying rectangular bounds and bindings
  alongside `ui.grid` (with named columns), `ui.dropdown`, `ui.radio` and
  `ui.tabs` controls.
- Model screen-to-screen navigation with a `navigation` relation (`control` or
  `ui.region` -> `ui.frame` screen with bounded non-executable trigger/action
  metadata) in `wireframe.ui@1`, and render the derived screen-flow view from
  those relations rather than a separate flow profile.
- Stamp `form_reference` (`SR-F` codes from `formReferences.json`) on the
  `ui_descriptors` form files and support importing ScratchRobin's own `SR-F`
  descriptor forms (and optional QA screenshot manifests) as `Draft` screen
  meshes.
- Destructively replace the stored `asset_blob` image when redacting regions on
  a screenshot so unredacted screenshot bytes are never retained in
  `designs.fdb`.

## Dashboard viewer, collector and history separation

Owner correction, 2026-10-10: engine/server/database dashboards are display-only.
Use dedicated collector connections independent of user sessions; policy-enabled
collection continues without an open viewer. ScratchBird is the intended history
store. Layout/binding edits belong only in the separate DDN dashboard editor,
opened via an authorized context-menu item. Follow
`docs/en_US/firebird_dashboards.rst`; do not introduce editing or administration
controls into the viewer or equate collector access with viewer authorization.

## Current completion scope (owner correction, 2026-10-14)

The owner now requires PostgreSQL, Firebird network and embedded, MySQL,
MariaDB, DuckDB and SQLite to reach the same level of backend completion.
Persistent monitoring history and the ScratchBird connection are included in
that work. Form presentation acceptance belongs to the human team; form
structure is generated from `web/pgadmin/cdeadmin/ui_descriptors/` and gated by
the build (owner direction 2026-10-25, below). Windows/macOS work and
qualification remain with the platform teams, and their evidence is required
before a cross-platform completion claim. All recorded Firebird/DDN/dashboard
requirements remain in scope, including published live dashboard bindings,
native DDN roundtrip/diff/apply and remaining FlameRobin parity. Persistent
SQL history, dashboard definitions and recipes remain in scope. Follow the
acceptance rules in `docs/en_US/firebird_functional_completion.rst`.

## Full native product coverage (owner direction, 2026-10-16)

MySQL, MariaDB, PostgreSQL, DuckDB, SQLite and Firebird network/embedded must be
catalog complete, feature complete, provide predictive SQL completion and syntax
checking, and expose complete native management/maintenance workflows inside
ScratchRobin. Follow `docs/en_US/six_engine_completion.rst` alongside the owning
engine checklists. Declared-task counts and driver receipts qualify only their
recorded scope; they cannot establish full product completion. Missing adapters
are implementation gaps, not reasons to declare a native feature inapplicable.
Native utility dependencies must be integrated with explicit execution-host and
outcome handling; requiring another administration tool or hand-written SQL does
not close a required workflow. Preserve the existing human form-validation and
platform-team ownership boundaries.

Owner correction, 2026-10-16: ScratchBird is under heavy development. Wire its
client drivers and the history integration, but do not run history tests for now.
Keep history qualification explicitly deferred until the owner resumes it; its
absence must not block implementation of the rest of the six-engine matrix.

## Beta edition and source scope (owner correction, 2026-10-20)

Beta supports the open source and source available versions of the engines.
Closed source Enterprise functionality is post beta and must be recorded with
its native dependency and reason for deferral, separately from beta gaps.
Inspect the implementation source, not just grammar, service interfaces or
packaging references, before claiming source availability. Available native
implementations need real tests; absent closed source implementations must not
be replaced with application emulation or counted as beta completion blockers.
MySQL dynamic masking policy administration/execution is post beta: the pinned
community source contains core SQL hooks and column-reference handling, but no
implementation of the required Enterprise object_policy component. Existing
column-reference tests do not establish working masking.

## SQLite version range (owner direction, 2026-10-29)

SQLite is supported from a declared minimum floor, not one exact version. The
floor is 3.35.0, declared once in
`web/pgadmin/cdeadmin/ui_descriptors/sqlite/capabilities.json`
(`version_range.minimum`); 3.53.0 stays the reference profile. Detect the
runtime version and its compile options/modules, and gate each
version-specific feature on both. Grammar, keyword and function tables track
features added and removed across versions, older and newer, until the owner
explicitly retires an older version by raising the floor. Never widen a version
check without the matching gate. The existing 3.53.0 tests stay mandatory; a
version with no available runtime is reported as not run.

## PostgreSQL onto the provider tree (owner direction, 2026-11-08)

PostgreSQL still uses the inherited pgAdmin object tree, while every other
engine uses the provider tree, so each cross-engine feature (Browse data,
To Diagram, the menu and permission model) has needed separate PostgreSQL
wiring or is missing there. Owner direction: move PostgreSQL onto the
provider tree in phases; "the new systems are getting close to the quality
of the legacy and it would be better to make the new system able to support
the old system". This continues the 2026-10-11 direction to preserve the
native PostgreSQL administration surface: its strengths are carried into
the provider tree, not dropped.
1. Parity matrix: every inherited node type and action, and every tool
   entry point, mapped to provider kinds and operations; closed-source
   EDB Advanced Server items recorded as post beta.
2. PostgreSQL navigation on the provider tree, reusing the PostgreSQL-family
   descriptors (YugabyteDB YSQL), switchable per registration while both
   trees exist.
3. Port the tabbed property forms with SQL preview and the version-specific
   SQL templates as shared family forms, reusing pgAdmin's tested SQL.
4. Re-point the tools (debugger, maintenance, backup and restore,
   import/export, grant wizard, schema diff, PSQL, search) to provider
   nodes.
5. Make the provider tree the default when the matrix passes, keep the
   inherited tree for one release, then retire it with dated notes in a
   revertible commit. Do not remove inherited behaviour before its
   replacement is verified.

Owner decision, 2026-11-08: the parity matrix (step 1) is done, and its
proposed order for the remaining work is accepted:
- M2, prerequisites. A PostgreSQL registration can be served by the
  provider tree beside the inherited one; a PostgreSQL navigator; every
  provider resource carries the inherited identity chain (server,
  database, schema, parent relation and object ids) so the inherited tools
  and dialogs still open from provider nodes; Schema Diff and the Query
  Tool list provider endpoints; the inherited-only actions (dashboard,
  monitoring, catalog diagrams, test data, large objects) are declared for
  the provider tree. The supported PostgreSQL version range is an owner
  decision to take first.
- M3, read-only parity for every kind the catalog capture produces, plus
  roles, tablespaces, columns, system catalogs, replica nodes and pgAgent.
- M4, editors where a PostgreSQL-family form already exists, smallest gap
  first; features the YugabyteDB forms refuse are added back for
  PostgreSQL, not inherited as refusals.
- M5, kinds with no reusable form.
- M6, operations and tool openers that do not need the Table family.
- M7, the Table family last, then the debugger and Schema Diff.
- EDB Advanced Server and EDB Distributed items stay post beta.

Owner decision, 2026-11-08 (M2 version range): ScratchRobin supports the
PostgreSQL versions the PostgreSQL project currently supports. A version the
project no longer supports (end of life, archived) is not supported by
ScratchRobin; every version the project supports is. The supported set
changes over time, so check the project's versioning policy when
implementing.

Owner decision, 2026-11-10 (M2 per-server opt-in): option 1. The PostgreSQL
registration stays preserved (inherited Connect, driver, saved password and
tools) and is browsed through the provider tree by a per-server choice kept on
the endpoint's extension profile; no second provider-endpoint manifest. Reason:
a survey found a PostgreSQL provider endpoint cannot verify today and would
lose the inherited tools until M6/M7, contradicting "nothing regresses while
parity is incomplete". Under this option endpoint verification stays the
inherited Connect; the provider's discovery records the runtime after it.

## Engine expansion to full parity (owner direction, 2026-10-29)

Dolt, TiDB, Vitess, CockroachDB, YugabyteDB YSQL, immudb and XTDB are to reach
the same level as PostgreSQL, Firebird, MySQL, MariaDB, SQLite and DuckDB: full
functionality, including each engine's distinctive native features. Order:
the MySQL-wire engines (Dolt, TiDB, Vitess) first, then the PostgreSQL-wire
engines (CockroachDB, YugabyteDB YSQL); immudb and XTDB are not yet ordered.

Forms: use the same forms as much as possible, but never lowest common
denominator. Surface every feature and filter per engine, so nothing is offered
that the engine does not directly support. Each engine keeps its own descriptor
folder over the shared family skeletons, reusing the shared field ids where the
backend field is the same.

Versions: track only significant compatibility breaks, not every minor
version; newer clients generally serve older servers.

## MySQL priorities and MariaDB handoff

Owner direction, 2026-10-22: adopt the eleven comparison-derived MySQL work
items in `docs/en_US/mysql_implementation_priorities.rst`, including the
lower-priority spatial, deployment-automation and notebook workflows. Complete
them alongside the current MySQL beta backlog and native inventory, preserving
their native acceptance requirements. Priority determines sequencing, not
deferral of an accepted item. Once this implementation scope is complete,
stop MySQL feature development and move the active implementation focus to
MariaDB. Keep externally owned forms/platform acceptance, owner-deferred
ScratchBird history testing and post-beta Enterprise functionality separately
recorded; they do not hold up that implementation handoff or establish full
cross-platform product acceptance. Further comparison research must not
automatically expand the agreed MySQL feature queue.

## Studio has its own notation tools (owner direction, 2026-12-31)

SBN/DDN is a separate project: a file format and data exchange format. The tools it
provides are standalone proofs of concept, for verifying diagrams and graphs that
other projects generate in that format.
- Studio creates its own viewer, designer, verifier and converter. Most of the work is
  done on the host. The client receives tiled areas to work on, so a diagram can be far
  more complex than the proof-of-concept tools allow while the client uses less memory
  and CPU.
- Where an earlier section says the DDN project owns rendering or visual editing, or
  tells Studio to use its tools for display and editing, this section takes precedence.
- The proof-of-concept tools remain the check on what Studio draws (2026-12-02).
- Diagram size is limited by a memory setting that the user controls, not by a fixed count. Studio never pins an item
  unless the user does so or sets that preference.
- The goals, decisions and proposed plan are in `docs/NOTATION_TOOLS.md`.

## Diagrams and the status report (owner direction, 2027-01-01)

- Studio must be able to make every diagram type of the notation. `ddn_render/resources/standard/diagram-types.json` is the list, `workspace/new_diagram.py`
  starts one, and `tools/tests/test_new_diagram.py` draws every type. A new type in the notation needs its module and its starter in `ddn_render/starters/`.
- All diagram calculation is on the host, in Python or C++. The browser displays tiles and sends changes back. Very large diagrams are tiled.
- Drawing speed is a requirement, not a later improvement. Measure a large diagram before and after a change to layout or routing.
- The status report is the folder `status` of the website and replaces the old status page; `make status-report` makes it. No other page of the website
  gives progress figures or says what works: such pages grow old. Exception (owner, 2027-01-01): the module pages mark each feature as working, partly working
  or planned; the website build takes the marks from the report's `status.json`, never by hand.

## Status report, names and ScratchBird scope (owner direction, 2026-12-31)

The owning document is `docs/STATUS_REPORT.md`; read it before changing the status
report or describing progress in the README, website or wiki.
- Stages are Complete (a person accepted it), Staged (Claude reviewed it in a
  browser), Tested, Partial with a counted percentage, Blocked, Planned and
  Proposed. Automation may lower a stage and never raises one to Staged or Complete.
- Public text is honest, straightforward, humble and forward looking. It is not
  marketing and does not claim to be better than other tools.
- Names: ScratchBird Studio (SBStudio) replaces ScratchRobin/Robin; ScratchBird
  Notation (SBNotation, SBN; `.sbnd`, `.sbna`, `.sbnn`) replaces DDN; logos stay. The rename is a
  separate piece of work with its own plan: do not rename files, identifiers or
  documents piecemeal.
  Update, 2026-12-31: at the owner's request the documents and the website now use the
  new names (`tools/name_check.py` checks them). Later the same day the owner asked
  for the name in the code to change too: program text, translations and class names now use
  the new names. Kept until the plan: the repository name, `cdeadmin` paths, `scratchrobin.*@1`
  format names, `SCRATCHROBIN_*` variables, `.robin/` folders and other stored identifiers.
  Update, 2026-12-31 (owner): the notation has been renamed. Files end in `.sbnd`, `.sbna` and
  `.sbnn`; the site is https://scratchbird-software-inc.github.io/ScratchBird-Notation/ and the
  repository https://github.com/scratchbird-software-inc/ScratchBird-Notation. Studio was
  moved to it on 2027-01-01: everything Studio writes uses the new names, and every reader passes older
  text through `web/pgadmin/cdeadmin/workspace/sbn_format.py` (`integrations/ddn/format.js` in the browser)
  first. Saved versions are not rewritten. Identifiers inside Studio that contain `ddn` (modules, the
  `ddn_text` column, `ddn-source-workspace@1`, `cdeadmin.ddn-asset.v1`, `static/vendor/ddn`) are not the
  notation's and stay until the plan. Where an earlier section says DDN or names the Diagram-Design-Notation
  repository, read ScratchBird Notation and the repository above.
- ScratchBird support is no longer in the Alpha 0.4 scope or release gate. It is
  blocked until ScratchBird is ready. The standalone requirement is unchanged.
  Update, 2027-01-01 (owner): the repository is renamed from `CDEadmin` to `ScratchBird-Studio`; the website moves with it to
  https://scratchbird-software-inc.github.io/ScratchBird-Studio/ and the old website address stops working. Folders, packages and programs named `cdeadmin` stay.
  Update, 2027-01-01 (owner): the full names are ScratchBird Engine (SB, the Convergent Data Engine), ScratchBird Notation (SBN), ScratchBird Studio (SBS),
  ScratchBird Studio Enterprise (SBE, coming soon: commercial, on-premises servers for small groups) and ScratchBird Collaboration (SBC, coming soon: a web
  subscription service, formerly Weaver). The short forms are for messages between agents and people. Documents, the website and the program's texts use the full
  names, unless a short form is explained there. `SBStudio` stays as a technical name (session names, headers, the program file).
  Progress is written only in the status report; the wiki, README and website link to it. The release gate is in `docs/RELEASE_GATE.md`.
- Release stages (owner, 2027-01-01): **Alpha** is a partial implementation (a chosen part of each module), **Beta** is fully implemented and in QA
  with fault repair, **Gold** is when QA passes. 0.4 is the first public binary release, so its goal is an installer: users do not build it. The status
  report is the detailed task list and is updated as work is done. Speed, memory-leak and similar tests are release gates. Security is corrected in
  stages. Checking the languages is part of QA. There are several alpha gates, each for specific tasks; beta gates after
  the first follow from QA findings. The alpha is a single-user application for Linux, macOS and Windows, built and tested with GitHub's tools. What is not ready
  is hidden. The open-source engines are in the alpha; only commercial engines are beta add-ons, once the first 24 are solid. Beta begins only when every module is built and all 25 databases (the 24 and the ScratchBird Engine) are fully supported (owner, 2027-01-01). Signing the installers comes later. Alpha 0.4 is the fourth release and the first official build (0.1 to 0.3 were private, targeted releases).
  The five alpha gates and their order are approved: `tools/status_report/alpha_gates.json`. Alpha 0.4 has to pass gate 1 only; the later gates are for the alpha releases after it. Gold changes only by repairs until the next planned release. `docs/RELEASE_GATE.md` has the details.
- The baseline (a recorded comparison of the reference engines' behaviour) is a
  planned goal and needs its own specification.
- Unfixed security faults are published as a number only.

## One UI standard and the end of the inherited PostgreSQL interface (owner direction, 2026-12-15)

The provider tree is the single interface for every engine, PostgreSQL
included. It becomes the PostgreSQL default when it does everything the
inherited interface does, and the inherited interface is then removed (one
revertible commit, dated note). The removal gate (G-1 to G-7), and the naming,
interface and coding rules (N, I, C), are in `docs/en_US/ui_standard.rst`; the
analysis is `docs/UI_NORMALIZATION_REPORT.md`. Do not add engine names to menu
labels (lint `engine_names_in_menu_labels`), do not branch shared UI on an
engine, and do not keep two implementations of one thing.

## Unified UI design (owner direction, 2026-10-25)

The owning design document is `docs/en_US/ui_unified_design.rst`. It supersedes per-engine form reviews for structure; `compact_forms.rst`
still governs presentation. All UI work on every engine follows it.

1. Object-centric. A user opens an object from the one browser tree and edits it in
   the family editor. Do not add kind pickers, operation pickers, in-panel trees or
   workspace tabs as a way to reach an object.
2. Family first. Before adding or changing any form, name its object family and tab
   (Section 5 of the design). A field that fits no canonical tab goes on the Engine
   tab. A tab that exists on no family is proposed in the design's open decisions,
   never added by one engine.
3. Declarative only. Forms, tree layout, operations, menu placement and capability
   live in `web/pgadmin/cdeadmin/ui_descriptors/<engine>/`. Do not add branches to
   `relational_admin.py`, `ProviderWorkspaceContent.jsx`, `server.js`,
   `navigator.py`, `context_menu.py` or any shared renderer. If a feature cannot be
   expressed in the descriptor, stop and record it as an open decision with the
   exact field or behaviour that is missing.
4. No raw JSON. `json` and free-text "native action" controls are not user-facing
   controls. Every native option gets a typed control or a grid.
5. No engine branches in UI code. `engine_id ===`, `profile_id ===` and
   `languageProfile ===` comparisons are forbidden outside the descriptor loader and
   provider backends; the lint enforces it. Behaviour differences are declared
   options available to every engine.
6. No new panels. Do not create files under `static/js/Dialogs/`. A form is an
   operation dialog or an editor tab; a tool is registered under Tools and opened
   from a menu. The panel tracker in `ui_unification_status.rst` is reduced, never
   grown.
7. Menus are categorised. Items go in the fixed categories (Section 7). Labels name
   the action, never the engine. Flat engine-prefixed entries are not accepted.
8. Every mutating dialog has a SQL tab showing the provider plan. Do not add a
   separate confirm-step preview.
9. Design system only. Import `cdeadmin_ui` primitives; `@mui/*` imports in provider
   and form code fail lint.
10. Backend features ship with their UI entry. A new provider operation lands with
    its `operations.json` entry, its form, and its family test, or it is recorded as
    unsurfaced in the engine's status page; a declared-task count is not a UI.
11. Delete as you migrate. When an engine's descriptor for a family lands, remove
    that engine's legacy `_form()` branch, `form()` module and panels in the same
    change. Do not leave two implementations.
12. Gates decide. A change is complete when the descriptor validator, the lint rules
    and the family render tests pass. Report the lint counts (json controls, mui
    imports, engine branches, panels) before and after in the change summary.
13. Wording. Labels name the thing ("Character set"), help text carries the native
    keyword, no "exact native ... reference" phrasing in labels. Follow
    `compact_forms.rst` for density and geometry.
14. Scope. The six beta engines get full family editors. The other connector roots
    get the generic family skeleton; do not hand-build forms for them before beta.
    Closed-source features remain post-beta as already recorded.
    Owner direction 2026-10-30: the parity engines (Dolt, TiDB, Vitess,
    CockroachDB, YugabyteDB YSQL, immudb, XTDB) are added to the list of beta
    engines. Each joins the gate lists (`tools/validate_ui_descriptors.py`,
    `tools/tests/test_ui_descriptor_service.py`, the family render fixtures)
    when its descriptor folder lands.

Backend engine streams populate `web/pgadmin/cdeadmin/ui_descriptors/<engine>/`
(see its README.md); the front-end stream owns `families/`, `schema/` and the
shell. Run `make ui-descriptors-check` before publishing; it fails when a form
breaks its family skeleton or when a retired lint count grows
(`tools/ui_lint_maximums.json`). Track progress in
`docs/en_US/ui_unification_status.rst`.

Owner ruling on UI design Decision10, 2026-10-25: MySQL user-key inspection is
metadata-only for beta (key type and byte length). Raw-key retrieval/export is
excluded from the current beta by owner scope, not as closed-source Enterprise
functionality. Keep key material out of public plans, receipts and downloads;
private fingerprint binding and existing native setup/store/generate/remove
remain in scope. This ruling does not implicitly defer native RANDOM PASSWORD
credential delivery or other protected-result workflows.

## Native executables and per-engine driver packs (owner direction, 2026-11-13)

ScratchRobin targets small, optimised, platform-specific native executables
(`linux-x86_64`, `linux-aarch64`, `windows-x86_64`, `windows-arm64`,
`macos-arm64`, `macos-x86_64`, single-architecture per download) paired with
signed, platform-specific per-engine driver packs (`.srpack`), rather than
shipping a full Python virtual environment, pip/wheel tooling or every engine's
client libraries in the base download. The owning specification and 13-pack
matrix are `docs/en_US/native_packaging_and_driver_packs.rst`.

Owner decisions, 2026-11-13:
- Drivers share an underlying `.srpack` unless doing so would lose native
  functionality or type fidelity. Wire-compatible engines without feature loss
  share a pack (`pg-wire` serves PostgreSQL, CockroachDB, YugabyteDB YSQL,
  immudb and XTDB; `mysql-wire` serves MySQL, TiDB, Vitess and Dolt;
  `cassandra-wire` serves Apache Cassandra and YugabyteDB YCQL), while MariaDB
  uses its own `mariadb` pack so neither MariaDB's patched temporal/type C
  connector nor MySQL's patched query-attribute connector is compromised.
- Do not bundle external vendor CLI utilities (`pg_dump`, `pg_restore`, `psql`,
  `mysqlsh`, `mysqlbinlog`, `mariadb-*`, `gbak`, `nbackup`, `gfix`, `isql`,
  `fdbcli`, `fdbbackup`, `cqlsh`, `ycqlsh`, `nodetool`, `sstableloader`) in
  Core or in driver packs. Provide those backup/restore, binlog, service and
  scripting capabilities natively inside ScratchRobin over engine wire
  protocols, C libraries and service APIs (retaining first-party bridges such
  as `cdeadmin-tikv-helper` and Core's tracked SQLite 3.53.0 C helpers); users
  needing standalone external CLIs use the engine vendor's own installer, with
  optional host binary path passthrough.
- Use a two-tier directory-mode compilation pipeline (`--onedir` /
  `--standalone`, never `--onefile` `/tmp` self-extractors) against the custom
  CPython 3.14 + tracked SQLite 3.53.0 build, static module manifest and
  `zstd`-compressed asset/catalog packs: `PyInstaller --onedir` for fast local
  and PR CI iteration, and `Nuitka --standalone --lto=yes` for release builds.
- Deliver and qualify the dependency split, native CLI replacements, `.srpack`
  loader (with Linux `patchelf` `$ORIGIN` RPATH, macOS `@loader_path` +
  same-`%TEAMID%` Hardened Runtime signing, and Windows `os.add_dll_directory`
  + Authenticode) and frozen `scratchrobin-core` executable inside the existing
  Electron runtime first; migrate the desktop UI shell from Electron to Tauri
  v2 only after everything is working and qualified in Electron.

## Data Navigator surfaces (owner-approved design, 2026-11-17)

Before changing the Data Viewer or SQL Editor, read
`docs/en_US/data_navigator_surfaces.rst`. It consolidates the approved two-surface
design, shared components, content/presentation/placement separation, adaptive
forms, explorer/help/colour/language preservation, formatting precedence and
conversion requirements. Its open decisions and implementation ledger distinguish
approval from completion; temporary mockups are not blanket approval. Update the
ledger with implementation and verification evidence as requirements land.
