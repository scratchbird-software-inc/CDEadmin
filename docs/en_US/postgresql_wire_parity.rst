.. _postgresql_wire_parity:

PostgreSQL-wire engine parity
=============================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 320 of 445 labels and names this page puts in emphasis or literal text are present in the application's source. **125 were not found**: ""en-US"", "'pg_class'", "'public, x'", "40 MiB", "ADD CONSTRAINT ... PRIMARY KEY", "ADD VALUE", "ALTER ATTRIBUTE", "ALTER CHANGEFEED" and 117 more. They may be renamed, ordinary emphasis, or features that have changed or gone, so treat this page as **unverified** until someone compares it with the interface.*

Owner direction, 2026-10-29 (``AGENTS.md``, "Engine expansion to full
parity"): CockroachDB and YugabyteDB YSQL reach full functionality at the
level of PostgreSQL, including their distinctive native features. Forms are
shared where possible and filtered per engine, so nothing is offered that the
engine does not directly support. This page records the live evidence for
that filter and the plan that follows from it. The MySQL-wire engines have the
same record in :ref:`mysql_wire_parity`.

(Added 2026-10-31: immudb 1.11.0, also reached over the PostgreSQL wire and
named in the same direction, is recorded here too; see "immudb 1.11.0"
below. Owner decision the same day: offer only what immudb can return, by
any engine method, SQL or not.)

(Added later on 2026-10-31: XTDB 2.1.0, also reached over the PostgreSQL
wire, under the same decision; see "XTDB 2.1.0" below.)

Method
------

``tools/cdeadmin_postgresql_wire_parity_probe.py`` runs a minimal native
statement sequence for each PostgreSQL object kind and clause, and for each
CockroachDB-native one, in a scratch database it creates and drops. Every
statement runs in autocommit on its own connection, so a failure never makes
a later statement fail for the wrong reason. A probe passes only when every
statement executes. Retention probes then read the object back from the
catalog (``pg_indexes``, ``pg_constraint``, ``information_schema``,
``pg_class``; CockroachDB-native clauses from ``SHOW CREATE TABLE``), because
an engine can accept a clause and discard it. The probe also keeps the
notices a statement draws: one that says the clause was ignored or will not
behave as asked marks the probe ``notice``.

Read the results with these limits:

-  Probes use PostgreSQL syntax. A "no" can mean different syntax, not a
   missing feature; the ``crdb-`` probes use CockroachDB's own syntax.
-  A "yes" shows the statements ran. It does not prove the semantics match
   PostgreSQL.
-  Results are for the pinned demo versions and their demo configuration
   (PostgreSQL 18.3, CockroachDB 26.1.3), probed 2026-10-30. Settings change
   results; each result file records the settings that gate features.
-  The CockroachDB demo is one insecure node with no locality and an empty
   ``enterprise.license`` setting. Probes that need regions or passwords fail
   on it for that reason, not because the engine lacks the feature (see
   below). Whether an unlicensed cluster is otherwise limited was not
   checked.
-  The demo turns ``kv.rangefeed.enabled`` on at each start, so changefeeds
   run (owner direction, 2026-10-30). The first probe run, with it off,
   refused them; the committed result is the second run.
-  YugabyteDB YSQL 2025.2.2.2 (PostgreSQL 15.12 based) joined later the
   same day, with ``ysql-`` probes for its own syntax. Its demo is one node
   placed at ``cloud1.datacenter1.rack1``, so tablespace placement can be
   probed there (the probes use that placement). The PostgreSQL and
   CockroachDB columns were re-run with the extended probe; their earlier
   rows did not change.

Regenerate a column with the probe (password from
``CDEADMIN_PROBE_PASSWORD``; for CockroachDB use ``--maintenance-database
defaultdb``), copy the result to
``tools/reference_engine_demos/postgresql_wire_parity/<engine>-<version>.json``,
then refresh the table with ``tools/cdeadmin_postgresql_wire_parity_report.py``.
``--check`` fails when the table and the committed results differ.

``notice`` means the statements ran but a notice said the clause was not
honoured; ``not kept`` means the statement ran but the catalog did not show
the clause afterwards; ``no (code)`` gives the SQLSTATE of the refusal.

Matrix
------

.. parity-matrix-start

======================================  ===============  ==================  =====================
Probe                                   postgresql-18.3  cockroachdb-26.1.3  yugabytedb-2025.2.2.2
======================================  ===============  ==================  =====================
aggregate                               yes              no (0A000)          yes
collation                               yes              no (42601)          yes
column-alter-type                       yes              yes                 yes
column-collate                          yes              no (42601)          yes
column-collate-icu                      no (42704)       yes                 no (42704)
column-generated-stored                 yes              yes                 yes
column-generated-virtual                yes              yes                 no (42601)
column-identity                         yes              yes                 yes
column-rename-drop                      yes              yes                 yes
comment                                 yes              yes                 yes
comment-function                        yes              no (0A000)          yes
comment-policy                          yes              no (42601)          yes
comment-view                            yes              no (42601)          yes
constraint-check                        yes              yes                 yes
constraint-deferrable                   yes              no (42601)          yes
constraint-exclusion                    yes              no (0A000)          no (0A000)
constraint-foreign-key                  yes              yes                 yes
constraint-not-valid                    yes              yes                 yes
constraint-primary-key-change           yes              no (42P15)          yes
constraint-primary-key-change-not-null  yes              yes                 yes
constraint-unique                       yes              yes                 yes
crdb-alter-primary-key                  no (42601)       yes                 no (42601)
crdb-backup                             no (42601)       yes                 no (42601)
crdb-backup-schedule                    no (42601)       yes                 no (42601)
crdb-changefeed                         no (42601)       yes                 no (42601)
crdb-column-families                    no (42704)       yes                 no (42704)
crdb-column-not-visible                 no (42601)       yes                 no (42601)
crdb-column-on-update                   no (42601)       yes                 no (42601)
crdb-database-placement                 no (42601)       no (42602)          no (42601)
crdb-export                             no (42601)       yes                 no (42601)
crdb-external-connection                no (42601)       yes                 no (42601)
crdb-index-hash-sharded                 no (42601)       yes                 no (42601)
crdb-index-inverted                     no (42601)       yes                 no (42601)
crdb-index-storing                      no (42601)       yes                 no (42601)
crdb-index-visibility                   no (42601)       yes                 no (42601)
crdb-retained-families                  no (42704)       yes                 no (42704)
crdb-retained-hash-sharded              no (42601)       yes                 no (42601)
crdb-retained-not-visible-column        no (42601)       yes                 no (42601)
crdb-retained-not-visible-index         no (42601)       yes                 no (42601)
crdb-retained-on-update                 no (42601)       yes                 no (42601)
crdb-retained-partition                 no (42601)       yes                 no (42601)
crdb-retained-row-ttl                   no (22023)       yes                 no (22023)
crdb-retained-storing                   no (42601)       yes                 no (42601)
crdb-row-ttl                            no (22023)       yes                 no (22023)
crdb-session-setting                    no (42704)       yes                 no (42704)
crdb-show-ranges                        no (42601)       yes                 no (42601)
crdb-split-scatter                      no (42601)       yes                 no (42601)
crdb-statistics                         no (42P17)       yes                 no (42P17)
crdb-table-partition-list               no (42601)       yes                 no (42601)
crdb-table-temporary-opt-in             no (42704)       yes                 no (42704)
crdb-zone-config                        no (42601)       yes                 no (42601)
database                                yes              yes                 yes
database-connection-limit               yes              no (0A000)          yes
database-template                       yes              yes                 yes
default-privileges                      yes              yes                 yes
domain                                  yes              no (0A000)          yes
event-trigger                           yes              no (42704)          yes
extension                               yes              yes                 yes
foreign-data                            yes              no (0A000)          yes
function-options                        yes              no (0A000)          yes
function-plpgsql                        yes              yes                 yes
function-set-returning                  yes              yes                 yes
function-sql                            yes              yes                 yes
function-variadic                       yes              no (0A000)          yes
grant-column                            yes              no (42601)          yes
grant-table                             yes              yes                 yes
index                                   yes              yes                 yes
index-brin                              yes              no (0A000)          no (XX000)
index-concurrently                      yes              yes                 no (0A000)
index-desc                              yes              yes                 yes
index-expression                        yes              yes                 yes
index-gin                               yes              yes                 yes
index-gist                              yes              no (42704)          no (XX000)
index-hash                              yes              no (0A000)          yes
index-include                           yes              yes                 yes
index-nulls-not-distinct                yes              no (42601)          yes
index-partial                           yes              yes                 yes
index-rename                            yes              yes                 yes
index-unique                            yes              yes                 yes
large-object                            yes              no (42883)          no (XX000)
listen-notify                           yes              no (42601)          notice
maintenance-analyze                     yes              yes                 yes
maintenance-cluster                     yes              no (42601)          no (0A000)
maintenance-reindex                     yes              no (42601)          no (0A000)
maintenance-vacuum                      yes              no (42601)          notice
materialized-view                       yes              yes                 yes
materialized-view-concurrently          yes              yes                 yes
operator                                yes              no (0A000)          yes
owner-change                            yes              yes                 yes
policy-alter-command                    no (42601)       no (42601)          no (42601)
procedure                               yes              yes                 yes
publication                             yes              no (0A000)          yes
retained-check                          yes              yes                 yes
retained-deferrable                     yes              no (0A000)          yes
retained-fk-actions                     yes              yes                 yes
retained-generated-virtual              yes              yes                 no (42601)
retained-identity                       yes              yes                 yes
retained-include                        yes              yes                 yes
retained-index-method-brin              yes              no (0A000)          no (XX000)
retained-index-method-hash              yes              no (0A000)          not kept
retained-nulls-not-distinct             yes              no (42601)          yes
retained-partial-index                  yes              yes                 yes
retained-security-barrier               yes              no (42601)          yes
retained-sequence-options               yes              yes                 not kept
retained-table-comment                  yes              yes                 yes
retained-unlogged                       yes              not kept            not kept
retained-view-check-option              yes              no (42601)          no (0A000)
role                                    yes              yes                 yes
role-comment                            yes              no (42601)          yes
role-connection-limit                   yes              no (42601)          yes
role-inherit                            yes              no (42601)          yes
role-membership                         yes              yes                 yes
role-password                           yes              no (28P01)          yes
role-rename                             yes              no (42601)          yes
role-superuser                          yes              no (42601)          yes
row-level-security                      yes              yes                 yes
rule                                    yes              no (0A000)          yes
schema                                  yes              yes                 yes
sequence                                yes              yes                 yes
sequence-comment                        yes              no (42601)          yes
sequence-cycle                          yes              no (0A000)          yes
sequence-owned-by                       yes              yes                 yes
statistics-extended                     yes              no (42601)          yes
table                                   yes              yes                 yes
table-as                                yes              yes                 yes
table-inherits                          yes              no (0A000)          yes
table-like                              yes              yes                 yes
table-partitioned                       yes              no (42601)          yes
table-temporary                         yes              no (XCEXF)          yes
table-unlogged                          yes              notice              notice
text-search                             yes              no (0A000)          yes
trigger                                 yes              yes                 yes
trigger-alter                           yes              no (42601)          yes
trigger-instead-of                      yes              no (0A000)          yes
trigger-or-replace                      yes              no (0A000)          yes
trigger-referencing                     yes              no (0A000)          no (0A000)
trigger-statement                       yes              no (0A000)          yes
trigger-truncate                        yes              no (0A000)          yes
trigger-update-of                       yes              no (0A000)          yes
truncate                                yes              yes                 yes
type-composite                          yes              yes                 yes
type-composite-alter                    yes              no (0A000)          no (0A000)
type-enum                               yes              yes                 yes
type-enum-alter                         yes              yes                 yes
type-range                              yes              no (0A000)          yes
view                                    yes              yes                 yes
view-check-option                       yes              no (42601)          no (0A000)
view-recursive                          yes              no (0A000)          yes
view-security-barrier                   yes              no (42601)          yes
ysql-colocated-database                 no (42601)       no (42601)          yes
ysql-hash-code                          no (42883)       no (42883)          yes
ysql-index-hash                         no (42704)       no (42804)          yes
ysql-index-nonconcurrently              no (42601)       no (42601)          yes
ysql-index-split                        no (42601)       no (42601)          yes
ysql-primary-key-hash                   no (42601)       no (42804)          yes
ysql-retained-primary-key-hash          no (42601)       no (42804)          yes
ysql-retained-split-at                  no (42601)       no (42601)          yes
ysql-retained-split-into                no (42601)       no (42601)          yes
ysql-retained-tablespace-placement      no (42601)       no (0A000)          yes
ysql-split-at                           no (42601)       no (42601)          yes
ysql-split-into                         no (42601)       no (42601)          yes
ysql-table-properties                   no (42883)       no (42883)          yes
ysql-tablegroup                         no (42601)       no (42601)          yes
ysql-tablespace-placement               no (42601)       no (0A000)          yes
======================================  ===============  ==================  =====================

.. parity-matrix-end

Findings per engine
-------------------

CockroachDB 26.1.3
~~~~~~~~~~~~~~~~~~

Shared surface it does not have (refused, so not offered):

-  Aggregates, operators, collations (``CREATE COLLATION``), domains, range
   types, rules, event triggers, text search configurations, publications,
   foreign data wrappers (``postgres_fdw`` is "not yet supported"), large
   objects, ``LISTEN``/``NOTIFY``, table inheritance and declarative
   ``PARTITION BY ... PARTITION OF`` partitioning.
-  ``VACUUM``, ``CLUSTER`` and ``REINDEX``; ``ANALYZE`` works.
-  Index methods ``hash``, ``brin`` and ``gist`` on ranges; ``NULLS NOT
   DISTINCT``. ``gin`` works (CockroachDB's inverted index).
-  Deferrable constraints and exclusion constraints.
-  Views ``WITH CHECK OPTION``, ``WITH (security_barrier)`` and recursive
   views.
-  Column-level ``GRANT SELECT (col)``.
-  Statement-level triggers ("not yet supported"); row-level ``BEFORE``
   triggers with a PL/pgSQL function that assigns ``NEW`` run.
-  PostgreSQL's extended-statistics form (``CREATE STATISTICS name
   (dependencies) ON a, b``); CockroachDB's own ``CREATE STATISTICS name ON
   col FROM t`` runs.

Shared surface with different behaviour:

-  ``UNLOGGED`` is accepted with the notice "UNLOGGED TABLE will behave as a
   regular table" and the table is permanent (``relpersistence`` ``p``).
-  ``CONCURRENTLY`` is accepted with a notice that it is not required: every
   index build and materialized-view refresh is already online.
-  ``CREATE TABLE ... AS`` copies no indexes, defaults or constraints and
   adds a hidden ``rowid`` primary key (its notice says so).
-  A primary key on a nullable column is refused; PostgreSQL makes the
   column ``NOT NULL`` itself. Declaring ``NOT NULL`` first works.
-  ``COLLATE "C"`` is not a CockroachDB locale; ICU locale tags such as
   ``"en-US"`` work.
-  ``CREATE EXTENSION`` works for the extensions CockroachDB builds in
   (``fuzzystrmatch`` probed); others are refused.
-  An identity or serial primary key draws a notice recommending UUIDs.

Configuration-gated on the demo (the feature exists; the demo does not
enable it):

-  Passwords: "setting or updating a password is not supported in insecure
   mode". Passwordless users work.
-  Temporary tables: refused unless the session sets
   ``experimental_enable_temp_tables`` (then they work).
-  Changefeeds: need ``kv.rangefeed.enabled``. The demo now sets it and
   ``crdb-changefeed`` passes (a ``null://`` sink, so no sink delivery is
   checked).
-  Multi-region (primary region, survival goals, table locality): the node
   has no locality, so the cluster has no regions.

CockroachDB-native surface that runs: hash-sharded, ``STORING`` and
inverted indexes, index visibility (``NOT VISIBLE``, partial ``VISIBILITY``),
``NOT VISIBLE`` columns, ``ON UPDATE`` columns, column families,
``ALTER PRIMARY KEY``, row-level TTL, ``PARTITION BY LIST`` with
``DEFAULT``, zone configurations, ``SPLIT AT``/``SCATTER``/``UNSPLIT``,
``CREATE STATISTICS``, external connections, ``BACKUP`` and backup
schedules, ``EXPORT`` (with a deprecation notice), ``SHOW RANGES`` and
session settings. Row-level security (``ENABLE ROW LEVEL SECURITY``,
``CREATE``/``ALTER``/``DROP POLICY``) runs, as do PL/pgSQL functions,
procedures and enum and composite types.

YugabyteDB YSQL 2025.2.2.2
~~~~~~~~~~~~~~~~~~~~~~~~~~

92 of the 141 probes run (the shared PostgreSQL surface is close to
PostgreSQL 15's). With the rows added later the same day for clauses first
checked by hand on CockroachDB, 112 of 164: YugabyteDB runs INSTEAD OF,
TRUNCATE, column-list, OR REPLACE and altered/commented triggers, SUPERUSER,
NOINHERIT, CONNECTION LIMIT, role rename and comment, sequence CYCLE and
comments, comments on views, functions and policies, VARIADIC and function
options, database CONNECTION LIMIT and TEMPLATE. It refuses transition
tables (``REFERENCING``) and composite ``ADD ATTRIBUTE``; ``ALTER POLICY ...
FOR`` is a syntax error there as on PostgreSQL 18.3 (so not a CockroachDB
restriction). Shared surface it does not have (refused, so not
offered):

-  Index methods ``brin`` and ``gist``; ``EXCLUDE`` constraints; ``VIEW
   WITH CHECK OPTION``; virtual generated columns (PostgreSQL 15 syntax has
   only ``STORED``).
-  ``CLUSTER``, ``REINDEX``, ``DROP INDEX CONCURRENTLY``, ``REFRESH
   MATERIALIZED VIEW CONCURRENTLY``, large objects. (Correction, same
   day: the probe row ``materialized-view-concurrently`` passes; the
   concurrent refresh I first tried by hand failed only because that view
   had no unique index, which PostgreSQL requires too.)

Accepted but not carried out (the notice says so):

-  ``UNLOGGED`` ("currently ignored"); ``VACUUM`` (a no-op: garbage
   collection is automatic); ``LISTEN``/``NOTIFY``/``UNLISTEN`` ("not
   supported yet and will be ignored").
-  ``USING hash`` becomes YugabyteDB's ``lsm (v HASH)`` ("substituting
   access method"); a sequence's ``CACHE`` is overridden by the server
   flag; table inheritance is a beta feature; tablegroups are beta and
   deprecated.
-  ``ALTER COLUMN TYPE`` and primary-key changes rewrite the table, with a
   notice that the rewrite "may lead to inconsistencies".

YSQL-native surface that runs: ``HASH`` and ``ASC``/``DESC`` key columns in
primary keys and indexes, ``SPLIT INTO n TABLETS`` and ``SPLIT AT VALUES``
(read back from ``yb_table_properties``), ``CREATE INDEX NONCONCURRENTLY``,
tablespaces with ``replica_placement`` (read back from ``pg_tablespace``),
colocated databases, ``yb_hash_code``. Partitioning, triggers (statement
level too), publications, row-level security and a large extension set
(``pg_trgm``, ``hstore``, ``vector``, ``pgcrypto``, ``pg_partman`` and
others) run as on PostgreSQL. Multi-node behaviour (tablet placement
across zones, leader preferences, xCluster) is untested on the one-node
demo.

YugabyteDB progress, 2026-10-30: ``ui_descriptors/yugabytedb`` exists and
YugabyteDB joined the beta-engine gate lists. Trigger and role (user, role)
forms are ``complete`` (``providers/yugabytedb/objects.py``, live round
trips in ``tools/tests/test_ui_descriptor_roundtrip_yugabytedb.py``): every
trigger timing, level and event, ``UPDATE OF`` columns, ``WHEN``, enable
modes, comments, ``CREATE OR REPLACE`` and rename; PostgreSQL role options,
connection limit, expiry, memberships, comments, rename and password
removal. Field ids match the CockroachDB forms where the concept is the
same. Trigger records come from ``pg_trigger`` (WHEN and ``UPDATE OF`` from
``pg_get_triggerdef``), one per trigger. The other families are drafts.

The table form is ``complete`` the same day (``providers/yugabytedb/
tables.py``): columns with identity, stored generated expressions,
collations and comments; primary keys with leading ``HASH`` columns and a
range order; unique, deferrable foreign-key and check constraints;
tablespace, ``SPLIT INTO``/``SPLIT AT``, colocation, partitioning, comment
and row-level security. Alter diffs columns and constraint grids against
the record (as for CockroachDB), changes identity, drops a stored
expression, restates the type to change a collation (the record carries
each column's type), rewrites the table to change its primary key (with a
warning) and moves it between tablespaces. Found live: deferrable
``UNIQUE`` constraints are refused ("not supported yet"; deferrable foreign
keys run), so the editor refuses them; the probe's deferrable row used a
foreign key. The constraint records now come from ``pg_constraint``
(``information_schema`` listed each NOT NULL column as a check). Table
DDL is slow on the one-node demo (the round trip takes about 11 minutes).

The index form is ``complete`` too (``providers/yugabytedb/indexes.py``):
keys with HASH / ASC / DESC (leading HASH keys hashed together),
``UNIQUE`` with ``NULLS NOT DISTINCT``, ``INCLUDE``, a partial predicate,
lsm or gin, tablespace, ``SPLIT INTO``/``SPLIT AT``, ``NONCONCURRENTLY``
and a comment; in place, rename, ``SET TABLESPACE`` and comment. Found
live: an index's ``SPLIT`` clause must come before ``WHERE`` (after
``TABLESPACE``); ``fillfactor`` is refused; gin reads back as ``ybgin``.

The type form (types and domains) is ``complete``
(``providers/yugabytedb/types.py``): enums (add and rename values;
dropping or reordering is refused, as PostgreSQL has no ``DROP VALUE``),
composites (fixed once created: YugabyteDB refuses every attribute
change), range types with a subtype and difference function, and domains
with base type, collation, default, ``NOT NULL`` and checks, of which only
the default, name and comment change afterwards (``ALTER DOMAIN`` ``NOT
NULL`` and constraint changes are "not supported yet"). Enum values use
the field id ``enum_values`` as YugabyteDB's and DuckDB's forms did; the
CockroachDB form's ``values`` is to be aligned when its demo next runs, so
the change is re-checked live. (Update 2026-10-31: aligned; the CockroachDB
type form, editor and record now use ``enum_values``, and its enum round
trip passes live on 26.1.3.)

Catalog speed, measured the same day: YSQL fetches catalog rows over RPC
and a new connection starts with a cold catalog cache. The column query
added for the table editor read every system relation (35 seconds cold);
it now reads user relations only, and a whole catalog read takes about
6 to 10 seconds on the demo, pooled or not. Earlier readings of 65 to 130
seconds were taken while a killed test's queries were still running.

The view form (views and materialized views) is ``complete``
(``providers/yugabytedb/views.py``): column names, recursive views,
``security_barrier`` and ``security_invoker``, comments, a materialized
view's tablespace and ``WITH NO DATA``. A view is altered by renaming
changed columns in place (``ALTER VIEW ... RENAME COLUMN``) and then
``CREATE OR REPLACE VIEW`` with the full column list; a materialized
view's query is fixed, its name, tablespace and comment change. YugabyteDB
had no refresh operation; it now has one (``CONCURRENTLY``, ``WITH NO
DATA``) in its control plane.

The sequence form is ``complete`` (``providers/yugabytedb/sequences.py``):
type, start, increment, bounds, cache, ``CYCLE``, ``OWNED BY``, restart,
comment and rename. ``pg_sequences`` reports YSQL sequences accurately
(CockroachDB's does not); a cache below the server's minimum is raised to
it (``CACHE 10`` read back as 100 on the demo).

The routine form (functions and procedures) is ``complete``
(``providers/yugabytedb/routines.py``): ``IN`` / ``OUT`` / ``INOUT`` /
``VARIADIC`` parameters with defaults, ``RETURNS [SETOF]`` or ``RETURNS
TABLE``, SQL and PL/pgSQL bodies, volatility, ``STRICT``, ``LEAKPROOF``,
``SECURITY DEFINER``, ``PARALLEL``, ``COST``, ``ROWS``, ``SET`` options,
comments and rename. Overloads share a name, so a routine's resource is
now ``name(argument types)`` (before, overloads collided on one name); its
parameters and return type are its identity and fixed once created, and
the rest is changed with ``CREATE OR REPLACE``.

Array types were refused by the editor, for routine parameters and table
columns alike, although YugabyteDB accepts them: the shared type check
had no brackets. A shared ``_safe_type`` now accepts array suffixes
(``int[]``, ``text[3][]``) and checks the base type as before; YugabyteDB
tables and routines use it, and a live test creates array columns and
changes one's type (``int[]`` to ``bigint[]``; ``text[3][]`` reads back
as ``text[]``, as PostgreSQL drops declared sizes). CockroachDB's table
editor still refuses arrays; it moves to ``_safe_type`` when its demo next
runs, so its narrower array support (no nested arrays) is checked live.
(Update 2026-10-31: done; see "CockroachDB alignment, 2026-10-31" below.)

The database form is ``complete`` (``providers/yugabytedb/databases.py``):
owner, template, encoding, libc or ICU locale, connection limit, allowing
connections, the template flag, colocation, comment, session defaults and
rename. Refused by YugabyteDB 2025.2.2.2 and so not offered: a database
tablespace (at create or after) and changing the template flag. Colocation
can be read only from inside the database (``yb_is_database_colocated()``),
so it is create-only and the record reports it for the connected database
alone. Two fixes found on the way:

-  The catalog listed only databases that allow connections, so a database
   edited to refuse them disappeared. It now lists every database except a
   template that refuses connections (``template0``); this is shared with
   CockroachDB, whose databases all allow connections, and immudb. I did
   not check immudb's catalog for ``datistemplate``, so when the wider
   query returns nothing the earlier connectable-only list is used.
-  A list setting such as ``search_path = public, x`` was written back
   quoted, which PostgreSQL reads as one schema named ``public, x``. A
   comma list of plain words is now written bare. CockroachDB's database
   editor still quotes it; whether CockroachDB reads it the same way is
   checked when its demo next runs. (Update 2026-10-31: it does, and its
   editor now writes the list bare too; see below.)

YugabyteDB had no row security policy kind; it now has one, registered
as CockroachDB's is (portfolio catalog, capabilities, navigator Security
group and table child) with a ``complete`` form
(``providers/yugabytedb/policies.py``). It reuses CockroachDB's rules,
which PostgreSQL shares (type and command fixed once created, a clause
cannot be removed; the refusals now name the engine), and adds ``COMMENT
ON POLICY``, which YugabyteDB accepts and CockroachDB refuses. The table's
``ENABLE`` / ``FORCE ROW LEVEL SECURITY`` switches were already in the
YugabyteDB table form.

Placement tablespaces have a ``complete`` engine-object form
(``providers/yugabytedb/tablespaces.py``), replacing the provider form's
raw JSON ``replica_placement`` control: replicas and a grid of placement
blocks (cloud, region, zone or ``*``, minimum replicas, leader
preference), owner and comment. YugabyteDB 2025.2.2.2 refuses changing
the placement or name ("ALTER TABLESPACE not supported yet"), so after
create only owner and comment change. The engine refuses minimum replicas
summing past the replicas and leader preferences that do not run from 1
without gaps; the editor says so before sending. It accepts unknown
placement keys and ``LOCATION`` without effect, so neither is sent. The
JSON-control cap drops to 304.

Extensions have a ``complete`` engine-object form
(``providers/yugabytedb/extensions.py``), replacing the provider's
create-only form: install with schema, version, dependencies
(``CASCADE``) and comment; afterwards ``ALTER EXTENSION UPDATE TO``, ``SET
SCHEMA`` (relocatable extensions only) and the comment. YugabyteDB spells
its own versions (``1.8-yb-1.0``), so the record lists the versions the
installed one has an update path to (``pg_extension_update_paths``) and
the editor refuses any other. 66 extensions are available on the demo,
among them ``vector``, ``pg_cron``, ``pg_partman``, ``documentdb``,
``orafce`` and ``hll``; the form takes the name as text, since a
server-fed choice list needs a catalog-driven options source.

Provider finding, 2026-10-30: the shared relational apply runs a plan in
one transaction, and YugabyteDB refuses ``CREATE DATABASE`` and ``CREATE
TABLESPACE`` there ("cannot run inside a transaction block"), so the
provider's database and tablespace creation had always failed. Plans may
now set ``statements_outside_transaction``; YugabyteDB sets it for database
and tablespace create and drop, and such a plan runs on an owned
autocommit connection (each statement commits on its own, with a warning
when there are several). Index creation on a populated table and a failed
statement's rollback behaved correctly in the same check. (Correction,
same day: that rollback check covered one failing statement, not earlier
DDL in the same plan; see below.)

DDL is not transactional on YugabyteDB 2025.2.2.2 by default. With
``yb_ddl_transaction_block_enabled`` off (its default, and a server-start
setting a session cannot change), ``CREATE TABLE``, ``CREATE SEQUENCE``,
``CREATE ROLE``, ``CREATE EXTENSION`` and ``COMMENT`` all survived a
``ROLLBACK``, and in a plan whose third statement failed the first two
stayed applied. So the editor's multi-statement YugabyteDB plans (a table
with comments, a view's column renames before its replacement, a routine
with its comment) are not atomic: a failure part way leaves the earlier
statements in place. Every such plan now carries a warning saying so.
Plain data changes (``INSERT`` / ``UPDATE`` / ``DELETE``) are not
affected. Not checked: whether enabling the setting on the server makes
these plans atomic. (Checked the same day, below.)

ScratchBird Studio now detects either mode (``providers/yugabytedb/ddl_mode.py``).
The demo starts YugabyteDB with
``--tserver_flags=ysql_yb_ddl_transaction_block_enabled=true``; with it,
``CREATE TABLE`` / ``INDEX`` / ``SEQUENCE`` / ``ROLE`` / ``EXTENSION``,
``ALTER TABLE ... ADD COLUMN`` and ``COMMENT`` (on a table or a database)
all rolled back with their transaction, and a plan failing at its third
statement left nothing; ``CREATE TABLESPACE`` (and ``CREATE DATABASE``)
still refuse a transaction block. The mode is read from
``yb_ddl_transaction_block_enabled``,
``yb_disable_ddl_transaction_block_for_read_committed`` (which turns it
back off for READ COMMITTED sessions) and ``transaction_isolation``:

-  Every catalog read records the server's mode. A plan of several DDL
   statements carries ``ddl_transaction_mode`` (``atomic``,
   ``per-statement`` or ``unknown``) and warns only when the server is
   known to run DDL per statement, or its mode is not known yet.
-  Apply reads the mode again before running several DDL statements; the
   response carries it, and a failure on a per-statement server says that
   the statements before the failing one stay applied.

Live: on the atomic demo a two-statement plan whose second statement
failed left nothing and carried no warning. The per-statement path is
covered by unit tests, and by the earlier live check before the flag was
set; it was not re-run live after the change. Changing the flag recreated
the demo container, and YugabyteDB keeps its data under ``/root/var``,
which is not a retained volume, so the demo cluster started empty and was
re-seeded (``dev.sh seed yugabytedb``). The demo's start check now waits
for a new node to record its masters.

The ``yb-admin`` operations, live on the one-node demo through their
descriptors (``test_control_plane_operations``). The demo writes a
``yb-admin`` wrapper that runs inside the node
(``demo_estate.write_yugabyte_tools``), since the master RPC port is not
published and the masters answer only at the node's advertised address
(its container hostname, read from ``yugabyted.conf`` at registration).

-  ``complete``: load balancer off and on; table flush (new) and compact;
   tablet split; moving a table onto a placement tablespace; restating the
   live placement; database snapshot, restore and delete; snapshot
   schedules (create, reopen, alter, point-in-time restore, delete) and
   CDCSDK streams (create with options, read back, delete), each with a
   new engine-object form.
-  Fixed on the way: schedules and streams sent a bare database name,
   which ``yb-admin`` reads as a YCQL keyspace, so both were rejected for
   YSQL; a namespace type (YSQL database by default) now prefixes
   ``ysql.``. The live-placement form took a key-value box the compiler
   refused; it is a grid of cloud, region, zone and minimum replicas.
   Rejections said only "rejected"; they now carry ``yb-admin``'s error
   line. Stream records held every stream's raw listing; each now carries
   its own options and state, and schedule records the form's interval,
   retention and namespace.
-  Found live: a split is accepted asynchronously and the master drops it
   when the tablet has no flushed data ("Either no SST file or too small
   SST files"), hence the flush operation. The server refuses ``IMPLICIT``
   stream checkpointing by default. A deleted stream stays listed as
   ``DELETING_METADATA`` for a while (over half an hour on the demo).
-  Untested, still ``draft``: node and leader draining (accepted on one
   node, nothing to move to), tablet and master leader step-down (need
   several replicas or masters), clearing the live placement (it ran on
   the demo and left no placement until reconfigured, which I restored by
   hand), and xCluster replication (needs a second cluster).
-  Fixed: with ``yb-admin`` configured, the control plane's table records
   replaced the SQL ones of the same id, so a table reopened with none of
   the editor's fields (found when the full live suite first ran with the
   wrapper). The catalog now keeps the SQL record and adds ``yb-admin``'s
   facts (``table_id``, which compact and flush use).
-  Timing, not explained: that full suite took 45 minutes against 18
   before; one catalog read of the demo database takes 12 to 14 seconds,
   with ``yb-admin`` adding about 1.6.
-  Not fixed: the navigator shows two cluster records for YugabyteDB, the
   shared PostgreSQL-wire catalog's (``YugabyteDB``) and the control
   plane's (``YugabyteDB cluster``, which the load-balancer operation
   targets). (Fixed later on 2026-10-31: the control plane names its
   record ``YugabyteDB`` as the SQL catalog does, so the two merge into one
   record carrying the ``yb-admin`` state; the load-balancer round trip
   passed live on it.)

immudb 1.11.0
~~~~~~~~~~~~~

Checked live on the demo and against the pinned 1.11.0 source,
2026-10-31. Owner decision the same day: offer only what can be read back,
by any engine method.

-  The PostgreSQL-wire layer turns a list of statements into reported
   successes that do nothing (``pkg/pgsql/server/stmts_handler.go:190``).
   The list includes ``ALTER TABLE ... ADD``, ``ALTER TABLE ... ALTER
   COLUMN``, ``GRANT``, ``REVOKE``, ``DROP INDEX``, ``COMMENT ON`` and
   ``CREATE FUNCTION`` / ``TYPE`` / ``TRIGGER`` / ``DOMAIN``. Seen live: an
   added column did not appear. It also drops a CHECK's name. The provider
   already sent column, index and grant changes through the native
   ``/db/sqlexec`` endpoint; table create, alter and drop now go there too.
   A batch there is one transaction: a batch whose second statement failed
   left nothing.
-  Not kept although accepted: ``ALTER COLUMN`` (``SET`` / ``DROP NOT
   NULL``, ``TYPE``) changes only the loaded catalog (``embedded/sql/
   stmt.go:1179``). A view is gone after a database unload and load. A
   sequence restarts: ``NEXTVAL`` gave 1 again after a reload, so it can
   hand out the same values twice. ``FOREIGN KEY`` is neither stored nor
   enforced (a row naming a missing parent went in). None is offered.
-  Read back, but by no catalog query: column defaults and CHECK
   constraints. ``COLUMNS()``, ``SHOW TABLE``, ``information_schema``
   (``column_default`` is the literal ``DEFAULT``) and ``pg_constraint``
   (primary and unique only) omit them. They are in the database's own
   catalog entries in the transaction log, which the native TxScan
   endpoint returns. ``providers/immudb/catalog_log.py`` scans keys only
   (row contents are not fetched), then reads the few catalog transactions
   with values. It caches per database and checks the cached last
   transaction's hash, so a database recreated under the same name is read
   afresh. A truncation commits a full catalog copy marked with its
   truncation point (``pkg/database/sql.go`` ``CopySQLCatalog``), and the
   reader restarts from the latest copy.
-  Untested: that truncation path. immudb requires a retention period of
   at least 24 hours, and nothing on the demo is that old except its
   seeded data, which was not truncated. It rests on the source and a
   unit test.
-  The key layouts are 1.11.0's own. On any other server version
   (``/serverinfo``) defaults and checks are reported unread, never empty.
   While they are unread, the editor refuses check changes and column
   renames or drops.
-  A key-only scan read 3,004 transactions in 0.14 s on the demo. A
   catalog read stops at 500,000 transactions and reports unread, keeping
   what it read, so the next read resumes. A key-only scan does not read
   the value log, and a truncation discards value logs but keeps the
   transaction log (source), so a truncated database still scans.
-  Untested on immudb: replica settings (a second server) and automatic
   history truncation (at least 24 hours of history); both are listed as
   gaps on the database form.
-  Engine behaviour the editor accounts for:

   -  Names fold to lowercase, quoted or not (``embedded/sql/parser.go``),
      so the editor refuses uppercase and quotes names (reserved words
      such as ``key`` then work).
   -  A CHECK fails on NULL, unlike standard SQL: ``CHECK (p >= 0)``
      refused an omitted ``p``. ``p IS NULL OR p >= 0`` allows it; the
      check help says so.
   -  A check keeps its text, so after renaming a column it reads every
      insert failed ("column does not exist (qty)"). The editor refuses
      renaming or dropping a column a check uses until the check is
      dropped.
   -  ``DROP TABLE`` failed ("tbtree: key not found") for every table that
      still had a check, and succeeded once the checks were dropped
      first. The drop sends both in one batch.
   -  There is no ``ADD CONSTRAINT``; a check is set at create and can only
      be dropped. ``CHECK (expr)`` with parentheses failed to parse over
      the PostgreSQL wire and parses natively.
   -  A partial index's ``WHERE`` is not stored in its catalog entry and no
      read returns it, so it is not offered.

-  Descriptor folder ``ui_descriptors/immudb`` (beta-engine gate lists).
   The table form is ``complete``, after a live round trip on 1.11.0
   (``tools/tests/test_ui_descriptor_roundtrip_immudb.py``). Database,
   index and role forms are drafts. View, sequence, routine, trigger and
   type are listed in ``omitted_families.json`` with the reasons above.
   The provider no longer declares view, sequence or constraint kinds.
   (Update the same day: the index, role and database forms are
   ``complete`` too, after live round trips, and the view, sequence and
   constraint entries are gone from ``visual_admin/portfolio_catalog.json``
   as well.)
-  Indexes: a VARCHAR or BLOB column needs a maximum length of at most
   1024 to be in a key or index ("Max key length for variable columns is
   1024"). The table editor refuses an unsized key column before sending,
   and the length and index help say so.
-  Users: immudb keeps every user. ``DROP USER`` deactivates it
   (``pkg/server/multidb_handler.go``), and the user list omits ``active``
   when it is false, so the record sets it. Each live test run leaves one
   deactivated ``rt_user_*`` user. Database permissions read back as
   numbers (1, 2, 254, 255 for sysadmin); the record names them.
-  Database settings: seven are fixed at create (``pkg/server/
   db_options.go`` ``overwriteWith``): file size, maximum key and value
   length, maximum entries per transaction, embedded values, preallocated
   files and index node size. ``update_settings`` offered all of them, and
   the dialog defaults booleans to false, so it always sent embedded
   values and preallocated files and was always refused. It now offers
   only the changeable settings and refuses the fixed ones. Protobuf JSON
   leaves out a false or zero value, so ``{"value": false}`` reads back as
   ``{}``; the post-state check accepts that.
-  Not fixed (engine): while any database is unloaded, immudb cannot list
   databases. ``/db/list``, ``/db/list/v2`` and ``SELECT * FROM
   DATABASES()`` all fail "already closed" (``DatabaseListV2`` reads each
   database's current state, a closed one included). The whole endpoint's
   catalog then fails until the database is loaded again. A failed test
   run left the demo in that state; it was recovered by loading and then
   deleting the leftover databases. The metrics endpoint keeps every
   database seen since the server started, deleted ones included, so it
   cannot stand in. Unload and load stay draft, untested, pending an owner
   decision. (Owner decision later on 2026-10-31: keep unload. Done the
   same day. ``/serverinfo`` also fails "already closed" while a database
   is unloaded, which had taken down the whole endpoint's catalog, not
   only the database list. The provider now reads the version from
   ``/health``, which still answers (``1.11.0-<commit>``). When the list
   fails, it takes the database names the metrics endpoint gives (new
   optional ``metrics_port`` connection field, default 9497) and checks
   each with ``/db/use``. That call succeeds for a loaded database, fails
   "already closed" for an unloaded one and "does not exist" for a deleted
   one, so the deleted names the metrics keep are filtered out, and an
   unloaded database is shown, marked unloaded, without settings, and can
   be loaded from the navigator. A name ``/db/use`` refuses for another
   reason is left out and named in the notice. If the connected database
   is the unloaded one, its tables, keys and documents are not read until
   it is loaded. A server-level "Load database by name" covers a database
   the metrics do not name. Unload and delete warn before running. Unload
   and load read back their state by ``/db/use``; so do database create
   and delete while the list cannot be read. Unload (of another database
   and of the connected one), load from the navigator and load by name
   passed live round trips and are ``complete``.)
-  Left after that work: while any database is unloaded, "Update database
   settings" cannot confirm its change (settings come only from the list),
   so it reports the outcome unconfirmed. The metrics read is plain HTTP;
   behind TLS it fails and only the connected database is checked, with
   the reason shown. Found on the way: the demo registration
   (``tools/reference_engine_demos/register_demo_profiles.py``) never set
   immudb's REST port, so a registered demo endpoint used the default
   8080 and its native features could not reach the demo's 58082. It now
   sets the REST and metrics ports; an endpoint registered earlier needs
   registering again.
-  The database listing fallback noted for immudb under YugabyteDB:
   ``pg_database`` lists only the connected database. immudb's databases
   come from the native list (``/db/list/v2``), which the provider already
   used.
-  2026-11-01 gap probe against the beta engines' administration:

   -  **Defect, fixed:** ``/db/scan`` returns a key reference
      (``/db/setreference``) as its target's entry, with the reference's
      own key in ``referencedBy``. The navigator listed it under the
      target's key, so it replaced the target and the reference was never
      shown. A reference is now listed under its own key, with the key it
      points to (live round trip; the old code fails it). The key form does
      not yet show that a record is a reference; its value is the
      target's. Untested: replacing its value should write a plain key
      over the reference (``/db/set`` on the reference's key), and logical
      delete should remove the reference, not the target.
   -  Not offered yet, all readable: creating key references, and sorted
      sets (``/db/zadd``, read with ``/db/zscan``). immudb has no call that
      lists sorted sets, so one can be read only by naming it, and a member
      cannot be removed.
   -  Sessions: immudb has no session list and no way to end another
      session; only a count (``immudb_active_sessions`` metric).
      ``UpdateAuthConfig`` and ``UpdateMTLSConfig`` return "not supported"
      (``pkg/server/server.go``). Users are covered, deactivate and
      reactivate included.
   -  Left on the demo: the probe's sorted set ``gp:z`` in ``defaultdb``
      (two additions of ``gp:k1``); its keys ``gp:k1`` and ``gp:ref1`` were
      logically deleted. The databases ``rt_db_0d2cd4`` and
      ``rt_side_0d2cd4`` were already there and are left alone.
   -  The round trip needs ``metrics_port`` in its settings when the
      metrics port is mapped (the demo maps 9497 to 59497). Without it, the
      unload tests could not list databases, failed, and left one unloaded.

XTDB 2.1.0
~~~~~~~~~~

Checked live on the demo and against the pinned 2.1.0 source,
2026-10-31, under the same owner decision: offer only what can be read
back, by any engine method.

-  XTDB 2.1.0's SQL has no table, index, view, constraint, sequence,
   routine, trigger or type statements (``core/src/main/antlr/xtdb/antlr/
   Sql.g4``). Its administration statements are ``CREATE USER`` / ``ALTER
   USER ... WITH PASSWORD`` and ``ATTACH`` / ``DETACH DATABASE``. A table
   comes into being with its first document. The provider no longer
   declares index, module, role, privilege, snapshot or compactor kinds,
   and the portfolio catalog no longer lists the first four. The families
   XTDB lacks are in ``ui_descriptors/xtdb/omitted_families.json``.
-  Databases: ``pg_database`` returns only the connected database, and
   ``information_schema.tables`` reports one catalog. ``SHOW
   SNAPSHOT_TOKEN`` names every attached database. It is the base64 of
   the ``TimeBasis`` protobuf (``api/src/main/proto/xtdb/proto/
   basis.proto``), keyed by database name. ``providers/xtdb/basis.py``
   decodes it by field number, version-gated to 2.1.0. On another
   version, or if the token cannot be decoded, the navigator shows the
   connected database and says why. Metrics carry no database name.
-  An attached database's log and storage configuration is not returned
   by anything. It is kept only in the primary database's log and block
   files (``core/src/main/clojure/xtdb/db_catalog.clj``). Attach without
   a configuration keeps log and storage in memory (``Database.kt``
   ``Config`` defaults), and the data is lost on restart. The database
   form stays a draft pending an owner decision on offering a
   configuration that cannot be read back. (Owner decision later on
   2026-10-31: offer it at create only, labelled as not readable
   afterwards. The database form is now ``complete``: the name and the
   attach itself are read back, and the attach and detach round trip
   passed live.)
-  Attach and detach both survived a restart (live). Detach leaves the
   database's files, and attaching the same paths again reopened the old
   data. After a restart, an attached database reappears only when the
   primary log replay reaches its attach message. One check right after
   ``/healthz/ready`` found it missing; a later one found it back.
-  Users are permanent. There is no ``DROP USER``, and
   ``pg_catalog.pg_user`` refuses writes ("Cannot write to table:
   pg_catalog/pg_user"). ``pg_user.passwd`` returns each user's argon2id
   hash to any client; the provider reads only the name and the superuser
   flag. A password change is confirmed by comparing a digest of the
   stored hash before and after. The hash itself is never returned; the
   SHA-256 digest taken before the change is in the operation's result,
   which the operation record shows.
-  The default authentication rule is TRUST for every connection
   (``core/src/main/kotlin/xtdb/api/Authenticator.kt`` ``DEFAULT_RULES``),
   and the demo uses it. A wrong password logged in, and
   ``current_user`` read ``xtdb`` for a session opened as another user. A
   password is stored, but checked only where the server's rules ask for
   it. The role form says so.
-  Tables: ``ERASE`` of every document leaves the table listed in
   ``information_schema.tables`` and ``xt.live_tables``, so "drop" is not
   offered. A column's type is the union of every type the field has
   held, including in erased documents. ``_id`` written as int2 and then
   int8 reads ``[:union :i16 :i64]`` for good. psycopg binds a small
   Python int as int2, so the provider now binds integers as int8, as
   XTDB SQL integer literals are typed. A decimal's type carries its
   value's precision (``[:decimal 32 2 128]``).
-  ``information_schema.schemata`` lists only the four built-in schemas.
   A schema created by a write is listed through its tables, which is how
   the navigator already found schemas.
-  Table create takes the first document as typed rows (``document_fields``:
   field, value type, value) instead of a raw JSON document. The record
   lists every column with XTDB's own type from
   ``information_schema.columns``. The provider had no post-state check;
   it now reads back attach and detach (snapshot token), a new user
   (``pg_user``), a password change (stored-hash digest), table create
   (the document, its columns and any valid-from or valid-to instant it
   was given) and erase (no version remains, ``FOR ALL VALID_TIME FOR ALL
   SYSTEM_TIME``). The check sets the write's await
   token first, so it reads its own write.
-  Descriptor folder ``ui_descriptors/xtdb`` (beta-engine gate lists).
   Table and role forms are ``complete``, and so is Erase on a table,
   after live round trips (``tools/tests/test_ui_descriptor_roundtrip_
   xtdb.py``, through ``create_provider``'s client, as the UI gets it;
   passed on repeated runs). The database form is a draft, as above (now
   ``complete``, see the decision noted above). Erase
   from the document and entity kinds is untested (draft): it is the same
   provider path. Finishing a transaction block (``POST /system/
   finish-block``) is untested (draft): no query reports the block index,
   so its effect cannot be read back here.
-  Left on the demo, all permanent: the probe user ``probe_u1``, the empty
   probe table ``probe_s.t1``, the round-trip user ``rt_xtdb_user``, the
   empty table ``rt_xtdb.orders`` (its ``_id`` and ``qty`` read
   ``[:union :i16 :i64]`` from a run before the int8 binding), and
   ``rt_xtdb.order_lines``, which the test reuses. Earlier runs had already
   left eight ``cdeadmin_user_*`` / ``visual_user_*`` users and ten
   ``cdeadmin_*`` tables. ``tools/cdeadmin_xtdb_live_gate.py``, run once
   here without its destructive checks as a regression check (every
   category it ran passed), writes a new table per run and added
   ``cdeadmin_xtdb_50fc76ab4c77``. The probe database's files were removed
   from the container after detach.
-  2026-11-01 gap probe: the provider listed the three ``xt.metrics_*``
   tables as metric resources, but the portfolio catalog had no metric
   object for XTDB, and inspecting one ran the generic ``xt.version()``
   query. The catalog now has the metric object, and inspect reads that
   metric table (live: 68 gauge rows). Sessions are not offered:
   ``pg_stat_activity`` returns no rows, and there is no ``SHOW ALL``.

Untested on CockroachDB
~~~~~~~~~~~~~~~~~~~~~~~

Owner decision, 2026-10-30: no multi-node, multi-region demo. These need more
than the demo's one node without locality, so neither the probe nor any live
round trip has exercised them. Where the editor offers them, they rest on
CockroachDB's documentation, not on evidence here:

-  Regions: database primary and added regions, survival goals (zone and
   region), table locality (``REGIONAL BY TABLE``, ``REGIONAL BY ROW``,
   ``GLOBAL``), super regions, ``PLACEMENT RESTRICTED``.
-  Range placement across nodes: zone-configuration replica counts and
   constraints actually being satisfied, lease preferences, replica
   relocation and rebalancing. ``SPLIT AT``, ``SCATTER`` and ``UNSPLIT`` pass
   on one node, which proves only that they run.
-  Node operations: decommission, recommission and drain, and node status
   for more than one node.
-  Changefeed delivery: the probe uses the ``null://`` sink, so no Kafka,
   webhook or cloud-storage sink has been checked.

Provider findings (2026-10-30)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

-  The catalog flags ``pg_catalog``, ``information_schema`` and
   ``crdb_internal`` objects as system objects but not ``pg_extension``,
   CockroachDB's own schema for ``spatial_ref_sys`` and the geometry
   catalogs, so its objects appear as user objects.
-  Hidden columns appear as ordinary columns: ``rowid`` (a table without a
   primary key) and the hash-sharded index's ``crdb_internal_..._shard_N``.
   ``information_schema.columns.is_hidden`` identifies them. An editor that
   reopens such a table would try to drop or re-add them.
-  Column records carry only the type and nullability: no position,
   default, generation or key membership, so a table editor cannot reopen a
   table faithfully (the MySQL-wire reader was enriched the same way for
   Dolt).
-  Node and locality records need the ``cockroach`` CLI (``cockroach_path``
   in the route), which the demo route does not set, so the catalog has no
   nodes. ``crdb_internal`` reads are refused in 26.1 unless the session sets
   ``allow_unsafe_internals``. Fixed the same day: the demo writes a
   ``cockroach`` wrapper (a one-shot container of the demo image on the host
   network) and registers it with ``cockroach_insecure``; the catalog now
   lists node 1, and ``node status --decommission`` reads through it.
   Decommission and recommission were not run (see "Untested on
   CockroachDB").
-  The provider passes CockroachDB through the generic relational forms:
   the trigger form offers Firebird's ``active`` and ``position`` and an
   ``INSTEAD OF`` timing; the user form offers MySQL's ``host`` and
   ``plugin`` and requires a password; the table form takes columns and
   constraints as JSON. ``type`` is inspect-only although enum and
   composite types run, and there is no policy kind although row-level
   security runs.
-  Fixed the same day: ``pg_extension`` is flagged as a system schema;
   hidden columns are marked (``hidden``) with CockroachDB's own type
   expression (``native_type``) and key membership (``column_key``);
   columns carry position, default, generation and identity (in the shared
   reader, with the narrow query as fallback); constraints come from
   ``pg_constraint`` with ordered columns, references, rules and check
   clauses, which leaves out the ``<ids>_not_null`` pseudo-checks
   ``information_schema`` lists; the constraints on hidden columns
   (``rowid``'s primary key, a shard column's check) are dropped and their
   index marked hidden; indexes carry columns, directions, ``STORING``,
   uniqueness, method (``inverted`` for gin), hash sharding with its bucket
   count, partial predicate and visibility.
-  Triggers and principals, 2026-10-30. ``information_schema.triggers``
   lists a trigger once per event, so a trigger on two events appeared
   twice; trigger records now come from ``pg_trigger`` and carry timing,
   events, function, arguments and the ``WHEN`` clause. User and role
   records carry login, SQL login, role options, expiry and memberships from
   ``SHOW ROLES``. The trigger, user and role forms are CockroachDB's own
   (``providers/cockroachdb/objects.py``) and their descriptors are
   ``complete`` after live round trips
   (``tools/tests/test_ui_descriptor_roundtrip_cockroachdb.py``).

Checked live on 26.1.3 for those forms (not yet in the probe):

-  Triggers: only ``FOR EACH ROW``, ``BEFORE`` or ``AFTER``, on ``INSERT``,
   ``UPDATE`` or ``DELETE``, with string arguments and a ``WHEN`` clause.
   Refused: ``INSTEAD OF`` (on views too), ``TRUNCATE``, column lists
   (``UPDATE OF``), ``REFERENCING``, statement-level triggers,
   ``CREATE OR REPLACE TRIGGER``, and every ``ALTER TRIGGER``,
   ``ENABLE``/``DISABLE TRIGGER`` and ``COMMENT ON TRIGGER``.
-  A ``WHEN`` clause must write row fields as ``(NEW).col``; ``NEW.col`` is
   refused ("no data source matches prefix").
-  A trigger argument containing a single quote cannot be stored: however
   the literal is written (``''``, ``E'\''``, dollar quoting), CockroachDB
   re-renders the statement with the quote unescaped and fails to parse it.
   The provider refuses such an argument with that reason.
-  Role options that run: ``LOGIN``, ``SQLLOGIN``, ``CREATEDB``,
   ``CREATEROLE``, ``CREATELOGIN``, ``CONTROLJOB``, ``CONTROLCHANGEFEED``,
   ``CANCELQUERY``, ``VIEWACTIVITY``, ``VIEWACTIVITYREDACTED``,
   ``VIEWCLUSTERSETTING``, ``MODIFYCLUSTERSETTING``, ``REPLICATION``,
   ``BYPASSRLS`` (each with its ``NO`` form), ``PASSWORD NULL`` and
   ``VALID UNTIL``. Refused: ``SUPERUSER``, ``INHERIT``, ``CONNECTION
   LIMIT``, ``RENAME`` and ``COMMENT ON ROLE``. ``ALTER ROLE ... [IN
   DATABASE] SET`` and ``GRANT SYSTEM`` run but have no editor yet.
-  Enum types: ``ADD VALUE`` (with ``BEFORE``/``AFTER``), ``RENAME VALUE``,
   ``DROP VALUE`` and ``RENAME TO`` run; composite ``ADD ATTRIBUTE`` is
   refused. Later the same day: composite ``DROP``, ``RENAME`` and
   ``ALTER ATTRIBUTE`` are unimplemented too; ``DROP VALUE`` is refused
   while a row holds the value. ``pg_type`` lists every table's row type
   as ``typtype 'c'`` (the old catalog reported each table as a composite
   type; fixed: a composite is the one whose ``pg_class`` row is
   ``relkind 'c'``). A user type's ``pg_type`` oid is its descriptor id
   plus 100000 while ``pg_description`` keeps the bare id, so
   ``obj_description`` finds no type comment; the catalog joins with the
   offset, restricted to ``pg_type`` descriptions.
-  Policies: ``CREATE``/``ALTER``/``DROP POLICY`` run and ``pg_policy`` and
   ``SHOW POLICIES`` read them back; ``COMMENT ON POLICY`` is refused.
   Later the same day: ``ALTER POLICY`` takes ``TO``, ``USING``, ``WITH
   CHECK`` and ``RENAME TO``; ``AS`` and ``FOR`` are syntax errors there.
   ``USING (NULL)`` and ``WITH CHECK (NULL)`` are stored as the
   expression ``NULL`` (refusing every row), and nothing removes a clause,
   so the editor refuses clearing one rather than drop and recreate the
   policy (which would leave the table unguarded in between).
   ``pg_policies`` gives role names; ``pg_class.relrowsecurity`` and
   ``relforcerowsecurity`` reflect ``ENABLE``/``FORCE ROW LEVEL
   SECURITY``. Policies are the ``row-policy`` kind (as for PostgreSQL),
   children of their table; the table editor has the two switches.
-  ``ALTER COLUMN ... TYPE`` is refused while a policy expression references
   the column.
-  Tables are created with ``schema_locked = true`` by default (seen in
   ``SHOW CREATE TABLE``).
-  Tables, checked for the table editor:

   -  ``ALTER PRIMARY KEY`` keeps the old key's columns as a ``UNIQUE``
      index (``<table>_<columns>_key``). So does ``DROP CONSTRAINT``
      plus ``ADD CONSTRAINT ... PRIMARY KEY`` in one statement, which was
      expected not to. The editor uses ``ALTER PRIMARY KEY`` and its plan
      warns of the index.
   -  ``DROP IDENTITY`` is refused while the table is ``schema_locked``
      ("cannot automatically unlock the table"); the editor unlocks and
      relocks around it. The other column changes it emits unlock by
      themselves.
   -  A ``UNIQUE`` constraint is dropped with ``DROP INDEX
      table@name CASCADE``; ``ALTER TABLE ... DROP CONSTRAINT`` is
      refused for it.
   -  ``ALTER COLUMN ... DROP STORED`` turns a stored computed column into
      a regular one; a virtual column is refused. A virtual computed
      column cannot belong to a family.
   -  ``SET DEFAULT`` type-checks strictly (an ``INT`` default on a
      ``STRING`` column is refused).
   -  ``ON UPDATE`` expressions and column families are visible only in
      ``SHOW CREATE TABLE`` (``SHOW CREATE ALL TABLES`` for the catalog);
      NOT VISIBLE columns share ``is_hidden`` with the engine's own hidden
      columns (``rowid``, ``crdb_internal_expiration``, hash-shard
      columns), which the catalog tells apart by name and default.
   -  A collation tag is stored normalized (``"en-US"`` reads back as
      ``en_US``).
   -  ``obj_description(oid)`` without a catalog argument matches
      built-in function descriptions: an uncommented table read back a
      function's help text as its comment. Fixed 2026-10-30 (table and
      index comments now name ``'pg_class'``); a live check covers it.
-  Operations, checked through their descriptors: zone configuration and
   reset (database, table), scatter (table, index), refresh, changefeed
   create / pause / resume / add and drop table / set sink / cancel, job
   pause / resume / cancel, schedule pause / resume, backup and restore.
   Findings: ``BACKUP`` and ``RESTORE`` inside the provider's transaction
   are refused ("cannot be used inside a multi-statement transaction
   without DETACHED"), so the operation failed every time; they now run
   ``DETACHED`` and the job is followed. ``range_min_bytes`` and
   ``range_max_bytes`` must be set together. ``ALTER CHANGEFEED`` needs a
   paused changefeed, and a changefeed keeps its sink type ("Altering the
   sink type of a changefeed is disallowed"); the provider refuses a type
   change. A job that is still pausing cannot be resumed. The demo
   profile registers backup and sink allowlists inside the node's
   ``nodelocal`` directory (and ``null://``). Node, region, locality and
   range-relocation operations stay untested on one node.
-  Databases: ``CREATE DATABASE`` with ``ENCODING 'UTF8'`` and
   ``OWNER``, ``COMMENT ON DATABASE``, ``ALTER DATABASE ... OWNER TO``,
   ``RENAME TO``, ``SET``/``RESET`` run (session defaults read back from
   ``SHOW DEFAULT SESSION VARIABLES FOR ROLE ALL``). Refused:
   ``CONNECTION LIMIT``, ``TEMPLATE``, ``LC_COLLATE``, ``LC_CTYPE``
   (correction, same day: the probe row ``database-template`` shows
   ``TEMPLATE template0`` accepted without a notice; the refusal came from
   ``LC_COLLATE`` in the same statement. Its effect was not checked and the
   editor does not offer it. ``CONNECTION LIMIT`` is refused unless -1);
   ``ALTER DATABASE ... PLACEMENT`` needs the session setting
   ``enable_multiregion_placement_policy``. The catalog had listed
   CockroachDB's ``system`` database as a user database; it is now flagged
   as a system object.
-  Routines: SQL and PL/pgSQL; ``IN``/``OUT``/``INOUT`` parameters with
   defaults; ``RETURNS [SETOF]`` (``RETURNS TABLE`` renders as ``OUT``
   parameters and ``SETOF RECORD``); volatility, ``STRICT``,
   ``LEAKPROOF`` (immutable only), ``SECURITY DEFINER``; ``CREATE OR
   REPLACE`` (which resets every option it does not name) and ``RENAME
   TO``. Refused: ``VARIADIC``, ``PARALLEL``, ``COST``, ``SET`` options
   and ``COMMENT ON FUNCTION``/``PROCEDURE``. ``pg_proc.prosecdef`` stays
   false after ``ALTER FUNCTION ... SECURITY DEFINER`` while ``SHOW
   CREATE`` shows ``DEFINER``; ``pg_get_function_arguments`` gives
   PostgreSQL type names without defaults. The record reads ``SHOW CREATE
   ALL ROUTINES``, matched to ``pg_proc`` by name and parameter names.
   Overloads share a name, so routine resources are now named
   ``name(arguments)`` (they collided before) and are dropped by
   signature; a trigger names its function ``name()``.
-  Sequences: ``AS INT2/INT4/INT8``, ``START``, ``INCREMENT``,
   ``MINVALUE``/``MAXVALUE`` (or ``NO``), ``CACHE`` with ``PER NODE`` or
   ``PER SESSION``, ``OWNED BY`` (or ``NONE``), ``RESTART [WITH]`` and
   ``RENAME TO`` run; ``CYCLE`` is unimplemented and ``COMMENT ON
   SEQUENCE`` is a syntax error. ``pg_sequences.data_type`` reports bigint
   for an ``INT4`` sequence; ``SHOW CREATE ALL TABLES`` renders sequences
   exactly and the record reads it. The cache scope has state: a cache
   above 1 is ``PER NODE`` by default; a scope-less ``CACHE n`` on a
   ``PER SESSION`` sequence is silently ignored, as is ``PER NODE CACHE
   n``; node becomes session directly, but session becomes node only after
   ``PER SESSION CACHE 1``. The editor names the scope on every step and
   resets first when leaving ``PER SESSION``.
-  Views: ``CREATE OR REPLACE VIEW`` refuses to rename an existing column
   ("cannot change name of view column") or drop one, so the editor always
   sends the column list with a replacement. ``COMMENT ON VIEW`` and
   ``COMMENT ON MATERIALIZED VIEW`` are syntax errors, and ``COMMENT ON
   TABLE`` refuses a view; ``CREATE OR REPLACE MATERIALIZED VIEW`` is a
   syntax error. ``pg_matviews.ispopulated`` stays true after ``WITH NO
   DATA`` (selecting says "has not been populated"), so the record does not
   report it. A materialized view has a hidden ``rowid`` column.
   ``REFRESH`` (``CONCURRENTLY``, ``WITH NO DATA``) runs.
-  Indexes: keys with directions and expressions, ``UNIQUE``, inverted
   (``USING GIN`` or ``CREATE INVERTED INDEX``), hash-sharded with a bucket
   count, ``STORING`` (``INCLUDE`` is accepted and read back as
   ``STORING``), a partial predicate and visibility run; in place an index
   takes ``RENAME TO``, ``VISIBLE``/``NOT VISIBLE``/``VISIBILITY`` and
   ``COMMENT ON INDEX``. Expression keys read back as
   ``crdb_internal_idx_expr`` in ``information_schema.statistics``, so the
   record takes keys from the ``pg_indexes`` definition; NOT VISIBLE reads
   back as visibility 0. The provider admits index ``alter`` from
   2026-10-30. Fixed the same day: the catalog lost a partial predicate
   when visibility was below 1 (rendered after the predicate).

CockroachDB alignment, 2026-10-31
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Items left from the YugabyteDB work, checked live on 26.1.3:

-  Enum values: the type form, editor and record use ``enum_values``, as
   YugabyteDB's and DuckDB's forms do (was ``values``).
-  Arrays: tables (create and column type change), routine parameters and
   return types, and composite type fields use the shared ``_safe_type``,
   which the editor had refused. CockroachDB has one array dimension:
   ``STRING[3][]`` is a syntax error ("unimplemented: this syntax") and
   ``STRING[3]`` is stored as ``STRING[]``, so the editor refuses a second
   dimension before sending. YugabyteDB's composite fields and domain base
   types still use the narrower check; they move when its demo next runs.
   (Done later on 2026-10-31, live on 2025.2.2.2: a composite type with
   ``text[]`` and ``int[][]`` fields reads back as ``text[]`` and
   ``integer[]``, since YSQL keeps no declared dimensions, and a domain
   over ``varchar(20)[]`` reads back as ``character varying(20)[]``. No
   dimension cap, as in PostgreSQL.)
-  Array routine arguments: ``pg_get_function_arguments`` gives an array
   by its internal name (``_int8``), so a function named
   ``rt_first(_int8)`` could not be found by ``rt_first(int8[])``. The
   record now writes array positions as ``int8[]``, using ``pg_type`` to
   tell which positions are arrays, since a user type can itself be named
   ``_odd``. Array slices (``a[1:1]``) are unimplemented in CockroachDB.
-  List settings: CockroachDB reads a quoted ``'public, x'`` as one schema
   named ``public, x``, as PostgreSQL does, so its database editor writes a
   comma list of plain words bare too. CockroachDB does not apply database
   session defaults to ``root``'s sessions (a login role received
   ``public, x`` and the time zone, ``root`` neither); the settings help
   says so, and the live test checks as a login role.
-  The policy refusals naming the engine and the shared database listing
   (every database except a template refusing connections) pass the
   CockroachDB row-security and database round trips.

Shared native administration, 2026-11-01
----------------------------------------

Probed live on CockroachDB 26.1.3 and YugabyteDB 2025.2.2.2, each feature
executed and read back before it was offered
(``providers/pgwire_administration.py``; each engine declares only what it
reads back). Every operation is confirmed by the provider's own read-back
after it runs, and the live round trips read it back again:

-  ``TRUNCATE TABLE`` (optionally ``CASCADE``), read back as an empty table;
-  ``ANALYZE``: CockroachDB, a ``SHOW STATISTICS`` row created within ten
   minutes (a fresh table has none); YugabyteDB,
   ``pg_stat_user_tables.last_analyze`` within ten minutes;
-  ``ALTER TABLE ... SET SCHEMA`` and ``OWNER TO``. CockroachDB refuses a new
   owner without ``CREATE`` on the table's schema; the refusal is passed on;
-  ``VALIDATE CONSTRAINT`` for a ``NOT VALID`` constraint
   (``pg_constraint.convalidated``);
-  role and user session defaults, ``ALTER ROLE ... [IN DATABASE ...]
   SET``/``RESET`` (``pg_db_role_setting``). Database defaults are already
   the database editor's settings grid and are not duplicated;
-  ``GRANT``/``REVOKE`` on a database, schema or type, read for the exact
   grantee (CockroachDB ``SHOW GRANTS`` also lists ``public``'s grants;
   YugabyteDB ``aclexplode``). CockroachDB accepts ``DROP``, ``RESTORE`` and
   ``ZONECONFIG`` on a database but never shows them in ``SHOW GRANTS``, so
   they are not offered; YugabyteDB offers ``TEMPORARY`` instead;
-  sessions: CockroachDB cluster-wide (``SHOW CLUSTER SESSIONS``, ``CANCEL
   QUERIES`` for the session's statements, ``CANCEL SESSION``;
   ``pg_stat_activity`` is empty there); YugabyteDB ``pg_stat_activity``
   with ``pg_cancel_backend`` and ``pg_terminate_backend``.

Not offered: YugabyteDB ``REINDEX`` and ``ALTER SYSTEM`` ("not supported
yet"), ``VACUUM`` (accepted with no observable effect), large objects; and
CockroachDB ``UNSPLIT AT`` (ranges merge asynchronously, so it cannot be read
back). Partition changes after create (CockroachDB repartitioning,
YugabyteDB attach and detach) read back but need a structured partition-bound
editor first, so they are not yet offered. Update, later on 2026-11-01: they
are offered with typed bounds on a single-column key. Each value is entered as
text and quoted by the provider; a range end is a value, ``MINVALUE`` or
``MAXVALUE``. YugabyteDB: Create partition and Attach partition (range, list,
hash or default) on a partitioned table, Detach on a partition, confirmed from
``pg_inherits`` and the bound ``pg_get_expr`` returns, compared value by value.
CockroachDB: Repartition the primary index by list (one row per value, or
Default) or range, or remove partitioning, confirmed from ``SHOW PARTITIONS``
value by value; CockroachDB refuses a column that is not the first primary key
column and the refusal is passed on. Multi-column keys, subpartitions and
CockroachDB index partitioning remain open.

CockroachDB's own administration, also added on 2026-11-01, each read back
live first:

-  cluster settings, listed from ``SHOW CLUSTER SETTINGS``: Set and Reset
   to default. ``SET CLUSTER SETTING`` cannot run in a transaction, so these
   run on their own autocommit connection. A set is confirmed by origin
   ``override`` and the value; CockroachDB normalizes some values (``40MiB``
   reads back ``40 MiB``), so spacing and case are ignored and any other
   difference is reported unconfirmed. A reset is confirmed by origin
   ``default``;
-  system privileges on a role or user, ``GRANT``/``REVOKE SYSTEM`` with or
   without grant option, read from ``SHOW SYSTEM GRANTS``. 22 privileges read
   back under their own names; ``REPAIRCLUSTERMETADATA`` is accepted but
   shown as ``REPAIRCLUSTER``, so it is not offered;
-  ``SPLIT AT`` on a single-column primary key, read from ``SHOW RANGES``
   (numbers render bare, strings quoted with ``\\`` and ``"`` escaped).
   ``UNSPLIT AT`` is not offered (see above);
-  table storage parameters, one per change, read from
   ``pg_class.reloptions``: ``exclude_data_from_backup``, ``schema_locked``
   and the ``sql_stats_*`` collection, forecast and histogram parameters.
   ``fillfactor`` and ``autovacuum_enabled`` are accepted and discarded, so
   they are not offered. Tables start with ``schema_locked = true``;
   CockroachDB records false by removing the option, and ``schema_locked``
   must change on its own.

The CockroachDB cluster settings,
system privileges, ``SPLIT AT`` and storage parameters (now offered, above),
and the YugabyteDB object kinds its catalog lacks (collation, event trigger,
publication, foreign data wrapper, aggregate, operator, cast, rule, language)
are recorded in the probe notes and are separate work.

YugabyteDB event triggers, rules, collations and publications, 2026-11-01
(``providers/yugabytedb/catalog_objects.py``), each probed live first and
edited from the object tree like every other kind. The dialect contract was
regenerated from a live qualification that executed every task (67 -> 79
tasks); the metrics contract is unchanged because the new snapshot lacked 33
lazily registered metrics.

-  Event triggers are the event variant of the trigger form (event, command
   tags, function, enable mode, comment, rename). Event, function and tags
   cannot change in place.
-  Rules (``CREATE [OR REPLACE] RULE``) on a table: event, ``INSTEAD`` or
   ``ALSO``, condition and commands; the record is read back from
   ``pg_get_ruledef``. ``ALTER RULE ... RENAME`` is refused by YugabyteDB, so a
   rule keeps its name.
-  Collations with the ICU or libc provider; rename, ``SET SCHEMA`` and
   comment. Nondeterministic collations are refused by YugabyteDB.
-  Publications for all tables or for listed tables (``SET``/``DROP TABLE``
   afterwards), rename and comment. YugabyteDB refuses publishing a subset of
   DML commands and schema-level publications; column lists and row filters
   are accepted but not yet read back or edited.

Aggregates, operators, casts, the foreign-data-wrapper chain and languages
remain.

Later on 2026-11-01, aggregates, operators and casts, each probed live first
(contract 79 -> 88 tasks from a live qualification):

-  Aggregates are the aggregate variant of the routine form: inputs, state
   function and type, final and combine functions, initial condition,
   parallel safety and sort operator; a definition change runs ``CREATE OR
   REPLACE AGGREGATE``; owner, comment and rename. ``ALTER AGGREGATE ... SET
   SCHEMA`` is refused by YugabyteDB; ordered-set aggregates are accepted but
   not offered yet.
-  Operators (prefix or binary): function, commutator, negator, estimators
   and hash/merge support; afterwards ``SET (RESTRICT, JOIN)``, ``SET
   SCHEMA``, owner and comment.
-  Casts with a function, through text (``WITH INOUT``) or binary-compatible,
   explicit, on assignment or implicit; only the comment changes in place.
   Only casts created in the database are listed. ``WITHOUT FUNCTION``
   between enum types is refused by YugabyteDB.

The foreign-data-wrapper chain and languages remain.

Later again on 2026-11-01, the postgres_fdw chain (contract 88 -> 97 tasks
from a live qualification):

-  Foreign servers: wrapper, type, version, options (``ADD``/``SET``/``DROP``
   afterwards), owner, comment and rename.
-  User mappings for a role or ``PUBLIC``, with options. A password is a
   secret: it is refused as a plain option, and a secret-reference path for
   FDW options is not built yet, so a mapping that needs one cannot be
   completed from the editor.
-  Foreign tables are the foreign variant of the table form: columns (no
   primary key, unique or identity), server and options; afterwards add, drop
   and rename columns, options, comment, rename and ``SET SCHEMA``. The
   shared listing showed a foreign table as an ordinary table; it is now only
   the foreign-table kind. Column options, column type changes and ``IMPORT
   FOREIGN SCHEMA`` (which needs a reachable server) are not offered yet.

Languages are not offered: ``ALTER LANGUAGE`` is refused by YugabyteDB
2025.2.2.2 ("not supported yet"), no procedural language beyond ``plpgsql``
and ``sql`` is available to install, and ``CREATE LANGUAGE`` could only alias
an existing handler.

Plan
----

#. Catalog: flag ``pg_extension``; mark hidden columns and keep them out of
   the editor's column grid; carry position, default, generation, identity
   and key membership on columns, and definitions on constraints and
   indexes (including ``STORING``, hash-sharded, inverted, partial and
   visibility).
#. Demo: a ``cockroach`` CLI wrapper for node status, decommission and
   recommission, as the Vitess demo has for ``vtctldclient``. Proposed, for
   the owner to decide: an opt-in demo setting for rangefeeds, and an
   opt-in multi-node, multi-region demo for the region and range
   operations, which one node cannot prove.

   Owner decision, 2026-10-30: rangefeeds are on in the demo; there is no
   multi-node demo, and what it would have proved is listed under
   "Untested on CockroachDB" below. The CLI wrapper is in the demo.
#. Provider forms per family, reusing the PostgreSQL provider's field ids
   (corrected 2026-10-30: the PostgreSQL provider has no effective forms of
   this kind to reuse, and its descriptors use pgAdmin's own ids.
   CockroachDB compiles through the shared relational administration, so
   its forms keep that layer's ids, as Vitess, TiDB and Dolt do):
   table (columns, constraints, families, TTL, locality), index (method,
   storing, hash-sharded, partial, visibility), trigger (row-level only),
   user and role (passwordless where the cluster requires it), type (enum,
   composite), policy (new kind), and the native surface on the Engine tab
   or as engine objects.
#. A descriptor folder ``ui_descriptors/cockroachdb`` drafted from the
   provider's effective forms, filtered by this matrix, with a form becoming
   ``complete`` only after a live round trip checks what the engine holds.
#. The shared PostgreSQL descriptors are still ``draft`` and are another
   stream's work; CockroachDB takes field ids from the PostgreSQL provider's
   effective forms, not from those drafts (see the correction above: the
   ids are the shared relational administration's).

Progress, 2026-10-30: the descriptor folder exists; trigger and role
(user, role) forms are ``complete``; database, table, index, sequence, view
and routine are drafts and type is pending. The table form's existing
columns take add, drop and rename only (the shared column diff), so a type,
default or nullability change on an existing column is not yet sent.
Update, same day: the table form is ``complete``
(``providers/cockroachdb/tables.py``). It creates tables with identity,
computed (stored or virtual), NOT VISIBLE, ON UPDATE, family and comment
per column, the four constraint kinds with foreign-key actions, row-level
TTL and a table comment; in alter mode it changes existing columns (type,
default, nullability, visibility, ON UPDATE, identity, stored to regular,
comment) and diffs each changed constraint grid against the table record.
Key membership and family stay fixed on existing columns.
The sequence and routine forms are ``complete`` too (``sequences.py``,
``routines.py``; the provider admits function and procedure alter).
The database form is ``complete`` the same day (``databases.py``), which
leaves no CockroachDB family form in draft. Row security policies followed as a new
``row-policy`` kind (``policies.py``; ``portfolio_catalog.json`` lists
it for CockroachDB), with a ``complete`` engine-object form.
The view (with materialized views; alter is admitted for them, which
``portfolio_catalog.json`` had excluded), index and type forms are
``complete`` the same day
(``providers/cockroachdb/indexes.py``, ``types.py``; the provider admits
type create, alter and drop).
