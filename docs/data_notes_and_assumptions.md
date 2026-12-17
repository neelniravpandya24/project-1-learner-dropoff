# Data Notes, Validation Rules & Analytical Assumptions

All numbers below are verified directly against `data/processed/validation_report.json` produced by `src/build_dataset.py`.

---

## 1. Raw Source Overview (OULAD)

| Raw CSV | Raw Rows | Columns | Primary Key / Grain |
|---|---:|---:|---|
| `courses.csv` | 22 | 3 | `(code_module, code_presentation)` |
| `assessments.csv` | 206 | 6 | `id_assessment` |
| `vle.csv` | 6,364 | 6 | `id_site` |
| `studentInfo.csv` | 32,593 | 12 | `(code_module, code_presentation, id_student)` |
| `studentRegistration.csv` | 32,593 | 5 | `(code_module, code_presentation, id_student)` |
| `studentAssessment.csv` | 173,912 | 5 | `(id_assessment, id_student)` |
| `studentVle.csv` | 10,655,280 | 6 | Clickstream log `(module, presentation, student, site, date, sum_click)` |

---

## 2. Missing Values Audit & Treatment

Raw missing values (`?`, `NA`, `null`, empty string):

1. **`studentInfo.imd_band`** — **1,111 nulls (3.41%)**  
   - *Treatment:* Imputed as `"Unknown"` so all demographic records remain intact without dropping 1,111 learners.
2. **`studentRegistration.date_registration`** — **45 nulls (0.14%)**  
   - *Treatment:* Retained rows, added boolean flag `missing_date_registration = True`, and preserved `NaN` rather than fabricating Day 0.
3. **`studentRegistration.date_unregistration`** — **22,521 nulls (69.10%)**  
   - *Treatment:* Expected structural missingness for learners who did not formally unregister (`Pass`, `Distinction`, and non-withdrawn `Fail` learners).
4. **`studentAssessment.score`** — **173 nulls (0.10%)**  
   - *Treatment:* Retained submission records so `assessments_submitted` accurately reflects submission attempts; preserved `NaN` in `score` so `mean_score` ignores ungraded entries rather than fabricating `0`.
5. **`assessments.date`** — **11 nulls (5.34%)**  
   - *Treatment:* All 11 missing due dates belong to final `Exam` assessments (`AAA`, `BBB`, `CCC`, `DDD`). Imputed `due_day` with `module_presentation_length` and flagged `raw_date_missing = True` for chronological milestone ordering.
6. **`vle.week_from` & `vle.week_to`** — **5,243 nulls (82.39%)**  
   - *Treatment:* Left untouched in metadata; all weekly trajectories are derived directly from actual `studentVle.date` timestamps (0 nulls) rather than planned module week tags.

---

## 3. Removed Rows & Deduplication

1. **Exact duplicates in `studentVle.csv`: 787,170 rows removed (7.39%)**  
   - `studentVle.csv` drops from **10,655,280** raw rows to **9,868,110** deduplicated rows.  
   - *Note:* Rows sharing `(code_module, code_presentation, id_student, id_site, date)` with *different* `sum_click` values represent distinct sessions/interactions and are intentionally preserved.
2. **Pre-start unregistrations (`date_unregistration <= 0`): 3,097 learner-course rows removed (9.50%)**  
   - Breakdown: `3,089 Withdrawn` and `8 Fail`.  
   - Removing learners who withdrew *before* Day 0 reduces the cohort from **32,593** raw enrolments to **29,496** active-course enrolments.
3. **Associated pre-start activity rows removed:**  
   - `16,933` deduplicated `studentVle` rows (leaving **9,851,177** active-cohort click rows).  
   - `59` `studentAssessment` rows (leaving **173,853** active-cohort assessment submissions, e.g., banked credits).

---

## 4. Referential Integrity & Sanity Validation

All 8 automated checks in `validation_report.json` passed with **0 violations**:
- Primary-key uniqueness on `studentInfo` and `studentRegistration` (`0` duplicates)
- 1:1 key alignment between `studentInfo` and `studentRegistration` (`0` mismatches)
- Zero orphan `id_assessment`, `id_student`, or `id_site` foreign keys
- Zero non-positive `sum_click` values (`min = 1`) and zero out-of-range scores (`0.0–100.0`)

---

## 5. Learner Group Definitions

Every active learner (`n = 29,496`) is assigned to one mutually exclusive, exhaustive group:

- **`Completed` (`n = 15,385` | 52.16%):** `final_result in {"Pass", "Distinction"}` (12,361 `Pass`, 3,024 `Distinction`).
- **`Engaged` (`n = 6,439` | 21.83%):** Did not complete (`Fail` or `Withdrawn`), yet sustained participation: `active_days >= 15` **AND** `assessments_submitted >= 2` **AND** `total_clicks >= 150`.
- **`At-Risk` (`n = 7,672` | 26.01%):** Did not complete (`Fail` or `Withdrawn`) **AND** fell below at least one `Engaged` threshold (`active_days < 15` OR `assessments_submitted < 2` OR `total_clicks < 150`).

---

## 6. Key Analytical Assumptions

1. **Active-course scope:** Measuring drop-off on learners who entered Day 0+ (`29,496`) prevents pre-start cancellations (`3,097`) from distorting in-course engagement rates.
2. **Relative timeline:** OULAD `date` is relative to official module start (`Day 0`); negative days represent pre-start orientation access. Week index is `floor(day / 7)`.
3. **Early window definition:** `Weeks 0–4` (`0 <= date <= 28`) captures the first four active weeks of instruction.
4. **What-If Simulator:** Projected lifts assume linear conversion rates within the selected subgroup and should be treated as scenario planning estimates rather than causal forecasts.
