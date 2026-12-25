
# Dataset and Research Paper References

This file contains the primary dataset source, original research paper,
dataset documentation, and software reference used in the UCI Student
Performance PC algorithm warm-up experiment.

---

## 1. Dataset

**Title:** Student Performance Dataset

**Repository:** UCI Machine Learning Repository

**Authors:** Paulo Cortez

**Year:** 2008

**Dataset URL:**
https://archive.ics.uci.edu/dataset/320/student

**DOI:**
https://doi.org/10.24432/C5TG7T

**Dataset file used:**
- student-mat.csv

**Subset used:** Mathematics

**Dataset characteristics:**
- Original observations: 395
- Original attributes: 33
- Selected variables for PC analysis: 15
- Data format: CSV (semicolon-separated)

---

## 2. Original Dataset Research Paper

**Title:** Using Data Mining to Predict Secondary School Student Performance

**Authors:** Paulo Cortez and Alice Maria Gonçalves Silva

**Year:** 2008

**Conference:** Proceedings of the 5th Future Business Technology Conference (FUBUTEC 2008)

**Pages:** 5–12

**ISBN:** 978-90-77381-39-7

**Paper URL:**
https://www3.dsi.uminho.pt/pcortez/student.pdf

**Relevance to this experiment:**

This paper introduces the student performance prediction problem
and describes the dataset used in this preliminary causal discovery
experiment.

---

## 3. Causal Discovery Library

**Library:** causal-learn

**Title:** Causal-learn: Causal Discovery in Python

**Authors:** Y. Zheng, B. Huang, W. Chen, J. Ramsey, M. Gong,
R. Cai, S. Shimizu, P. Spirtes, and K. Zhang

**Year:** 2024

**Journal:** Journal of Machine Learning Research

**Volume:** 25

**Article:** 60

**Pages:** 1–8

**Research paper:**
https://www.jmlr.org/papers/v25/23-0970.html

**GitHub repository:**
https://github.com/py-why/causal-learn

**Package version used:** 0.1.4.9

**Relevance to this experiment:**

The causal-learn Python package was used to implement the
Peter–Clark (PC) constraint-based causal discovery algorithm.

---

## 4. Software and Libraries

| Package | Version | Purpose |
|---|---|---|
| Python | 3.10.0 | Programming environment |
| pandas | 2.3.0 | Data loading and preprocessing |
| NumPy | 2.2.6 | Numerical operations |
| Matplotlib | 3.10.3 | Result visualisation |
| causal-learn | 0.1.4.9 | PC algorithm implementation |

---

## 5. Experiment Scope

The UCI Student Performance dataset was used as a preliminary
warm-up dataset to practise:

1. Educational dataset preprocessing.
2. Discrete variable preparation.
3. PC-based causal structure discovery.
4. Conditional independence testing.
5. Significance-level sensitivity analysis.
6. Graph visualisation and stability interpretation.

The experiment is a methodological warm-up for the broader
Causal AI for Learning Analytics research project, where
OULAD is the primary research dataset.

---

## 6. Important Notes

- The Mathematics subset (`student-mat.csv`) was used independently.
- The Mathematics and Portuguese datasets were not merged.
- The original dataset was not modified.
- The processed 15-variable dataset was generated specifically
  for the PC experiment.
- The learned graph is exploratory and does not independently
  establish causal relationships.
