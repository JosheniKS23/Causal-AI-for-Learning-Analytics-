# Data dictionary and key relationships

This is a concise project-level guide. For complete field definitions, consult the official OULAD documentation and the supplied `OULAD.names` file.

## Tables
- **courses.csv:** module and presentation identifiers and course length.
- **assessments.csv:** assessment identifiers, module/presentation, assessment type, date and weight.
- **studentInfo.csv:** student attributes and final course result.
- **studentRegistration.csv:** registration and unregistration dates.
- **studentAssessment.csv:** student assessment records, including scores and submission dates.
- **vle.csv:** VLE resource metadata, including activity type and week-related fields.
- **studentVle.csv:** student-resource interactions, dates and click counts.

## Key structure
- Course records are scoped by module and presentation identifiers.
- Student records are generally scoped by module presentation and student identifier.
- Assessment records link through assessment and student identifiers.
- Student VLE records link to VLE resource metadata through the resource identifier, with module/presentation context used for validation.

## Project decisions
1. Validate keys and relationships before joining tables.
2. Analyse exact duplicate rows separately from repeated composite keys.
3. Do not assume repeated composite keys with different click values are erroneous.
4. Retain students with zero recorded VLE activity in student-level summaries.
5. Document the time windows used for early-engagement features.
6. Review highly correlated features before causal discovery.
