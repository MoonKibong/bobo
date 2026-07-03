# Deliverable Checklist

Every proposal engagement produces these artifacts. Check each off before delivery.

## Required Deliverables

### 1. Feasibility Report (English)
- [ ] Executive summary (1 page)
- [ ] Scope assessment with asset categorization and counts
- [ ] Scope boundaries (in/out/questions)
- [ ] Additional scope coverage (views, sequences, UDTs, functions)
- [ ] Target platform assumptions
- [ ] Product capability mapping (which products handle what)
- [ ] Conversion examples (6-8 representative samples, source→target)
- [ ] Non-standard SQL pattern analysis (platform-specific constructs)
- [ ] Complexity classification and risk items (SPs, triggers, embedded SQL)
- [ ] Embedded SQL ripple analysis (if applicable)
- [ ] 3-4 scenario models with PM breakdown
- [ ] Recommended scenario with justification
- [ ] Sensitivity analysis (what if estimates are wrong?)
- [ ] Risk register (R1-Rn with likelihood, impact, mitigation)
- [ ] Phase timeline overview
- [ ] Location: `docs/proposals/<name>/FEASIBILITY.md`

### 2. Korean Proposal (한국어)
- [ ] Full translation of feasibility report
- [ ] PM = Person-Month footnote (PM ≠ Project Manager)
- [ ] Korean-appropriate formatting (tables, headers)
- [ ] Blank line before every markdown table (pandoc requirement for PDF)
- [ ] Location: `docs/proposals/<name>/제안서.md`

### 3. Korean PDF
- [ ] Generated via pandoc + xelatex (or weasyprint)
- [ ] Korean font (NanumGothic or similar) configured
- [ ] Tables render correctly (Lua filter for column widths if using LaTeX)
- [ ] Page numbers, headers, confidentiality footer
- [ ] Location: `docs/proposals/<name>/제안서.pdf`

### 4. Presentation Deck (Korean, <20 slides)
- [ ] Title slide with engagement name
- [ ] Challenge overview (what they're migrating, why it's hard)
- [ ] Asset breakdown and complexity analysis
- [ ] Product capability mapping
- [ ] Representative conversion examples (2-3)
- [ ] Scenario comparison (table or chart)
- [ ] Recommended scenario detail
- [ ] WBS/timeline overview
- [ ] Team composition
- [ ] Risk summary
- [ ] Next steps
- [ ] Location: `docs/proposals/<name>/제안서.pptx`

### 5. WBS Gantt Chart
- [ ] Timeline matches recommended scenario
- [ ] Roles × months matrix
- [ ] Total PM matches stated total exactly
- [ ] Korean text with appropriate font size
- [ ] PNG for embedding in presentations
- [ ] PDF for standalone printing
- [ ] Excel with 3 sheets:
  - Gantt chart
  - PM allocation table
  - Task explanations (plain-language descriptions + glossary)
- [ ] Client-provided roles marked with ☆
- [ ] Location: `docs/proposals/<name>/WBS_Gantt.*`

## Quality Checks

Before delivery, verify:
- [ ] PM totals are consistent across ALL deliverables
- [ ] Role names match across report, deck, and WBS
- [ ] Scenario labels (A/B/C/D) match across all docs
- [ ] Risk IDs (R1, R2...) match between report and deck
- [ ] No customer-specific data in reusable templates
- [ ] All tables render correctly in PDF (check pages 10+)
- [ ] Korean text has no mojibake or font fallback issues
- [ ] Scripts in `scripts/` reproduce the artifacts from current source

## Generation Scripts

| Script | Output | Notes |
|--------|--------|-------|
| `scripts/generate_gantt.py` | PNG, PDF, Excel | Requires matplotlib, openpyxl, NanumGothic font |
| `scripts/generate_deck.py` | PPTX | Requires python-pptx |
| `scripts/generate_pdf.py` | PDF | Requires pandoc + xelatex OR weasyprint |
