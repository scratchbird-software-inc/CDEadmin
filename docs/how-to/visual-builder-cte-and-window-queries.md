# How to Build CTE, Recursive CTE, and Window Queries Using the Visual Builders

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*

The labels in this guide were compared with the source. The steps and the sample SQL were not run in the program, so check the **`SQL`** tab before you apply anything, and use a database you can afford to lose.

This guide shows how to build staged Common Table Expressions (`WITH` and `WITH RECURSIVE`) and SQL Window Analytics (`OVER (...)`, `PARTITION BY`, `ORDER BY`, `ROWS` / `RANGE` / `GROUPS` frames, and reusable `WINDOW` clauses) in the visual query builder of ScratchBird Studio.

> **PostgreSQL opens an older tree and an older Query Tool first.** The builder described here is in the newer SQL Editor. Open that from the Applications menu, or right-click the server and choose **Browse with the provider tree**.

---

## Overview: Two Query Builders

1. **The visual builder in the SQL Editor**, which this guide describes (`View -> Visual Query Builder (DDN)` inside any SQL Editor tab):
   - A drawing area that uses ScratchBird Notation (SBN, formerly DDN), with a **Query Pipeline** bar across the top and a **Visual Query Inspector** on the right (`Sources · CTEs · Columns · Windows · Joins · Clauses`).
   - Supports multi-stage `WITH` / `WITH RECURSIVE` CTEs, `[↻ SELF]` recursive self-joins, `Window Analytics (OVER)` cards, named `WINDOW` clauses, a button that wraps the query so you can filter on a window result, and a mark that says whether the drawing and the SQL agree (`Sync: exact`).
2. **The form-guided query builder in Analytics** (**New datasource**, choose a query, then **Build the query...**):
   - Goes through the query part by part (`FROM`, `JOIN`, `SELECT`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT` / `ROWS`).
   - A query that uses a parameter can be built and then cannot be run, because there is nowhere to give it a value. Its texts are in English only.

Both hide the system tables of the database at first and have a **Show system objects** checkbox whenever you want to inspect catalog tables or views (`pg_catalog.*`, `RDB$*` / `MON$*` / `SEC$*`, `information_schema.*`, `sqlite_*`, `duckdb_*`).

---

## Step 1: Open the Visual Query Builder & Control System Object Visibility

1. Open **Data Navigator** from the left rail, expand your target connector and database (for example, `SQLite -> localhost -> org_analytics_demo.sqlite`), right-click the database, and choose the entry that opens its SQL editor (**Open SQLite SQL editor...** in this example).
2. Switch to the visual canvas from the top menu via **View -> Visual Query Builder (DDN)** (or the **Workspace & Panels** ribbon group).
3. In the right-hand **Visual Query Inspector -> Sources** tab:
   - Notice **Show system objects** is **unchecked by default**, so internal tables are not listed (a small badge such as `1 hidden` says how many). You see your own tables, views, CTEs, and procedures that return rows.
   - Check **Show system objects** at any time when you want to build metadata/diagnostic queries against engine system views (system entries appear with a `SYS` badge).

![Visual Query Builder Sources palette with Show system objects off by default](images/01-visual-builder-sources-no-system-objects.png)

---

## Step 2: Create a `WITH` or `WITH RECURSIVE` CTE Stage

Suppose we want to traverse an organizational hierarchy (`employees.id` <- `employees.manager_id`) to compute every employee's reporting `depth`, and then rank salaries and compute running payroll totals inside each department.

1. Click **`+ Add CTE`** on the top **Query Pipeline** bar, or open the **`CTEs`** tab in the **Visual Query Inspector**.
2. Choose either:
   - **`+ Standard CTE (WITH)`** for staged aggregations, deduplication, or readable multi-step pipelines, or
   - **`+ Recursive CTE (WITH RECURSIVE)`** for hierarchical trees, bill-of-materials graphs, or series generation.
3. In the CTE card:
   - Set **CTE Name** to `org_hierarchy`.
   - Set **Explicit Column List (optional)** to `emp_id, emp_name, dept, salary, depth` (recommended for recursive CTEs and required on engines such as Firebird 5 when column names are referenced by the recursive step).
   - Optionally select **Materialization** (`MATERIALIZED` / `NOT MATERIALIZED` on PostgreSQL, SQLite 3.35+ and DuckDB) or enable **SQL CYCLE Detection Clause** (`CYCLE emp_id SET is_cycle USING traversal_path` on PostgreSQL only).

Two things change on the screen:
- The **Query Pipeline** bar at the top expands into clickable stages:
  `WITH RECURSIVE: [CTE org_hierarchy · Anchor] UNION ALL [↻ org_hierarchy · Recursive] -> [Final SELECT]`.
- A red safety banner warns that `org_hierarchy` currently has no `WHERE` depth guard, `CYCLE` clause, or outer row limit. Such a query might never end.

![Creating the org_hierarchy WITH RECURSIVE pipeline stage](images/02-create-recursive-cte-pipeline.png)

---

## Step 3: Build the Recursive Anchor Stage (Base Case)

With **`CTE org_hierarchy · Anchor`** active in the **Query Pipeline** bar:

1. Open **`Sources`** and click **`+ Add`** next to `employees` (or drag `employees` from **Data Navigator** onto the canvas). It lands on the stage canvas as `employees (t1)`.
2. Open **`Columns`** and define the five anchor output columns matching `org_hierarchy (emp_id, emp_name, dept, salary, depth)`:
   - `t1.id` -> alias `emp_id`
   - `t1.name` -> alias `emp_name`
   - `t1.dept` -> alias `dept`
   - `t1.salary` -> alias `salary`
   - `0` -> alias `depth` (seed level `0` for root executives)
3. Open **`Clauses`** and enter the root condition in **WHERE Condition**:
   ```sql
   t1.manager_id IS NULL
   ```

![Configuring the Anchor stage canvas and base projections](images/03-recursive-cte-anchor-stage.png)

---

## Step 4: Build the Recursive Step (`↻` Self-Reference Join & Termination Guard)

1. Click the amber **`↻ org_hierarchy · Recursive`** pill in the **Query Pipeline** bar (or click **Edit ↻ Recursive Canvas** inside the `CTEs` tab).
2. Notice the canvas automatically pre-populates an amber **`↻ org_hierarchy (r1)`** (`CTE_SELF`) card exposing the output columns inferred from your CTE (`emp_id`, `emp_name`, `dept`, `salary`, `depth`).
3. Open **`Sources`** and click **`+ Add`** next to `employees` to place `employees (t1)` alongside `↻ org_hierarchy (r1)`.
4. Connect `r1.emp_id` to `t1.manager_id` either by dragging directly from the `emp_id` port on `↻ org_hierarchy (r1)` to `manager_id` on `employees (t1)`, or via **`Joins -> + Add Join Relation`** (`INNER JOIN`: `r1.emp_id = t1.manager_id`).
5. Open **`Columns`** and project the inductive columns in matching order:
   - `t1.id`
   - `t1.name`
   - `t1.dept`
   - `t1.salary`
   - `r1.depth + 1`
6. Open **`Clauses`** and add a recursion depth guard in **WHERE Condition**:
   ```sql
   r1.depth < 6
   ```
   As soon as the termination guard is added, the red runaway-recursion warning banner clears automatically.

![Joining the self-reference CTE card to employees on the Recursive Step canvas](images/04-recursive-cte-step-self-join.png)

---

## Step 5: Query the CTE & Add Window Functions (`OVER`) on `Final SELECT`

Now click **`Final SELECT`** in the **Query Pipeline** bar to use `org_hierarchy` and add window calculations to it:

1. Open **`Sources`**. Notice `org_hierarchy` now appears as a **`CTE`** source in the list. Click **`+ Add`** to place **`org_hierarchy (c1)`** on the `Final SELECT` canvas.
2. *(Optional — Reusable Named Window)* Open **`Windows`**, click **`+ Add WINDOW`**, and define:
   - **Window Name**: `w_dept`
   - **PARTITION BY**: `c1.dept`
   - **ORDER BY**: `c1.salary DESC`
3. Open **`Columns`**:
   - Add standard output columns (`c1.emp_name` -> `employee`, `c1.dept` -> `department`, `c1.depth` -> `level`, `c1.salary` -> `salary`).
   - Click **`+ Window (OVER)`** to add window projections (or switch any existing column's function dropdown to **`OVER (...)`**).
4. Configure each window column using either the **1-click Presets** (`Row #`, `Rank`, `Running Total`, `Moving Avg`, `Prior Row (LAG)`) or full custom controls:
   - **`dept_rank`**: choose **`ROW_NUMBER()`** and set **OVER Window Source** to **`WINDOW w_dept`** (compiles to `ROW_NUMBER() OVER "w_dept" AS "dept_rank"`).
   - **`running_payroll`**: click the **`Running Total`** preset on `c1.salary`, set **PARTITION BY** to `c1.dept`, **Window ORDER BY** to `c1.salary DESC`, and keep the frame `ROWS` from `UNBOUNDED PRECEDING` to `CURRENT ROW` (compiles to `SUM(c1.salary) OVER (PARTITION BY c1.dept ORDER BY c1.salary DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS "running_payroll"`).

On the canvas, Studio automatically renders a linked cyan **`Window Analytics (OVER)`** node wired to the contributing source table/CTE (`OVER (2)`).

![Final SELECT canvas with CTE source wired to Window Analytics (OVER)](images/05-final-select-window-over-canvas.png)

### Named `WINDOW` Clauses & Post-Window Filtering Helper

Opening the **`Windows`** inspector tab displays all reusable `WINDOW` definitions for the current stage, plus a button for filtering on window results:

![Named WINDOW clause inspector and 1-click Wrap in CTE helper](images/06-named-window-and-wrap-cte-helper.png)

---

## Step 6: Review Dialect SQL & Run It (`SQL + Data Split`)

1. Switch to **View -> SQL + Data Split** to inspect the synchronized SQL generated by the Visual Builder alongside the result grid.
2. Click **Execute Statement (`F9`)** (the **`▶`** button in the **Execute** ribbon section):

```sql
WITH RECURSIVE
  "org_hierarchy" ("emp_id", "emp_name", "dept", "salary", "depth") AS (
    SELECT
      t1.id AS "emp_id",
      t1.name AS "emp_name",
      t1.dept AS "dept",
      t1.salary AS "salary",
      0 AS "depth"
    FROM "employees" AS "t1"
    WHERE (t1.manager_id IS NULL)
    UNION ALL
    SELECT
      t1.id,
      t1.name,
      t1.dept,
      t1.salary,
      r1.depth + 1
    FROM "org_hierarchy" AS "r1"
    INNER JOIN "employees" AS "t1" ON r1.emp_id = t1.manager_id
    WHERE (r1.depth < 6)
  )
SELECT
  c1.emp_name AS "employee",
  c1.dept AS "department",
  c1.depth AS "level",
  c1.salary AS "salary",
  ROW_NUMBER() OVER "w_dept" AS "dept_rank",
  SUM(c1.salary) OVER (
    PARTITION BY c1.dept
    ORDER BY c1.salary DESC
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS "running_payroll"
FROM "org_hierarchy" AS "c1"
WINDOW "w_dept" AS (PARTITION BY c1.dept ORDER BY c1.salary DESC)
```

![Executed WITH RECURSIVE + WINDOW SQL and live result grid in SQL + Data Split](images/07-executed-recursive-cte-and-window-results.png)

---

## Step 7: Filter on a Window Result (`WHERE dept_rank = 1`)

Standard SQL evaluates `WHERE` *before* `OVER (...)` window functions (of the six supported databases, only DuckDB has `QUALIFY` for this). Whenever you want only the top-ranked row per partition (`dept_rank = 1`):

1. Return to **View -> Visual Query Builder (DDN)** -> **`Windows`** tab.
2. Click **`Wrap in CTE & Filter Outer Query`**.
3. Studio promotes your current `Final SELECT` (including its `OVER` projections and `WINDOW` definitions) into a new CTE stage (`windowed_stage_2`) and creates a clean outer `Final SELECT` referencing `windowed_stage_2 (c1)` with its `WINDOW`-typed columns ready to filter.
4. Open **`Clauses`** on the new `Final SELECT` and enter:
   ```sql
   c1.dept_rank = 1
   ```

![One-click wrapped CTE stage filtering c1.dept_rank = 1 in the outer Final SELECT](images/08-wrapped-cte-filter-window-rank.png)

---

## Differences Between the Databases

Studio writes quotes, row limits and recursive queries in the way the connected database expects. This was checked on one version of each: PostgreSQL 18.3, Firebird 5.0.4, SQLite 3.53.0, DuckDB 1.5.2 and 2.0.1, MySQL 9.7.0 and MariaDB 12.2.2.

| Engine | Recursive CTE Syntax | Window Frame & Named `WINDOW` Support | Row Limit Clause Emitted |
| :--- | :--- | :--- | :--- |
| **PostgreSQL** | `WITH RECURSIVE` + `MATERIALIZED` + `CYCLE` | `ROWS`, `RANGE`, `GROUPS`, Named `WINDOW` | `LIMIT n` |
| **Firebird** | `WITH RECURSIVE` (explicit CTE column list recommended) | `ROWS`, `RANGE`, Named `WINDOW` | `FETCH FIRST n ROWS ONLY` |
| **SQLite** | `WITH RECURSIVE` + `MATERIALIZED` | `ROWS`, `RANGE`, `GROUPS`, Named `WINDOW` | `LIMIT n` |
| **DuckDB** | `WITH RECURSIVE` + `MATERIALIZED` | `ROWS`, `RANGE`, `GROUPS`, Named `WINDOW` | `LIMIT n` |
| **MySQL** | `WITH RECURSIVE` | `ROWS`, `RANGE`, Named `WINDOW` | `LIMIT n` |
| **MariaDB** | `WITH RECURSIVE` | `ROWS`, `RANGE`, Named `WINDOW` | `LIMIT n` |
