"""Automated tests for data pipeline, learner grouping, chart builders, and Streamlit UI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from build_dataset import (  # noqa: E402
    ENGAGED_MIN_ACTIVE_DAYS,
    ENGAGED_MIN_ASSESSMENTS,
    ENGAGED_MIN_CLICKS,
    assign_learner_group,
)
from charts import (  # noqa: E402
    chart_1_group_and_outcome_breakdown,
    chart_2_weekly_engagement_trajectory,
    chart_3_dropoff_timing_gap,
    chart_4_early_activity_vs_completion,
    chart_5_course_and_term_dropoff,
    chart_6_assessment_milestone_dropoff,
    chart_7_vle_activity_profile,
    chart_8_demographic_and_prior_attempts_risk,
)


def test_raw_and_processed_files_exist() -> None:
    raw_expected = [
        "assessments.csv",
        "courses.csv",
        "studentAssessment.csv",
        "studentInfo.csv",
        "studentRegistration.csv",
        "studentVle.csv",
        "vle.csv",
    ]
    for fname in raw_expected:
        fpath = RAW_DIR / fname
        assert fpath.exists() and fpath.stat().st_size > 0, f"Missing raw file: {fpath}"

    processed_expected = [
        "learners_clean.parquet",
        "weekly_engagement.parquet",
        "activity_type_summary.parquet",
        "assessment_dropoff.parquet",
        "assessments_clean.parquet",
        "validation_report.json",
    ]
    for fname in processed_expected:
        fpath = PROCESSED_DIR / fname
        assert fpath.exists() and fpath.stat().st_size > 0, f"Missing processed file: {fpath}"


def test_validation_report_and_reconciliation() -> None:
    with open(PROCESSED_DIR / "validation_report.json", "r", encoding="utf-8") as f:
        report = json.load(f)

    raw_c = report["raw_row_counts"]
    clean_c = report["cleaned_row_counts"]

    assert clean_c["learners_raw_merged"] == raw_c["studentInfo.csv"] == raw_c["studentRegistration.csv"]
    assert clean_c["learners_raw_merged"] - clean_c["learners_pre_start_removed"] == clean_c["learners_active_clean"]
    assert clean_c["studentVle_raw"] - clean_c["studentVle_exact_dupes_removed"] == clean_c["studentVle_deduplicated"]
    assert clean_c["studentVle_deduplicated"] - clean_c["studentVle_pre_start_removed"] == clean_c["studentVle_active_clean"]

    for check_name, violations in report["integrity_checks"].items():
        assert violations == 0, f"Integrity check failed: {check_name}={violations}"

    assert sum(report["learner_group_counts"].values()) == clean_c["learners_active_clean"]


def test_cleaned_learners_invariants_and_group_rules() -> None:
    learners = pd.read_parquet(PROCESSED_DIR / "learners_clean.parquet")
    assert len(learners) == 29_496
    assert learners["imd_band"].isna().sum() == 0
    assert (learners["date_unregistration"].dropna() > 0).all()
    assert set(learners["learner_group"].unique()) == {"Completed", "Engaged", "At-Risk"}

    # Verify group assignment matches documented rule deterministically
    recomputed = assign_learner_group(learners)
    assert (recomputed == learners["learner_group"]).all()

    engaged = learners[learners["learner_group"] == "Engaged"]
    assert (engaged["active_days"] >= ENGAGED_MIN_ACTIVE_DAYS).all()
    assert (engaged["assessments_submitted"] >= ENGAGED_MIN_ASSESSMENTS).all()
    assert (engaged["total_clicks"] >= ENGAGED_MIN_CLICKS).all()
    assert (~engaged["final_result"].isin(["Pass", "Distinction"])).all()


@pytest.mark.parametrize(
    "course_filter,group_filter",
    [
        (None, None),
        (["CCC"], ["Completed", "Engaged", "At-Risk"]),
        (["AAA", "BBB"], ["Completed"]),
        (["DDD"], ["At-Risk"]),
        ([], []),
    ],
)
def test_all_eight_charts_handle_slices(course_filter: list[str] | None, group_filter: list[str] | None) -> None:
    learners = pd.read_parquet(PROCESSED_DIR / "learners_clean.parquet")
    weekly = pd.read_parquet(PROCESSED_DIR / "weekly_engagement.parquet")
    activity = pd.read_parquet(PROCESSED_DIR / "activity_type_summary.parquet")
    assess = pd.read_parquet(PROCESSED_DIR / "assessment_dropoff.parquet")

    if course_filter is not None:
        learners = learners[learners["code_module"].isin(course_filter)]
        weekly = weekly[weekly["code_module"].isin(course_filter)]
        activity = activity[activity["code_module"].isin(course_filter)]
        assess = assess[assess["code_module"].isin(course_filter)]
    if group_filter is not None:
        learners = learners[learners["learner_group"].isin(group_filter)]
        weekly = weekly[weekly["learner_group"].isin(group_filter)]
        activity = activity[activity["learner_group"].isin(group_filter)]
        assess = assess[assess["learner_group"].isin(group_filter)]

    results = [
        chart_1_group_and_outcome_breakdown(learners),
        chart_2_weekly_engagement_trajectory(weekly, learners),
        chart_3_dropoff_timing_gap(learners),
        chart_4_early_activity_vs_completion(learners),
        chart_5_course_and_term_dropoff(learners),
        chart_6_assessment_milestone_dropoff(assess, learners),
        chart_7_vle_activity_profile(activity, learners),
        chart_8_demographic_and_prior_attempts_risk(learners),
    ]
    for fig, takeaway in results:
        assert isinstance(fig, go.Figure)
        assert isinstance(takeaway, str) and len(takeaway.strip()) > 10


def test_streamlit_app_all_pages_and_filters() -> None:
    at = AppTest.from_file(str(SRC_DIR / "app.py"), default_timeout=30)
    at.run()
    assert not at.exception, f"Initial Overview page raised: {at.exception}"
    assert any("Where Do Learners Drop Off?" in t.value for t in at.title)
    assert len(at.metric) == 5

    # Navigate through every page and verify zero exceptions
    for page_name in [
        "Course, Assessments & Activity",
        "What-If Simulator",
        "Numbers Check",
        "One-Page Memo",
    ]:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception, f"Page '{page_name}' raised: {at.exception}"

    # Verify interactive filter slicing on Overview page
    at.sidebar.radio[0].set_value("Overview & Drop-Off Funnel").run()
    at.sidebar.multiselect[0].set_value(["CCC", "DDD"]).run()
    at.sidebar.radio[1].set_value("Feb (B)").run()
    assert not at.exception, f"Filtered run raised: {at.exception}"
