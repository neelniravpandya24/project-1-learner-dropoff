"""Clean, validate, and aggregate raw OULAD CSVs into processed analytics tables."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# Explicit learner-group classification thresholds (active cohort after pre-start removal)
ENGAGED_MIN_ACTIVE_DAYS = 15
ENGAGED_MIN_ASSESSMENTS = 2
ENGAGED_MIN_CLICKS = 150


def _missing_summary(df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    total = len(df)
    summary: dict[str, dict[str, Any]] = {}
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        summary[col] = {
            "null_count": null_count,
            "null_pct": round((null_count / total) * 100, 3) if total else 0.0,
            "dtype": str(df[col].dtype),
        }
    return summary


def assign_learner_group(df: pd.DataFrame) -> pd.Series:
    """Classify each active learner-course enrolment into Completed, Engaged, or At-Risk.

    Rules (mutually exclusive and exhaustive on the active cohort):
    1. Completed: final_result in {'Pass', 'Distinction'}
    2. Engaged: not Completed, AND active_days >= 15, AND assessments_submitted >= 2,
       AND total_clicks >= 150 (sustained participation without course pass)
    3. At-Risk: not Completed, AND below one or more Engaged thresholds
       (early disengagement, zero/low VLE activity, or < 2 assessments submitted)
    """
    completed_mask = df["final_result"].isin(["Pass", "Distinction"])
    engaged_mask = (
        ~completed_mask
        & (df["active_days"] >= ENGAGED_MIN_ACTIVE_DAYS)
        & (df["assessments_submitted"] >= ENGAGED_MIN_ASSESSMENTS)
        & (df["total_clicks"] >= ENGAGED_MIN_CLICKS)
    )
    return pd.Series(
        np.where(completed_mask, "Completed", np.where(engaged_mask, "Engaged", "At-Risk")),
        index=df.index,
        dtype="object",
    )


def build_all(raw_dir: Path = RAW_DIR, processed_dir: Path = PROCESSED_DIR) -> dict[str, Any]:
    """Run full cleaning, validation, feature engineering, and aggregation pipeline."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    na_vals = ["?", "NA", "null", ""]

    print("Loading raw OULAD CSV files...")
    courses = pd.read_csv(raw_dir / "courses.csv", na_values=na_vals)
    assessments = pd.read_csv(raw_dir / "assessments.csv", na_values=na_vals)
    vle = pd.read_csv(raw_dir / "vle.csv", na_values=na_vals)
    student_info = pd.read_csv(raw_dir / "studentInfo.csv", na_values=na_vals)
    student_reg = pd.read_csv(raw_dir / "studentRegistration.csv", na_values=na_vals)
    student_assess = pd.read_csv(raw_dir / "studentAssessment.csv", na_values=na_vals)
    student_vle_raw = pd.read_csv(raw_dir / "studentVle.csv", na_values=na_vals)

    raw_counts = {
        "courses.csv": int(len(courses)),
        "assessments.csv": int(len(assessments)),
        "vle.csv": int(len(vle)),
        "studentInfo.csv": int(len(student_info)),
        "studentRegistration.csv": int(len(student_reg)),
        "studentAssessment.csv": int(len(student_assess)),
        "studentVle.csv": int(len(student_vle_raw)),
    }

    missing_before = {
        "courses.csv": _missing_summary(courses),
        "assessments.csv": _missing_summary(assessments),
        "vle.csv": _missing_summary(vle),
        "studentInfo.csv": _missing_summary(student_info),
        "studentRegistration.csv": _missing_summary(student_reg),
        "studentAssessment.csv": _missing_summary(student_assess),
        "studentVle.csv": _missing_summary(student_vle_raw),
    }

    # --- 1. Referential integrity checks (raw) ---
    integrity_checks = {
        "student_info_pk_duplicates": int(
            student_info.duplicated(subset=["code_module", "code_presentation", "id_student"]).sum()
        ),
        "student_reg_pk_duplicates": int(
            student_reg.duplicated(subset=["code_module", "code_presentation", "id_student"]).sum()
        ),
        "student_info_vs_reg_mismatch": int(
            len(
                set(zip(student_info["code_module"], student_info["code_presentation"], student_info["id_student"]))
                ^ set(zip(student_reg["code_module"], student_reg["code_presentation"], student_reg["id_student"]))
            )
        ),
        "orphan_student_assessment_ids": int((~student_assess["id_assessment"].isin(assessments["id_assessment"])).sum()),
        "orphan_student_assessment_students": int((~student_assess["id_student"].isin(student_info["id_student"])).sum()),
        "orphan_student_vle_sites": int((~student_vle_raw["id_site"].isin(vle["id_site"])).sum()),
        "nonpositive_vle_clicks": int((student_vle_raw["sum_click"] <= 0).sum()),
        "out_of_range_scores": int(((student_assess["score"] < 0) | (student_assess["score"] > 100)).sum()),
    }

    # --- 2. Clean studentInfo & studentRegistration ---
    imd_missing_count = int(student_info["imd_band"].isna().sum())
    student_info_clean = student_info.copy()
    student_info_clean["imd_band"] = student_info_clean["imd_band"].fillna("Unknown")

    reg_date_missing_count = int(student_reg["date_registration"].isna().sum())
    student_reg_clean = student_reg.copy()
    student_reg_clean["missing_date_registration"] = student_reg_clean["date_registration"].isna()

    learners_all = (
        student_info_clean
        .merge(student_reg_clean, on=["code_module", "code_presentation", "id_student"], how="inner", validate="one_to_one")
        .merge(courses, on=["code_module", "code_presentation"], how="left", validate="many_to_one")
    )
    learners_all["term_intake"] = np.where(
        learners_all["code_presentation"].str.endswith("B"),
        "Feb (B)",
        "Oct (J)",
    )
    learners_all["term_year"] = learners_all["code_presentation"].str[:4].astype(int)

    # Identify and remove pre-start unregistrations (date_unregistration <= 0)
    pre_start_mask = learners_all["date_unregistration"].notna() & (learners_all["date_unregistration"] <= 0)
    pre_start_removed = learners_all[pre_start_mask].copy()
    pre_start_breakdown = {str(k): int(v) for k, v in pre_start_removed["final_result"].value_counts().items()}

    learners = learners_all[~pre_start_mask].copy().reset_index(drop=True)

    # --- 3. Clean studentVle (remove exact duplicate rows + filter to active cohort) ---
    vle_exact_dupes = int(student_vle_raw.duplicated().sum())
    student_vle_dedup = student_vle_raw.drop_duplicates().copy()

    active_keys = learners[["code_module", "code_presentation", "id_student"]].drop_duplicates()
    student_vle_active = student_vle_dedup.merge(
        active_keys, on=["code_module", "code_presentation", "id_student"], how="inner"
    )
    vle_prestart_rows_removed = int(len(student_vle_dedup) - len(student_vle_active))

    # Join activity_type from vle.csv
    student_vle_active = student_vle_active.merge(
        vle[["id_site", "activity_type"]], on="id_site", how="left"
    )
    student_vle_active["week"] = np.floor(student_vle_active["date"] / 7.0).astype(int)

    # --- 4. Clean assessments & studentAssessment ---
    assessments_clean = assessments.merge(
        courses[["code_module", "code_presentation", "module_presentation_length"]],
        on=["code_module", "code_presentation"],
        how="left",
    )
    assessments_clean["raw_date_missing"] = assessments_clean["date"].isna()
    assessments_clean["due_day"] = assessments_clean["date"].fillna(assessments_clean["module_presentation_length"])
    assessments_clean = assessments_clean.sort_values(
        ["code_module", "code_presentation", "due_day", "id_assessment"]
    ).reset_index(drop=True)
    assessments_clean["assessment_seq"] = (
        assessments_clean.groupby(["code_module", "code_presentation"]).cumcount() + 1
    )

    sa_missing_score_count = int(student_assess["score"].isna().sum())
    sa_active = student_assess.merge(
        assessments_clean[
            [
                "id_assessment",
                "code_module",
                "code_presentation",
                "assessment_type",
                "due_day",
                "weight",
                "assessment_seq",
                "raw_date_missing",
            ]
        ],
        on="id_assessment",
        how="inner",
    ).merge(active_keys, on=["code_module", "code_presentation", "id_student"], how="inner")
    sa_prestart_rows_removed = int(len(student_assess) - len(sa_active))

    # --- 5. Engineer learner-level engagement & assessment features ---
    print("Engineering learner-level VLE and assessment features...")
    vle_agg = (
        student_vle_active
        .groupby(["code_module", "code_presentation", "id_student"], as_index=False)
        .agg(
            total_clicks=("sum_click", "sum"),
            active_days=("date", "nunique"),
            active_weeks=("week", "nunique"),
            unique_sites_visited=("id_site", "nunique"),
            first_click_day=("date", "min"),
            last_click_day=("date", "max"),
        )
    )
    vle_w0_4 = (
        student_vle_active[student_vle_active["date"].between(0, 28)]
        .groupby(["code_module", "code_presentation", "id_student"], as_index=False)
        .agg(
            clicks_w0_4=("sum_click", "sum"),
            active_days_w0_4=("date", "nunique"),
        )
    )
    sa_agg = (
        sa_active
        .groupby(["code_module", "code_presentation", "id_student"], as_index=False)
        .agg(
            assessments_submitted=("id_assessment", "count"),
            mean_score=("score", "mean"),
            banked_assessments=("is_banked", "sum"),
            first_submit_day=("date_submitted", "min"),
            last_submit_day=("date_submitted", "max"),
        )
    )

    learners = (
        learners
        .merge(vle_agg, on=["code_module", "code_presentation", "id_student"], how="left")
        .merge(vle_w0_4, on=["code_module", "code_presentation", "id_student"], how="left")
        .merge(sa_agg, on=["code_module", "code_presentation", "id_student"], how="left")
    )

    zero_fill_cols = [
        "total_clicks",
        "active_days",
        "active_weeks",
        "unique_sites_visited",
        "clicks_w0_4",
        "active_days_w0_4",
        "assessments_submitted",
        "banked_assessments",
    ]
    for col in zero_fill_cols:
        learners[col] = learners[col].fillna(0).astype(int)

    learners["last_active_week"] = np.floor(learners["last_click_day"] / 7.0)
    learners["unreg_week"] = np.floor(learners["date_unregistration"] / 7.0)
    learners["zero_vle_flag"] = learners["total_clicks"] == 0
    learners["learner_group"] = assign_learner_group(learners)

    # Early-activity bucket for Chart 4
    learners["w0_4_click_band"] = pd.cut(
        learners["clicks_w0_4"],
        bins=[-1, 0, 50, 150, 300, 600, 1_000_000],
        labels=["0 clicks", "1-50", "51-150", "151-300", "301-600", "600+"],
    ).astype(str)

    # --- 6. Build aggregated tables for fast Streamlit rendering ---
    print("Building aggregated tables for dashboard charts...")
    cohort_group_map = learners[["code_module", "code_presentation", "id_student", "learner_group"]]

    # 6a. Weekly engagement trajectory (Weeks -4 to 39)
    vle_with_group = student_vle_active.merge(
        cohort_group_map, on=["code_module", "code_presentation", "id_student"], how="inner"
    )
    weekly_active = (
        vle_with_group
        .groupby(["code_module", "code_presentation", "learner_group", "week"], as_index=False)
        .agg(
            active_learners=("id_student", "nunique"),
            total_clicks=("sum_click", "sum"),
        )
    )
    cohort_sizes = (
        learners
        .groupby(["code_module", "code_presentation", "learner_group"], as_index=False)
        .agg(cohort_learners=("id_student", "count"))
    )
    weekly_engagement = weekly_active.merge(
        cohort_sizes, on=["code_module", "code_presentation", "learner_group"], how="left"
    )
    weekly_engagement["active_pct"] = (
        weekly_engagement["active_learners"] / weekly_engagement["cohort_learners"] * 100
    ).round(2)

    # 6b. Activity-type summary
    activity_type_summary = (
        vle_with_group
        .groupby(["code_module", "code_presentation", "learner_group", "activity_type"], as_index=False)
        .agg(
            total_clicks=("sum_click", "sum"),
            unique_learners=("id_student", "nunique"),
        )
        .merge(cohort_sizes, on=["code_module", "code_presentation", "learner_group"], how="left")
    )
    activity_type_summary["clicks_per_cohort_learner"] = (
        activity_type_summary["total_clicks"] / activity_type_summary["cohort_learners"]
    ).round(2)

    # 6c. Assessment milestone drop-off
    sa_with_group = sa_active.merge(
        cohort_group_map, on=["code_module", "code_presentation", "id_student"], how="inner"
    )
    sa_milestone = (
        sa_with_group
        .groupby(
            [
                "code_module",
                "code_presentation",
                "id_assessment",
                "assessment_type",
                "due_day",
                "weight",
                "assessment_seq",
                "learner_group",
            ],
            as_index=False,
        )
        .agg(
            submissions=("id_student", "nunique"),
            mean_score=("score", "mean"),
        )
    )
    # Cross-join assessments with learner groups so 0-submission milestones appear cleanly
    groups_df = pd.DataFrame({"learner_group": ["Completed", "Engaged", "At-Risk"]})
    assess_grid = assessments_clean[
        ["code_module", "code_presentation", "id_assessment", "assessment_type", "due_day", "weight", "assessment_seq"]
    ].merge(groups_df, how="cross")
    assessment_dropoff = (
        assess_grid
        .merge(
            sa_milestone,
            on=[
                "code_module",
                "code_presentation",
                "id_assessment",
                "assessment_type",
                "due_day",
                "weight",
                "assessment_seq",
                "learner_group",
            ],
            how="left",
        )
        .merge(cohort_sizes, on=["code_module", "code_presentation", "learner_group"], how="left")
    )
    assessment_dropoff["submissions"] = assessment_dropoff["submissions"].fillna(0).astype(int)
    assessment_dropoff["cohort_learners"] = assessment_dropoff["cohort_learners"].fillna(0).astype(int)
    assessment_dropoff["submission_rate_pct"] = np.where(
        assessment_dropoff["cohort_learners"] > 0,
        (assessment_dropoff["submissions"] / assessment_dropoff["cohort_learners"] * 100).round(2),
        0.0,
    )

    # --- 7. Save processed artifacts ---
    learners.to_parquet(processed_dir / "learners_clean.parquet", index=False)
    weekly_engagement.to_parquet(processed_dir / "weekly_engagement.parquet", index=False)
    activity_type_summary.to_parquet(processed_dir / "activity_type_summary.parquet", index=False)
    assessment_dropoff.to_parquet(processed_dir / "assessment_dropoff.parquet", index=False)
    assessments_clean.to_parquet(processed_dir / "assessments_clean.parquet", index=False)

    # --- 8. Build Numbers Check & Validation Report ---
    group_counts = {str(k): int(v) for k, v in learners["learner_group"].value_counts().items()}
    result_counts = {str(k): int(v) for k, v in learners["final_result"].value_counts().items()}

    validation_report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_row_counts": raw_counts,
        "cleaned_row_counts": {
            "learners_raw_merged": int(len(learners_all)),
            "learners_pre_start_removed": int(len(pre_start_removed)),
            "learners_active_clean": int(len(learners)),
            "studentVle_raw": raw_counts["studentVle.csv"],
            "studentVle_exact_dupes_removed": vle_exact_dupes,
            "studentVle_deduplicated": int(len(student_vle_dedup)),
            "studentVle_pre_start_removed": vle_prestart_rows_removed,
            "studentVle_active_clean": int(len(student_vle_active)),
            "studentAssessment_raw": raw_counts["studentAssessment.csv"],
            "studentAssessment_pre_start_removed": sa_prestart_rows_removed,
            "studentAssessment_active_clean": int(len(sa_active)),
            "weekly_engagement_rows": int(len(weekly_engagement)),
            "activity_type_summary_rows": int(len(activity_type_summary)),
            "assessment_dropoff_rows": int(len(assessment_dropoff)),
        },
        "missing_values_raw": missing_before,
        "missing_value_treatments": {
            "studentInfo.imd_band": {
                "missing_count": imd_missing_count,
                "treatment": "Imputed '?' / NaN as 'Unknown' to retain all learners without dropping demographic rows.",
            },
            "studentRegistration.date_registration": {
                "missing_count": reg_date_missing_count,
                "treatment": "Retained rows; flagged missing_date_registration=True and left date_registration as NaN.",
            },
            "studentRegistration.date_unregistration": {
                "missing_count": int(student_reg["date_unregistration"].isna().sum()),
                "treatment": "Expected NaN for learners who never formally withdrew (Distinction, Pass, Fail, or informal drop).",
            },
            "studentAssessment.score": {
                "missing_count": sa_missing_score_count,
                "treatment": "Retained submission record for submission counts; left score as NaN so mean_score ignores ungraded entries.",
            },
            "assessments.date": {
                "missing_count": int(assessments["date"].isna().sum()),
                "treatment": "All 11 missing dates are final Exams; imputed due_day with module_presentation_length and flagged raw_date_missing=True.",
            },
            "vle.week_from_and_week_to": {
                "missing_count": int(vle["week_from"].isna().sum()),
                "treatment": "Left as-is in raw metadata; dashboard uses actual studentVle.date timestamps rather than planned week_from/week_to.",
            },
        },
        "removed_rows_log": [
            {
                "table": "studentVle.csv",
                "rows_removed": vle_exact_dupes,
                "reason": "Exact duplicate rows across all 6 columns (known OULAD export artifact).",
            },
            {
                "table": "studentInfo + studentRegistration",
                "rows_removed": int(len(pre_start_removed)),
                "reason": f"Pre-start unregistrations (date_unregistration <= 0): withdrew before Day 0 course start ({pre_start_breakdown}).",
            },
            {
                "table": "studentVle.csv (deduped)",
                "rows_removed": vle_prestart_rows_removed,
                "reason": "Pre-course VLE clicks belonging exclusively to the 3,097 removed pre-start unregistrations.",
            },
            {
                "table": "studentAssessment.csv",
                "rows_removed": sa_prestart_rows_removed,
                "reason": "Assessment rows belonging to the removed pre-start unregistrations (e.g., banked credits).",
            },
        ],
        "integrity_checks": integrity_checks,
        "learner_group_rules": {
            "Completed": "final_result in {'Pass', 'Distinction'}",
            "Engaged": (
                f"Not Completed AND active_days >= {ENGAGED_MIN_ACTIVE_DAYS} "
                f"AND assessments_submitted >= {ENGAGED_MIN_ASSESSMENTS} "
                f"AND total_clicks >= {ENGAGED_MIN_CLICKS}"
            ),
            "At-Risk": (
                f"Not Completed AND (active_days < {ENGAGED_MIN_ACTIVE_DAYS} "
                f"OR assessments_submitted < {ENGAGED_MIN_ASSESSMENTS} "
                f"OR total_clicks < {ENGAGED_MIN_CLICKS})"
            ),
        },
        "learner_group_counts": group_counts,
        "final_result_counts_active": result_counts,
        "assumptions": [
            "Pre-start unregistrations (date_unregistration <= 0, n=3,097) are excluded from the active-course cohort so drop-off metrics measure learners who actually entered Day 0+ of a module.",
            "Exact duplicate rows in studentVle.csv (n=787,170) are removed; distinct rows sharing (student, site, date) with different click counts are preserved.",
            "Courses use OULAD relative days where Day 0 is official module start; negative days represent pre-start orientation access.",
            "Week index is computed as floor(day / 7); Days 0-28 represent Weeks 0-4 (first 4 active weeks).",
            "Engaged non-completers represent active learners who persisted through 15+ days, 150+ clicks, and 2+ assessments yet failed or withdrew later.",
        ],
    }

    with open(processed_dir / "validation_report.json", "w", encoding="utf-8") as f:
        json.dump(validation_report, f, indent=2)

    print("\nPipeline complete!")
    print(f"  Active clean learners: {len(learners):,}")
    print(f"  Learner groups: {group_counts}")
    return validation_report


if __name__ == "__main__":
    build_all()
