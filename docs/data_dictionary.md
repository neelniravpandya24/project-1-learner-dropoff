# Data Dictionary

## A. Raw OULAD Tables (`data/raw/`)

1. **`courses.csv`** (22 rows)
   - `code_module` (`str`): Module identifier (`AAA`–`GGG`).
   - `code_presentation` (`str`): Term/intake code (`YYYYB` = Feb, `YYYYJ` = Oct).
   - `module_presentation_length` (`int64`): Official module duration in days (`234`–`269`).
2. **`assessments.csv`** (206 rows)
   - `code_module`, `code_presentation`: Module-presentation key.
   - `id_assessment` (`int64`): Assessment identifier.
   - `assessment_type` (`str`): `TMA` (Tutor-Marked), `CMA` (Computer-Marked), or `Exam`.
   - `date` (`float64`): Scheduled cutoff day relative to Day 0 (`11` Exam rows are null).
   - `weight` (`float64`): Assessment weight (%).
3. **`vle.csv`** (6,364 rows)
   - `id_site` (`int64`): VLE resource identifier.
   - `code_module`, `code_presentation`: Module-presentation key.
   - `activity_type` (`str`): Resource category (`oucontent`, `forumng`, `quiz`, `subpage`, `homepage`, `resource`, `url`, `ouwiki`, etc.).
   - `week_from`, `week_to` (`float64`): Planned curriculum weeks (`82.39%` null).
4. **`studentInfo.csv`** (32,593 rows)
   - `code_module`, `code_presentation`, `id_student`: Composite learner-course key.
   - `gender`, `region`, `highest_education`, `imd_band` (Index of Multiple Deprivation decile; `1,111` nulls), `age_band`, `disability`: Learner demographics.
   - `num_of_prev_attempts` (`int64`): Previous attempts at this module.
   - `studied_credits` (`int64`): Total concurrent credits studied.
   - `final_result` (`str`): `Distinction`, `Pass`, `Fail`, or `Withdrawn`.
5. **`studentRegistration.csv`** (32,593 rows)
   - `code_module`, `code_presentation`, `id_student`: Composite learner-course key.
   - `date_registration` (`float64`): Registration day relative to Day 0 (`45` nulls).
   - `date_unregistration` (`float64`): Unregistration day relative to Day 0 (`22,521` nulls).
6. **`studentAssessment.csv`** (173,912 rows)
   - `id_assessment`, `id_student`: Foreign keys.
   - `date_submitted` (`int64`): Relative submission day.
   - `is_banked` (`int64`): `1` if score was transferred from a previous attempt, `0` otherwise.
   - `score` (`float64`): Score from `0.0` to `100.0` (`173` nulls).
7. **`studentVle.csv`** (10,655,280 raw rows; 9,868,110 deduplicated)
   - `code_module`, `code_presentation`, `id_student`, `id_site`, `date`, `sum_click`.

---

## B. Processed Analytics Tables (`data/processed/`)

1. **`learners_clean.parquet`** (29,496 rows — 1 row per active learner-course enrolment)
   - All cleaned demographic & registration columns (`imd_band` missing filled as `"Unknown"`, `missing_date_registration` flag).
   - `term_intake` (`str`): `"Feb (B)"` or `"Oct (J)"`.
   - `term_year` (`int`): Intake year (`2013` or `2014`).
   - `total_clicks`, `active_days`, `active_weeks`, `unique_sites_visited`, `first_click_day`, `last_click_day`: Full-course VLE engagement metrics.
   - `clicks_w0_4`, `active_days_w0_4`: Engagement during Weeks 0–4 (`0 <= date <= 28`).
   - `w0_4_click_band` (`str`): Early-activity bucket (`0 clicks`, `1-50`, `51-150`, `151-300`, `301-600`, `600+`).
   - `assessments_submitted`, `mean_score`, `banked_assessments`, `first_submit_day`, `last_submit_day`: Assessment activity summaries.
   - `last_active_week`, `unreg_week`: `floor(day / 7)`.
   - `zero_vle_flag` (`bool`): True when `total_clicks == 0`.
   - `learner_group` (`str`): `"Completed"`, `"Engaged"`, or `"At-Risk"`.
2. **`weekly_engagement.parquet`** (2,569 rows)
   - `code_module`, `code_presentation`, `learner_group`, `week`, `active_learners`, `total_clicks`, `cohort_learners`, `active_pct`.
3. **`activity_type_summary.parquet`** (683 rows)
   - `code_module`, `code_presentation`, `learner_group`, `activity_type`, `total_clicks`, `unique_learners`, `cohort_learners`, `clicks_per_cohort_learner`.
4. **`assessment_dropoff.parquet`** (618 rows)
   - `code_module`, `code_presentation`, `id_assessment`, `assessment_type`, `due_day`, `weight`, `assessment_seq`, `learner_group`, `submissions`, `mean_score`, `cohort_learners`, `submission_rate_pct`.
5. **`assessments_clean.parquet`** (206 rows)
   - Cleaned assessment metadata with `due_day`, `raw_date_missing`, and `assessment_seq`.
6. **`validation_report.json`**
   - Structured JSON audit consumed by the dashboard's **Numbers Check** page.
