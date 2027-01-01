.. _sql_builder:

***********************
`SQL builder`:index:
***********************

.. note::

   Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation,
   not yet released). The capability table at the end is generated from the engine
   descriptors and was checked current (``python tools/generate_sql_builder_docs.py
   --check``); the engine paragraphs and the list of engines that offer the button
   were corrected to match it. The builder's behaviour was not re-run in the
   interface.

   Owner direction, 2026-11-06 (option b): a visual SQL builder opened from
   the SQL tab writes a query into the editor. Owner direction, 2026-11-08:
   SQLite and DuckDB first, then MySQL and MariaDB. Added 2026-11-08.

The SQL builder is a form that writes a ``SELECT`` statement in the
connection's own SQL and puts it in the SQL tab's editor. It never runs the
statement: review it, change it if you like, and run it as usual.

Opening the builder
===================

On the SQL tab of a connection whose engine offers the builder, click
*Build query…* on the toolbar. As of 4 December 2026 connections of the six
engines in the table at the end of this page (SQLite, DuckDB, MySQL, MariaDB,
PostgreSQL and Firebird) offer it; on other connections the button is not
shown.

The *Build a query* dialog (form reference SR-F-010017) reads the tables
and views of the connection's catalog, with their columns, and the options
the connected engine has.

Options and why some are disabled
=================================

Every option is shown for every connection. An option the connection lacks
is disabled, and the reason is shown with it: in the choice's label in a
list, or under the field. *Options for this connection*, at the top of the
dialog, lists all of them.

The main options are the following; the table at the end of this page lists
every option, including window functions, ``CYCLE`` and ``INTERSECT ALL``, and
the answer of each engine:

* common table expressions (``WITH``), ``RECURSIVE``, and ``MATERIALIZED`` or
  ``NOT MATERIALIZED``;
* ``DISTINCT`` and ``DISTINCT ON``;
* inner, left, right, full, cross and natural joins, and joins on equal
  column names (``USING``);
* ``WHERE`` conditions, combined with ``AND`` or ``OR``;
* the aggregates ``count``, ``sum``, ``avg``, ``min`` and ``max``, also over
  distinct values;
* ``GROUP BY`` columns, ``ROLLUP``, ``CUBE``, ``GROUPING SETS`` and
  ``GROUP BY ALL``, and ``HAVING``;
* ``ORDER BY`` with ``NULLS FIRST`` or ``NULLS LAST``, ``LIMIT`` and
  ``OFFSET``;
* ``UNION``, ``UNION ALL``, ``INTERSECT`` and ``EXCEPT``.

Each engine declares which options it has, from which version, and the
reason shown when one is missing. The declaration is checked against the
version of the connected server or library:

* **SQLite** has no ``DISTINCT ON``, ``ROLLUP``, ``CUBE``, ``GROUPING SETS``
  or ``GROUP BY ALL``. Right and full joins are offered from SQLite 3.45.1,
  the oldest tracked SQLite build that accepts them; SQLite 3.35.0 refuses
  them.
* **DuckDB** has every option. It was checked on DuckDB 1.5.2 only.
* **MySQL** has no ``MATERIALIZED`` common table expressions, ``DISTINCT
  ON``, full joins, ``CUBE``, ``GROUPING SETS`` or ``GROUP BY ALL``. It was
  checked on MySQL 9.7.0, the version ScratchBird Studio supports.
* **MariaDB** lacks the same options. ``ROLLUP`` is written ``GROUP BY ...
  WITH ROLLUP``, and MariaDB cannot sort such a result: a query that uses
  both ``ROLLUP`` and ``ORDER BY`` is refused with that reason. It was
  checked on MariaDB 12.2.2; the versions from 10.6.0 up to it were not
  checked.
* **PostgreSQL** has every option except ``GROUP BY ALL``. It was checked on
  PostgreSQL 18.3 only.
* **Firebird** has no ``MATERIALIZED`` common table expressions, ``CYCLE``,
  ``DISTINCT ON``, ``ROLLUP``, ``CUBE``, ``GROUPING SETS``, ``GROUP BY ALL``,
  ``INTERSECT``, ``EXCEPT`` or ``INTERSECT ALL``. It was checked on Firebird
  5.0.4 only.

The server checks the options again when it writes the statement. If a
query uses an option the connection lacks, the dialog shows the reason and
nothing is put in the editor.

Building a query
================

A query is one or more ``SELECT`` blocks. Each block has:

* **FROM**: a table, view or common table expression, with an optional
  alias, and any joins;
* **Columns**: columns, aggregates or values, each with an optional alias,
  or all columns (``*``). With no columns, every column is read;
* **WHERE**, **Grouping** and **HAVING**.

*Add SELECT (UNION, INTERSECT, EXCEPT)* adds another block, joined to the
previous one by a set operation. *ORDER BY, LIMIT and OFFSET* apply to the
whole query. When the query has more than one block, it is sorted by the
names of its result columns.

Under *WITH*, *Add common table expression* adds a named query that the
main query, and later common table expressions, can read like a table. With
*RECURSIVE*, a common table expression can also read itself; give it a
second block joined by ``UNION ALL`` that follows its rows, for example
from an employee to the people reporting to them.

Column choices are written as *alias.column*, or *table.column* when the
source has no alias. If you rename an alias or a common table expression
after choosing its columns, those choices are marked *(no longer
available)* and are still written as chosen, until you choose again.

*Preview SQL* shows the statement in the dialog. *Insert into editor* puts
it in the editor. If the editor holds text you wrote, you are asked before
it is replaced; nothing is replaced while a statement is running.

How names and values are written
================================

Names are written the way *Browse data* writes them: without quotes when
the connection's SQL reads the name back unchanged, and quoted otherwise.
Text values are written as SQL string literals; numbers must be finite.
Values are never pasted into the statement as SQL.

On MySQL and MariaDB a backslash in quoted text is an escape character
unless the session's ``sql_mode`` includes ``NO_BACKSLASH_ESCAPES``, and the
builder writes the statement before it knows the session. When a text value
contains a backslash, every text value of that statement is written as a
hexadecimal literal (for example ``_utf8mb4 X'433A5C78'`` for ``C:\x``),
which reads back the same in every ``sql_mode``. The builder writes a
``LIKE`` pattern as you enter it, so a backslash in the pattern keeps the
engine's own meaning: checked 2026-11-08, MySQL 9.7.0 treats it as an
escape unless ``sql_mode`` includes ``NO_BACKSLASH_ESCAPES``, and MariaDB
12.2.2 treats it as an escape in both modes.

What the generator can write
============================

The generator behind the dialog (``sdk/sql_builder.py``, model ``sqlmodel@2``) writes, on every engine that has them: arithmetic,
concatenation, ``CASE``, ``COALESCE``, ``NULLIF``, casts and a short per-engine list of functions; ``BETWEEN``, ``LIKE``,
``IN`` lists and subqueries, ``EXISTS``, ``IS DISTINCT FROM``; derived tables, ``VALUES`` lists and ``LATERAL``; multiple CTEs,
recursive ones (the anchor must come first), ``MATERIALIZED``, ``SEARCH`` and ``CYCLE``; set operations; and window functions
(ranking, ``lag``/``lead``, ``first_value``, ``last_value``, ``nth_value``, aggregates) with ``PARTITION BY``, ``ORDER BY``,
``ROWS``/``RANGE``/``GROUPS`` frames, ``EXCLUDE``, ``IGNORE NULLS``, named ``WINDOW`` clauses and ``QUALIFY`` (native on DuckDB,
a derived table elsewhere). Values are bound as parameters and are never written into the text. Each option below was run on the
engine named, by ``tools/sql_probes.py``; an option an engine lacks is refused with its reason.

.. begin generated capability table

====================================================  ===========  ======  =====  =======  ==========  ========
Option                                                SQLite       DuckDB  MySQL  MariaDB  PostgreSQL  Firebird
====================================================  ===========  ======  =====  =======  ==========  ========
Common table expressions (WITH)                       yes          yes     yes    yes      yes         yes     
Recursive common table expressions                    yes          yes     yes    yes      yes         yes     
MATERIALIZED and NOT MATERIALIZED                     yes          yes     no     no       yes         no      
Recursive CTE cycle detection (CYCLE)                 no           no      no     no       yes         no      
SELECT DISTINCT                                       yes          yes     yes    yes      yes         yes     
DISTINCT ON                                           no           yes     no     no       yes         no      
Inner join                                            yes          yes     yes    yes      yes         yes     
Left outer join                                       yes          yes     yes    yes      yes         yes     
Right outer join                                      from 3.45.1  yes     yes    yes      yes         yes     
Full outer join                                       from 3.45.1  yes     no     no       yes         yes     
Cross join                                            yes          yes     yes    yes      yes         yes     
Natural join                                          yes          yes     yes    yes      yes         yes     
Join on equal column names (USING)                    yes          yes     yes    yes      yes         yes     
WHERE                                                 yes          yes     yes    yes      yes         yes     
OR conditions                                         yes          yes     yes    yes      yes         yes     
Aggregate functions                                   yes          yes     yes    yes      yes         yes     
Aggregates of distinct values                         yes          yes     yes    yes      yes         yes     
Window functions (OVER)                               yes          yes     yes    yes      yes         yes     
Window PARTITION BY                                   yes          yes     yes    yes      yes         yes     
Window ORDER BY                                       yes          yes     yes    yes      yes         yes     
GROUP BY                                              yes          yes     yes    yes      yes         yes     
GROUP BY ROLLUP                                       no           yes     yes    yes      yes         no      
GROUP BY CUBE                                         no           yes     no     no       yes         no      
GROUP BY GROUPING SETS                                no           yes     no     no       yes         no      
GROUP BY ALL                                          no           yes     no     no       no          no      
HAVING                                                yes          yes     yes    yes      yes         yes     
ORDER BY                                              yes          yes     yes    yes      yes         yes     
NULLS FIRST and NULLS LAST                            yes          yes     yes    yes      yes         yes     
LIMIT                                                 yes          yes     yes    yes      yes         yes     
OFFSET                                                yes          yes     yes    yes      yes         yes     
UNION                                                 yes          yes     yes    yes      yes         yes     
UNION ALL                                             yes          yes     yes    yes      yes         yes     
INTERSECT                                             yes          yes     yes    yes      yes         no      
EXCEPT                                                yes          yes     yes    yes      yes         no      
INTERSECT ALL                                         no           yes     yes    yes      yes         no      
EXCEPT ALL                                            no           yes     yes    yes      yes         no      
Parenthesised set operands                            no           yes     yes    yes      yes         yes     
Recursive CTE ordering (SEARCH)                       no           no      no     no       yes         no      
WITH inside a derived table or subquery               yes          yes     yes    yes      yes         yes     
Derived tables (subquery in FROM)                     yes          yes     yes    yes      yes         yes     
VALUES lists                                          no           yes     yes    yes      yes         no      
LATERAL derived tables                                no           yes     yes    no       yes         yes     
Function calls                                        yes          yes     yes    yes      yes         yes     
CAST                                                  yes          yes     yes    yes      yes         yes     
Scalar subqueries, EXISTS and IN (subquery)           yes          yes     yes    yes      yes         yes     
Case-insensitive LIKE (ILIKE)                         no           yes     no     no       yes         no      
IS DISTINCT FROM                                      yes          yes     no     no       yes         yes     
Aggregate FILTER (WHERE ...)                          yes          yes     no     no       yes         yes     
Window lag, lead, first_value, last_value, nth_value  yes          yes     yes    yes      yes         yes     
Window lag and lead with an offset default            yes          yes     yes    no       yes         yes     
Window percent_rank, cume_dist, ntile                 yes          yes     yes    yes      yes         yes     
Window frames (ROWS)                                  yes          yes     yes    yes      yes         yes     
RANGE frames                                          yes          yes     yes    yes      yes         yes     
GROUPS frames                                         yes          yes     no     no       yes         no      
Frame EXCLUDE                                         yes          yes     no     no       yes         no      
IGNORE NULLS                                          no           yes     no     no       no          no      
Named windows (WINDOW clause)                         yes          yes     yes    yes      yes         yes     
Filtering on window results (QUALIFY)                 yes          yes     yes    yes      yes         yes     
====================================================  ===========  ======  =====  =======  ==========  ========

* SQLite: 2026-12-02: each option run on sqlite 3.53.0 by tools/sql_probes.py; other versions were not run.
* DuckDB: 2026-12-02: each option run on duckdb 1.5.2 by tools/sql_probes.py; other versions were not run.
* MySQL: 2026-12-02: each option run on mysql 9.7.0 by tools/sql_probes.py; other versions were not run.
* MariaDB: 2026-12-02: each option run on mariadb 12.2.2-MariaDB-ubu2404-log by tools/sql_probes.py; other versions were not run.
* PostgreSQL: 2026-12-02: each option run on postgresql 18.3 (Debian 18.3-1.pgdg13+1) by tools/sql_probes.py; other versions were not run.
* Firebird: 2026-12-02: each option run on firebird 5.0.4 by tools/sql_probes.py; other versions were not run.

.. end generated capability table

The dialog itself still offers the earlier subset (column references, values, aggregates, window functions with ``PARTITION BY``
and one ``ORDER BY`` column, CTEs); the Analytics query builder (``docs/ANALYTICS_MODULE.md``, phase 3) is the same component in
the SQL Editor and in Analytics, and offers all of the above. It does not keep a query once the dialog is closed. Edit the
statement in the editor for anything else.
