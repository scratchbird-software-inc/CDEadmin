# How to Create, Alter, Restart, Comment, and Drop MariaDB 12.2 Sequences & `AUTO_INCREMENT`

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*

The labels in this guide were compared with the source. The steps and the sample SQL were not run in the program, so check the **`SQL`** tab before you apply anything, and use a database you can afford to lose.

Unlike MySQL, **MariaDB 12.2** has SQL **Sequences** (`CREATE SEQUENCE`, `ALTER SEQUENCE`, `NEXT VALUE FOR` / `NEXTVAL()`, `PREVIOUS VALUE FOR` / `LASTVAL()`, `SETVAL()`) which it stores as special tables, as well as `AUTO_INCREMENT` columns.

This guide shows creating, inspecting, restarting, commenting, and dropping MariaDB sequences using ScratchBird Studio's **Sequence Editor (`SR-F-020047`)**, and combining sequences with `AUTO_INCREMENT` in the SQL Editor.

---

## MariaDB 12.2 Sequence Capabilities Covered

1. **Signed & Unsigned Integer Storage Types (`AS TINYINT..BIGINT [UNSIGNED]`)**:
   - Choose `TINYINT`, `SMALLINT`, `MEDIUMINT`, `INT`, or `BIGINT` with optional **`UNSIGNED`** (`0` up to `18,446,744,073,709,551,615`).
2. **Creation Modifiers (`OR REPLACE`, `TEMPORARY`, `IF NOT EXISTS`)**:
   - `CREATE OR REPLACE SEQUENCE` and `CREATE SEQUENCE IF NOT EXISTS`, plus session-scoped `CREATE TEMPORARY SEQUENCE`.
3. **Bounds, Pre-Allocation Cache (`CACHE` / `NOCACHE`) & Cycling (`CYCLE` / `NOCYCLE`)**:
   - Explicit `MINVALUE` / `NO MINVALUE`, `MAXVALUE` / `NO MAXVALUE`, `CACHE <n>` (setting `0` emits `NOCACHE`), and `CYCLE` / `NOCYCLE`.
4. **Sequence Comments on Both Create & Alter**:
   - MariaDB accepts `COMMENT = '...'` inside `CREATE SEQUENCE`, whereas `ALTER SEQUENCE` does not accept `COMMENT = '...'` directly — because MariaDB implements sequences as sequence tables, Studio writes `ALTER TABLE <db>.<seq> COMMENT = '...'` alongside `ALTER SEQUENCE` when updating comments in **`Edit...`**.
5. **Non-Advancing Live Value Inspection & Confirmation-Guarded `RESTART`**:
   - **`Edit...`** reads `SELECT next_not_cached_value, cycle_count FROM <seq>` without advancing the sequence, and guards `RESTART` / `RESTART WITH <n>` behind an exact sequence-name confirmation field.

---

## Step 1: Open Create Sequence from Data Navigator

1. Expand `MariaDB -> <server> -> <database>` (for example, `cdeadmin_demo`).
2. Right-click **`Sequences`** (or right-click `<database>` and choose **`Create -> Sequence...`**) and click **`Create Sequence...`**.

*[Screenshot to be added: Opening Create Sequence under a MariaDB 12.2 database in Data Navigator]*

---

## Step 2: Configure Unsigned Integer Type, Bounds, Cache, Cycle & Comment

1. On the **`General`** tab of **Create sequence (`SR-F-020047`)**:
   - Set **Name** = `seq_order_ticket` and **Database** = `cdeadmin_demo`.
   - Select **Native integer type** = `BIGINT` and tick **Unsigned (requires explicit type)** (`AS BIGINT UNSIGNED`).
   - Enter **Comment** = `Unsigned 64-bit order ticket generator`.
2. Further down the same tab (there is no separate tab for these fields):
   - Set **Exact start value** = `100000`, **Exact signed increment** = `1`, and **Exact signed cache size (0 = NOCACHE)** = `50`.
   - Set **Minimum intent** = `VALUE` and **Exact minimum** = `100000`. Leave **Maximum intent** as it is to keep the normal upper limit of the type.
   - Set **Cycle intent** = `NOCYCLE`.

*[Screenshot to be added: Configuring MariaDB 12.2 BIGINT UNSIGNED sequence bounds, cache, NOCYCLE, and comment]*

---

## Step 3: Preview Native MariaDB Sequence DDL & Apply

Switch to the **`SQL`** tab to read the statement, then click **`Apply`**. It should look like this:

```sql
CREATE SEQUENCE `cdeadmin_demo`.`seq_order_ticket`
  AS BIGINT UNSIGNED
  START WITH 100000
  INCREMENT BY 1
  CACHE 50
  MINVALUE 100000
  NOCYCLE
  COMMENT = 'Unsigned 64-bit order ticket generator'
```

*[Screenshot to be added: Reviewing MariaDB CREATE SEQUENCE AS BIGINT UNSIGNED DDL preview]*

---

## Step 4: Inspect Uncached Position, Restart & Edit Comment (`Edit...`)

Right-click `seq_order_ticket` under **`Sequences`** and select **`Edit...`**:

1. Look at **Current position (next_not_cached_value)**. Reading it does not use up a number. Because numbers are taken in blocks, it can be ahead of the last number used.
2. To restart the sequence at `200000`:
   - Enter **Exact next value** = `200000` and type `seq_order_ticket` in **Sequence name (restart only)**. To go back to the beginning, use **Restart at original start** instead.
3. Update **Comment**. Studio writes both `ALTER SEQUENCE \`cdeadmin_demo\`.\`seq_order_ticket\` RESTART WITH 200000` and `ALTER TABLE \`cdeadmin_demo\`.\`seq_order_ticket\` COMMENT = '...'`.

> [!NOTE]
> MariaDB forbids combining `ALTER SEQUENCE ... AS <new_type>` with other `ALTER SEQUENCE` options in a single statement. Change the type in one edit and the other settings in another.

*[Screenshot to be added: Restarting a MariaDB 12.2 sequence and updating its comment in the Sequence Editor]*

---

## Step 5: Drop a MariaDB Sequence (`Drop...` Confirmation Modal)

1. Right-click an obsolete sequence (`seq_legacy_batch`) under **`Sequences`** and click **`Drop...`**.
2. Enter `seq_legacy_batch` in **Type seq_legacy_batch to confirm**, click **`Preview`** to inspect the Planned Statement Impact and `DROP SEQUENCE \`cdeadmin_demo\`.\`seq_legacy_batch\``, and click **`Run`**.

*[Screenshot to be added: Dropping a MariaDB sequence via OperationDialog with typed confirmation]*

---

## Step 6: Try It With SQL — `NEXT VALUE FOR`, `PREVIOUS VALUE FOR`, and `AUTO_INCREMENT`

Right-click the database and choose **Open MariaDB SQL editor...** to try `DEFAULT (NEXT VALUE FOR ...)`, `PREVIOUS VALUE FOR`, and `AUTO_INCREMENT` together:

```sql
CREATE TABLE ticket_dispatches (
  row_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  ticket_no BIGINT UNSIGNED NOT NULL DEFAULT (NEXT VALUE FOR seq_order_ticket) UNIQUE,
  channel VARCHAR(32) NOT NULL
) ENGINE=InnoDB;

INSERT INTO ticket_dispatches (channel) VALUES ('WEB-PORTAL'), ('API-GATEWAY');

SELECT
  row_id,
  ticket_no,
  channel,
  PREVIOUS VALUE FOR seq_order_ticket AS session_last_seq
FROM ticket_dispatches
ORDER BY row_id;
```

*[Screenshot to be added: Executing MariaDB 12.2 NEXT VALUE FOR, PREVIOUS VALUE FOR, and AUTO_INCREMENT together in the SQL Editor]*
