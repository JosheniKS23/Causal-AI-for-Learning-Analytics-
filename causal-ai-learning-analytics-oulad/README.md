# Causal AI for Learning Analytics — OULAD

## Overview
This repository documents the exploration, validation, engagement feature engineering and temporal analysis completed so far using the Open University Learning Analytics Dataset (OULAD).

The broader research direction is causal discovery of learning-outcome drivers from virtual learning environment data. **The current results are exploratory and descriptive; they are not causal findings.** OULAD is the primary research dataset. The UCI Student Performance dataset was used separately as a PC-algorithm warm-up.

## Dataset
The project uses seven OULAD tables: `assessments.csv`, `courses.csv`, `studentAssessment.csv`, `studentInfo.csv`, `studentRegistration.csv`, `studentVle.csv` and `vle.csv`. The original data are not redistributed here. See `data/README.md` for access information.

## Work completed
- **Stage 1 — Exploration:** inspected table dimensions, schemas and missing values.
- **Stage 2.1 — Relationship validation:** examined primary keys, foreign keys and composite relationships.
- **Stage 2.2 — Duplicate investigation:** distinguished exact duplicate rows from repeated composite keys; repeated keys were not automatically treated as erroneous.
- **Stage 2.3 — Activity-type investigation:** linked student VLE interactions to resource metadata and examined activity-type patterns.
- **Stage 2.4 — Engagement features:** constructed daily/weekly representations and student-level summaries, including students with no recorded VLE activity.
- **Stage 2.5 — Temporal analysis:** examined weekly trends, early-versus-full engagement and feature correlations.

## Selected validation results
- `studentVle` records analysed: 10,655,280.
- Total clicks represented in Stage 2.4: 39,605,099.
- Students in the final student-level summary: 32,593.
- Students with no recorded VLE activity: 3,365.
- Daily engagement panel rows: 1,808,119.
- Unmatched student joins in Stage 2.4: 0.
- Weekly trend rows in Stage 2.5: 3,447.
- Feature pairs examined: 66; pairs with absolute Spearman correlation at least 0.85: 35.

## Repository structure
- `src/` — experiment scripts.
- `results/` — selected compact outputs.
- `docs/` — dataset overview, data dictionary and references.
- `reports/` — progress report.
- `data/` — dataset access notes; raw data are not committed.

## Reproducibility
The work was run on Windows 11 with Python 3.10.0. See `ENVIRONMENT.md` and `requirements.txt`. Some scripts may contain local paths; review or convert these to project-relative paths before claiming the repository is fully portable.

## Limitations
OULAD is observational. Associations and correlations do not establish causal effects. Repeated student-VLE composite keys require careful interpretation. Early-window features and temporal definitions must be reviewed before causal discovery. Highly correlated features may be redundant.

## Next steps
Define the student-course analytical unit and candidate causal variables; establish baseline causal discovery; compare unconstrained and domain-knowledge-informed discovery; evaluate graph recovery on synthetic data with known ground truth; assess graph stability across courses; and only then estimate carefully defined intervention effects with appropriate refutation checks.

See `docs/references.md` for sources.
