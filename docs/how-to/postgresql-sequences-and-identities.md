# How to Create, Alter, Restart, Comment, and Drop PostgreSQL Sequences & Identity Columns

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*

The labels in this guide were compared with the source. The steps and the sample SQL were not run in the program, so check the **`SQL`** tab before you apply anything, and use a database you can afford to lose.

This guide shows how to manage PostgreSQL 18.3 **Sequences** (`CREATE SEQUENCE`, `ALTER SEQUENCE`, `RESTART`, `OWNED BY`, `UNLOGGED`, `COMMENT ON SEQUENCE`, `GRANT`, `SECURITY LABEL`, and `DROP SEQUENCE`) using ScratchBird Studio's **Sequence Editor (`SR-F-020064`)**, as well as SQL-standard **`GENERATED {ALWAYS | BY DEFAULT} AS IDENTITY`** columns.

> **PostgreSQL opens an older tree and older forms first.** This guide describes the newer ones. Right-click the server and choose **Browse with the provider tree** before you start.

---

## Capabilities Covered

1. **Typed Integer Sequences (`AS smallint | integer | bigint`)**:
   - Choosing 16-bit (`smallint`), 32-bit (`integer`), or 64-bit (`bigint`, default) sequence arithmetic bounds.
2. **Custom Increment, Bounds, Pre-Allocation Cache, Cycling & Persistence**:
   - Positive or negative `INCREMENT BY`, explicit `START WITH` / `MINVALUE` / `MAXVALUE`, per-session `CACHE`, `CYCLE`, and `UNLOGGED` sequences (`pg_class.relpersistence = 'u'`).
3. **Column Dependency Ownership (`OWNED BY schema.table.column`)**:
   - Binding a sequence's lifecycle to a specific table column so dropping the column or table automatically drops the sequence.
4. **Non-Advancing Live Inspection & Online `ALTER SEQUENCE` (`Edit...`)**:
   - Reading **Current value** from `pg_catalog.pg_sequences` **without** advancing the sequence, setting the next value (**Current value**) or going back to the start value (**Restart at start value (RESTART)**), changing data type, toggling `LOGGED` / `UNLOGGED`, updating `COMMENT ON SEQUENCE`, and managing `USAGE` / `SELECT` / `UPDATE` privileges and `SECURITY LABEL`s.
5. **Safe Destructive Removal (`Drop...`)**:
   - Reviewing `DROP SEQUENCE ... [CASCADE | RESTRICT]` with typed-name confirmation and Planned Statement Impact.

---

## Step 1: Open Create Sequence from Data Navigator

1. Expand `PostgreSQL -> <server> -> <database> -> Schemas -> <schema>` (for example, `seq_showcase`).
2. Right-click **`Sequences`** (or right-click `<schema>` and choose **`Create -> Sequence...`**) and click **`Create Sequence...`**.

*[Screenshot to be added: Opening Create Sequence from the PostgreSQL schema Sequences folder in Data Navigator]*

---

## Step 2: Configure General Identity, Integer Type & Comment

On the **`General`** tab of **Create sequence (`SR-F-020064`)**:

1. Set **Name** to `seq_invoice_number`.
2. Verify **Schema** is pre-filled with `seq_showcase` (and optionally set **Owner**).
3. Select **Data type** = `bigint` (`smallint` bounds to `±32,767`; `integer` bounds to `±2,147,483,647`; `bigint` bounds to `±9,223,372,036,854,775,807`).
4. Enter a **Comment** (`Fiscal invoice allocation sequence`), which emits `COMMENT ON SEQUENCE` in the same transaction.

*[Screenshot to be added: Configuring PostgreSQL sequence name, schema, bigint data type, and comment]*

---

## Step 3: Configure Increment, Start, Min/Max Bounds, Cache, Cycle & Ownership

Stay on the **`General`** tab; there is no separate tab for these fields:

1. Set **Increment** = `10` (negative increments such as `-1` create descending sequences).
2. Set **Start** = `1000`, **Minimum** = `1000`, and **Maximum** = `9999990`.
3. Set **Cache** = `20` (each session takes 20 values at a time, so some numbers may be skipped).
4. Leave **Cycled** unchecked, so that PostgreSQL reports an error when the numbers run out and does not start again. On the **`PostgreSQL`** tab, leave **Unlogged?** unchecked, so that the position survives a crash.
5. On the **`PostgreSQL`** tab you can also choose **Owned by Table** and **Column** (`OWNED BY`) if the sequence belongs exclusively to one table column.

*[Screenshot to be added: Configuring PostgreSQL sequence increment, start, bounds, cache, cycle, and unlogged options]*

---

## Step 4: Read the SQL and Apply

Switch to the **`SQL`** tab to read the statements before you apply them. They should look like this:

```sql
CREATE SEQUENCE "seq_showcase"."seq_invoice_number"
  AS bigint
  INCREMENT 10
  MINVALUE 1000
  MAXVALUE 9999990
  START 1000
  CACHE 20;
COMMENT ON SEQUENCE "seq_showcase"."seq_invoice_number" IS 'Fiscal invoice allocation sequence'
```

Click **`Apply`** to create the sequence and refresh `Sequences` in **Data Navigator**.

*[Screenshot to be added: Reviewing the generated PostgreSQL CREATE SEQUENCE and COMMENT ON SEQUENCE DDL]*

---

## Step 5: Inspect Live Position & Alter / Restart (`Edit...`)

Right-click `seq_invoice_number` under **`Sequences`** and select **`Edit...`**:

1. On **`General`**, **Current value** shows the last value given out. Reading it does **not** use up a number.
2. To jump the counter forward (or backward within `MINVALUE`..`MAXVALUE`), set **Current value** = `5000`. That becomes the next value to be given out. To go back to the start value, tick **Restart at start value (RESTART)**.
3. Change **Increment** = `25` and update **Comment**. Privileges and security labels are on the **`Security`** tab.
4. Read the statements on the **`SQL`** tab. The increment is changed with `ALTER SEQUENCE`, and the new position is set with `setval(...)`. Then click **`Apply`**.

*[Screenshot to be added: Altering a PostgreSQL sequence to restart at 5000, change increment, and update its comment]*

---

## Step 6: Drop a Sequence Safely (`Drop...` Confirmation Modal)

To remove an obsolete sequence (`seq_temp_ticket`):

1. Right-click `seq_temp_ticket` under **`Sequences`** and choose **`Drop...`**.
2. In the **`Drop Sequence`** (`OperationDialog`) modal:
   - Toggle **Drop dependent objects** (`CASCADE`) if column defaults depend on the sequence (or leave unchecked to enforce PostgreSQL `RESTRICT` safety).
   - Type `seq_temp_ticket` into **Type seq_temp_ticket to confirm** and click **`Preview`** to inspect the Planned Statement Impact and `DROP SEQUENCE "seq_showcase"."seq_temp_ticket" CASCADE` statement.
3. Click **`Run`**.

*[Screenshot to be added: Dropping a PostgreSQL sequence with CASCADE and typed-name confirmation]*

---

## Step 7: Try It With SQL — `nextval()`, `currval()`, and `GENERATED AS IDENTITY`

Open the **SQL Editor** and choose the database to try both standalone sequences and SQL-standard identity columns (`GENERATED ALWAYS AS IDENTITY` vs `GENERATED BY DEFAULT AS IDENTITY`):

```sql
CREATE TABLE seq_showcase.invoices (
  internal_id bigint GENERATED ALWAYS AS IDENTITY (START WITH 1 INCREMENT BY 1) PRIMARY KEY,
  invoice_no bigint NOT NULL DEFAULT nextval('seq_showcase.seq_invoice_number') UNIQUE,
  customer_code text NOT NULL
);

ALTER SEQUENCE seq_showcase.seq_invoice_number OWNED BY seq_showcase.invoices.invoice_no;

INSERT INTO seq_showcase.invoices (customer_code) VALUES ('CUST-ALPHA'), ('CUST-BETA');

SELECT internal_id, invoice_no, customer_code, currval('seq_showcase.seq_invoice_number') AS session_currval
FROM seq_showcase.invoices ORDER BY internal_id;
```

*[Screenshot to be added: Executing PostgreSQL nextval, currval, OWNED BY, and GENERATED ALWAYS AS IDENTITY in the SQL Editor]*
