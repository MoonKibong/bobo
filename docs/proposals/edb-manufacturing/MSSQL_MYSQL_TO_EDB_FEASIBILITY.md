# MSSQL + MySQL → PostgreSQL EDB Migration — Feasibility & Project Plan

> **Status**: Draft v1.0 | **Date**: 2026-06-24 | **Classification**: Commercial Proposal

---

**This migration is feasible at the stated scale because Mimi already provides the deterministic, config-driven, validation-first pipeline the work requires — and the remaining gap is a bounded, one-time capability build (two source parsers, trigger support, a shell-script SQL scanner, and an EDB target preset), not net-new engine architecture.**

The corpus is large but homogeneous in *shape*: 22,000+ SQL queries, embedded SQL, stored procedures, triggers, and shell scripts that wrap SQL. That shape maps cleanly onto Mimi's parse → map → generate → score → validate pipeline (see [`../architecture/MIGRATION_ARCHITECTURE.md`](../architecture/MIGRATION_ARCHITECTURE.md) §5). MSSQL and MySQL source support and the EDB/EPAS target preset are delivered as config files plus pluggable parser modules — the engine core does not change.

The value here is the same as every Mimi engagement: **risk elimination through coverage**. Every one of the 22,000+ queries gets a deterministic conversion with a confidence score; every converted procedure and trigger gets a validation test; nothing reaches the target on a "trust me."

---

## Scope Ambiguity — Resolve Before Engagement

Four questions materially change effort and must be answered before the proposal is finalized. This report proceeds on documented assumptions (stated inline) and treats each unknown as an explicit risk category.

1. **EDB flavor.** Is the target **EnterpriseDB Postgres Advanced Server (EPAS)** — with its Oracle/`EDB-SPL` compatibility layer and `edb_redwood_*` behaviors — or **community PostgreSQL packaged/supported by EnterpriseDB**? EPAS changes the SP and trigger strategy substantially (EPAS supports richer procedural compatibility; community PG forces PL/pgSQL rewrites). *Assumed: EPAS. Confirm.*
2. **Query split, host languages, and access patterns.** How are the 22,000+ SQL queries divided between MSSQL and MySQL? In which host languages is the **embedded SQL** found (Java/JDBC, C#/.NET, PHP, Python)? Critically: (a) **ORM or raw driver?** — ORM (Hibernate/EF/MyBatis) shrinks host-code adaptation by 50-70%; raw JDBC/ADO.NET means full manual adaptation. (b) **Source DBMS versions?** — MSSQL 2008/2012 uses deprecated types that widen the gap (§5.3.2). This drives embedded-SQL scanner scope, host-code effort, and the number of host-language adapters needed.
3. **Shell-script profile.** How many shell scripts, in which shells (bash/ksh/sh), and how do they invoke SQL — `sqlcmd`/`osql` (MSSQL), the `mysql` client, `isql`, `bcp`, or here-documents piped into a client? This drives the shell scanner's extraction rules.
4. **Trigger inventory.** Count and procedural complexity of triggers per source — unknown today. Triggers are treated as a first-class risk category (see §5).

---

## 1. Why This Migration Fits Mimi

This is not "AI might help." The corpus characteristics — high volume, two heterogeneous source dialects, business logic buried in procedural code and shell glue, and a validation burden that scales with every artifact — are precisely the conditions under which a deterministic migration pipeline beats both manual conversion and prompt-based chat.

| Factor | Scale | Why Manual / Ad-hoc Fails |
|--------|-------|---------------------------|
| SQL queries | **22,000+** | Mechanical at unit level, ruinous at scale — one bad function mapping silently corrupts thousands of downstream results |
| Embedded SQL | Count unknown | Buried in host code; manual extraction is lossy and inconsistent across files |
| Stored procedures | Count unknown | T-SQL (`@vars`, `TRY/CATCH`, table variables) and MySQL procedural logic have no 1:1 PG mapping — requires parse + understanding |
| **Triggers** | **Count unknown** | Business logic encoded as side effects; firing semantics differ (MSSQL statement-level vs PG row-level) — see §5 |
| Shell scripts w/ SQL | Count unknown | SQL hidden in here-docs and CLI invocations; the silent workstream that derails timelines |
| Two source dialects | MSSQL + MySQL | Doubles the front-end surface; bracket-quoting vs backtick-quoting, `GETDATE()` vs `NOW()`, `TOP n` vs `LIMIT n` |
| Validation | All of the above | Hand-writing equivalence tests for 22,000+ artifacts is the bottleneck that blows the schedule |

**Mimi makes this migration coverable.** Every artifact gets converted *and* validated — no sampling, no fatigue, no Friday-afternoon shortcuts. The deterministic pipeline guarantees the same input always yields the same output, which is what makes the audit trail and confidence scoring meaningful.

---

## 2. Scope Summary

Dual source → single target: **Microsoft SQL Server + MySQL → PostgreSQL EDB (EPAS assumed)**.

### 2.1 Artifact Classes — Estimated Breakdown

Based on manufacturing industry patterns (ERP/MES/WMS/SCM systems typical of mid-to-large manufacturers):

| # | Artifact Class | Est. Volume | % | Source(s) | Profile |
|---|----------------|-------------|---|-----------|---------|
| 1 | Direct SQL queries | **~11,000** | 50% | MSSQL + MySQL | Reports (production yields, inventory, cost roll-ups, quality KPIs), dashboards, analytics — manufacturing runs on reporting. Mostly `SELECT` with complex `GROUP BY`/window functions. **Easiest to migrate.** |
| 2 | Embedded SQL | **~6,600** | 30% | MSSQL + MySQL | Application-layer CRUD in Java/.NET (ERP screens, MES work-order entry, WMS pick/pack/ship, barcode scanning apps). **Risk category** — query changes may ripple into host code (§5.3). |
| 3 | Stored procedures | **~3,300** | 15% | MSSQL + MySQL | BOM explosion, MRP/scheduling, costing roll-ups (FIFO/LIFO/weighted avg), month-end close, inventory valuation. **Risk category** — medium-to-high procedural complexity expected (§5.2). |
| 4 | Shell scripts w/ queries | **~1,100** | 5% | n/a (wrap both) | Nightly batch — ETL from shop floor, EDI import/export, inventory sync, scheduled report generation. Small count but high blast radius. |
| 5 | Triggers | **~200–500** (additive) | — | MSSQL + MySQL | Audit trails on inventory movements, auto-decrement stock on shipment, BOM cascade updates, lot/serial tracking. **Risk category** (§5.1). |

**Why this distribution**: Manufacturing reporting dominance (50% direct queries) is Mimi's sweet spot — mechanical, pattern-based, high automation. The 15% SP layer and 30% embedded SQL layer are the risk drivers.

**Additional schema objects** (not separate rows above — explicit disposition so nothing is silently assumed):

| Object | Disposition | Rationale |
|--------|-------------|-----------|
| **Views** | **In scope** | `graph.rs` already carries `NodeKind::View`; a view body is a query and is dialect-translated exactly like the §3a direct-query examples (`GETDATE()`→`NOW()`, `[id]`→`"id"`, backtick strip). Materialized views are flagged for refresh-strategy review. |
| **Sequences / identity** | **In scope** | Folded into the EDB target preset (§4 row 6): MSSQL `IDENTITY(seed,incr)` and MySQL `AUTO_INCREMENT` → PG `GENERATED ... AS IDENTITY` / `SERIAL` / explicit `SEQUENCE`. Mechanical, high confidence. |
| **Scalar & table-valued functions** | **Partial** | Treated like SPs/procedural code — the §5.2 complexity tiers apply. T-SQL inline TVFs map cleanly to PG SQL functions; multi-statement TVFs and scalar UDFs with control flow need the same procedural rewrite (and SME review) as stored procedures. |
| **User-defined types (UDTs)** | **Case-by-case (Phase A)** | T-SQL CLR/alias types and MySQL `ENUM`/`SET` are assessed in Phase A. `ENUM`/`SET` → PG `enum` type or `CHECK`-constrained `text`; alias types → underlying base type; CLR types are flagged as likely out-of-scope (see §2.4). |

Any object determined out-of-scope during Phase A assessment is recorded in §2.4.

### 2.2 Target

| Item | Value |
|------|-------|
| Target platform | PostgreSQL EDB — **EnterpriseDB Postgres Advanced Server (EPAS)** assumed (Scope Q1) |
| Compatibility mode | EPAS Oracle-compat layer available — confirm whether in use |
| Deployment | Assumed on-premise / customer-isolated — Mimi runs air-gapped with on-prem LLM (Ollama/vLLM) |

### 2.3 Scope Questions to Resolve

Carried from the ambiguity section above; restated here as the engagement's day-one checklist:

1. EDB flavor — EPAS vs community PostgreSQL (Scope Q1).
2. MSSQL/MySQL query split + embedded-SQL host languages (Scope Q2).
3. Shell count, shell type, and SQL-invocation style (Scope Q3).
4. Trigger count and complexity per source (Scope Q4).
5. Are MSSQL and MySQL being **consolidated** onto one EDB instance, or migrated to separate EDB databases? (Affects cross-database reference handling and schema-collision risk.)

### 2.4 Out of Scope — Data Movement

This engagement is **schema + code conversion**, not data transfer. The following are explicitly excluded and assumed handled by EDB-native tooling:

| Excluded | Why / Who Owns It |
|----------|-------------------|
| **Bulk data load / ETL of actual row data** | The physical movement of table rows from MSSQL/MySQL into EDB is assumed handled by EDB-native tooling (`pg_dump`/`COPY`, the **EDB Migration Toolkit**, or a customer ETL job). Mimi converts the DDL and code that *operate on* the data, not the data itself. |
| **Data validation / reconciliation of moved rows** | Row-level source-vs-target reconciliation of *transferred data* belongs to the data-movement tool's validation step. Mimi's `validate` output (row-count/checksum/sample/equivalence) validates **conversion correctness** — that a converted query/SP/trigger produces equivalent results — not that the bulk load copied every row faithfully. |
| **Application refactoring beyond embedded-SQL touch points** | Only the embedded-SQL touch points (§5.3) are in scope. Broader application redesign, UI changes, or framework upgrades unrelated to the database swap are excluded (consistent with §10.6). |
| **CLR / proprietary runtime objects** | T-SQL CLR assemblies, CLR UDTs/UDFs, and other non-SQL runtime objects (§2.1) are flagged out-of-scope unless a same-language host replacement is in scope. |

**Mimi's hard rule reinforces this boundary**: source access is **read-only** — extraction and validation queries only, **never DDL/DML against the source** (CLAUDE.md priority #2). Mimi does not move data; it converts the schema and code that surround it.

---

## 3. Mimi Platform Capabilities

Mimi's engine is **source/target-agnostic by design** — vendor-specific logic lives in config files (type maps, dialect rules) and pluggable parser modules, not in the engine core. The engine has been validated on production-scale migrations, and new source/target pairs require only config + adapter additions, not engine changes.

| Capability | Engine Module | MSSQL+MySQL→EDB Coverage |
|------------|--------------------------|--------------------------|
| DDL parsing | `parse` module — pluggable per-source parsers; extracts tables/columns/types/PKs/constraints | MSSQL (`[bracket]`, `GO`, T-SQL tokens) + MySQL (backtick, `ENGINE=`, `AUTO_INCREMENT`) parsers |
| Type mapping | Config-driven (`config/type_maps/*.toml`); extensible per source→target pair | MSSQL→EDB + MySQL→EDB configs |
| SQL dialect rules | Config-driven (`config/dialect_rules/*.toml`); extensible per source→target pair | MSSQL→EDB + MySQL→EDB configs |
| SP analysis | `sp` module + `SpPatternConfig` — extensible per-platform pattern sets | MSSQL + MySQL pattern sets |
| Triggers | `trigger` module — parse, classify firing model, emit target trigger+function pair | MSSQL + MySQL trigger configs |
| ETL / shell scan | `etl` module — shell script scanning with SQL extraction, connection detection, CLI-tool recognition (`sqlcmd`/`mysql`/`bcp`/`isql`/here-doc) | MSSQL + MySQL connection presets |
| Target DDL options | `convert.rs` — extensible platform presets (PostgreSQL, Snowflake, MySQL, EDB/EPAS) | EDB/EPAS preset |
| Validation generator | `validate` module — parameterized, dialect-selected by config | **No change** (config-driven) |
| Migration graph | `graph.rs` — vendor-neutral node kinds including `Table`, `Column`, `View`, `StoredProcedure`, `Trigger`, `Etl` | **No change** (vendor-neutral) |
| Orchestration | `orchestrate` module — dispatches by platform name, persists `Plan` to `.mimi/plan.json` | **No change** |
| Embedded SQL | `embedded` module — extract SQL from host files (Java/C#/PHP), translate, emit change manifest | MSSQL + MySQL host-language extractors |

All engine modules (graph, validate, orchestrate) are platform-agnostic. Source/target additions are config files + pluggable parsers, not engine rewrites.

---

## 3a. Conversion Examples by Artifact Class

Concrete before/after examples so the audience can gauge difficulty and understand hidden risks. Each example is representative of the manufacturing domain (inventory, BOM, production, quality). Examples run from the most mechanical to the most risk-bearing: direct queries (§3a.1–§3a.2), stored procedure (§3a.3), trigger (§3a.4), embedded SQL (§3a.5), shell script (§3a.6), **cursors / dynamic cursors (§3a.7)**, **complex joins (§3a.8)** — the last two being the constructs most likely to push a stored procedure into the Medium/High complexity tier (§5.2, §5.4) — and finally **non-standard SQL extensions (§3a.9)**, the most divergent class, where constructs like `MERGE`, multi-table `UPDATE`, `PIVOT`, and system-catalog (`sys.*`) queries either have no PostgreSQL equivalent or change result semantics silently (risk matrix in §5.5, tracked as R11 in §7).

### 3a.1 Direct SQL Query — Inventory Report (MSSQL → EDB)

**Source (MSSQL T-SQL):**
```sql
SELECT TOP 100
    w.warehouse_name,
    p.part_number,
    i.qty_on_hand,
    i.last_receipt_date,
    ISNULL(i.safety_stock, 0) AS safety_stock,
    CASE WHEN i.qty_on_hand < ISNULL(i.safety_stock, 0)
         THEN 'REORDER' ELSE 'OK' END AS stock_status,
    GETDATE() AS report_date
FROM inventory i WITH (NOLOCK)
JOIN parts p ON p.part_id = i.part_id
JOIN warehouses w ON w.warehouse_id = i.warehouse_id
WHERE i.qty_on_hand > 0
ORDER BY i.qty_on_hand ASC
```

**Target (EDB PostgreSQL):**
```sql
SELECT
    w.warehouse_name,
    p.part_number,
    i.qty_on_hand,
    i.last_receipt_date,
    COALESCE(i.safety_stock, 0) AS safety_stock,
    CASE WHEN i.qty_on_hand < COALESCE(i.safety_stock, 0)
         THEN 'REORDER' ELSE 'OK' END AS stock_status,
    NOW() AS report_date
FROM inventory i
JOIN parts p ON p.part_id = i.part_id
JOIN warehouses w ON w.warehouse_id = i.warehouse_id
WHERE i.qty_on_hand > 0
ORDER BY i.qty_on_hand ASC
LIMIT 100
```

**Conversions applied** (all automatable by Mimi):
| Change | Rule | Confidence |
|--------|------|------------|
| `TOP 100` → `LIMIT 100` (moved to end) | Dialect rule | 1.0 |
| `ISNULL(a,b)` → `COALESCE(a,b)` | Dialect rule | 1.0 |
| `GETDATE()` → `NOW()` | Dialect rule | 1.0 |
| `WITH (NOLOCK)` → removed | Strip clause (PG has no table hints) | 0.9 — flag: verify isolation level |

**Hidden risk**: `WITH (NOLOCK)` removal changes read consistency. MSSQL `NOLOCK` allows dirty reads for performance; PG equivalent is `SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED` (rarely used). The query will now block on concurrent writes. **Human review needed** to confirm acceptable behavior change.

---

### 3a.2 Direct SQL Query — Production Yield (MySQL → EDB)

**Source (MySQL):**
```sql
SELECT
    `production_line`,
    DATE_FORMAT(`shift_date`, '%Y-%m-%d') AS shift_day,
    COUNT(*) AS total_units,
    SUM(IF(`quality_status` = 'PASS', 1, 0)) AS passed,
    ROUND(SUM(IF(`quality_status` = 'PASS', 1, 0)) / COUNT(*) * 100, 2) AS yield_pct
FROM `production_output`
WHERE `shift_date` BETWEEN '2026-01-01' AND '2026-06-30'
GROUP BY `production_line`, DATE_FORMAT(`shift_date`, '%Y-%m-%d')
HAVING yield_pct < 95.0
ORDER BY yield_pct ASC
LIMIT 50 OFFSET 10;
```

**Target (EDB PostgreSQL):**
```sql
SELECT
    production_line,
    TO_CHAR(shift_date, 'YYYY-MM-DD') AS shift_day,
    COUNT(*) AS total_units,
    SUM(CASE WHEN quality_status = 'PASS' THEN 1 ELSE 0 END) AS passed,
    ROUND(SUM(CASE WHEN quality_status = 'PASS' THEN 1 ELSE 0 END)::NUMERIC / COUNT(*) * 100, 2) AS yield_pct
FROM production_output
WHERE shift_date BETWEEN '2026-01-01' AND '2026-06-30'
GROUP BY production_line, TO_CHAR(shift_date, 'YYYY-MM-DD')
HAVING ROUND(SUM(CASE WHEN quality_status = 'PASS' THEN 1 ELSE 0 END)::NUMERIC / COUNT(*) * 100, 2) < 95.0
ORDER BY yield_pct ASC
LIMIT 50 OFFSET 10;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| Backtick quoting removed | Dialect rule (strip backticks) | 1.0 |
| `DATE_FORMAT(d, '%Y-%m-%d')` → `TO_CHAR(d, 'YYYY-MM-DD')` | Dialect rule | 1.0 |
| `IF(cond, a, b)` → `CASE WHEN cond THEN a ELSE b END` | Dialect rule | 1.0 |
| Integer division → `::NUMERIC` cast | Dialect rule (PG integer division truncates) | 0.9 |
| `HAVING yield_pct` → full expression (PG disallows alias in HAVING) | Dialect rule | 0.85 — flag: verify alias expansion |
| `LIMIT 50 OFFSET 10` | Unchanged (syntax compatible) | 1.0 |

**Hidden risk**: The `HAVING` clause alias expansion is a common MySQL→PG trap. MySQL allows `HAVING yield_pct < 95.0` using the SELECT alias; PG requires the full expression. Mimi must expand the alias, which requires correlating the HAVING clause with the SELECT list — not just regex substitution.

---

### 3a.3 Stored Procedure — BOM Explosion (MSSQL → EDB)

**Source (T-SQL):**
```sql
CREATE PROCEDURE dbo.sp_explode_bom
    @parent_part_id INT,
    @quantity DECIMAL(18,4) = 1.0
AS
BEGIN
    SET NOCOUNT ON;

    -- Recursive BOM explosion with cumulative quantity
    ;WITH bom_tree AS (
        SELECT
            child_part_id, parent_part_id,
            qty_per_assembly * @quantity AS total_qty,
            1 AS level
        FROM bom_details
        WHERE parent_part_id = @parent_part_id

        UNION ALL

        SELECT
            bd.child_part_id, bd.parent_part_id,
            bd.qty_per_assembly * bt.total_qty,
            bt.level + 1
        FROM bom_details bd
        JOIN bom_tree bt ON bd.parent_part_id = bt.child_part_id
        WHERE bt.level < 20  -- prevent infinite recursion
    )
    SELECT
        bt.child_part_id, p.part_number, p.description,
        bt.total_qty, bt.level,
        CASE WHEN i.qty_on_hand < bt.total_qty
             THEN 'SHORTAGE' ELSE 'OK' END AS availability
    FROM bom_tree bt
    JOIN parts p ON p.part_id = bt.child_part_id
    LEFT JOIN inventory i ON i.part_id = bt.child_part_id
    ORDER BY bt.level, p.part_number
    OPTION (MAXRECURSION 100);
END
```

**Target (EDB PL/pgSQL):**
```sql
CREATE OR REPLACE FUNCTION sp_explode_bom(
    p_parent_part_id INTEGER,
    p_quantity NUMERIC(18,4) DEFAULT 1.0
) RETURNS TABLE (
    child_part_id INTEGER,
    part_number VARCHAR,
    description TEXT,
    total_qty NUMERIC,
    bom_level INTEGER,
    availability VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    WITH RECURSIVE bom_tree AS (
        SELECT
            bd.child_part_id, bd.parent_part_id,
            bd.qty_per_assembly * p_quantity AS total_qty,
            1 AS level
        FROM bom_details bd
        WHERE bd.parent_part_id = p_parent_part_id

        UNION ALL

        SELECT
            bd.child_part_id, bd.parent_part_id,
            bd.qty_per_assembly * bt.total_qty,
            bt.level + 1
        FROM bom_details bd
        JOIN bom_tree bt ON bd.parent_part_id = bt.child_part_id
        WHERE bt.level < 20
    )
    SELECT
        bt.child_part_id, p.part_number, p.description,
        bt.total_qty, bt.level,
        CASE WHEN i.qty_on_hand < bt.total_qty
             THEN 'SHORTAGE'::VARCHAR ELSE 'OK'::VARCHAR END
    FROM bom_tree bt
    JOIN parts p ON p.part_id = bt.child_part_id
    LEFT JOIN inventory i ON i.part_id = bt.child_part_id
    ORDER BY bt.level, p.part_number;
END;
$$ LANGUAGE plpgsql;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `CREATE PROCEDURE` → `CREATE OR REPLACE FUNCTION ... RETURNS TABLE` | SP template (PG has no procedures with result sets before v11; use function) | 0.7 — **flag: EPAS may support `CREATE PROCEDURE` natively** |
| `@param` → `p_param` (naming) + positional binding | SP template | 0.9 |
| `DECIMAL(18,4)` → `NUMERIC(18,4)` | Type map | 1.0 |
| `SET NOCOUNT ON` → removed | Strip (PG has no equivalent) | 1.0 |
| `;WITH` → `WITH RECURSIVE` | Dialect rule | 0.95 |
| `OPTION (MAXRECURSION 100)` → removed | Strip (PG uses `max_recursive_iterations` GUC, not per-query) | 0.7 — **flag: recursion limit changes behavior** |
| `BEGIN...END` → `$$ ... $$ LANGUAGE plpgsql` | SP template | 1.0 |

**Hidden risks**:
1. **PROCEDURE vs FUNCTION**: MSSQL procedures return result sets via `SELECT`; PG requires `RETURNS TABLE` function or `RETURNS SETOF`. EPAS supports `CREATE PROCEDURE` with implicit result sets — this is why Scope Q1 (EPAS vs community PG) is critical.
2. **MAXRECURSION removal**: MSSQL's `OPTION (MAXRECURSION 100)` limits CTE depth. PG has no per-query equivalent. If BOM data has cycles, the query runs forever. Must add application-level depth check or set `max_recursive_iterations` (PG 16+).
3. **VARCHAR cast in CASE**: PG is stricter about type inference in CASE expressions than MSSQL. May need explicit `::VARCHAR` casts.

---

### 3a.4 Trigger — Inventory Auto-Decrement on Shipment (MSSQL → EDB)

**Source (T-SQL — statement-level trigger):**
```sql
CREATE TRIGGER trg_shipment_decrement_inventory
ON shipments
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    -- Decrement inventory for all shipped items (set-based)
    UPDATE i
    SET i.qty_on_hand = i.qty_on_hand - ins.shipped_qty,
        i.last_issue_date = GETDATE()
    FROM inventory i
    JOIN inserted ins ON ins.part_id = i.part_id
                     AND ins.warehouse_id = i.warehouse_id;

    -- Flag shortages
    INSERT INTO inventory_alerts (part_id, warehouse_id, alert_type, created_at)
    SELECT i.part_id, i.warehouse_id, 'SHORTAGE', GETDATE()
    FROM inventory i
    JOIN inserted ins ON ins.part_id = i.part_id
                     AND ins.warehouse_id = i.warehouse_id
    WHERE i.qty_on_hand < ISNULL(i.safety_stock, 0);
END;
```

**Target (EDB PostgreSQL — row-level trigger + function):**
```sql
CREATE OR REPLACE FUNCTION fn_shipment_decrement_inventory()
RETURNS TRIGGER AS $$
BEGIN
    -- Decrement inventory for this shipped item (row-level, called per row)
    UPDATE inventory
    SET qty_on_hand = qty_on_hand - NEW.shipped_qty,
        last_issue_date = NOW()
    WHERE part_id = NEW.part_id
      AND warehouse_id = NEW.warehouse_id;

    -- Flag shortage if below safety stock
    IF (SELECT qty_on_hand FROM inventory
        WHERE part_id = NEW.part_id AND warehouse_id = NEW.warehouse_id)
       < COALESCE((SELECT safety_stock FROM inventory
                   WHERE part_id = NEW.part_id AND warehouse_id = NEW.warehouse_id), 0)
    THEN
        INSERT INTO inventory_alerts (part_id, warehouse_id, alert_type, created_at)
        VALUES (NEW.part_id, NEW.warehouse_id, 'SHORTAGE', NOW());
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_shipment_decrement_inventory
    AFTER INSERT ON shipments
    FOR EACH ROW
    EXECUTE FUNCTION fn_shipment_decrement_inventory();
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| Monolithic trigger → function + trigger pair | Trigger template (PG requires separate function) | 0.8 |
| `inserted` pseudo-table → `NEW` record | Trigger template (fundamental model change) | 0.6 — **flag: set-based → row-based behavioral change** |
| `UPDATE ... FROM ... JOIN` → single-row `UPDATE ... WHERE` | Trigger template | 0.5 — **requires manual verification** |
| `GETDATE()` → `NOW()` | Dialect rule | 1.0 |
| `ISNULL` → `COALESCE` | Dialect rule | 1.0 |

**Hidden risks — THIS IS THE HARDEST CONVERSION CLASS**:
1. **Statement-level → row-level semantics**: The MSSQL trigger fires ONCE per INSERT statement and uses `inserted` (a table containing ALL rows inserted). The PG trigger fires ONCE PER ROW. If a single `INSERT ... SELECT` inserts 1,000 shipment rows, the MSSQL trigger runs 1 UPDATE affecting 1,000 inventory rows; the PG trigger runs 1,000 individual UPDATEs. **Performance and transactional behavior differ fundamentally.**
2. **Race condition**: Row-level firing means concurrent inserts for the same part_id can interleave, potentially reading stale `qty_on_hand`. The MSSQL set-based approach serializes on the `inserted` table. PG needs explicit `FOR UPDATE` locking or a `STATEMENT`-level trigger (PG 10+ supports `FOR EACH STATEMENT` with transition tables via `REFERENCING NEW TABLE AS`).
3. **Alert duplication**: The shortage check runs per-row in PG, potentially inserting duplicate alerts for the same part/warehouse in a multi-row insert. MSSQL's set-based approach naturally deduplicates.

**Automation ceiling**: Triggers with `inserted`/`deleted` pseudo-tables can be mechanically translated to row-level `NEW`/`OLD`, but **behavioral equivalence is not guaranteed** without human review of set-based vs row-based semantics. Confidence: **0.5–0.6** for complex triggers. This is why §5.1 marks triggers as a first-class risk category.

**EPAS statement-level trigger alternative (preferred — preserves set-based semantics):**

The row-level form above loses MSSQL's set-based behavior. PostgreSQL 10+/EPAS support **statement-level triggers with transition tables** (`REFERENCING NEW TABLE AS ...`), which expose all affected rows as a relation — the direct analogue of the MSSQL `inserted` pseudo-table. This recovers a faithful, set-based conversion and resolves hidden risks #1–#3 above:

```sql
CREATE OR REPLACE FUNCTION fn_shipment_decrement_inventory()
RETURNS TRIGGER AS $$
BEGIN
    -- Set-based: one UPDATE over ALL inserted rows (mirrors MSSQL's `inserted`)
    UPDATE inventory i
    SET qty_on_hand = i.qty_on_hand - nr.shipped_qty,
        last_issue_date = NOW()
    FROM new_rows nr
    WHERE nr.part_id = i.part_id
      AND nr.warehouse_id = i.warehouse_id;

    -- Set-based shortage flagging; DISTINCT avoids the per-row alert duplication
    INSERT INTO inventory_alerts (part_id, warehouse_id, alert_type, created_at)
    SELECT DISTINCT i.part_id, i.warehouse_id, 'SHORTAGE', NOW()
    FROM inventory i
    JOIN new_rows nr ON nr.part_id = i.part_id
                    AND nr.warehouse_id = i.warehouse_id
    WHERE i.qty_on_hand < COALESCE(i.safety_stock, 0);

    RETURN NULL;   -- AFTER STATEMENT triggers ignore the return value
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_shipment_decrement_inventory
    AFTER INSERT ON shipments
    REFERENCING NEW TABLE AS new_rows
    FOR EACH STATEMENT
    EXECUTE FUNCTION fn_shipment_decrement_inventory();
```

**Why this is preferred**: it fires **once per statement** (like MSSQL), the single set-based `UPDATE ... FROM new_rows` matches the source's `UPDATE ... FROM inserted` row-for-row (resolving hidden risk #1, performance), the set-based UPDATE serializes naturally instead of interleaving per-row reads (resolving #2, the race condition), and `SELECT DISTINCT` collapses duplicate shortage alerts (resolving #3, alert duplication). Transition tables require **PostgreSQL 10+ / EPAS**; confirm the target version (Scope Q1). Confidence for this form: **0.75–0.85** — materially higher than the row-level port because it is a structural match to the source. Use the row-level `FOR EACH ROW` form only when the logic is genuinely per-row (e.g. it must reference `OLD`/`NEW` scalar values without a set context).

---

### 3a.5 Embedded SQL — Work Order Screen (Java/JDBC, MSSQL → EDB)

**Source (Java with MSSQL JDBC):**
```java
import com.microsoft.sqlserver.jdbc.SQLServerDataSource;
// ...
String connUrl = "jdbc:sqlserver://mfg-db01:1433;databaseName=MES;encrypt=true";
Connection conn = DriverManager.getConnection(connUrl, user, pass);

String sql = "SELECT TOP 50 wo.work_order_id, wo.part_number, " +
    "wo.qty_ordered, wo.qty_completed, " +
    "DATEDIFF(HOUR, wo.start_time, GETDATE()) AS elapsed_hours, " +
    "ISNULL(wo.priority, 'NORMAL') AS priority " +
    "FROM work_orders wo WITH (NOLOCK) " +
    "WHERE wo.status = ? AND wo.production_line = ? " +
    "ORDER BY wo.start_time DESC";

PreparedStatement ps = conn.prepareStatement(sql);
ps.setNString(1, status);        // nvarchar parameter
ps.setString(2, lineId);
ResultSet rs = ps.executeQuery();
while (rs.next()) {
    int woId = rs.getInt("work_order_id");
    BigDecimal qty = rs.getBigDecimal("qty_ordered");
    int hours = rs.getInt("elapsed_hours");
    String prio = rs.getNString("priority");  // nvarchar result
    // ... build UI row
}
```

**Target (Java with PostgreSQL JDBC):**
```java
import org.postgresql.ds.PGSimpleDataSource;
// ...
String connUrl = "jdbc:postgresql://edb-prod:5444/MES";   // or jdbc:edb://
Connection conn = DriverManager.getConnection(connUrl, user, pass);

String sql = "SELECT wo.work_order_id, wo.part_number, " +
    "wo.qty_ordered, wo.qty_completed, " +
    "EXTRACT(EPOCH FROM (NOW() - wo.start_time)) / 3600 AS elapsed_hours, " +
    "COALESCE(wo.priority, 'NORMAL') AS priority " +
    "FROM work_orders wo " +
    "WHERE wo.status = ? AND wo.production_line = ? " +
    "ORDER BY wo.start_time DESC " +
    "LIMIT 50";

PreparedStatement ps = conn.prepareStatement(sql);
ps.setString(1, status);          // no nvarchar distinction in PG
ps.setString(2, lineId);
ResultSet rs = ps.executeQuery();
while (rs.next()) {
    int woId = rs.getInt("work_order_id");
    BigDecimal qty = rs.getBigDecimal("qty_ordered");
    double hours = rs.getDouble("elapsed_hours");  // EXTRACT returns double, not int
    String prio = rs.getString("priority");          // no getNString in PG
    // ... build UI row
}
```

**Changes required across FOUR layers**:

| Layer | Change | Automated by Mimi? | Confidence |
|-------|--------|---------------------|------------|
| **Import** | `com.microsoft.sqlserver.jdbc.*` → `org.postgresql.*` | Pattern-based replace | 0.9 |
| **Connection URL** | `jdbc:sqlserver://host:1433;databaseName=X` → `jdbc:postgresql://host:5444/X` | `ConnectionConfig` preset | 0.95 |
| **SQL string** | `TOP 50` → `LIMIT 50`; `DATEDIFF(HOUR,...)` → `EXTRACT(EPOCH FROM ...)/3600`; `ISNULL` → `COALESCE`; `WITH (NOLOCK)` stripped | Dialect rules (extract + translate) | 0.85 |
| **Driver API** | `setNString` → `setString`; `getNString` → `getString`; `getInt("elapsed_hours")` → `getDouble(...)` (return type change) | **No — manual** | — |

**Hidden risks**:
1. **`DATEDIFF` → `EXTRACT`**: MSSQL `DATEDIFF(HOUR, start, end)` returns an integer (truncated). PG `EXTRACT(EPOCH FROM interval) / 3600` returns a `double precision`. The host code's `rs.getInt("elapsed_hours")` will throw a type mismatch or silently truncate. **The host code must change to `getDouble()` or the SQL must wrap in `FLOOR()`.**
2. **`nvarchar` → `varchar`**: PG has no `nvarchar`/`nchar` distinction — everything is UTF-8 `varchar`/`text`. The JDBC `setNString`/`getNString` methods don't exist in the PG driver. Host code must change to `setString`/`getString`.
3. **Connection string structure**: MSSQL uses semicolon-delimited properties (`databaseName=X;encrypt=true`); PG uses path-style (`/dbname`) + query-string properties (`?ssl=true`). Not just a find-replace.

**This is why embedded SQL is the most deceptively complex category** (§5.3). Mimi automates the SQL extraction and translation (~60-70%), but 3 out of 4 layers require host-code changes that are language-specific and driver-specific.

---

### 3a.6 Shell Script — Nightly Inventory Sync (MSSQL → EDB)

**Source (bash + sqlcmd):**
```bash
#!/bin/bash
# Nightly inventory snapshot → CSV export for warehouse system
EXPORT_DIR="/data/exports/inventory"
LOG="/var/log/mfg/inv_sync.log"

echo "[$(date)] Starting inventory sync" >> "$LOG"

sqlcmd -S mfg-db01 -U sa -P "${MSSQL_PWD}" -d MES -Q "
    SET NOCOUNT ON;
    SELECT part_number, warehouse_code, qty_on_hand, safety_stock,
           CONVERT(VARCHAR(10), last_receipt_date, 120) AS last_receipt
    FROM inventory
    WHERE qty_on_hand > 0
    ORDER BY warehouse_code, part_number
" -s "," -W -o "${EXPORT_DIR}/inv_$(date +%Y%m%d).csv"

if [ $? -ne 0 ]; then
    echo "[$(date)] ERROR: sqlcmd failed" >> "$LOG"
    exit 1
fi

# BCP bulk export of production history
bcp "SELECT * FROM production_output WHERE shift_date = CAST(GETDATE()-1 AS DATE)" \
    queryout "${EXPORT_DIR}/prod_$(date +%Y%m%d).csv" \
    -S mfg-db01 -U sa -P "${MSSQL_PWD}" -d MES -c -t ","

echo "[$(date)] Inventory sync complete" >> "$LOG"
```

**Target (bash + psql):**
```bash
#!/bin/bash
# Nightly inventory snapshot → CSV export for warehouse system
EXPORT_DIR="/data/exports/inventory"
LOG="/var/log/mfg/inv_sync.log"

echo "[$(date)] Starting inventory sync" >> "$LOG"

PGPASSWORD="${EDB_PWD}" psql -h edb-prod -p 5444 -U app_user -d MES -c "
    COPY (
        SELECT part_number, warehouse_code, qty_on_hand, safety_stock,
               TO_CHAR(last_receipt_date, 'YYYY-MM-DD') AS last_receipt
        FROM inventory
        WHERE qty_on_hand > 0
        ORDER BY warehouse_code, part_number
    ) TO STDOUT WITH (FORMAT csv, HEADER)
" > "${EXPORT_DIR}/inv_$(date +%Y%m%d).csv"

if [ $? -ne 0 ]; then
    echo "[$(date)] ERROR: psql failed" >> "$LOG"
    exit 1
fi

# COPY export of production history (replaces bcp)
PGPASSWORD="${EDB_PWD}" psql -h edb-prod -p 5444 -U app_user -d MES -c "
    COPY (
        SELECT * FROM production_output
        WHERE shift_date = CURRENT_DATE - INTERVAL '1 day'
    ) TO STDOUT WITH (FORMAT csv)
" > "${EXPORT_DIR}/prod_$(date +%Y%m%d).csv"

echo "[$(date)] Inventory sync complete" >> "$LOG"
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `sqlcmd -S host -U user -P pwd -d db -Q "..."` → `PGPASSWORD=... psql -h host -p port -U user -d db -c "..."` | Shell scanner + connection preset | 0.8 |
| `bcp ... queryout` → `psql -c "COPY (...) TO STDOUT"` | Shell scanner (BCP pattern) | 0.7 — **flag: bcp semantics differ from COPY** |
| `CONVERT(VARCHAR(10), date, 120)` → `TO_CHAR(date, 'YYYY-MM-DD')` | Dialect rule | 1.0 |
| `GETDATE()-1` → `CURRENT_DATE - INTERVAL '1 day'` | Dialect rule | 0.95 |
| `SET NOCOUNT ON` → removed | Strip | 1.0 |
| `-s "," -W -o file` (sqlcmd CSV flags) → `WITH (FORMAT csv, HEADER)` | Shell scanner | 0.7 |
| `sa` user → `app_user` | **Manual** — security review | — |

**Hidden risks**:
1. **`bcp` → `COPY`**: `bcp` supports queryout with authentication flags; PG `COPY TO STDOUT` requires the query wrapped in `COPY(...)`. The row format, quoting, and NULL handling differ. CSV output may not be byte-identical.
2. **Authentication**: MSSQL uses `-U sa -P pwd` (SQL auth); PG uses `PGPASSWORD` env var or `.pgpass` file. The `sa` superuser should NOT be carried over — requires security review.
3. **Exit codes**: `sqlcmd` and `psql` have different exit-code semantics for partial failures. The `$?` check may need adjustment.

---

### 3a.7 Stored-Procedure Cursor — Cost Roll-Up Loop (MSSQL → EDB)

Cursors are the single most common reason an SP drops from the Low to the Medium/High complexity tier (§5.2). This example shows a T-SQL `FAST_FORWARD` cursor walking work orders to post a weighted-average cost roll-up, converted two ways: (a) the **preferred set-based rewrite** that eliminates the cursor entirely, and (b) a **faithful row-by-row PG form** when the loop body genuinely must run per row. The cursor-type risk taxonomy (FAST_FORWARD / SCROLL / KEYSET / DYNAMIC) is in §5.4.

**Source (T-SQL — `LOCAL FAST_FORWARD` cursor):**
```sql
CREATE PROCEDURE dbo.sp_rollup_workorder_cost
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @wo_id INT, @part_id INT, @qty DECIMAL(18,4), @unit_cost DECIMAL(18,6);

    DECLARE wo_cursor CURSOR LOCAL FAST_FORWARD FOR
        SELECT wo.work_order_id, wo.part_id, wo.qty_completed
        FROM work_orders wo
        WHERE wo.status = 'COMPLETE' AND wo.cost_posted = 0;

    OPEN wo_cursor;
    FETCH NEXT FROM wo_cursor INTO @wo_id, @part_id, @qty;

    WHILE @@FETCH_STATUS = 0
    BEGIN
        -- weighted-average unit cost for the part
        SELECT @unit_cost = AVG(unit_cost)
        FROM cost_history
        WHERE part_id = @part_id;

        UPDATE work_orders
        SET total_cost = @qty * @unit_cost, cost_posted = 1
        WHERE work_order_id = @wo_id;

        FETCH NEXT FROM wo_cursor INTO @wo_id, @part_id, @qty;
    END

    CLOSE wo_cursor;
    DEALLOCATE wo_cursor;
END
```

**Target (a) — preferred set-based rewrite (no cursor):**
```sql
CREATE OR REPLACE PROCEDURE sp_rollup_workorder_cost()
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE work_orders wo
    SET total_cost = wo.qty_completed * ch.avg_cost,
        cost_posted = 1
    FROM (
        SELECT part_id, AVG(unit_cost) AS avg_cost
        FROM cost_history
        GROUP BY part_id
    ) ch
    WHERE wo.part_id = ch.part_id
      AND wo.status = 'COMPLETE'
      AND wo.cost_posted = 0;
END;
$$;
```

**Target (b) — faithful row-by-row form (`FOR ... IN` loop) when per-row logic is required:**
```sql
CREATE OR REPLACE PROCEDURE sp_rollup_workorder_cost()
LANGUAGE plpgsql AS $$
DECLARE
    rec        RECORD;
    v_unit_cost NUMERIC(18,6);
BEGIN
    -- FOR ... IN <query> LOOP replaces DECLARE/OPEN/FETCH/CLOSE/DEALLOCATE;
    -- the implicit cursor is forward-only read-only — the exact FAST_FORWARD semantics.
    FOR rec IN
        SELECT wo.work_order_id, wo.part_id, wo.qty_completed
        FROM work_orders wo
        WHERE wo.status = 'COMPLETE' AND wo.cost_posted = 0
    LOOP
        SELECT AVG(unit_cost) INTO v_unit_cost
        FROM cost_history
        WHERE part_id = rec.part_id;

        UPDATE work_orders
        SET total_cost = rec.qty_completed * v_unit_cost, cost_posted = 1
        WHERE work_order_id = rec.work_order_id;
    END LOOP;
END;
$$;
```

If the loop must hand a cursor back to a caller (e.g. an application that streams rows), use an explicit bound cursor instead: `DECLARE cur CURSOR FOR ...` / `OPEN cur` or a function `RETURNS refcursor`.

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `DECLARE CURSOR LOCAL FAST_FORWARD` + `OPEN`/`FETCH NEXT`/`CLOSE`/`DEALLOCATE` → `FOR rec IN ... LOOP` | Cursor template (form b) | 0.85 — forward-only read-only maps cleanly |
| Cursor loop → single set-based `UPDATE ... FROM` | Set-based rewrite (form a) | 0.6 — **flag: preferred, but requires SME confirmation that per-row ordering/side-effects are not relied upon** |
| `@@FETCH_STATUS = 0` loop guard → implicit loop termination | Cursor template | 1.0 |
| `@var` locals → `DECLARE ... ; SELECT ... INTO` | SP template | 0.9 |
| `CREATE PROCEDURE` → `CREATE OR REPLACE PROCEDURE ... LANGUAGE plpgsql` | SP template (EPAS/PG 11+ procedures) | 0.8 |

**Hidden risks**:
1. **Set-based vs row-based equivalence**: form (a) is faster and cleaner but is only valid if the loop body has **no order-dependent side effects** (e.g. running totals, sequence-dependent inserts, per-row trigger firing). If any exist, only form (b) is safe. **Classify before rewriting.**
2. **`FAST_FORWARD` is the easy case**: it is forward-only and read-only, so the `FOR` loop is a faithful match. The harder T-SQL cursor variants — `SCROLL`, `KEYSET`, `DYNAMIC` — do **not** map to a `FOR` loop and carry semantic mismatches (§5.4).
3. **Positioned updates**: T-SQL `UPDATE ... WHERE CURRENT OF <cursor>` requires a PG **bound** cursor (`DECLARE ... CURSOR` + `UPDATE ... WHERE CURRENT OF`), not a `FOR` loop. Detect and route these separately.
4. **Cursor leak parity**: T-SQL requires explicit `CLOSE`/`DEALLOCATE`; the PG `FOR` loop auto-closes its implicit cursor. Explicit PG cursors must still be closed (or rely on transaction end) — flag any unbalanced open in the source.

**Automation ceiling**: forward-only `FAST_FORWARD`/default cursors → **0.85** (mechanical to a `FOR` loop). The set-based rewrite is preferred but caps at **~0.6** confidence because equivalence depends on business semantics. `SCROLL`/`KEYSET`/`DYNAMIC` cursors push confidence below 0.5 and toward SME review — see §5.4.

---

### 3a.8 Complex Joins (MSSQL → EDB)

Join syntax is where T-SQL diverges most from ANSI SQL, and where a mechanical translation can **silently change result semantics**. Four patterns recur in manufacturing schemas (work-order ↔ operations ↔ inventory ↔ lot). MSSQL deprecated the non-ANSI `*=`/`=*` outer-join operators (unsupported at compatibility level ≥ 90 / SQL Server 2005+), and `APPLY` has no MySQL equivalent (MySQL uses derived tables, or `LATERAL` in 8.0.14+).

**(1) `CROSS APPLY` → `CROSS JOIN LATERAL`** — per-row correlated subquery (e.g. last 3 operations per work order):

```sql
-- MSSQL
SELECT wo.work_order_id, op.operation_seq, op.machine_id
FROM work_orders wo
CROSS APPLY (
    SELECT TOP 3 o.operation_seq, o.machine_id
    FROM operations o
    WHERE o.work_order_id = wo.work_order_id
    ORDER BY o.operation_seq DESC
) op;
```
```sql
-- EDB PostgreSQL
SELECT wo.work_order_id, op.operation_seq, op.machine_id
FROM work_orders wo
CROSS JOIN LATERAL (
    SELECT o.operation_seq, o.machine_id
    FROM operations o
    WHERE o.work_order_id = wo.work_order_id
    ORDER BY o.operation_seq DESC
    LIMIT 3
) op;
```

**(2) `OUTER APPLY` → `LEFT JOIN LATERAL ... ON true`** — keep the driving row even when the correlated subquery returns nothing:

```sql
-- MSSQL
SELECT wo.work_order_id, inv.qty_on_hand
FROM work_orders wo
OUTER APPLY (
    SELECT i.qty_on_hand
    FROM inventory i
    WHERE i.part_id = wo.part_id
      AND i.warehouse_id = wo.warehouse_id
) inv;
```
```sql
-- EDB PostgreSQL
SELECT wo.work_order_id, inv.qty_on_hand
FROM work_orders wo
LEFT JOIN LATERAL (
    SELECT i.qty_on_hand
    FROM inventory i
    WHERE i.part_id = wo.part_id
      AND i.warehouse_id = wo.warehouse_id
) inv ON true;     -- ON true is mandatory: it preserves OUTER APPLY's keep-left semantics
```

**(3) Legacy non-ANSI outer joins `*=` / `=*` → ANSI `LEFT`/`RIGHT OUTER JOIN ... ON`**:

```sql
-- MSSQL (deprecated, compat level < 90 only)
SELECT wo.work_order_id, i.qty_on_hand
FROM work_orders wo, inventory i
WHERE wo.part_id *= i.part_id        -- left outer join
  AND wo.qty_completed > 0;          -- this filter is on the LEFT table — stays a filter
```
```sql
-- EDB PostgreSQL (ANSI)
SELECT wo.work_order_id, i.qty_on_hand
FROM work_orders wo
LEFT OUTER JOIN inventory i ON wo.part_id = i.part_id
WHERE wo.qty_completed > 0;
```
The `*=`/`=*` operators bury the join condition in the `WHERE` clause. Disentangling **which predicates are join conditions** (move to `ON`) versus **which are filters** (stay in `WHERE`) is the entire risk — and it is exactly the place where outer joins silently collapse to inner joins (see pattern 4). `=*` becomes `RIGHT OUTER JOIN`.

**(4) Multi-table outer-join chain — the outer→inner collapse pitfall** (work order → operations → inventory):

```sql
-- MSSQL — intent: keep every work order, even with no operations / no inventory
SELECT wo.work_order_id, op.operation_seq, i.qty_on_hand
FROM work_orders wo
LEFT JOIN operations op ON op.work_order_id = wo.work_order_id
LEFT JOIN inventory  i  ON i.part_id = op.part_id
WHERE i.qty_on_hand > 0;     -- BUG: predicate on the right table of a LEFT JOIN
```
```sql
-- EDB PostgreSQL — two correct readings; the converter must NOT guess silently
-- (a) if the filter was intended, the LEFT JOINs are effectively INNER — make it explicit:
SELECT wo.work_order_id, op.operation_seq, i.qty_on_hand
FROM work_orders wo
JOIN operations op ON op.work_order_id = wo.work_order_id
JOIN inventory  i  ON i.part_id = op.part_id
WHERE i.qty_on_hand > 0;

-- (b) if "keep every work order" was intended, move the predicate into the ON clause:
SELECT wo.work_order_id, op.operation_seq, i.qty_on_hand
FROM work_orders wo
LEFT JOIN operations op ON op.work_order_id = wo.work_order_id
LEFT JOIN inventory  i  ON i.part_id = op.part_id AND i.qty_on_hand > 0;
```

**The pitfall, stated explicitly**: a predicate on the **right (null-able) table of a `LEFT JOIN` placed in the `WHERE` clause silently converts that outer join into an inner join** — because `NULL > 0` is never true, every row that the outer join was meant to preserve gets filtered out. T-SQL and PG behave **identically** here, so the bug is faithfully carried across unless someone notices. The converter cannot know whether the original author intended a filter (a) or a kept-row condition (b); both are flagged for human decision. Null-propagation also depends on **chain order**: in `A LEFT JOIN B LEFT JOIN C`, if `B` produces no match, `C`'s `ON` columns are `NULL`, so any later `C` predicate must live in `C`'s `ON` clause to avoid pruning `A` rows.

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `CROSS APPLY` → `CROSS JOIN LATERAL`; `TOP n` inside → `LIMIT n` | Dialect rule | 0.9 |
| `OUTER APPLY` → `LEFT JOIN LATERAL ... ON true` | Dialect rule | 0.85 — flag: verify `ON true` preserved |
| `*=` / `=*` → `LEFT` / `RIGHT OUTER JOIN ... ON` (split join-cond vs filter) | Dialect rule + predicate analysis | 0.6 — **flag: requires correlating WHERE predicates to join vs filter** |
| Multi-table outer-join chain | Pass-through (syntax already ANSI) | 1.0 syntax / **0.5 semantics — flag WHERE-on-right-table** |

**Hidden risks / pitfalls**:
1. **Outer→inner collapse**: a `WHERE` predicate on the right table of a `LEFT JOIN` turns it into an inner join (pattern 4). Mimi flags any `WHERE` reference to a left/outer-joined table's columns for human review — it cannot auto-decide filter-vs-keep intent.
2. **`*=`/`=*` predicate disentangling**: the converter must classify each `WHERE` term as a join condition (→ `ON`) or a residual filter (→ `WHERE`). Misclassification flips inner/outer results. Deprecated since SQL Server 2005, so these appear only in legacy code — but when present they are high-risk.
3. **`OUTER APPLY` without `ON true`**: omitting `ON true` (or writing `ON false`) silently drops the keep-left semantics, turning it into a cross/inner behavior.
4. **MySQL has no APPLY**: MySQL sources using `CROSS APPLY`/`OUTER APPLY` shapes are expressed as correlated derived tables or (8.0.14+) `LATERAL`; the MySQL front-end normalizes these before the same PG `LATERAL` output.
5. **`LATERAL` performance**: `JOIN LATERAL` runs the subquery per driving row; for large work-order sets the planner may differ from MSSQL's `APPLY`. Performance is validated in Phase E, not assumed.

---

### 3a.9 Non-Standard SQL Extensions (MSSQL / MySQL → EDB)

The §3a.1–§3a.8 examples cover the common conversions. This section covers nine **non-standard SQL extensions** — constructs that exceed ANSI SQL and recur in MSSQL and MySQL manufacturing databases. They are the most divergent class because each either (a) has *no* PostgreSQL equivalent, or (b) maps to a PG form whose semantics differ in ways a regex substitution cannot detect. They appear in inventory valuation (MERGE upsert), BOM updates (multi-table UPDATE), production reporting (PIVOT, window functions), schema-introspection scripts (DMVs), and ETL staging (temp tables). The automatable-vs-manual breakdown for all nine is consolidated as a risk matrix in §5.5, and the residual risk is tracked as R11 (§7).

Each pattern below follows the §3a house style: before/after, a `Conversions applied` table with a `Confidence` column, hidden risks, and a manufacturing-context tag.

#### Pattern 1 — MERGE / UPSERT (inventory valuation, stock upsert)

**Source (MSSQL `MERGE`):**
```sql
MERGE inventory AS tgt
USING staging_receipts AS src
   ON tgt.part_id = src.part_id AND tgt.warehouse_id = src.warehouse_id
WHEN MATCHED THEN
    UPDATE SET tgt.qty_on_hand = tgt.qty_on_hand + src.received_qty,
               tgt.last_receipt_date = GETDATE()
WHEN NOT MATCHED BY TARGET THEN
    INSERT (part_id, warehouse_id, qty_on_hand, last_receipt_date)
    VALUES (src.part_id, src.warehouse_id, src.received_qty, GETDATE())
WHEN NOT MATCHED BY SOURCE AND tgt.warehouse_id = @wh THEN
    DELETE;
```

**Target (EDB PostgreSQL):**
```sql
-- WHEN MATCHED + WHEN NOT MATCHED BY TARGET → INSERT ... ON CONFLICT
INSERT INTO inventory (part_id, warehouse_id, qty_on_hand, last_receipt_date)
SELECT src.part_id, src.warehouse_id, src.received_qty, NOW()
FROM staging_receipts src
ON CONFLICT (part_id, warehouse_id) DO UPDATE
    SET qty_on_hand = inventory.qty_on_hand + EXCLUDED.qty_on_hand,
        last_receipt_date = NOW();

-- WHEN NOT MATCHED BY SOURCE THEN DELETE → has NO ON CONFLICT equivalent; separate statement
DELETE FROM inventory tgt
WHERE tgt.warehouse_id = :wh
  AND NOT EXISTS (SELECT 1 FROM staging_receipts src
                  WHERE src.part_id = tgt.part_id
                    AND src.warehouse_id = tgt.warehouse_id);
```

**Source (MySQL `INSERT ... ON DUPLICATE KEY UPDATE`):**
```sql
INSERT INTO inventory (part_id, warehouse_id, qty_on_hand, last_receipt_date)
VALUES (101, 5, 40, NOW())
ON DUPLICATE KEY UPDATE
    qty_on_hand = qty_on_hand + VALUES(qty_on_hand),
    last_receipt_date = NOW();
```

**Target (EDB PostgreSQL):**
```sql
INSERT INTO inventory (part_id, warehouse_id, qty_on_hand, last_receipt_date)
VALUES (101, 5, 40, NOW())
ON CONFLICT (part_id, warehouse_id) DO UPDATE
    SET qty_on_hand = inventory.qty_on_hand + EXCLUDED.qty_on_hand,
        last_receipt_date = NOW();
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| MySQL `ON DUPLICATE KEY UPDATE` → `ON CONFLICT (cols) DO UPDATE` | Dialect rule | 0.9 |
| MySQL `VALUES(col)` → `EXCLUDED.col` | Dialect rule | 0.9 |
| MSSQL `WHEN MATCHED` + `WHEN NOT MATCHED [BY TARGET]` → `INSERT ... ON CONFLICT DO UPDATE` | MERGE decomposition | 0.6 — flag: requires the conflict target (unique/PK columns) to be inferred from the `ON` clause |
| MSSQL `WHEN NOT MATCHED BY SOURCE THEN DELETE/UPDATE` → separate `DELETE`/`UPDATE ... NOT EXISTS` | **No `ON CONFLICT` equivalent** | 0.45 — **flag: manual — must be split into a second statement; atomicity/ordering changes** |

**Hidden risks**:
1. **`WHEN NOT MATCHED BY SOURCE` has no `ON CONFLICT` analogue.** `INSERT ... ON CONFLICT` only sees rows being inserted; it cannot touch target rows absent from the source. The delete/update-of-unmatched branch must become a separate `DELETE`/`UPDATE ... WHERE NOT EXISTS`, which breaks the single-statement atomicity MSSQL `MERGE` guarantees. **Manual.**
2. **Conflict-target inference.** `ON CONFLICT` needs an explicit unique index / PK column list; the converter must derive it from the `MERGE ... ON` predicate and confirm a matching constraint exists. A wrong or missing constraint silently changes which rows update vs insert.
3. **MySQL multi-row `VALUES()` + `LAST_INSERT_ID()` interplay** and MSSQL `MERGE` `OUTPUT` clause have no direct PG carry-over (`RETURNING` is per-statement, not per-branch).
4. **MSSQL `MERGE` concurrency bugs** (the well-known race/`HOLDLOCK` requirement) do not map; PG `ON CONFLICT` is atomic per row but the decomposed multi-statement form is not.

*Manufacturing context: inventory valuation / upsert stock levels from staging receipts.*

#### Pattern 2 — Multi-table UPDATE with JOIN (BOM updates)

**Source (MSSQL `UPDATE ... FROM ... JOIN`):**
```sql
UPDATE bom
SET bom.std_cost = pc.unit_cost * bom.qty_per_assembly
FROM bom
JOIN part_costs pc ON pc.part_id = bom.child_part_id
WHERE bom.parent_part_id = @assembly_id;
```

**Target (EDB PostgreSQL — `UPDATE ... FROM`, single target):**
```sql
UPDATE bom
SET std_cost = pc.unit_cost * bom.qty_per_assembly
FROM part_costs pc
WHERE pc.part_id = bom.child_part_id
  AND bom.parent_part_id = :assembly_id;
```

**Source (MySQL multi-target UPDATE — updates TWO tables at once):**
```sql
UPDATE bom b
JOIN part_costs pc ON pc.part_id = b.child_part_id
SET b.std_cost   = pc.unit_cost * b.qty_per_assembly,
    pc.last_used = NOW()
WHERE b.parent_part_id = 42;
```

**Target (EDB PostgreSQL — must split; PG updates one table per statement):**
```sql
-- PG cannot update bom AND part_costs in one statement → two statements (wrap in a txn)
UPDATE bom b
SET std_cost = pc.unit_cost * b.qty_per_assembly
FROM part_costs pc
WHERE pc.part_id = b.child_part_id
  AND b.parent_part_id = 42;

UPDATE part_costs pc
SET last_used = NOW()
FROM bom b
WHERE pc.part_id = b.child_part_id
  AND b.parent_part_id = 42;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| MSSQL `UPDATE t SET ... FROM t JOIN u` → `UPDATE t SET ... FROM u WHERE ...` (drop self-reference in `FROM`) | Dialect rule | 0.8 — flag: target table must NOT be repeated in PG `FROM` (self-join trap) |
| MySQL single-target `UPDATE t1 JOIN t2 SET t1.x=...` → `UPDATE t1 SET ... FROM t2 WHERE ...` | Dialect rule | 0.8 |
| MySQL **multi-target** `UPDATE ... SET t1.x=..., t2.y=...` → multiple PG `UPDATE` statements | UPDATE decomposition | 0.55 — **flag: PG cannot update two tables in one statement; split breaks single-statement atomicity** |

**Hidden risks**:
1. **Target table repeated in `FROM`.** In MSSQL the target appears in both `UPDATE` and `FROM`; copying that to PG creates an unintended self-join (a cartesian-like duplication) and silently wrong results. The converter must drop the target from the PG `FROM` list.
2. **MySQL multi-target UPDATE has no single-statement PG form.** Splitting into multiple `UPDATE`s changes atomicity (each statement commits its own row locks) and ordering — a concurrent reader can observe table 1 updated but table 2 not. Must be wrapped in an explicit transaction, and even then the visibility model differs. **Manual review.**
3. **Join multiplicity.** If the join matches multiple source rows per target row, MSSQL picks an arbitrary one (non-deterministic); PG raises no error but also picks arbitrarily via `FROM`. Result drift unless the join is provably 1:1.

*Manufacturing context: BOM cost roll-down / propagating part-cost changes through assemblies.*

#### Pattern 3 — Non-standard GROUP BY (production reporting)

**Source (MySQL — bare `GROUP BY`, `sql_mode` without `ONLY_FULL_GROUP_BY`):**
```sql
SELECT production_line, shift_code, part_number, SUM(units_produced) AS total
FROM production_output
GROUP BY production_line;   -- shift_code, part_number NOT in GROUP BY (legal in legacy MySQL)
```

**Target (EDB PostgreSQL):**
```sql
-- PG requires every non-aggregated SELECT column in GROUP BY...
SELECT production_line, shift_code, part_number, SUM(units_produced) AS total
FROM production_output
GROUP BY production_line, shift_code, part_number;

-- ...OR, if "one representative row per line" was the intent, use DISTINCT ON:
SELECT DISTINCT ON (production_line)
       production_line, shift_code, part_number,
       SUM(units_produced) OVER (PARTITION BY production_line) AS total
FROM production_output
ORDER BY production_line;
```

**Source (MSSQL legacy `GROUP BY ALL`):**
```sql
SELECT production_line, SUM(units_produced) AS total
FROM production_output
WHERE shift_date >= '2026-01-01'
GROUP BY ALL production_line;   -- deprecated; emits groups even for rows filtered by WHERE
```

**Target (EDB PostgreSQL):**
```sql
SELECT production_line, SUM(units_produced) AS total
FROM production_output
WHERE shift_date >= '2026-01-01'
GROUP BY production_line;   -- GROUP BY ALL has no PG form; the "empty group" rows are dropped
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| MySQL bare `GROUP BY` → expand `GROUP BY` to all non-aggregated SELECT columns | GROUP BY completion | 0.6 — **flag: changes result granularity; SME must confirm intended grouping** |
| MySQL bare `GROUP BY` → `DISTINCT ON` (representative-row intent) | Alternative rewrite | 0.5 — **flag: only if "one row per group" was intended** |
| MSSQL `GROUP BY ALL` → `GROUP BY` (drop `ALL`) | Dialect rule | 0.55 — **flag: `ALL` emitted empty groups for WHERE-excluded keys; PG drops them** |

**Hidden risks**:
1. **Bare GROUP BY is semantically ambiguous.** MySQL returns an arbitrary value for the non-grouped columns. PG forbids it outright. The converter cannot know whether the author wanted those columns in the grouping key (changing row count) or a representative value (`DISTINCT ON` / `MIN`/`MAX`). **SME decision required** — wrong choice silently changes report totals.
2. **`GROUP BY ALL` is not a no-op.** It produced groups (with `NULL`/empty aggregates) even for keys eliminated by `WHERE`. PG has no equivalent; those rows vanish. Any downstream report expecting the empty-group rows breaks.
3. **Functional-dependency leniency.** Even with `ONLY_FULL_GROUP_BY`, MySQL permits columns functionally dependent on the PK; PG is stricter. Columns legal in MySQL may need explicit addition or an aggregate wrapper in PG.

*Manufacturing context: production-reporting roll-ups by line/shift where legacy queries grouped loosely.*

#### Pattern 4 — Metadata / system-catalog queries (schema-introspection scripts)

**Source (MSSQL `INFORMATION_SCHEMA` + `sys.*` DMVs):**
```sql
-- INFORMATION_SCHEMA (portable)
SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo';

-- sys.* DMVs (MSSQL-specific)
SELECT t.name AS table_name, c.name AS column_name, ty.name AS type_name
FROM sys.tables t
JOIN sys.columns c ON c.object_id = t.object_id
JOIN sys.types  ty ON ty.user_type_id = c.user_type_id;

SELECT name FROM sys.procedures;
SELECT name FROM sys.triggers WHERE is_disabled = 0;
```

**Target (EDB PostgreSQL):**
```sql
-- INFORMATION_SCHEMA maps mechanically (note: schema 'dbo' → 'public')
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public';

-- sys.tables/sys.columns/sys.types → pg_catalog (no mechanical 1:1; manual remap)
SELECT c.relname AS table_name, a.attname AS column_name,
       format_type(a.atttypid, a.atttypmod) AS type_name
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE c.relkind = 'r' AND n.nspname = 'public';

SELECT proname FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public';
SELECT tgname FROM pg_trigger WHERE NOT tgisinternal;   -- sys.triggers → pg_trigger
```

**Source (MySQL `INFORMATION_SCHEMA`):**
```sql
SELECT TABLE_NAME, AUTO_INCREMENT, ENGINE
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = DATABASE();
```

**Target (EDB PostgreSQL):**
```sql
-- ENGINE / AUTO_INCREMENT have no PG analogue; sequence value via pg_sequences
SELECT table_name FROM information_schema.tables
WHERE table_schema = current_schema();
-- AUTO_INCREMENT next value → SELECT last_value FROM <table>_<col>_seq;  (manual per-table)
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `INFORMATION_SCHEMA.<view>` (shared columns) → `information_schema.<view>` (lowercase) | Dialect rule | 0.85 — flag: schema name `dbo`/`DATABASE()` → `public`/`current_schema()` |
| MSSQL `sys.tables`/`sys.columns`/`sys.types` → `pg_class`/`pg_attribute` + `format_type()` | Catalog remap | 0.45 — **flag: manual — no column-for-column mapping; OID-based joins** |
| MSSQL `sys.procedures`/`sys.triggers` → `pg_proc`/`pg_trigger` (with `tgisinternal` filter) | Catalog remap | 0.5 — **flag: manual; PG exposes system/internal rows that must be filtered** |
| MySQL `ENGINE`/`AUTO_INCREMENT` catalog columns → no PG equivalent | — | 0.3 — **flag: manual — concept does not exist in PG** |

**Hidden risks**:
1. **`sys.*` DMVs are MSSQL-proprietary.** They expose OID/object_id-based metadata with no column-for-column PG analogue. The rewrite to `pg_catalog` is a manual remap, not a substitution — joins move from `object_id` to `oid`/`attrelid`, and types come from `format_type()` rather than a `name` column.
2. **`pg_catalog` exposes internal objects.** `pg_trigger` includes FK-enforcement internal triggers (`tgisinternal`), `pg_proc` includes built-ins — queries must add filters MSSQL never needed, or introspection scripts over-report.
3. **MySQL engine concepts vanish.** `ENGINE=InnoDB`, `AUTO_INCREMENT` as a table attribute, and `INFORMATION_SCHEMA.STATISTICS` index layout have no PG equivalent; introspection logic that branches on them must be redesigned.
4. **Case sensitivity.** MSSQL `INFORMATION_SCHEMA` is case-insensitive; PG folds unquoted identifiers to lowercase and `information_schema` columns are lowercase — scripts comparing `TABLE_NAME` literally can miss rows.

*Manufacturing context: data-dictionary / schema-introspection scripts that audit MES/ERP tables, columns, and procedures.*

#### Pattern 5 — Nested / correlated subqueries with MSSQL-specific behavior (cleanup jobs)

**Source (MSSQL — `TOP` in subquery, correlated `DELETE`):**
```sql
-- TOP n inside a subquery (pick latest cost row per part)
SELECT p.part_id,
       (SELECT TOP 1 ch.unit_cost
        FROM cost_history ch
        WHERE ch.part_id = p.part_id
        ORDER BY ch.effective_date DESC) AS latest_cost
FROM parts p;

-- Correlated DELETE via DELETE ... FROM ... JOIN
DELETE wo
FROM work_orders wo
JOIN closed_periods cp ON cp.period_id = wo.period_id
WHERE cp.is_locked = 1;
```

**Target (EDB PostgreSQL):**
```sql
-- TOP 1 → LIMIT 1 (ORDER BY is mandatory for determinism)
SELECT p.part_id,
       (SELECT ch.unit_cost
        FROM cost_history ch
        WHERE ch.part_id = p.part_id
        ORDER BY ch.effective_date DESC
        LIMIT 1) AS latest_cost
FROM parts p;

-- Correlated DELETE → DELETE ... USING ...
DELETE FROM work_orders wo
USING closed_periods cp
WHERE cp.period_id = wo.period_id
  AND cp.is_locked = true;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `TOP n` inside subquery → `LIMIT n` (kept after `ORDER BY`) | Dialect rule | 0.9 — flag: `TOP` without `ORDER BY` is non-deterministic in both dialects |
| MSSQL `DELETE t FROM t JOIN u` → `DELETE FROM t USING u WHERE ...` | Dialect rule | 0.7 — flag: target must not be repeated in `USING` (same self-join trap as Pattern 2) |
| `EXISTS (...)` correlated predicate | Pass-through (compatible) | 0.95 |
| `EXISTS` over a side-effecting/`OUTPUT`-bearing subquery | — | 0.4 — **flag: rare; behavioral — PG cannot embed DML side effects in `EXISTS`** |

**Hidden risks**:
1. **`TOP` without `ORDER BY`.** MSSQL `TOP 1` with no `ORDER BY` returns an arbitrary row; converting to `LIMIT 1` preserves the arbitrariness but a reviewer may wrongly assume determinism. Flag for an explicit `ORDER BY`.
2. **Correlated DELETE self-reference.** As with multi-table UPDATE (Pattern 2), the target table must appear only in `DELETE FROM`, never in `USING`; repeating it produces a self-join and over-deletes.
3. **`EXISTS` with side effects.** T-SQL occasionally smuggles DML/`OUTPUT` into a subquery; PG forbids data-modifying subqueries inside `EXISTS`. These must be lifted to CTEs (`WITH ... AS (DELETE ... RETURNING ...)`) or separate statements — behavioral redesign.

*Manufacturing context: period-close cleanup jobs that purge work orders in locked periods and resolve latest-cost lookups.*

#### Pattern 6 — Window functions with MSSQL/MySQL extensions (production reporting, running totals)

**Source (MSSQL — implicit frame + `STRING_AGG`):**
```sql
SELECT part_id, shift_date, units_produced,
       SUM(units_produced) OVER (PARTITION BY part_id ORDER BY shift_date)
           AS running_total,                       -- default frame = RANGE ... CURRENT ROW
       STRING_AGG(operator_code, ',')
           WITHIN GROUP (ORDER BY operator_code) AS operators
FROM production_output
GROUP BY part_id, shift_date, units_produced;
```

**Source (MySQL — `GROUP_CONCAT`):**
```sql
SELECT part_id,
       GROUP_CONCAT(DISTINCT operator_code ORDER BY operator_code SEPARATOR ',') AS operators
FROM production_output
GROUP BY part_id;
```

**Target (EDB PostgreSQL):**
```sql
SELECT part_id, shift_date, units_produced,
       SUM(units_produced) OVER (PARTITION BY part_id ORDER BY shift_date
                                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
           AS running_total,                       -- make the frame EXPLICIT (see risk 1)
       string_agg(operator_code, ',' ORDER BY operator_code) AS operators
FROM production_output
GROUP BY part_id, shift_date, units_produced;

-- GROUP_CONCAT(DISTINCT ... ORDER BY ... SEPARATOR ',') → string_agg(DISTINCT ...)
SELECT part_id,
       string_agg(DISTINCT operator_code, ',' ORDER BY operator_code) AS operators
FROM production_output
GROUP BY part_id;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `STRING_AGG(x, sep) WITHIN GROUP (ORDER BY y)` → `string_agg(x, sep ORDER BY y)` | Dialect rule | 0.9 — flag: `ORDER BY` moves *inside* the `string_agg` args |
| `GROUP_CONCAT(DISTINCT x ORDER BY y SEPARATOR s)` → `string_agg(DISTINCT x, s ORDER BY y)` | Dialect rule | 0.85 — **flag: `GROUP_CONCAT` truncates at `group_concat_max_len` (default 1024); `string_agg` does not** |
| Window `OVER (... ORDER BY ...)` with implicit frame → add explicit `ROWS/RANGE` clause | Frame normalization | 0.8 — **flag: default frame is `RANGE`; peers/ties aggregate together, differing from `ROWS`** |

**Hidden risks**:
1. **Implicit frame default = `RANGE`, not `ROWS`.** With `ORDER BY` and no frame clause, both MSSQL and PG default to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` — which sums *all peer rows with the same ORDER BY value* into the current row's total. If the source had duplicate `shift_date` values, a running total computed as `RANGE` differs from `ROWS`. Author intent (`ROWS` vs `RANGE`) is invisible; making the frame explicit is mandatory and flagged.
2. **`GROUP_CONCAT` silent truncation.** MySQL caps concatenated output at `group_concat_max_len` (1024 bytes by default) and truncates silently; `string_agg` has no cap. A converted query can return *longer* strings than the original, changing downstream parsing/column widths.
3. **`STRING_AGG` separators and NULLs.** MSSQL `STRING_AGG` ignores NULLs; `GROUP_CONCAT` ignores NULLs; `string_agg` also skips NULLs — mostly aligned, but `WITHIN GROUP` vs inline `ORDER BY` placement is a syntactic trap that breaks the query if mis-moved.

*Manufacturing context: production-reporting running totals and per-part operator/lot concatenation.*

#### Pattern 7 — Temp tables and table variables (ETL staging)

**Source (MSSQL — `#temp`, `##global`, `@table_variable`):**
```sql
-- Session/connection-scoped local temp table
SELECT part_id, SUM(received_qty) AS qty
INTO #stage_receipts
FROM raw_receipts
GROUP BY part_id;

-- Global temp table (visible to ALL sessions)
CREATE TABLE ##nightly_batch_status (batch_id INT, status VARCHAR(20));

-- Table variable (statement-scoped, no statistics)
DECLARE @line_totals TABLE (line_id INT, total INT);
INSERT INTO @line_totals SELECT line_id, COUNT(*) FROM production_output GROUP BY line_id;
```

**Target (EDB PostgreSQL):**
```sql
-- #temp → TEMPORARY TABLE (session-scoped; default ON COMMIT PRESERVE ROWS)
CREATE TEMPORARY TABLE stage_receipts AS
SELECT part_id, SUM(received_qty) AS qty
FROM raw_receipts
GROUP BY part_id;

-- ##global → NO PG equivalent; nearest is a regular/unlogged table + manual lifecycle
CREATE UNLOGGED TABLE nightly_batch_status (batch_id INT, status VARCHAR(20));
-- (must be explicitly dropped; visible to all sessions but NOT auto-cleaned like ##global)

-- @table_variable → TEMPORARY TABLE (or array/CTE for small sets)
CREATE TEMPORARY TABLE line_totals (line_id INT, total INT) ON COMMIT DROP;
INSERT INTO line_totals SELECT line_id, COUNT(*) FROM production_output GROUP BY line_id;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `SELECT ... INTO #temp` / `CREATE TABLE #temp` → `CREATE TEMPORARY TABLE` | Dialect rule | 0.8 — flag: PG temp default is `ON COMMIT PRESERVE ROWS`; MSSQL `#temp` drops at session end |
| `@table_variable` → `CREATE TEMPORARY TABLE ... ON COMMIT DROP` (or CTE/array) | Temp-table template | 0.6 — **flag: scope, no-statistics, and transaction-visibility differences** |
| `##global_temp` → unlogged/regular table + manual drop | — | 0.4 — **flag: no PG equivalent; manual lifecycle & cleanup required** |

**Hidden risks**:
1. **`##global` temp tables have no PG equivalent.** MSSQL global temps are auto-dropped when the last referencing session ends; PG has no cross-session auto-cleaned temp. A regular/unlogged table substitute leaks unless an explicit drop/cleanup job is added. **Manual lifecycle.**
2. **Table-variable scope & statistics.** `@table_variable` is statement/batch-scoped and the optimizer assumes 1 row (no statistics), which can be load-bearing for the *source's* query plans. PG temp tables are session-scoped and DO collect statistics — plan behavior and even result visibility inside transactions differ. Choosing `ON COMMIT DROP` vs `PRESERVE ROWS` is a semantic decision, not cosmetic.
3. **`ON COMMIT` default mismatch.** PG `CREATE TEMPORARY TABLE` defaults to `PRESERVE ROWS`; an ETL step expecting MSSQL's per-batch fresh `#temp` can accumulate stale rows across transactions unless `ON COMMIT DELETE ROWS`/`DROP` is set.
4. **`tempdb` contention assumptions** in MSSQL ETL do not translate; PG temp tables live in the session's temp tablespace with different performance characteristics.

*Manufacturing context: nightly ETL staging — shop-floor receipts, batch-status tracking, per-line aggregation.*

#### Pattern 8 — PIVOT / UNPIVOT (production-reporting matrices)

**Source (MSSQL `PIVOT`):**
```sql
SELECT part_number, [Morning], [Afternoon], [Night]
FROM (
    SELECT part_number, shift_code, units_produced
    FROM production_output
) src
PIVOT (
    SUM(units_produced) FOR shift_code IN ([Morning], [Afternoon], [Night])
) pvt;
```

**Target (EDB PostgreSQL — option A, `FILTER` aggregates — portable):**
```sql
SELECT part_number,
       SUM(units_produced) FILTER (WHERE shift_code = 'Morning')   AS "Morning",
       SUM(units_produced) FILTER (WHERE shift_code = 'Afternoon') AS "Afternoon",
       SUM(units_produced) FILTER (WHERE shift_code = 'Night')     AS "Night"
FROM production_output
GROUP BY part_number;
```

**Target (EDB PostgreSQL — option B, `crosstab()` — needs the `tablefunc` extension):**
```sql
-- Requires: CREATE EXTENSION tablefunc;  (air-gap: confirm the contrib module is installed)
SELECT * FROM crosstab(
    'SELECT part_number, shift_code, SUM(units_produced)
     FROM production_output GROUP BY part_number, shift_code ORDER BY 1,2',
    'SELECT unnest(ARRAY[''Morning'',''Afternoon'',''Night''])'
) AS ct(part_number TEXT, "Morning" INT, "Afternoon" INT, "Night" INT);
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| MSSQL `PIVOT (agg FOR col IN (...))` → conditional `agg ... FILTER (WHERE col = v)` per value | Pivot rewrite (FILTER) | 0.6 — **flag: pivot value list must be static/known at conversion time** |
| MSSQL `PIVOT` → `crosstab()` | Pivot rewrite (crosstab) | 0.5 — **flag: requires `tablefunc` extension + a fixed output-column definition list; air-gap caveat** |
| MSSQL `UNPIVOT` → `LATERAL (VALUES ...)` / `unnest` | Unpivot rewrite | 0.6 — flag: column-set must be enumerated |

**Hidden risks**:
1. **Dynamic pivots cannot be auto-converted.** If the MSSQL `IN (...)` column list is built with dynamic SQL (`sp_executesql`), neither `FILTER` nor `crosstab` can enumerate columns at conversion time — PG cannot return a variable column set from a single static query. **SME redesign** (app-side pivot or two-step dynamic SQL).
2. **`crosstab()` extension dependency.** `crosstab` lives in the `tablefunc` contrib extension, which must be installed — a real constraint in **air-gapped** EPAS deployments (CLAUDE.md priority #1). The `FILTER`-aggregate form is more portable and extension-free but verbose.
3. **`crosstab` column-definition list.** `crosstab` requires an explicit `AS ct(...)` output definition that must exactly match the pivot values and types; a mismatch errors at runtime, not conversion time.
4. **NULL vs zero semantics.** MSSQL `PIVOT` emits `NULL` for absent combinations; a `SUM(...) FILTER` also yields `NULL` (not 0) — matching, but any report assuming 0 needs `COALESCE`.

*Manufacturing context: production-reporting matrices (parts × shifts, lines × defect-codes).*

#### Pattern 9 — Common Table Expressions with `TOP`/`ORDER BY` inside (reporting, ranked staging)

**Source (MSSQL — non-recursive CTE with `TOP` + `ORDER BY` in the CTE body):**
```sql
WITH top_parts AS (
    SELECT TOP 10 part_id, SUM(units_produced) AS total
    FROM production_output
    GROUP BY part_id
    ORDER BY total DESC          -- legal inside a MSSQL CTE because of TOP
)
SELECT tp.part_id, tp.total, p.part_number
FROM top_parts tp
JOIN parts p ON p.part_id = tp.part_id;
```

**Target (EDB PostgreSQL):**
```sql
WITH top_parts AS (
    SELECT part_id, SUM(units_produced) AS total
    FROM production_output
    GROUP BY part_id
    ORDER BY total DESC
    LIMIT 10                      -- TOP 10 → LIMIT 10; ORDER BY now requires LIMIT to be legal/meaningful
)
SELECT tp.part_id, tp.total, p.part_number
FROM top_parts tp
JOIN parts p ON p.part_id = tp.part_id;
```

**Conversions applied**:
| Change | Rule | Confidence |
|--------|------|------------|
| `TOP n` inside CTE body → `LIMIT n` | Dialect rule | 0.85 |
| `ORDER BY` inside CTE **with** `TOP` → `ORDER BY ... LIMIT n` | Dialect rule | 0.8 |
| `ORDER BY` inside CTE **without** `TOP`/`LIMIT` → add `LIMIT` or drop (intent-dependent) | CTE normalization | 0.7 — **flag: a bare `ORDER BY` in a PG CTE is allowed but does NOT guarantee output order; conveys intent PG silently ignores** |

**Hidden risks**:
1. **`ORDER BY` in a CTE without `LIMIT` is silently meaningless in PG.** MSSQL rejects `ORDER BY` in a CTE unless paired with `TOP`/`OFFSET`; legacy code therefore always pairs them. But if an author *did* write a bare `ORDER BY` (e.g. via a view inlined into a CTE), PG accepts it and then **does not guarantee the ordering** — the outer query can reorder freely. The author's ordering intent is lost. Needs a `LIMIT` (to make it a true top-N) or the ordering pushed to the outer query.
2. **`TOP` ties.** MSSQL `TOP n` without `WITH TIES` breaks ties arbitrarily; `LIMIT n` does the same — but if the source used `TOP n WITH TIES`, PG needs `RANK()`/`FETCH FIRST n ROWS WITH TIES` (PG 13+), not `LIMIT`. Mis-conversion changes the row count.
3. **CTE materialization differences.** PG may inline or materialize a CTE (`MATERIALIZED`/`NOT MATERIALIZED` since PG 12); MSSQL CTEs are always inlined. Performance and, with volatile functions, even results can differ.

*Manufacturing context: top-N production / ranked staging queries feeding dashboards.*

**Automation ceiling**: the nine patterns split into three tiers. **Automatable (≥ 0.85, mechanical):** MySQL `ON DUPLICATE KEY UPDATE` (P1), single-target UPDATE rewrites (P2), `TOP`-in-subquery and `string_agg`/`GROUP_CONCAT` translation (P5, P6), shared `INFORMATION_SCHEMA` columns (P4), `#temp` tables (P7), and CTE `TOP`→`LIMIT` (P9). **Flag-for-review (~0.5–0.8, convert + human confirm):** MSSQL `MERGE` matched/not-matched branches (P1), `UPDATE ... FROM` self-reference (P2), bare/`ALL` GROUP BY (P3), correlated DELETE (P5), implicit window frames (P6), `@table_variable` (P7), `PIVOT`→`FILTER`/`crosstab` (P8), and CTE `ORDER BY`-without-`LIMIT` (P9). **SME-redesign (< 0.5, no PG equivalent):** `MERGE ... WHEN NOT MATCHED BY SOURCE` (P1), MySQL multi-target UPDATE (P2), `sys.*` DMVs / MySQL engine catalog columns (P4), `##global` temp (P7), and dynamic `PIVOT` (P8). The disposition for every pattern is consolidated in the §5.5 risk matrix, and the residual is tracked as R11 (§7).

---

## 4. Feature Gap Analysis (Deliverable 1)

Each row names the **exact new file(s)** to create, following the `{source}_to_{target}` / `parse/{source}.rs` naming convention from architecture §9. Effort tags: **S** ≤ 0.5 PM, **M** 0.5–1.5 PM, **L** 1.5–3 PM.

| # | Capability | Current State (evidence) | Required Addition (exact files) | Type | Effort | Confidence |
|---|------------|--------------------------|----------------------------------|------|--------|------------|
| 1 | **MSSQL source parser** | `parse.rs` generic; no `[bracket]` quoting, `GO`, `nvarchar/datetime2/bit/uniqueidentifier`, or T-SQL constructs | `crates/mimi-core/src/parse/mssql.rs` (registered in parser registry); `config/type_maps/mssql_to_edb.toml`; `config/dialect_rules/mssql_to_edb.toml` (`GETDATE()`→`NOW()`, `TOP n`→`LIMIT n`, `ISNULL`→`COALESCE`, `[id]`→`"id"`, `+` string concat→`\|\|`) | new module + config | L | Med-High |
| 2 | **MySQL source parser** | `parse.rs` generic; MySQL appears only as a *target* preset in `convert.rs`, not a source. No backtick quoting, `ENGINE=`, `AUTO_INCREMENT`, `unsigned`, `tinyint(1)`, `enum`/`set` | `crates/mimi-core/src/parse/mysql.rs` (registered); `config/type_maps/mysql_to_edb.toml`; `config/dialect_rules/mysql_to_edb.toml` (`` `id` ``→`"id"`, `IFNULL`→`COALESCE`, `LIMIT a,b`→`LIMIT b OFFSET a`, backtick strip, `tinyint(1)`→`boolean`) | new module + config | M-L | Med-High |
| 3 | **Trigger support** | No trigger handling anywhere in `mimi-core` | `crates/mimi-core/src/trigger.rs` — parse `CREATE TRIGGER`, classify firing model (MSSQL statement-level `inserted`/`deleted` pseudo-tables, MySQL `NEW`/`OLD` row-level), emit EPAS trigger + trigger-function pair; add a `NodeKind::Trigger` variant to `graph.rs` for trigger lineage edges; `config/sp_patterns/mssql.toml` + `config/sp_patterns/mysql.toml` shared with SP work | new module + config + additive enum variant | L | Low-Med |
| 4 | **SP pattern sets** | `SpPatternConfig` presets are code-only; `config/sp_patterns/` directory does not exist | `config/sp_patterns/mssql.toml` (T-SQL: `@@`/`TRY-CATCH`/table vars/`MERGE`/dynamic `EXEC`), `config/sp_patterns/mysql.toml` (`DELIMITER`, handlers, cursors); SP conversion template for EPAS (`EDB-SPL`/PL/pgSQL) | config + template | M | Low-Med |
| 5 | **Shell-script SQL scanner** | `etl.rs` recognizes `.sh/.bash/.ksh` but detects DB2 connections only; no CLI-tool or here-doc SQL extraction | `crates/mimi-core/src/etl/shell.rs` — detect `sqlcmd`/`osql`/`mysql`/`isql`/`bcp` invocations + here-doc (`<<EOF … EOF`) SQL blocks; feed extracted SQL into the dialect translator; emit connection-string conversions to EPAS | new submodule | M-L | Med |
| 6 | **EDB/EPAS target config** | `convert.rs` has RedShift/PG/Snowflake/MySQL presets; no EDB | `TargetDdlOptions::edb()` preset in `convert.rs` (sequence/`SERIAL` identity, EPAS-compatible type emission, schema-qualification rules); `ConnectionConfig` EPAS preset (`jdbc:edb://` / `jdbc:postgresql://` prefix) | new preset | S-M | High |
| 7 | **Embedded-SQL coverage** | No embedded-SQL extraction; `sql.rs` translates standalone SQL strings only | `crates/mimi-core/src/embedded.rs` — extract SQL string literals from host files (Java/C#/PHP per Scope Q2), route through existing translator, re-inject with confidence flags; per-language extractors registered like parsers | new module | M-L | Med |

### 4.1 What Does NOT Change

Per architecture §9, the engine modules below need **no structural change** — they absorb new sources through config and registration, with the single additive `NodeKind::Trigger` enum variant noted above as the only exception:

- `sql.rs` (dialect translator) — reads new TOML rule sets at runtime.
- `graph.rs` (migration graph) — existing node kinds (`Table`/`Column`/`View`/`StoredProcedure`/`Metric`/`Report`/`Etl`/`Screen`) are already vendor-neutral and cover tables, columns, and procedures with no change; ingestion, traversal, impact analysis, and Cypher export are untouched. **One additive exception:** representing triggers as first-class nodes for the cross-object call graph (§5.1, §7) requires adding a single `NodeKind::Trigger` enum variant — an additive change folded into the §4 row-3 trigger module, not a structural rewrite.
- `orchestrate.rs` (pipeline) — dispatches to the new parsers/generators by platform name from `project.toml`.
- `validate.rs` (test generator) — emits parameterized SQL; EPAS dialect selected via `ValidationDialect` config.

All additions are new files (parsers, configs, modules) plugged into existing registries. This is the §9 contract working as designed.

### 4.2 Capability-Build Summary

| Bucket | Files | Effort (PM) |
|--------|-------|-------------|
| Source parsers (MSSQL, MySQL) + 4 configs | rows 1–2 | 3.0 |
| Trigger + SP patterns + EPAS SP template | rows 3–4 | 2.0 |
| Shell scanner + embedded-SQL | rows 5, 7 | 1.5 |
| EDB target preset | row 6 | 0.5 |
| **Total capability build** | | **7.0** |

This is a one-time platform investment, amortized across this and any future MSSQL/MySQL→EDB engagement. It feeds the **Mimi capability build** line in the budget (§9).

---

## 5. Risk Categories — Triggers and Procedural Complexity

Based on prior Mimi engagements, two categories can move this project from a contained engagement to a critical-path problem. Both are currently unsized.

### 5.1 Triggers

Triggers are not a line item — they are a risk category, because firing semantics differ between sources and target:

- **MSSQL triggers are statement-level** and operate on `inserted`/`deleted` pseudo-tables (set-based). **PostgreSQL/EPAS triggers are row-level or statement-level** with `NEW`/`OLD` records and a separate trigger *function*. A naive 1:1 port silently changes behavior when a statement touches multiple rows.
- **MySQL triggers are row-level** (`FOR EACH ROW`, `NEW`/`OLD`) — closer to PG, but `BEFORE`/`AFTER` ordering and multi-trigger-per-event rules differ.
- Trigger bodies often contain the **only authoritative copy** of a business rule (cascades, audit writes, denormalization).

**Recommendation:** trigger inventory (count, firing model, body LOC, cross-trigger/SP call edges) must be a first-deliverable of the Analysis phase.

### 5.2 Stored-Procedure Procedural Complexity

| Scenario | SP/Trigger Profile | AI Contribution | Impact |
|----------|--------------------|-----------------|--------|
| **Low** | Mostly CRUD, simple parameter passing, few triggers | 40–50% automation | Contained within Migration Execution |
| **Medium** | Cursors, `TRY/CATCH`, table variables, moderate trigger logic | 20–30% automation | Adds 1–3 PM; dedicated SP/trigger sub-team |
| **High** | Dynamic SQL (`EXEC`/`sp_executesql`), nested procedures, complex transaction control, heavy trigger cascades | 10–20% automation | **Critical path.** Adds 3–6 PM; requires early discovery |

EPAS materially helps here: its `EDB-SPL` compatibility narrows the gap for Oracle/T-SQL-style procedural code versus community PostgreSQL's pure PL/pgSQL — another reason Scope Q1 must be resolved early.

**Manufacturing profile expectation:** with ~3,300 SPs covering BOM recursion, MRP netting, and multi-step costing, expect **Medium** complexity (20–30% automation). If dynamic SQL or nested procedures are prevalent, this moves to High and adds 3–5 PM. Cursors are a major tier driver: forward-only cursors stay automatable, but `SCROLL`/`KEYSET`/`DYNAMIC` cursors carry semantic mismatches that push their SPs toward High — see §5.4 for the taxonomy and §3a.7 for a worked conversion.

### 5.3 Embedded SQL — Host-Code Ripple Effect

Embedded SQL (~6,600 queries, 30% of corpus) is the most **deceptively complex** category. Unlike direct queries where Mimi translates SQL in isolation, embedded SQL lives inside host-language code (Java, C#, PHP). Changing the query can break the encapsulating code at multiple layers:

#### 5.3.1 Why Query Translation Alone Is Insufficient

| Layer | What Changes | Example |
|-------|-------------|---------|
| **SQL dialect** | Function names, syntax, quoting | `GETDATE()` → `NOW()`, `TOP 10` → `LIMIT 10`, `[column]` → `"column"` |
| **Driver / connection** | JDBC URL, driver class, connection API | `com.microsoft.sqlserver.jdbc.SQLServerDriver` → `org.postgresql.Driver`; `jdbc:sqlserver://` → `jdbc:edb://` or `jdbc:postgresql://` |
| **Parameter binding** | Placeholder style, type mapping | MSSQL `@param` → PG `$1` (positional) or named via framework; `datetime2` → `timestamp` type binding |
| **Result set mapping** | Column names from system functions, column order, type coercion | `SCOPE_IDENTITY()` returns as `DECIMAL` in MSSQL vs `BIGINT` from `RETURNING id` in PG; result-set column names may differ |
| **Error handling** | SQL state codes, exception classes, retry logic | `com.microsoft.sqlserver.jdbc.SQLServerException` → `org.postgresql.util.PSQLException`; deadlock codes differ (`1205` → `40P01`) |
| **Transaction semantics** | Implicit commit behavior, savepoint syntax, isolation defaults | MSSQL auto-commits by default; PG doesn't. `SET TRANSACTION ISOLATION LEVEL` syntax differs subtly |

#### 5.3.2 The Version Gap Factor

The severity of host-code ripple depends on the **semantic distance** between source and target DBMS *at their specific versions*:

| Gap Category | Distance | Host-Code Impact | Example |
|-------------|----------|------------------|---------|
| **Syntax-only** | Low | Query changes, host code untouched | `ISNULL(a,b)` → `COALESCE(a,b)` — same return type, same parameter count |
| **Type coercion** | Medium | Query + result-mapping code changes | `BIT` (MSSQL) → `BOOLEAN` (PG) — host code checking `rs.getInt("flag") == 1` must become `rs.getBoolean("flag")` |
| **API shape** | High | Query + driver + connection + binding code changes | Switching from `SqlCommand` (.NET/MSSQL) to `NpgsqlCommand` (.NET/PG) — constructor, parameter syntax, reader API all change |
| **Semantic** | Very High | Query + host logic changes | MSSQL `@@IDENTITY` scope semantics differ from PG `RETURNING` — surrounding transaction/insert logic may need restructuring |

**Older source versions amplify the gap**: MSSQL 2008/2012 code often uses deprecated patterns (`datetime` instead of `datetime2`, `TEXT`/`NTEXT` instead of `varchar(max)`) that have no direct PG equivalent and require both query and host-code modernization.

#### 5.3.3 What Mimi Can and Cannot Do

| Scope | Mimi Handles | Manual / SME Required |
|-------|-------------|----------------------|
| SQL extraction from host files | Yes — `embedded.rs` scanner extracts SQL string literals | — |
| SQL dialect translation | Yes — same pipeline as direct queries | — |
| Confidence scoring on translated SQL | Yes — flags low-confidence items for review | — |
| Connection string conversion | Yes — `ConnectionConfig` presets (`jdbc:sqlserver://` → `jdbc:edb://`) | — |
| Driver class replacement | Partially — pattern-based (`s/SQLServerDriver/org.postgresql.Driver/`) | Review needed for non-standard patterns |
| Parameter binding changes | No | **Manual** — `@param` → `$N` positional requires host-code rewrite |
| Result-set type mapping | No | **Manual** — `getInt("flag")` → `getBoolean("flag")` changes host logic |
| Error handling / SQL state codes | No | **Manual** — exception class + code changes are host-language-specific |
| Transaction semantic changes | No | **Manual / SME** — implicit commit, isolation, savepoint differences |

**Bottom line**: Mimi automates the SQL-inside extraction and translation (~60-70% of the embedded work), but the host-code adaptation around it is manual. For the ~6,600 embedded queries, estimate that **30-40% will require host-code changes** beyond the query itself — roughly **2,000-2,600 touch points** needing developer review.

#### 5.3.4 Mitigation Strategy

1. **Phase A profiling**: classify embedded SQL by host language and gap category (syntax-only vs type-coercion vs API-shape vs semantic). This sizes the manual effort before commitment.
2. **Framework detection**: if the host code uses an ORM (Hibernate, Entity Framework, MyBatis), the migration surface shrinks dramatically — ORM handles driver/binding/mapping. If raw JDBC/ADO.NET, the surface is full.
3. **Layered approach**: Mimi extracts + translates SQL, emits a **change manifest** per host file listing: original query, translated query, confidence, and flagged host-code impacts (connection, binding, result-type). Developers review the manifest, not raw diffs.
4. **Version-aware rules**: add source DBMS version to `project.toml` config so dialect rules account for version-specific deprecated patterns (e.g., MSSQL 2008 `TEXT` → PG `text` with a flag about potential encoding issues).

**Recommendation**: Scope Q2 must capture not just "which host languages" but also: (a) ORM vs raw driver usage, (b) source DBMS version(s), and (c) a sample of 50-100 embedded-SQL host files for gap profiling. This determines whether embedded SQL is a contained sub-team or the critical path.

### 5.4 Cursors and Dynamic Cursors

Cursors are the most common reason a stored procedure leaves the Low tier (§5.2): they are explicit row-by-row constructs whose **behavior depends on the cursor *type*** declared in T-SQL, and PostgreSQL/EPAS has no type-for-type equivalent. A worked conversion is in §3a.7; this section is the risk taxonomy. The preferred target is almost always a **set-based rewrite** (no cursor) or a **`FOR ... IN` loop**; an explicit PG `refcursor` is used only when the row-by-row contract is real (positioned updates, streaming a cursor to a caller).

| T-SQL cursor type | Semantics | PG/EPAS conversion target | Confidence / risk |
|-------------------|-----------|---------------------------|-------------------|
| **`FAST_FORWARD`** (and default forward-only read-only) | Forward-only, read-only, single pass | **Set-returning function / `FOR ... IN` loop** — drop the cursor entirely where possible | **0.85** — faithful; the easy case (§3a.7) |
| **`SCROLL`** | Absolute/relative navigation (`FETCH FIRST/LAST/ABSOLUTE n/RELATIVE n/PRIOR`) | **No direct equivalent.** PG scrollable `refcursor` (`DECLARE ... SCROLL CURSOR`) supports `FETCH ABSOLUTE/RELATIVE/PRIOR`, but only for explicit bound cursors — not a `FOR` loop. Often re-architected to app-side buffering. | **0.4–0.5** — re-architecture, not translation |
| **`KEYSET`** | Membership (set of keys) **fixed at `OPEN`**; non-key column changes are visible, inserts are not | **No equivalent.** PG cursors are within-transaction snapshots; there is no keyset-membership model. **Behavioral change** — must be redesigned (e.g. snapshot the key set into a temp table at open). | **< 0.4** — semantic mismatch, SME redesign |
| **`DYNAMIC`** | Sees **live** inserts/updates/deletes from other transactions while open | **No equivalent.** PG cursors are effectively snapshot/insensitive — they do **not** see concurrent changes. **Semantic mismatch — flag for SME**; the original may rely on seeing live data mid-loop. | **< 0.4** — flag for SME, behavioral redesign |

**MySQL cursors** are simpler: read-only, forward-only, asensitive, declared inside the SP body with `DECLARE ... CURSOR` + a `NOT FOUND` handler. They map to the same PG `FOR ... IN` loop (or set-based rewrite) at **~0.85** confidence — comparable to T-SQL `FAST_FORWARD`.

**Automation ceiling**: forward-only cursors (T-SQL `FAST_FORWARD`, default, and all MySQL cursors) translate mechanically at ~0.85; `SCROLL` requires an explicit scrollable `refcursor` or app-side buffering (0.4–0.5); `KEYSET` and `DYNAMIC` have **no behavioral equivalent** and must be flagged for SME redesign (< 0.4). Any non-forward-only cursor pushes its SP into the **Medium or High** tier of §5.2 and is sized as such in Phase A. Phase A must classify every cursor by type — the type, not the row count, drives the effort. Worked examples and the positioned-update (`WHERE CURRENT OF`) case are in §3a.7.

### 5.5 Non-Standard SQL Complexity

Beyond procedural code (SPs, triggers, cursors), a third complexity driver is **non-standard SQL extensions** — the nine patterns worked in §3a.9. These are not procedural; they appear in ordinary queries, ETL staging, and reporting, which makes them easy to under-estimate. Some convert mechanically; others have **no PostgreSQL equivalent** and force a redesign. The matrix below sets the disposition per pattern so Phase A can size them, and feeds the auto-vs-flag-vs-SME routing used in Phase C. Each row links back to its §3a.9 worked example.

| Pattern (→ §3a.9) | Source(s) | Automatable? | Confidence band | Disposition |
|-------------------|-----------|--------------|-----------------|-------------|
| **P1 MERGE — matched / not-matched-by-target** (inventory upsert) | MSSQL | Partly | 0.6 | **flag-review** — decompose to `INSERT ... ON CONFLICT`; infer conflict target |
| **P1 UPSERT** `ON DUPLICATE KEY UPDATE` | MySQL | Yes | 0.9 | **auto** — clean `ON CONFLICT DO UPDATE` |
| **P1 MERGE — `WHEN NOT MATCHED BY SOURCE`** | MSSQL | No | 0.45 | **SME-redesign** — no `ON CONFLICT` analogue; separate `DELETE`/`UPDATE` |
| **P2 Multi-table UPDATE — single target** (BOM cost) | MSSQL + MySQL | Yes | 0.8 | **flag-review** — drop target self-reference from `FROM` |
| **P2 Multi-target UPDATE** (two tables in one stmt) | MySQL | No | 0.55 | **SME-redesign** — split into N statements; atomicity changes |
| **P3 Bare GROUP BY / `GROUP BY ALL`** (production reporting) | MySQL + MSSQL | Partly | 0.5–0.7 | **flag-review** — SME confirms grouping/representative intent |
| **P4 `INFORMATION_SCHEMA` (shared columns)** | MSSQL + MySQL | Yes | 0.85 | **auto** — lowercase + schema-name remap |
| **P4 `sys.*` DMVs / MySQL engine catalog** (introspection) | MSSQL + MySQL | No | 0.3–0.5 | **SME-redesign** — `pg_catalog` OID remap; some concepts absent |
| **P5 `TOP`-in-subquery / correlated DELETE** (cleanup jobs) | MSSQL | Yes | 0.7–0.9 | **auto/flag** — `LIMIT` / `DELETE ... USING`; `EXISTS`-side-effects flagged |
| **P6 Window funcs — `STRING_AGG`/`GROUP_CONCAT`/`string_agg`** | MSSQL + MySQL | Yes | 0.85 | **auto** — translate; truncation + frame caveats flagged |
| **P6 Implicit window frame (`ROWS` vs `RANGE`)** | MSSQL + MySQL | Partly | 0.8 | **flag-review** — make frame explicit; peer/tie behavior |
| **P7 `#temp` tables** (ETL staging) | MSSQL | Yes | 0.8 | **auto** — `TEMPORARY TABLE` + `ON COMMIT` choice |
| **P7 `@table_variable`** | MSSQL | Partly | 0.6 | **flag-review** — scope / statistics / visibility differences |
| **P7 `##global` temp** | MSSQL | No | < 0.5 | **SME-redesign** — no PG equivalent; manual lifecycle |
| **P8 PIVOT/UNPIVOT (static)** (reporting matrices) | MSSQL | Partly | 0.5–0.6 | **flag-review** — `FILTER` aggregate or `crosstab` (extension) |
| **P8 PIVOT (dynamic column list)** | MSSQL | No | < 0.5 | **SME-redesign** — variable column set; app-side or 2-step |
| **P9 CTE with `TOP`/`ORDER BY` inside** (ranked staging) | MSSQL | Yes | 0.7–0.85 | **auto/flag** — add `LIMIT`; bare `ORDER BY` intent flagged |

**Rule (consistent with §5.4): the pattern *type*, not the occurrence count, drives effort.** A thousand `ON DUPLICATE KEY UPDATE` upserts auto-convert at 0.9; a single `MERGE ... WHEN NOT MATCHED BY SOURCE`, multi-target UPDATE, dynamic PIVOT, or `sys.*` introspection script needs SME redesign. Phase A must classify each non-standard construct by pattern (not just count it) and route per the Disposition column above.

---

## 6. Project Plan & WBS (Deliverable 2)

Six phases. Each maps onto Mimi's four-gate process (AI Generates → Human Reviews → AI Validates → Human Signs Off) and produces gated, evidence-backed deliverables.

### 6.1 Phase A — Analysis

**Work packages**
- A1 — Source extraction & inventory: DDL exports (both sources), SP/trigger catalogs, embedded-SQL host-file inventory, shell-script inventory with invocation-style classification.
- A2 — Corpus profiling: classify the 22,000+ queries by complexity tier; size SP/trigger risk (§5); produce a sample corpus for parser tuning.

**Deliverables:** source inventory report; complexity distribution; sized risk register entries for triggers and SPs.
**Exit criteria:** every artifact class has a count (or a documented "unknown + discovery plan"); sample corpus available for §4 parser development; Scope Q1–Q5 answered or escalated.

### 6.2 Phase B — Planning

**Work packages**
- B1 — Capability-build plan: finalize §4 gap items into a Mimi work plan (parsers, configs, trigger/shell/embedded modules, EDB preset); each gets a task (`T#`) per the repo workflow.
- B2 — Migration sequencing & environment plan: wave plan (DDL → queries → SPs → triggers → shell/embedded), validation strategy, environment topology (§8), cutover & rollback outline.

**Deliverables:** approved capability-build backlog; wave/sequencing plan; environment & access plan.
**Exit criteria:** §4 additions estimated and scheduled; source read-only access confirmed; EDB target provisioned in dev.

### 6.3 Phase C — Migration Execution

**Work packages**
- C1 — Schema & DDL: batch-convert all tables from both sources to EPAS DDL via the new parsers + type maps.
- C2 — Queries & embedded SQL: translate the 22,000+ queries and embedded SQL through the new dialect rule sets + embedded extractor.
- C3 — Procedures & triggers: convert SPs and triggers to EPAS (`EDB-SPL`/PL/pgSQL), queue low-confidence items for SME review (Gate 2).
- C4 — Shell scripts: rewrite extracted SQL and connection strings via the shell scanner; emit converted scripts to a review queue.
- C5 — Embedded-SQL host-code adaptation: resolve the host-code touch points around translated embedded SQL (the ~2,000–2,600 touch points sized in §5.3.3 / §10.1). Covers the manual / Cucu-governed (§10.2) **driver swap**, **parameter-binding rewrite** (`@param` → `$N`/named), **result-set type mapping** (`getInt` → `getBoolean`/`getDouble` where return types change), and **error-handling changes** (exception class + SQL-state code remap). Driven by the per-host-file **change manifests** from §5.3.4; scope is conditional on ORM-vs-raw-driver (Scope Q2, §5.3).

**Deliverables:** converted DDL, queries, SPs, triggers, shell scripts — each with confidence score and audit record; **C5 host-code change manifests** with reviewed/resolved status per embedded-SQL touch point.
**Exit criteria:** 100% of artifacts have a conversion output + confidence; all <0.6-confidence items flagged for manual conversion; **all C5 host-code touch points resolved or explicitly deferred, with change manifests reviewed**; Gate 1 + Gate 2 complete per wave.

### 6.4 Phase D — Unit Test

**Work packages**
- D1 — Per-artifact validation generation: Mimi `validate` emits row-count/checksum/sample tests per converted table and equivalence harnesses per SP/trigger.
- D2 — Unit execution & triage: run unit validations against the dev EDB; categorize discrepancies (rounding vs logic vs scope) and route to owners.

**Deliverables:** unit test suite; per-artifact pass/fail with discrepancy categorization.
**Exit criteria:** every converted artifact has ≥1 executed validation (Gate 3); unit pass rate meets agreed threshold; no uncategorized discrepancies.

### 6.5 Phase E — Integration Test

**Work packages**
- E1 — Cross-artifact flows: execute SP→trigger→table chains and shell→SQL pipelines end-to-end on the test EDB; verify referential and side-effect behavior.
- E2 — Impact-driven coverage: use Mimi's migration graph (`graph impact`) to ensure every dependency edge is exercised; confirm no unmapped sources remain.

**Deliverables:** integration test results; impact-coverage report; updated discrepancy log.
**Exit criteria:** all critical dependency chains pass; `graph unmapped` returns empty for in-scope objects; performance within agreed envelope.

### 6.6 Phase F — UAT

**Work packages**
- F1 — Business validation: SMEs run real business questions against source vs EPAS; semantic-equivalence comparison at row level.
- F2 — Sign-off & cutover readiness: assemble validation evidence per artifact; finalize runbooks and rollback procedures.

**Deliverables:** UAT report with evidence; signed acceptance per workstream; cutover + rollback runbook.
**Exit criteria:** business owner sign-off with attached evidence (Gate 4); documented rollback for every migration step; go/no-go decision recorded.

### 6.7 Compressed Variant — 6-Month Schedule (Scenario D)

The same six phases (A–F) can be compressed onto a **6-month calendar** when the conversion runs as **batch AI execution** rather than serial human review. This is the schedule behind Scenario D in the budget (§10.4.1, ~24 PM, 3–5 FTE). Phase ordering is unchanged — only the cadence compresses.

| Month | Phase(s) | Activity | Gating constraint |
|-------|----------|----------|-------------------|
| **M1** | A (Analysis) + B (Planning) | Mimi scans the full corpus in days; classify complexity, size SP/trigger risk, finalize wave plan | **Scope-Q resolution (Q1–Q5)** — paced by customer answers, not extraction labor |
| **M2** | C1–C2 (Conversion) | DDL + the ~11,000 direct queries converted in **batch** | Batch run completes in hours; high-confidence items accepted with audit evidence |
| **M3** | C3 (Conversion) | Stored procedures + triggers rewritten via **Cucu parallel** governed change orders | SP complexity must be Medium-or-lower; < 0.6-confidence items routed to SME |
| **M4** | C4–C5 (Conversion) | Embedded SQL + shell scripts + host-code touch points | ORM-vs-raw-driver profile (Scope Q2) sizes host-code work |
| **M5** | D + E (Test) | Mimi generates validation SQL; team **executes + triages** unit and integration tests | Validation throughput (human-paced), not conversion, sets the floor |
| **M6** | F (Test / UAT) | Business validation, semantic-equivalence sign-off, cutover + rollback runbook | Business owner sign-off (Gate 4) |

**Totals:** 1 month analysis + 3 months conversion (M2–M4) + 2 months test (M5–M6) = **6 months**.

**Applicability:** this compressed variant requires **all** Scenario-D prerequisites (§10.4.1) — Mimi capability pre-built/in-progress before start, EDB environments provisioned by M1, customer commitment to fast scope-Q resolution, and **SP complexity Medium or lower**. If any prerequisite fails (most commonly High-complexity SPs), the standard **10–12 month plan (Scenario C)** applies instead.

---

## 7. Risks

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|------------|
| R1 | Trigger count/complexity higher than expected; firing-semantics mismatch corrupts data silently | Med | High | Trigger inventory as Phase A first-deliverable (§5.1); statement-vs-row-level classification before conversion; behavioral equivalence tests in Phase D |
| R2 | High procedural complexity in SPs (dynamic SQL, cursors, nested calls) becomes critical path | Med | High | Size in Phase A; dedicated SP sub-team; lean on EPAS `EDB-SPL` compat (pending Scope Q1) |
| R3 | EDB flavor is community PG, not EPAS — forces pure PL/pgSQL rewrites | Med | High | Resolve Scope Q1 before Planning; branch SP/trigger strategy on the answer; reflect in estimate band |
| R4 | Embedded SQL spread across many host languages — scanner scope balloons | Med | Med | Scope Q2 in Phase A; prioritize top 1–2 host languages; per-language extractor is incremental |
| R4a | **Embedded SQL host-code ripple** — query translation requires driver, binding, result-mapping, and error-handling changes in encapsulating code (§5.3) | **High** | **High** | Profile ORM-vs-raw-driver in Phase A; if ORM-heavy, effort drops 50-70%. If raw JDBC/ADO.NET, budget the full ~2,000-2,600 touch points. Source DBMS version (2008 vs 2016+) widens/narrows the gap. |
| R4b | **Source DBMS version gap** — older MSSQL (2008/2012) uses deprecated types (`TEXT`, `NTEXT`, `datetime`) that have no direct PG equivalent; forces modernization of both query AND host code | Med | Med-High | Capture exact source versions in Scope Q2; add version-aware dialect rules to Mimi config; flag deprecated-type usage in Phase A profiling |
| R5 | Shell scripts use heterogeneous SQL-invocation styles / obfuscated here-docs | Med | Med | Scope Q3 profiling in Phase A; scanner covers `sqlcmd`/`mysql`/`isql`/`bcp`/here-doc; manual review queue for outliers |
| R6 | Two source dialects double parser/test surface; cross-dialect edge cases | Med | Med | Independent `parse/mssql.rs` + `parse/mysql.rs` with isolated config + test corpora; no shared-state coupling |
| R7 | MSSQL+MySQL consolidation onto one EDB instance causes schema/name collisions | Low-Med | Med | Resolve Scope Q5 in Planning; schema-qualification rules in EDB target preset; collision check via migration graph |
| R8 | Air-gapped environment limits LLM assistance on complex SPs | Low | Med | Mimi runs deterministic pipeline without network; on-prem LLM (Ollama/vLLM) for the LLM-assisted minority; conversion never depends solely on LLM |
| R9 | **Cursor semantics mismatch** — T-SQL `SCROLL`/`KEYSET`/`DYNAMIC` cursors have no PG/EPAS equivalent; a naive 1:1 port silently changes which rows the loop sees (§5.4) | Med | Med-High | Classify every cursor by type in Phase A (type, not count, drives effort); prefer set-based rewrites (§3a.7); flag `KEYSET`/`DYNAMIC` for SME redesign; behavioral-equivalence tests in Phase D |
| R11 | **Non-standard SQL extensions** — `MERGE` semantics, multi-target `UPDATE`, bare/`ALL` GROUP BY, `sys.*` DMV introspection, `PIVOT`, and temp/table-variable scope (§3a.9) silently change results or have no PG equivalent | Med | Med-High | Classify every construct per the §5.5 matrix in Phase A (type, not count, drives effort); auto-convert high-confidence patterns; route `MERGE ... WHEN NOT MATCHED BY SOURCE`, multi-target UPDATE, dynamic PIVOT, `sys.*`/engine introspection, and `##global` temp to SME redesign; behavioral-equivalence tests in Phase D (§3a.9) |

*(R10 is intentionally unused — the risk register jumps from R9 to R11 because this entry was added under that identifier per the originating order; existing R-numbers are not retroactively resequenced.)*

---

## 8. Prerequisites

1. **DDL exports for both sources** — full schema dump from MSSQL and from MySQL.
2. **SP + trigger inventory** — counts, body LOC, dynamic-SQL/cursor usage, firing model, cross-object call graph (or commitment to produce in Phase A).
3. **Shell-script inventory** — file list, shell type, and SQL-invocation style per script (Scope Q3).
4. **Embedded-SQL host-file inventory** — which host languages and roughly how many files (Scope Q2).
5. **EDB version/compatibility decision** — EPAS vs community PG, and whether the Oracle-compat layer is enabled (Scope Q1).
6. **Sample corpus** — a representative slice (tables, queries, ≥1 SP, ≥1 trigger, ≥1 shell script) per source for parser tuning and pilot validation.
7. **Source read-only access** — extraction and validation queries only; **no DDL/DML against source** (Mimi hard rule).
8. **Target EDB environment** — provisioned dev/test/UAT instances (§8 environments below).

---

## 9. Logistics (Deliverable 3)

### 9.1 Team Composition

| Role | Count | Responsibility |
|------|-------|----------------|
| Migration Engineer (Rust) | 1–2 | Build §4 capability additions (parsers, configs, trigger/shell/embedded modules, EDB preset); run Mimi pipeline |
| T-SQL + MySQL SME | 1 | Validate SP/trigger conversions for business correctness (Gate 2); resolve dialect edge cases |
| EDB / PostgreSQL DBA | 1 | EPAS environment setup, target DDL review, performance tuning, EPAS compat decisions |
| QA / Validation Engineer | 1 | Own validation harness execution (Gate 3), discrepancy triage, integration & UAT coordination |
| Project Manager | 1 | Workflow gates (`P#`/`T#`), wave sequencing, risk reviews, sign-off coordination |
| Host-language Dev *(conditional on Scope Q2)* | **1–2 if raw driver; 0 if ORM** | Host-code adaptation around embedded SQL — driver swap, parameter binding, result-set type mapping, error handling (C5, §5.3). **Required (1–2)** when embedded SQL uses **raw drivers** (JDBC/ADO.NET/PHP `mysqli`): the full ~2,000–2,600 touch points need manual/Cucu-governed adaptation. **Optional/none** when **ORM-based** (Hibernate/EF/MyBatis): the ORM absorbs driver/binding/mapping changes, shrinking host-code work 50–70%. Resolve Scope Q2 (ORM vs raw driver) to fix this count. |

### 9.2 Tooling

- **Mimi** — migration engine (deterministic pipeline, confidence scoring, audit trail, migration graph). Handles SQL translation, type mapping, validation generation. Produces change manifests for downstream tools.
- **Cucu** *(Scenario C)* — governed multi-agent code modification platform. Consumes Mimi's change manifests and handles program-level work: SP rewriting with business-logic awareness, host-code adaptation (driver, binding, result-mapping), and trigger firing-model translation. Operates as plan→execute→review with approval gates. Air-gap capable with on-premise LLMs.
- **New §4 additions** — `parse/mssql.rs`, `parse/mysql.rs`, `mssql_to_edb.*` / `mysql_to_edb.*` configs, `trigger.rs`, `etl/shell.rs`, `embedded.rs`, `TargetDdlOptions::edb()`.
- **EDB target** — EPAS instance(s) for conversion targets and validation execution.
- **Validation harness** — Mimi `validate` output (row-count/checksum/sample/equivalence) run against EDB.
- **Air-gapped LLM** — on-prem Ollama/vLLM for both Mimi (LLM-assisted SP analysis) and Cucu (planner/executor/reviewer personas); no external network dependency.
- **Source extraction tooling** — read-only DDL/SP/trigger export from MSSQL and MySQL.

### 9.3 Environments

| Environment | Purpose | Access |
|-------------|---------|--------|
| **Dev** | Capability build + first-pass conversion; unit validation | Read-only source snapshot; dev EDB (writable) |
| **Test** | Integration testing of cross-artifact flows | Read-only source; test EDB seeded with converted artifacts |
| **UAT** | Business validation & semantic equivalence; sign-off | Read-only source; UAT EDB mirroring production shape |
| Source (read-only) | Extraction + validation queries only — **never DDL/DML** | Read-only credentials enforced |

---

## 10. Budget Model (Deliverable 4)

Effort in **person-months (PM)**. The table is the canonical estimate (single-point per cell for arithmetic consistency); prose below states the ±30% band.

### 10.1 Effort by Artifact Category (Manufacturing Profile)

Four scenarios: (A) manual, (B) Mimi only, (C) Mimi + Cucu, (D) Mimi + Cucu compressed (§10.4.1).

**Cucu** is a governed multi-agent code modification platform. It operates as a plan→execute→review loop: a planner decomposes each SP or glue-code change into steps, an executor rewrites the code, and a reviewer verifies behavioral equivalence — all governed by approval gates. It handles the **program-level** work that Mimi's deterministic pipeline cannot: business-logic-aware SP rewriting and host-code adaptation around embedded SQL. Cucu works in air-gapped environments with on-premise LLMs.

| Artifact Category | Est. Count | (A) Manual | (B) Mimi only | (C) Mimi + Cucu | Notes |
|-------------------|-----------|-----------|---------------|-----------------|-------|
| Direct SQL queries | ~11,000 | 16 | 5 | 5 | Mimi handles fully — cucu not needed for mechanical query translation |
| Embedded SQL — query translation | ~6,600 | 8 | 3 | 3 | Mimi extracts + translates the SQL itself |
| Embedded SQL — host-code adaptation | ~2,000-2,600 touch points | 6 | 5 | **2.5** | **Cucu governs**: driver swap, binding rewrite, result-mapping, error-handling — each as a planned change with review |
| Stored procedures | ~3,300 | 10 | 5 | **3** | **Cucu governs**: business-logic-aware T-SQL→PL/pgSQL rewrite with domain context from Mimi's confidence flags |
| Triggers | ~200-500 | 3 | 2 | **1.5** | **Cucu governs**: firing-model translation with behavioral equivalence review |
| Shell scripts w/ queries | ~1,100 | 3 | 1.5 | 1.5 | Mostly Mimi — cucu adds value only for complex multi-tool scripts |

### 10.2 Why Cucu Matters for SPs and Glue Code

Stored procedures and embedded-SQL host code are not SQL translation problems — they are **program modification** problems. A BOM explosion SP contains recursive business logic, error handling, transaction control, and cross-object calls. A Java file with embedded SQL has driver initialization, parameter binding, result-set iteration, and exception handling — all of which change when the database changes.

Mimi's deterministic pipeline handles the SQL *inside* these artifacts. Cucu handles the *program around* the SQL:

| Concern | Mimi | Cucu | Why Both |
|---------|------|------|----------|
| SQL dialect translation | Yes | No | Mimi translates `GETDATE()→NOW()`, `TOP→LIMIT` etc. mechanically |
| Business logic understanding | No | Yes | Cucu's planner reads the SP body, identifies BOM recursion / MRP netting / costing logic, and plans the PL/pgSQL rewrite preserving semantics |
| Host-code driver/binding changes | No | Yes | Cucu's executor rewrites `setNString→setString`, `getInt→getDouble`, connection URLs — governed by reviewer for correctness |
| Error handling adaptation | No | Yes | Cucu rewrites `catch (SQLServerException)` → `catch (PSQLException)` with correct SQL state code mapping |
| Transaction semantic changes | No | Partially | Cucu plans the adaptation; human SME reviews for implicit-commit and isolation-level differences |
| Behavioral equivalence review | Confidence score | Governed review | Mimi flags confidence < 0.6; Cucu's reviewer verifies the rewrite preserves the business contract |

**The handoff**: Mimi produces a **change manifest** per artifact (original SQL, translated SQL, confidence, flagged host-code impacts). Cucu consumes the manifest as input to its planner, which decomposes each flagged item into a governed change order. The executor writes the code. The reviewer checks it. Low-confidence items get routed to human SMEs instead of auto-approved.

### 10.3 Cucu in Air-Gapped Environments

Cucu operates with on-premise LLMs (Ollama, vLLM) for all three personas:

| Persona | Role | Air-Gap Model Requirement |
|---------|------|---------------------------|
| **Planner** | Decomposes SP/glue-code change into steps | Reasoning-capable model (70B+ recommended for BOM/MRP logic) |
| **Executor** | Writes PL/pgSQL / modifies host code | Code-generation model (34B+ for multi-file changes) |
| **Reviewer** | Verifies behavioral equivalence | Reasoning-capable model (same as planner; independent instance for objectivity) |

Quality scales with model capability. For the manufacturing domain — where SPs encode costing formulas, MRP netting, and inventory valuation — the planner and reviewer need strong reasoning. Simpler CRUD SPs can use smaller models. Cucu routes by complexity tier: Mimi's confidence score determines which model tier handles each item.

### 10.4 Consolidated Budget — Four Scenarios

| Line | (A) Manual | (B) Mimi only | (C) Mimi + Cucu | (D) Mimi + Cucu compressed |
|------|-----------|---------------|-----------------|----------------------------|
| Mimi capability build (§4) | — | 7 | 7 | *prereq — pre-built* |
| Cucu integration + prompt tuning | — | — | 2 | *prereq — pre-built* |
| Phase A — Analysis | 5 | 3 | 3 | 2 |
| Phase B — Planning | 3 | 2 | 2 | 1 |
| Phase C — Migration Execution | 46 | 21.5 | **16** | **11** |
| Phase D — Unit Test | 10 | 5 | 4 | 4 |
| Phase E — Integration Test | 10 | 6 | 5 | 3 |
| Phase F — UAT | 4 | 3 | 3 | 3 |
| **Total** | **78** | **47.5** | **42** | **24** |
| **vs Manual** | — | **-39% (30.5 PM)** | **-46% (36 PM)** | **-69% (54 PM)** |
| **vs Mimi only** | — | — | **-12% (5.5 PM)** | **-49% (23.5 PM)** |
| **Timeline** | 14-18 mo | 12-14 mo | 10-12 mo | **6 mo** |
| **Team size** | 5-6 FTE | 4-5 FTE | 3-4 FTE | **3-5 FTE** |

> **Scenario D's 24 PM is pure migration labor.** Unlike B and C, the Mimi capability build (7 PM) and Cucu integration (2 PM) are **prerequisites that must already be built (or in-progress) before the engagement starts** — they are not counted in the 24 PM. Scenario D is only available when those prerequisites are met (see §10.4.1).

**Where Cucu saves PM** (C vs B):
- Migration Execution: 21.5 → 16 PM (**-5.5 PM**) — SP rewriting (5→3), host-code adaptation (5→2.5), triggers (2→1.5)
- Unit Test: 5 → 4 PM (**-1 PM**) — cucu-reviewed SPs need less manual re-testing
- Integration Test: 6 → 5 PM (**-1 PM**) — governed review catches integration issues earlier

**Cucu integration cost** (2 PM one-time):
- Prompt tuning for manufacturing SP patterns (BOM, MRP, costing, inventory)
- Change manifest → cucu planner pipeline wiring
- Complexity-tier routing rules (confidence thresholds → model tier)
- Air-gap deployment validation with on-prem LLM

### 10.4.1 Scenario D — Compressed Timeline (Mimi + Cucu batch execution)

Scenario D collapses the same six-phase plan into a **6-month, ~24 PM, 3–5 FTE** engagement by running the conversion as **batch AI execution** instead of serial human review. The end-to-end schedule is mapped month-by-month in §6.7.

**Rationale — why 6 months, not 10–12:**
- **Mimi processes the corpus in hours, not months.** The 22,000+ queries are scanned, translated, and confidence-scored in a single batch run — the throughput bottleneck of manual conversion (one engineer reviewing one query at a time) does not exist.
- **Only the low-confidence minority needs human eyes.** Items scoring **< 0.6** — empirically **~10–15%** of the corpus — are routed to SME review; the **high-confidence majority is accepted from the batch** with audit-trail evidence rather than line-by-line re-review.
- **Cucu parallelizes the SP/trigger rewrites.** The program-level work (SP rewriting, host-code adaptation, trigger firing-model translation) runs as parallel governed change orders across the corpus, not as a serial backlog worked by a single SP sub-team.
- **The traditional 10–12 month estimate (Scenario C) assumes serial human review.** Batch AI execution removes that serialization. Scenario D is the *same scope* as C, executed with a compressed, parallelized cadence.

**Month map (6 months total):**
- **1 month — Analysis.** Mimi scans the corpus in days; the gating constraint is **scope-question resolution (Scope Q1–Q5)**, not labor. The month is paced by how fast the customer answers, not by extraction effort.
- **3 months — Conversion (batch).**
  - *Month 1:* DDL + the ~11,000 direct queries — converted in batch.
  - *Month 2:* Stored procedures + triggers — rewritten via Cucu parallel governed change orders.
  - *Month 3:* Embedded SQL + shell scripts + host-code touch points.
- **2+ months — Test.** Mimi generates the validation SQL automatically; the team **executes, triages discrepancies, and runs UAT**. This is the human-paced tail — validation throughput, not conversion, sets the floor.

**Prerequisites for Scenario D (all must hold — otherwise the standard 10–12 mo plan, Scenario C, applies):**
1. **Mimi capability build is pre-built or in-progress before engagement start.** The §4 parsers, configs, trigger/shell/embedded modules, and EDB preset are not built inside the 6 months — they are a prerequisite (hence excluded from the 24 PM).
2. **EDB environments provisioned by month 1.** Dev/test/UAT EPAS instances ready so conversion output has somewhere to land and validate.
3. **Customer commits to fast scope-question resolution.** Scope Q1–Q5 answered within the analysis month — slow answers push the whole schedule.
4. **SP complexity is Medium or lower.** High-complexity SPs (heavy dynamic SQL, deeply nested calls, BOM cascades) cannot be safely batch-executed on a compressed cadence and force the Scenario C timeline.

### 10.5 Scenario Selection Guide

| If... | Use Scenario |
|-------|-------------|
| Budget is the constraint, team is available | **(B) Mimi only** — 48 PM, proven pipeline, no cucu dependency |
| Timeline is the constraint (< 12 months) | **(C) Mimi + Cucu** — 42 PM, faster SP/glue-code throughput |
| Air-gapped AND strong on-prem LLM available (70B+) | **(C) Mimi + Cucu** — cucu runs locally, governed review compensates for model quality |
| Air-gapped AND weak on-prem LLM only (7B-14B) | **(B) Mimi only** — cucu's reviewer quality degrades; manual SP review is more reliable |
| SP complexity turns out Low (mostly CRUD) | **(B) Mimi only** — cucu overhead not justified for simple SPs |
| SP complexity turns out High (dynamic SQL, nested, BOM cascades) | **(C) Mimi + Cucu** — cucu's governed rewrite loop prevents the SP workstream from becoming critical path |
| Timeline is the hard constraint (≤ 6 months) **and all §10.4.1 prerequisites are met** (Mimi capability pre-built, EDB provisioned by M1, fast scope-Q resolution, SP complexity Medium-or-lower) | **(D) Mimi + Cucu compressed** — ~24 PM, 3–5 FTE, batch AI execution (§10.4.1, §6.7) |
| Timeline pressure but §10.4.1 prerequisites **not** met (capability not pre-built, or High-complexity SPs) | **(C) Mimi + Cucu** — fall back to the 10–12 mo plan; the compressed cadence is unsafe without the prerequisites |

### 10.6 Assumptions & Confidence

- **Capability build (7 PM) is equal across B and C** — it is one-time *tool* development, not migration labor. Amortizable across future engagements.
- **Cucu integration (2 PM) is one-time** — prompt tuning and pipeline wiring for the manufacturing domain. Reusable for future MSSQL/MySQL engagements in similar domains.
- **Migration Execution is the only line where cucu has material impact** — it targets the two least-automatable items (SP rewriting + host-code adaptation). Direct queries, shell scripts, and query-level embedded SQL are already well-served by Mimi alone.
- **ORM vs raw driver remains the swing factor for embedded SQL** — if ORM-heavy, the host-code adaptation line drops in both B and C scenarios (cucu's benefit shrinks proportionally).
- **Cucu quality depends on on-prem model capability** — 70B+ reasoning model recommended for manufacturing SPs. With weaker models, cucu's reviewer may not catch subtle business-logic errors, reducing the effective automation rate. The scenario selection guide (§10.5) accounts for this.
- **Confidence: Medium**, band **±25%** for scenario B, **±20%** for scenario C (cucu's governed review reduces variance on the SP/glue-code lines), and **±25%** for scenario D — its compressed cadence concentrates risk in the §10.4.1 prerequisites rather than the labor estimate. A paid pilot would collapse all three bands (B, C, D) to **±5–10%**. The full optimistic/base/pessimistic distribution is in §10.7.
- **Excluded:** full application refactoring beyond the embedded-SQL touch points, data movement/bulk load (assumed EDB tooling), and ongoing hypercare beyond UAT sign-off (see §2.4).

### 10.7 Confidence Distribution — Optimistic / Base / Pessimistic

Each scenario's total carries a three-point distribution. The **base** column is the canonical §10.4 estimate; the **optimistic** and **pessimistic** columns bound it.

| Scenario | Optimistic | Base | Pessimistic |
|----------|-----------:|-----:|------------:|
| (A) Manual | 60 PM | **78 PM** | 95 PM |
| (B) Mimi only | 38 PM | **48 PM** | 60 PM |
| (C) Mimi + Cucu | 33 PM | **42 PM** | 54 PM |
| (D) Mimi + Cucu compressed | 20 PM | **24 PM** | 30 PM |

> **The base estimates sit at roughly the 60th percentile** — deliberately conservative, weighted toward the pessimistic side rather than the optimistic. After a **paid pilot** measures real per-class automation rates against the actual corpus, each band **collapses to ±5–10%** around the re-anchored base. (B's base shows as 48 PM here — the §10.4 line-item arithmetic totals 47.5 PM; 48 is the rounded figure used in prose and the confidence band.)

---

## 11. Recommended Next Steps

1. **Resolve Scope Q1–Q5** — especially EDB flavor (EPAS vs community PG), which branches the SP/trigger strategy.
2. **Assess on-prem LLM capability** — if air-gapped, determine available model size (7B/14B/34B/70B+). This decides whether Scenario C (Mimi + Cucu) is viable or Scenario B (Mimi only) is the right fit (see §10.5).
3. **Run a paid pilot** on the §8 sample corpus — measure real per-class automation rates and size the §5 risk categories. If Scenario C, include 5-10 SPs in a Cucu-governed rewrite trial to validate the plan→execute→review loop on manufacturing business logic.
4. **Approve the §4 capability-build backlog** — create `P#`/`T#` issues per the repo workflow and begin parser/config development in parallel with Phase A discovery.

---

> Engine design and the multi-source/target generalization contract: [`../architecture/MIGRATION_ARCHITECTURE.md`](../architecture/MIGRATION_ARCHITECTURE.md) §9. Domain-agnostic design rules: [`../patterns/LOCALITY_PRINCIPLE.md`](../patterns/LOCALITY_PRINCIPLE.md).
