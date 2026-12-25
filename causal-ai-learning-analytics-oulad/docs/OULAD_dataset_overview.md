# OULAD dataset overview

## Source
The Open University Learning Analytics Dataset (OULAD) contains anonymised information about students, courses, assessments, registrations and interactions with a virtual learning environment.

Official dataset page: https://analyse.kmi.open.ac.uk/open-dataset

## Seven source tables
| File | Main contents |
|---|---|
| `assessments.csv` | Assessment definitions, dates, types and weights |
| `courses.csv` | Module and presentation information |
| `studentAssessment.csv` | Student assessment records and scores |
| `studentInfo.csv` | Student attributes and final results |
| `studentRegistration.csv` | Registration and unregistration information |
| `studentVle.csv` | Student interactions with VLE resources, dates and click counts |
| `vle.csv` | VLE resource metadata and activity types |

## Project-specific scale
The analysed `studentVle` table contained 10,655,280 interaction records. The final student-level engagement summary contained 32,593 students, including 3,365 students with no recorded VLE activity.

## Analytical cautions
- Tables have different grains; joins must respect module, presentation and student keys.
- Repeated student-VLE composite keys are not automatically invalid duplicates.
- Students with no recorded VLE activity should not be silently excluded from student-level summaries.
- Outcome comparisons are descriptive, not causal.
