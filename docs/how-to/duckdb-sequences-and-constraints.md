# How to Create, Alter, Comment, and Drop DuckDB 1.5.2 Sequences & Default Identifiers

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*

The labels in this guide were compared with the source. The steps and the sample SQL were not run in the program, so check the **`SQL`** tab before you apply anything, and use a database you can afford to lose.

DuckDB 1.5.2 provides schema-scoped 64-bit signed **Sequences** (`CREATE [OR REPLACE] [TEMPORARY] SEQUENCE [IF NOT EXISTS]`) with `nextval()` / `currval()` functions and `COMMENT ON SEQUENCE` metadata inspected via `duckdb_sequences()`.

This guide shows creating, inspecting, commenting, replacing, and dropping DuckDB sequences using ScratchBird Studio's **Sequence Editor (`SR-F-020023`)**, and binding sequences to table columns via `DEFAULT nextval(...)`.

---

## How DuckDB 1.5.2 Sequences Work

1. **Creation Clauses (`OR REPLACE`, `TEMPORARY`, `IF NOT EXISTS`, Bounds & `CYCLE`)**:
   - DuckDB supports `CREATE [OR REPLACE] [TEMPORARY] SEQUENCE [IF NOT EXISTS]`, `START WITH`, `INCREMENT BY` (positive or negative non-zero), `MINVALUE <n>` / `NO MINVALUE`, `MAXVALUE <n>` / `NO MAXVALUE`, and `CYCLE` / `NO CYCLE`.
   - DuckDB forbids combining `OR REPLACE` and `IF NOT EXISTS` in one statement; Studio's form does not let you choose both.
2. **Comment-Preserving Edits vs Parameter Replacement (`Edit...`)**:
   - DuckDB 1.5.2 has no in-place `ALTER SEQUENCE ... INCREMENT BY / RESTART WITH` grammar (`ALTER SEQUENCE` only supports `RENAME` and non-durable `OWNED BY`).
   - In Studio (`SR-F-020023`):
     - **Comment-only edits** run `COMMENT ON SEQUENCE <schema>.<name> IS '...'` (or `NULL`), and leave the counter alone.
     - **Parameter changes** (`start`, `increment`, `minimum`, `maximum`, `cycle`) require checking **`Confirm generator reset on parameter replacement`** on the **`DuckDB`** tab and run `CREATE OR REPLACE SEQUENCE ...`, which **starts the counter again**, followed by `COMMENT ON SEQUENCE ...` to keep the comment.
3. **Non-Advancing Inspection (`duckdb_sequences()`)**:
   - Opening **`Edit...`** displays **Last generated value** directly from `duckdb_sequences().last_value` (`NULL` before first `nextval`) without advancing the sequence.

---

## Step 1: Create a DuckDB Sequence with Bounds & Comment

1. Expand `DuckDB -> <server> -> <database.duckdb> -> Schemas -> main` in **Data Navigator**.
2. Right-click **`Sequences`** (or right-click `main` and choose **`Create -> Sequence...`**) and click **`Create Sequence...`**.
3. Configure **Create sequence (`SR-F-020023`)**:
   - **Name**: `seq_batch_run`
   - **Schema**: `main`
   - **Start value**: `1000`
   - **Increment**: `10`
   - **No minimum bound (`NO MINVALUE`)**: **Checked**
   - **Maximum**: `900000`
   - **Cycle**: **Unchecked**
   - **Comment**: `Analytical batch run counter`
4. Switch to **`SQL`** to read the two statements, then click **`Apply`**. They should look like this:

```sql
CREATE SEQUENCE "main"."seq_batch_run" START WITH 1000 INCREMENT BY 10 NO MINVALUE MAXVALUE 900000;
COMMENT ON SEQUENCE "main"."seq_batch_run" IS 'Analytical batch run counter'
```

*[Screenshot to be added: Creating a DuckDB 1.5.2 sequence with NO MINVALUE, MAXVALUE, and COMMENT ON SEQUENCE]*

---

## Step 2: Inspect `last_value`, Edit Comment, or Replace Parameters (`Edit...`)

Right-click `seq_batch_run` under **`Sequences`** and select **`Edit...`**:

1. Inspect **Last generated value** (read-only from `duckdb_sequences()`).
2. To update only the **Comment** (or toggle **Clear comment**), edit **Comment** on **`General`** and click **`Apply`** — Studio runs `COMMENT ON SEQUENCE` without resetting the counter.
3. To re-seed or change step parameters (for example **Start value** = `5000`, **Increment** = `20`), switch to the **`DuckDB`** tab, enable **`Confirm generator reset on parameter replacement`**, check on the **`SQL`** tab that Studio writes both `CREATE OR REPLACE SEQUENCE ...` and `COMMENT ON SEQUENCE ...`, and click **`Apply`**.

*[Screenshot to be added: Editing and replacing a DuckDB sequence while preserving its COMMENT ON SEQUENCE metadata]*

---

## Step 3: Drop a DuckDB Sequence (`Drop...` Confirmation Modal)

1. Right-click an obsolete sequence (`seq_temp_stage`) under **`Sequences`** and click **`Drop...`**.
2. Choose whether to drop dependent objects too (`CASCADE`), enter `seq_temp_stage` to confirm, click **`Preview`** to inspect the Planned Statement Impact and `DROP SEQUENCE "main"."seq_temp_stage" CASCADE`, and click **`Run`**.

*[Screenshot to be added: Dropping a DuckDB sequence through OperationDialog with CASCADE and typed confirmation]*

---

## Step 4: Try It With SQL — `DEFAULT nextval()`, `currval()`, and `duckdb_sequences()`

Right-click the database and choose **Open DuckDB SQL editor...** to bind `seq_batch_run` to a table's primary key default and inspect `duckdb_sequences()` without advancing it:

```sql
CREATE TABLE pipeline_runs (
  run_id BIGINT DEFAULT nextval('main.seq_batch_run') PRIMARY KEY,
  pipeline_name VARCHAR NOT NULL,
  rows_processed BIGINT NOT NULL CHECK (rows_processed >= 0)
);

INSERT INTO pipeline_runs (pipeline_name, rows_processed) VALUES
  ('bronze_ingest', 125000),
  ('silver_transform', 124890),
  ('gold_rollup', 18400);

SELECT
  r.run_id,
  r.pipeline_name,
  r.rows_processed,
  currval('main.seq_batch_run') AS session_currval,
  s.last_value AS catalog_last_value,
  s.comment AS sequence_comment
FROM pipeline_runs r
CROSS JOIN (SELECT last_value, comment FROM duckdb_sequences() WHERE sequence_name = 'seq_batch_run') s
ORDER BY r.run_id;
```

*[Screenshot to be added: Executing DuckDB nextval, currval, and duckdb_sequences() metadata inspection in the SQL Editor]*
