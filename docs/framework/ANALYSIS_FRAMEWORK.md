# Analysis Framework

Step-by-step process for analyzing a new opportunity and producing a feasibility assessment.

## 1. Intake — Gather Requirements

Collect the following from the prospect:

### Technical Landscape
- **Source platform(s)**: Database vendor(s), version(s), edition(s)
- **Target platform(s)**: Database vendor(s), version(s), edition(s)
- **Asset inventory**: Counts or estimates for each category:
  - SQL queries (direct)
  - Embedded SQL (in what host languages?)
  - Stored procedures / functions
  - Triggers
  - Views (regular + materialized)
  - Sequences / identity columns
  - User-defined types
  - Shell scripts with SQL
  - ETL programs
  - BI objects (reports, metrics, dashboards)
  - Application code (services, APIs)
  - Legacy documentation
- **Environment constraints**: Cloud? On-premise? Air-gapped? Hybrid?
- **Timeline expectations**: Hard deadline? Flexible?
- **Team size constraints**: How many people can they allocate?
- **Compliance requirements**: Data residency, audit, regulatory

### Business Context
- **Industry**: Manufacturing, retail, finance, healthcare, etc.
- **Motivation**: Cost reduction, vendor lock-in escape, EOL, modernization, compliance
- **Budget range**: If disclosed
- **Decision criteria**: Cost vs speed vs risk tolerance

## 2. Scope Assessment — Categorize Assets

### Query Distribution Estimation

When exact counts aren't available, estimate from industry patterns:

| Industry | Direct SQL | Embedded SQL | SPs | Shell/ETL | Triggers |
|----------|-----------|-------------|-----|-----------|----------|
| Manufacturing | 50% | 30% | 15% | 5% | separate |
| Retail | 45% | 25% | 20% | 10% | separate |
| Finance | 35% | 30% | 25% | 10% | separate |
| Healthcare | 40% | 30% | 20% | 10% | separate |

These are starting points — adjust based on actual prospect data.

### Complexity Tiers

For each asset category, classify into:

| Tier | Confidence | Automation | Human Effort |
|------|-----------|------------|-------------|
| **Mechanical** | 0.9-1.0 | Fully automated | Spot-check only |
| **Pattern-based** | 0.7-0.9 | Template + validation | Review flagged items |
| **SME-required** | <0.7 | Analysis + suggestion | Full rewrite/review |

### Non-Standard Pattern Detection

Check for platform-specific patterns that resist mechanical conversion:

- MERGE/UPSERT syntax differences
- Multi-table UPDATE with JOIN
- Non-standard GROUP BY (columns not in SELECT)
- Metadata/DMV queries
- Correlated subqueries with platform-specific functions
- Window function syntax variations
- Temp table semantics (#table vs CREATE TEMP)
- PIVOT/UNPIVOT
- CTE + TOP/LIMIT + ORDER BY
- Cursor patterns (static, dynamic, keyset)
- Trigger firing models (statement-level vs row-level)

## 3. Product Mapping

Map each asset category to the product(s) that handle it. See `PRODUCT_CATALOG.md` for capability details.

**Rule**: Only claim a product handles something if it does TODAY. Future capabilities are flagged as "roadmap" and excluded from the automated estimate.

## 4. Scope Boundaries

Every proposal must explicitly state:
- **In scope**: What this engagement covers
- **Out of scope**: What it does NOT cover
- **Scope questions**: Items that need prospect clarification before committing

Common out-of-scope items:
- Bulk data transfer / ETL (tools like pg_dump handle this)
- Data validation post-transfer (migration tool responsibility)
- Application refactoring beyond SQL touchpoints
- CLR / proprietary runtime objects
- Performance tuning on target platform
- End-user training

## 5. Risk Identification

Every proposal needs a risk register. Common risks:

| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|-----------|--------|-----------|
| R1 | Asset count higher than estimated | Medium | High | Phase A scope validation |
| R2 | Non-standard patterns exceed estimate | Medium | Medium | Early pattern scan |
| R3 | Embedded SQL requires host code changes | High | High | Ripple analysis in Phase A |
| R4 | Schema incompatibilities | Low | Medium | Type mapping validation |
| R5 | Performance regression on target | Medium | High | Benchmark critical queries |
| R6 | Trigger semantics differ | Medium | High | Firing model analysis |

Customize for the specific opportunity. Add industry-specific risks.
