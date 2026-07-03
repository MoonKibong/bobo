# Product Catalog

Detailed capability mapping for each IGX product. Use this to determine which products apply to a given opportunity.

## Mimi — Migration Platform

**What it does**: Deterministic pipeline for database migration. Parses source DDL, converts schema, translates SQL dialects, analyzes stored procedures, generates validation suites, and orchestrates the full migration workflow.

**Supported today**:
| Capability | Status | Notes |
|-----------|--------|-------|
| DDL parsing | Production | DB2 parser shipped; pluggable architecture for MSSQL/MySQL/Oracle |
| Type mapping | Production | Config-driven TOML (`config/type_maps/*.toml`), any source→target pair |
| SQL dialect translation | Production | Config-driven TOML (`config/dialect_rules/*.toml`) |
| SP analysis | Production | Feature detection, complexity classification, auto-convert simple SPs |
| Trigger analysis | Production | Parsing, firing model classification, target trigger+function generation |
| ETL/shell scanning | Production | SQL extraction, connection detection, CLI tool recognition |
| Validation generation | Production | Row count, checksum, sample, per-column stats |
| Migration graph | Production | In-memory (petgraph), impact analysis, lineage, Cypher export |
| Orchestration | Production | Multi-phase pipeline, checkpoint/resume, audit trail |
| Confidence scoring | Production | 0.0-1.0 on all conversions |
| LLM-assisted conversion | Production | Air-gap capable (Ollama/vLLM), Gogo gateway integration |
| Multi-source/target | Production | Platform presets: PostgreSQL, RedShift, Snowflake, MySQL, EDB/EPAS |

**Roadmap**:
- Adapter trait impls for Oracle, MySQL, PG source-side (Phase 10.8)
- Dodo integration for ArcPlan screen parsing (G5)

**Key constraint**: Source access is READ-ONLY — extraction and validation queries only. Never executes DDL/DML against source databases.

## Coco — Code Generation

**What it does**: Template-driven code generation and scaffolding across multiple languages. Generates boilerplate, API stubs, type definitions, and test harnesses.

**Use in proposals**: Application code migration, API modernization, test generation.

## Kiki — Knowledge & Governance

**What it does**: Knowledge graph construction, governance dashboard, lineage visualization. Consumes schema graphs, dependency maps, and migration artifacts.

**Use in proposals**: Migration impact visualization, governance reporting, schema lineage tracking, compliance dashboards.

## Dodo — Document Parsing

**What it does**: Document parsing and OCR. Extracts structured information from legacy documentation, screenshots, and reports.

**Use in proposals**: Legacy system documentation extraction, ArcPlan screen parsing, requirements capture from existing docs.

## Cucu — Governed Code Modification (pipi/pepe)

**What it does**: Multi-agent orchestration platform with governed plan→execute→review loops. Pipi for connected environments, pepe for air-gapped. Manages code modification at scale with deterministic quality gates.

**Use in proposals**: Stored procedure rewriting, embedded SQL host-code modification, glue-code adaptation. Cucu handles the code changes that require understanding and rewriting (not just mechanical translation).

**Key capabilities**:
- Plan quality gate before execution begins
- Executor→reviewer→revise loop with bounded rounds
- Confidence-gated acceptance
- Full audit trail
- Air-gap capable (pepe)

**How it complements Mimi**: Mimi identifies WHAT needs changing and HOW (analysis + mechanical conversion). Cucu handles the changes that require creative rewriting — stored procedures with complex control flow, embedded SQL where host code must adapt, trigger logic that needs semantic transformation.

## Product Combinations

| Opportunity Type | Primary | Supporting |
|-----------------|---------|-----------|
| Database migration | Mimi | Cucu (SPs), Kiki (governance), Dodo (legacy docs) |
| Application modernization | Coco | Mimi (DB layer), Kiki (impact analysis) |
| BI/reporting migration | Mimi | Kiki (metric lineage), Dodo (report screenshots) |
| Full platform migration | Mimi + Coco | Cucu, Kiki, Dodo |
| Documentation extraction | Dodo | Kiki (knowledge graph) |
