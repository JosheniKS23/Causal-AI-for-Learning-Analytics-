# Causal Discovery on UCI Student Performance Dataset

## Overview

This repository contains a preliminary causal discovery experiment using the Peter–Clark (PC) algorithm on the UCI Student Performance dataset.

The experiment serves as a methodological warm-up for the broader research project on causal discovery of learning-outcome drivers using the Open University Learning Analytics Dataset (OULAD).

## Dataset

- Dataset: UCI Student Performance
- Subject: Mathematics
- File: `student-mat.csv`
- Original observations: 395
- Original attributes: 33
- Selected variables for PC: 15

Dataset source: https://archive.ics.uci.edu/dataset/320/student

## Methodology

1. Load and inspect the Mathematics dataset.
2. Select 15 relevant educational and demographic variables.
3. Encode categorical variables and discretise selected numerical variables.
4. Run the PC algorithm using the chi-square conditional-independence test.
5. Perform sensitivity analysis using significance levels 0.01, 0.05 and 0.10.
6. Compare learned adjacencies and visualise graph stability.

## PC Configuration

- Algorithm: PC
- Independence test: Chi-square
- Baseline alpha: 0.05
- Stable PC: True
- Sample size: 395
- Selected variables: 15

## Results

| Alpha | Number of adjacencies |
|---|---:|
| 0.01 | 10 |
| 0.05 | 11 |
| 0.10 | 11 |

Ten relationships remained present across all three tested significance levels. The age–schoolsup relationship was threshold-sensitive.

## Repository Structure

- `src/`: Python experiment scripts.
- `results/`: Baseline and sensitivity-analysis outputs.
- `report/`: Consolidated technical report.
- `references/`: Dataset and research references.

## Limitations

- The dataset is observational and does not establish causal effects.
- The sample contains 395 observations.
- Discretisation may result in information loss.
- The learned graph may be affected by unobserved confounding and variable selection.
- Sensitivity analysis across three alpha values does not establish sampling stability.

## Reproducibility

Install dependencies:

```bash
pip install -r requirements.txt
```

Place the UCI Mathematics dataset in the expected data location and run the scripts in this order:

1. `run_pc_student_math.py`
2. `pc_sensitivity_analysis.py`
3. `plot_pc_sensitivity.py`

Refer to the technical report for preprocessing details and experimental results.

## Research Context

This is a preliminary warm-up experiment. OULAD remains the primary dataset for the larger Causal AI for Learning Analytics research project.

## References

See the references section in the accompanying technical report.
:::