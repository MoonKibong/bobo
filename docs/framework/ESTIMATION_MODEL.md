# Estimation Model

How to build effort estimates and scenario models for proposals.

## Scenario Structure

Every proposal includes 3-4 scenarios:

| Scenario | Description | When to Use |
|----------|------------|-------------|
| **A — Manual** | No automation. All work done by engineers. | Baseline for comparison. Shows the cost of NOT using our tools. |
| **B — Tool-Assisted** | Primary product only (e.g., Mimi for migration). Human handles everything the tool flags. | Conservative estimate. Good for risk-averse prospects. |
| **C — Full Automation** | All applicable products (Mimi + Cucu + Kiki). Maximum automation. | Recommended scenario. Best cost/quality balance. |
| **D — Compressed** | Full automation + aggressive timeline + larger team. | When timeline is the hard constraint. Higher burn rate. |

## PM Calculation

**PM = Person-Month**. Always define this in the proposal — Korean readers may confuse with Project Manager.

### Role Catalog

Standard roles for migration projects:

| Role | Typical Allocation | Responsibility |
|------|-------------------|----------------|
| Technical Lead (TL) | Full duration | Architecture, platform config, risk decisions |
| Migration Engineer | Core phases | Tool configuration, conversion runs, validation |
| Application Engineer | Embedded SQL phases | Host-code changes, integration testing |
| QA Engineer | Test + validation phases | Test design, regression, UAT support |
| DevOps/Infra | Setup + deployment | Target platform, CI/CD, monitoring |
| DBA | Varies | Source extraction, target tuning, production cutover |

**Note**: DBA is often provided by the client. State this explicitly. Mark client-provided roles with ☆.

### Allocation Rules

1. **Total PM = Σ(role_months)** — must exactly match the stated total
2. **No fractional people in the summary** — "6 people × 8 months = 48 PM" not "5.3 people"
3. **Part-time roles are fine** — a DevOps at 50% for 4 months = 2 PM
4. **Phase overlap is normal** — analysis and conversion can overlap; testing starts before conversion ends
5. **Buffer**: Add 10-15% for unknowns in the recommended scenario

### Timeline Estimation

| Phase | Typical Duration | Dependencies |
|-------|-----------------|-------------|
| Analysis (Phase A) | 1-2 months | Source access required |
| Conversion (Phase B) | 2-4 months | After Phase A scope is confirmed |
| Testing (Phase C) | 2-3 months | Overlaps Phase B by 1 month |
| Deployment (Phase D) | 1 month | After Phase C sign-off |

Scale by asset count:
- <5,000 assets: short end of ranges
- 5,000-20,000 assets: mid range
- >20,000 assets: long end, consider phased delivery

## Cost Model

### Inputs
- **PM rate**: varies by market (Korea: typically ₩12-18M/PM for senior engineers)
- **Tool licensing**: Mimi, Cucu, etc. — state separately from labor
- **Infrastructure**: Target platform, LLM hosting (if air-gapped), CI/CD
- **Contingency**: 10-15% of labor cost

### Presentation
- Show labor cost per scenario
- Show tool cost separately (not bundled into PM rate)
- Show savings vs manual scenario as both absolute and percentage
- Include ROI calculation if engagement > 6 months

## Sensitivity Analysis

For the recommended scenario, show what happens if:
- Asset count is 20% higher than estimated
- Non-standard pattern ratio is 2x the estimate
- Timeline is compressed by 1 month
- One role is unavailable

This is NOT optional — it demonstrates professional rigor and builds trust.
