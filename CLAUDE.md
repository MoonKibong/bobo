# CLAUDE.md

> **Keep under 150 lines.** Move details to `docs/`. Priority: process > templates > structure.

---

## What This Is

**Bobo** — opportunity-to-proposal framework for the IGX product family. Given a prospect's technical landscape (databases, queries, code, BI, docs), Bobo guides analysis, feasibility assessment, scenario modeling, effort estimation, and deliverable generation. Product-agnostic — works with any combination of Mimi (migration), Coco (code gen), Kiki (knowledge), Dodo (doc parsing), and Cucu (governed code modification via pipi/pepe).

## Priority Guide

**ALWAYS ENFORCE:**
1. **Product-agnostic analysis**: Frame capabilities generically. NEVER hardcode one product as the only solution — map each asset category to whichever product(s) apply.
2. **Conservative estimates**: Flag uncertainty, don't hide it. Pad for unknowns. Three scenarios minimum: manual baseline, tool-assisted, full automation.
3. **Bilingual deliverables**: English analysis first, Korean (한국어) version for client-facing. PM = Person-Month (not Project Manager) — footnote in Korean docs.
4. **Confidentiality**: Treat all customer data as confidential. NEVER include real customer data in examples. Use anonymized/synthetic examples only.
5. **Reproducible artifacts**: Scripts generate deliverables deterministically. Same input → same output.
6. **Scenario honesty**: Each scenario must state what it assumes, what it automates, and what still requires human effort. No inflated automation claims.
7. **Cost transparency**: Break down PM allocation by role, phase, and month. Show the math.
8. **Risk register**: Every proposal needs risks (R1-Rn) with likelihood, impact, and mitigation. Don't hide hard problems.
9. **Validation-first claims**: Only claim a product "handles X" if it actually does today. Future capabilities are flagged as roadmap items.
10. **Air-gap capable**: All products work in on-premise/isolated environments. Always mention this — it's a differentiator.

**DATA SAFETY:**
11. **No customer names in reusable code/templates**: Customer identity in proposal docs only, never in scripts or framework files.
12. **No real data in examples**: Synthetic data only in templates and framework docs.

---

## Analysis Framework

When a new opportunity arrives, follow this process. See `docs/framework/` for details.

### Phase 1 — Scope Assessment
Categorize the prospect's technical assets:

| Category | Examples | Products |
|----------|----------|----------|
| SQL queries (direct) | Reports, dashboards, analytics | Mimi |
| Embedded SQL | Java/.NET/PHP with inline SQL | Mimi + Cucu |
| Stored procedures | Business logic in DB | Mimi + Cucu |
| Triggers | Event-driven DB logic | Mimi |
| Shell scripts with SQL | Batch jobs, ETL, cron | Mimi |
| BI objects | Reports, metrics, dashboards | Mimi (MSTR), Kiki |
| Application code | Services, APIs, microservices | Coco |
| Documentation | Legacy docs, screenshots | Dodo |
| Knowledge graphs | Schema relationships, lineage | Kiki |

### Phase 2 — Complexity Classification
For each category, estimate distribution across complexity tiers:
- **Mechanical** (high confidence, rule-based conversion)
- **Pattern-based** (medium confidence, requires template + validation)
- **Requires human review** (low confidence, SME sign-off needed)

### Phase 3 — Scenario Modeling
Build 3-4 scenarios: see `docs/framework/ESTIMATION_MODEL.md`

### Phase 4 — Deliverable Generation
See `docs/framework/DELIVERABLE_CHECKLIST.md`

## Product Catalog

| Product | Path | Capability |
|---------|------|------------|
| **Mimi** | `../mimi` | Schema conversion, SQL dialect translation, SP analysis, validation generation, migration orchestration |
| **Coco** | `../coco` | Code generation, template-driven scaffolding, multi-language output |
| **Kiki** | `../kiki` | Knowledge graph, governance dashboard, lineage visualization |
| **Dodo** | `../dodo` | Document parsing, screenshot OCR, legacy doc extraction |
| **Cucu** | pipi/pepe | Governed multi-agent code modification (plan→execute→review loop) |

See `docs/framework/PRODUCT_CATALOG.md` for detailed capability mapping.

## Commands

```bash
# Generate deliverables from a proposal config
python3 scripts/generate_gantt.py     # WBS Gantt chart (PNG/PDF/Excel)
python3 scripts/generate_deck.py      # PowerPoint deck
python3 scripts/generate_pdf.py       # PDF from Korean markdown

# Fonts (Korean)
fc-list :lang=ko family              # Check available Korean fonts
```

## Directory Structure

```
docs/
├── framework/              # Reusable analysis framework
│   ├── ANALYSIS_FRAMEWORK.md
│   ├── PRODUCT_CATALOG.md
│   ├── ESTIMATION_MODEL.md
│   └── DELIVERABLE_CHECKLIST.md
├── proposals/              # One directory per opportunity
│   └── edb-manufacturing/  # First proposal (MSSQL+MySQL → EDB)
scripts/                    # Deliverable generators
templates/                  # Report/deck/WBS templates
```

## Documentation Rule

| Rule | Description |
|------|-------------|
| CLAUDE.md < 150 lines | Process + product map + doc links |
| Framework in `docs/framework/` | Reusable methodology |
| Proposals in `docs/proposals/<name>/` | One dir per opportunity |
| Templates in `templates/` | Starting points, not final docs |
| Scripts in `scripts/` | Generators for PDF/PPTX/Gantt |

## Workflow

1. **Intake** → Receive opportunity details (industry, source/target, asset inventory)
2. **Analyze** → Scope assessment, complexity classification, product mapping
3. **Model** → Build scenarios, estimate PM/cost, identify risks
4. **Draft** → English feasibility report using framework templates
5. **Translate** → Korean version for client-facing delivery
6. **Generate** → PDF, PPTX deck, WBS Gantt chart via scripts
7. **Review** → Final check against deliverable checklist
