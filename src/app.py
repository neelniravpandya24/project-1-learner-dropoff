"""Interactive Streamlit dashboard for Project 1: Where do learners drop off? (OULAD)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from charts import (
    GROUP_COLORS,
    GROUP_ORDER,
    chart_1_group_and_outcome_breakdown,
    chart_2_weekly_engagement_trajectory,
    chart_3_dropoff_timing_gap,
    chart_4_early_activity_vs_completion,
    chart_5_course_and_term_dropoff,
    chart_6_assessment_milestone_dropoff,
    chart_7_vle_activity_profile,
    chart_8_demographic_and_prior_attempts_risk,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MEMO_PATH = PROJECT_ROOT / "docs" / "one_page_memo.md"

st.set_page_config(
    page_title="Where Do Learners Drop Off? | OULAD Analytics",
    page_icon="📉",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner="Loading processed OULAD analytics tables...")
def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    learners = pd.read_parquet(PROCESSED_DIR / "learners_clean.parquet")
    weekly = pd.read_parquet(PROCESSED_DIR / "weekly_engagement.parquet")
    activity = pd.read_parquet(PROCESSED_DIR / "activity_type_summary.parquet")
    assess = pd.read_parquet(PROCESSED_DIR / "assessment_dropoff.parquet")
    with open(PROCESSED_DIR / "validation_report.json", "r", encoding="utf-8") as f:
        report = json.load(f)
    return learners, weekly, activity, assess, report


def _render_chart_with_takeaway(fig: Any, takeaway: str) -> None:
    st.plotly_chart(fig, width="stretch")
    st.info(f"**Takeaway:** {takeaway}")


def _filter_data(
    learners: pd.DataFrame,
    weekly: pd.DataFrame,
    activity: pd.DataFrame,
    assess: pd.DataFrame,
    selected_courses: list[str],
    selected_terms: list[str],
    selected_groups: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    f_learners = learners[
        learners["code_module"].isin(selected_courses)
        & learners["code_presentation"].isin(selected_terms)
        & learners["learner_group"].isin(selected_groups)
    ].copy()
    f_weekly = weekly[
        weekly["code_module"].isin(selected_courses)
        & weekly["code_presentation"].isin(selected_terms)
        & weekly["learner_group"].isin(selected_groups)
    ].copy()
    f_activity = activity[
        activity["code_module"].isin(selected_courses)
        & activity["code_presentation"].isin(selected_terms)
        & activity["learner_group"].isin(selected_groups)
    ].copy()
    f_assess = assess[
        assess["code_module"].isin(selected_courses)
        & assess["code_presentation"].isin(selected_terms)
        & assess["learner_group"].isin(selected_groups)
    ].copy()
    return f_learners, f_weekly, f_activity, f_assess


def render_overview_page(f_learners: pd.DataFrame, f_weekly: pd.DataFrame) -> None:
    st.subheader("Executive Overview & Drop-Off Funnel")

    total = len(f_learners)
    completed = int((f_learners["learner_group"] == "Completed").sum())
    engaged = int((f_learners["learner_group"] == "Engaged").sum())
    at_risk = int((f_learners["learner_group"] == "At-Risk").sum())
    non_comp = f_learners[f_learners["learner_group"] != "Completed"]
    med_last_wk = non_comp["last_active_week"].median() if not non_comp.empty else np.nan

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Active Learners", f"{total:,}")
    c2.metric("Completed", f"{completed:,}", f"{(completed / total * 100):.1f}%" if total else "0.0%")
    c3.metric("Engaged (Non-Completers)", f"{engaged:,}", f"{(engaged / total * 100):.1f}%" if total else "0.0%")
    c4.metric("At-Risk (Early Drop-Off)", f"{at_risk:,}", f"{(at_risk / total * 100):.1f}%" if total else "0.0%")
    c5.metric(
        "Median Drop-Off Last Click",
        f"Week {med_last_wk:.0f}" if pd.notna(med_last_wk) else "N/A",
        help="Median last active VLE week among Engaged + At-Risk non-completing learners.",
    )

    st.divider()

    col_left, col_right = st.columns(2)
    with col_left:
        fig1, t1 = chart_1_group_and_outcome_breakdown(f_learners)
        _render_chart_with_takeaway(fig1, t1)
    with col_right:
        fig2, t2 = chart_2_weekly_engagement_trajectory(f_weekly, f_learners)
        _render_chart_with_takeaway(fig2, t2)

    col_left2, col_right2 = st.columns(2)
    with col_left2:
        fig3, t3 = chart_3_dropoff_timing_gap(f_learners)
        _render_chart_with_takeaway(fig3, t3)
    with col_right2:
        fig4, t4 = chart_4_early_activity_vs_completion(f_learners)
        _render_chart_with_takeaway(fig4, t4)


def render_deep_dive_page(
    f_learners: pd.DataFrame, f_activity: pd.DataFrame, f_assess: pd.DataFrame
) -> None:
    st.subheader("Course, Assessment & Activity Deep Dive")

    col_left, col_right = st.columns(2)
    with col_left:
        fig5, t5 = chart_5_course_and_term_dropoff(f_learners)
        _render_chart_with_takeaway(fig5, t5)
    with col_right:
        fig6, t6 = chart_6_assessment_milestone_dropoff(f_assess, f_learners)
        _render_chart_with_takeaway(fig6, t6)

    col_left2, col_right2 = st.columns(2)
    with col_left2:
        fig7, t7 = chart_7_vle_activity_profile(f_activity, f_learners)
        _render_chart_with_takeaway(fig7, t7)
    with col_right2:
        fig8, t8 = chart_8_demographic_and_prior_attempts_risk(f_learners)
        _render_chart_with_takeaway(fig8, t8)

    st.divider()
    st.markdown("#### Course × Term Performance Summary Table")
    if f_learners.empty:
        st.warning("No learners match the current filter selection.")
        return

    summary = (
        f_learners.groupby(["code_module", "code_presentation", "term_intake"], as_index=False)
        .agg(
            active_learners=("id_student", "count"),
            completed=("learner_group", lambda s: int((s == "Completed").sum())),
            engaged=("learner_group", lambda s: int((s == "Engaged").sum())),
            at_risk=("learner_group", lambda s: int((s == "At-Risk").sum())),
            median_clicks=("total_clicks", "median"),
            median_w0_4_clicks=("clicks_w0_4", "median"),
            median_assessments=("assessments_submitted", "median"),
        )
        .sort_values(["code_module", "code_presentation"])
    )
    summary["completed_pct"] = (summary["completed"] / summary["active_learners"] * 100).round(1)
    summary["at_risk_pct"] = (summary["at_risk"] / summary["active_learners"] * 100).round(1)
    st.dataframe(summary, width="stretch", hide_index=True)


def render_what_if_page(f_learners: pd.DataFrame) -> None:
    st.subheader("What-If Intervention & Threshold Simulator")
    st.caption(
        "Model projected completion lift from targeted retention interventions on the currently filtered cohort, "
        "or test how changing Engaged vs At-Risk classification thresholds alters segment sizing."
    )

    if f_learners.empty:
        st.warning("No learners match the current filter selection.")
        return

    tab_sim, tab_thresh = st.tabs(
        ["1. Intervention Retention Lift Simulator", "2. Engagement Threshold Sensitivity Explorer"]
    )

    with tab_sim:
        col_ctrl1, col_ctrl2, col_ctrl3 = st.columns(3)
        with col_ctrl1:
            at_risk_lift_pct = st.slider(
                "Weeks 1-4 Onboarding Rescue (% of At-Risk converted)",
                min_value=0,
                max_value=50,
                value=15,
                step=1,
                help="Share of At-Risk learners recovered through Week 1-4 nudge/onboarding outreach.",
            )
        with col_ctrl2:
            engaged_lift_pct = st.slider(
                "Mid-Course Assessment Support (% of Engaged converted)",
                min_value=0,
                max_value=60,
                value=25,
                step=1,
                help="Share of Engaged non-completers converted to Pass through assignment feedback/tutoring.",
            )
        with col_ctrl3:
            target_scope = st.radio(
                "Intervention Scope",
                options=["All Filtered Courses", "High-Attrition Courses Only (>50% non-completion)"],
                index=0,
            )

        sim_df = f_learners.copy()
        course_non_comp = sim_df.groupby("code_module")["learner_group"].transform(
            lambda s: (s != "Completed").mean()
        )
        eligible_course = (
            pd.Series(True, index=sim_df.index)
            if target_scope == "All Filtered Courses"
            else (course_non_comp > 0.50)
        )

        by_course = (
            sim_df.assign(eligible=eligible_course)
            .groupby("code_module", as_index=False)
            .agg(
                total=("id_student", "count"),
                base_completed=("learner_group", lambda s: int((s == "Completed").sum())),
                engaged=("learner_group", lambda s: int((s == "Engaged").sum())),
                at_risk=("learner_group", lambda s: int((s == "At-Risk").sum())),
                eligible=("eligible", "max"),
            )
        )
        by_course["rescued_at_risk"] = np.where(
            by_course["eligible"], np.round(by_course["at_risk"] * (at_risk_lift_pct / 100.0)), 0
        ).astype(int)
        by_course["rescued_engaged"] = np.where(
            by_course["eligible"], np.round(by_course["engaged"] * (engaged_lift_pct / 100.0)), 0
        ).astype(int)
        by_course["projected_completed"] = (
            by_course["base_completed"] + by_course["rescued_at_risk"] + by_course["rescued_engaged"]
        )
        by_course["baseline_rate"] = (by_course["base_completed"] / by_course["total"] * 100).round(1)
        by_course["projected_rate"] = (by_course["projected_completed"] / by_course["total"] * 100).round(1)

        total_n = int(by_course["total"].sum())
        base_comp_n = int(by_course["base_completed"].sum())
        proj_comp_n = int(by_course["projected_completed"].sum())
        saved_n = proj_comp_n - base_comp_n
        base_rate = base_comp_n / total_n * 100
        proj_rate = proj_comp_n / total_n * 100

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Baseline Completion", f"{base_rate:.1f}%", f"{base_comp_n:,} learners")
        m2.metric("Projected Completion", f"{proj_rate:.1f}%", f"+{proj_rate - base_rate:.1f} pp")
        m3.metric("Projected Learners Saved", f"+{saved_n:,}")
        m4.metric(
            "Rescued Breakdown",
            f"{int(by_course['rescued_engaged'].sum()):,} Engaged / {int(by_course['rescued_at_risk'].sum()):,} At-Risk",
        )

        melted = by_course.melt(
            id_vars=["code_module"],
            value_vars=["baseline_rate", "projected_rate"],
            var_name="Scenario",
            value_name="Completion Rate (%)",
        )
        melted["Scenario"] = melted["Scenario"].replace(
            {"baseline_rate": "Baseline", "projected_rate": "Projected (What-If)"}
        )
        fig_sim = px.bar(
            melted,
            x="code_module",
            y="Completion Rate (%)",
            color="Scenario",
            barmode="group",
            color_discrete_map={"Baseline": "#94A3B8", "Projected (What-If)": "#16A34A"},
            text=melted["Completion Rate (%)"].map(lambda v: f"{v:.1f}%"),
            title="Baseline vs Projected Completion Rate by Course",
        )
        fig_sim.update_traces(textposition="outside")
        fig_sim.update_yaxes(range=[0, 105])
        fig_sim.update_layout(template="plotly_white", height=420)
        st.plotly_chart(fig_sim, width="stretch")
        st.info(
            f"**What-If Takeaway:** Rescuing {engaged_lift_pct}% of Engaged non-completers and {at_risk_lift_pct}% of "
            f"At-Risk learners lifts completion from {base_rate:.1f}% to {proj_rate:.1f}% (+{saved_n:,} completions)."
        )

    with tab_thresh:
        st.markdown("Test alternative behavioral cutoffs separating **Engaged** vs **At-Risk** among non-completers:")
        tc1, tc2, tc3 = st.columns(3)
        with tc1:
            min_days = st.slider("Min Active Days (Baseline = 15)", 1, 60, 15, 1)
        with tc2:
            min_subs = st.slider("Min Assessments Submitted (Baseline = 2)", 0, 6, 2, 1)
        with tc3:
            min_clicks = st.slider("Min Total Clicks (Baseline = 150)", 10, 800, 150, 10)

        t_df = f_learners.copy()
        is_comp = t_df["final_result"].isin(["Pass", "Distinction"])
        is_eng = (
            ~is_comp
            & (t_df["active_days"] >= min_days)
            & (t_df["assessments_submitted"] >= min_subs)
            & (t_df["total_clicks"] >= min_clicks)
        )
        t_df["sim_group"] = np.where(is_comp, "Completed", np.where(is_eng, "Engaged", "At-Risk"))
        counts = t_df["sim_group"].value_counts().reindex(GROUP_ORDER, fill_value=0).reset_index()
        counts.columns = ["Group", "Learners"]
        counts["Share (%)"] = (counts["Learners"] / len(t_df) * 100).round(1)

        col_t1, col_t2 = st.columns([1, 2])
        with col_t1:
            st.dataframe(counts, width="stretch", hide_index=True)
        with col_t2:
            fig_th = px.bar(
                counts,
                x="Group",
                y="Learners",
                color="Group",
                color_discrete_map=GROUP_COLORS,
                text=counts.apply(lambda r: f"{r['Learners']:,} ({r['Share (%)']:.1f}%)", axis=1),
                title="Simulated Group Sizes Under Custom Thresholds",
            )
            fig_th.update_traces(textposition="outside")
            fig_th.update_layout(template="plotly_white", showlegend=False, height=340)
            st.plotly_chart(fig_th, width="stretch")


def render_numbers_check_page(report: dict[str, Any], learners: pd.DataFrame) -> None:
    st.subheader("Numbers Check & Data Validation Audit")
    st.caption(f"Pipeline validation snapshot generated at: `{report['generated_at_utc']}`")

    # 1. Row counts comparison
    st.markdown("#### 1. Raw vs Cleaned Row Counts")
    raw_c = report["raw_row_counts"]
    clean_c = report["cleaned_row_counts"]
    row_audit = pd.DataFrame(
        [
            {
                "Dataset / Artifact": "courses.csv",
                "Raw Rows": raw_c["courses.csv"],
                "Cleaned Rows": raw_c["courses.csv"],
                "Delta": 0,
                "Notes": "22 module-presentations (7 modules, 4 presentations)",
            },
            {
                "Dataset / Artifact": "assessments.csv",
                "Raw Rows": raw_c["assessments.csv"],
                "Cleaned Rows": raw_c["assessments.csv"],
                "Delta": 0,
                "Notes": "11 Exam rows had null due date -> imputed with presentation length",
            },
            {
                "Dataset / Artifact": "vle.csv",
                "Raw Rows": raw_c["vle.csv"],
                "Cleaned Rows": raw_c["vle.csv"],
                "Delta": 0,
                "Notes": "Metadata table; activity_type has 0 nulls",
            },
            {
                "Dataset / Artifact": "studentInfo + studentRegistration",
                "Raw Rows": clean_c["learners_raw_merged"],
                "Cleaned Rows": clean_c["learners_active_clean"],
                "Delta": clean_c["learners_active_clean"] - clean_c["learners_raw_merged"],
                "Notes": "Removed 3,097 pre-start unregistrations (date_unregistration <= 0)",
            },
            {
                "Dataset / Artifact": "studentAssessment.csv",
                "Raw Rows": raw_c["studentAssessment.csv"],
                "Cleaned Rows": clean_c["studentAssessment_active_clean"],
                "Delta": clean_c["studentAssessment_active_clean"] - raw_c["studentAssessment.csv"],
                "Notes": "Removed 59 rows belonging to pre-start unregistrations",
            },
            {
                "Dataset / Artifact": "studentVle.csv",
                "Raw Rows": raw_c["studentVle.csv"],
                "Cleaned Rows": clean_c["studentVle_active_clean"],
                "Delta": clean_c["studentVle_active_clean"] - raw_c["studentVle.csv"],
                "Notes": "Removed 787,170 exact duplicates + 16,933 pre-start rows",
            },
        ]
    )
    st.dataframe(row_audit, width="stretch", hide_index=True)

    # 2. Removed rows log
    st.markdown("#### 2. Removed Rows Log")
    removed_df = pd.DataFrame(report["removed_rows_log"])
    removed_df.columns = ["Table", "Rows Removed", "Reason"]
    st.dataframe(removed_df, width="stretch", hide_index=True)

    # 3. Missing values audit
    st.markdown("#### 3. Missing Values Audit & Treatment")
    mv_rows = []
    for table_name, cols in report["missing_values_raw"].items():
        for col_name, stats in cols.items():
            if stats["null_count"] > 0:
                mv_rows.append(
                    {
                        "Raw Table": table_name,
                        "Column": col_name,
                        "Raw Nulls": stats["null_count"],
                        "Raw Null %": f"{stats['null_pct']:.2f}%",
                        "Dtype": stats["dtype"],
                    }
                )
    mv_df = pd.DataFrame(mv_rows)
    treatments_df = pd.DataFrame(
        [
            {"Field / Scope": k, "Missing Count": v["missing_count"], "Cleaning Treatment": v["treatment"]}
            for k, v in report["missing_value_treatments"].items()
        ]
    )
    col_mv1, col_mv2 = st.columns(2)
    with col_mv1:
        st.dataframe(mv_df, width="stretch", hide_index=True)
    with col_mv2:
        st.dataframe(treatments_df, width="stretch", hide_index=True)

    # 4. Integrity checks
    st.markdown("#### 4. Automated Referential & Sanity Checks")
    checks_df = pd.DataFrame(
        [
            {
                "Validation Check": k.replace("_", " ").title(),
                "Violations Found": v,
                "Status": "PASS" if v == 0 else "WARNING",
            }
            for k, v in report["integrity_checks"].items()
        ]
    )
    st.dataframe(checks_df, width="stretch", hide_index=True)

    # 5. Learner group verification cross-tab
    st.markdown("#### 5. Learner Group Classification Verification (Full Active Cohort)")
    col_g1, col_g2 = st.columns(2)
    with col_g1:
        rules_df = pd.DataFrame(
            [{"Learner Group": k, "Rule": v, "Count": report["learner_group_counts"].get(k, 0)} for k, v in report["learner_group_rules"].items()]
        )
        rules_df["Share (%)"] = (rules_df["Count"] / len(learners) * 100).round(2)
        st.dataframe(rules_df, width="stretch", hide_index=True)
    with col_g2:
        ct = pd.crosstab(learners["learner_group"], learners["final_result"], margins=True)
        st.dataframe(ct, width="stretch")

    # 6. Assumptions
    st.markdown("#### 6. Documented Analytical Assumptions")
    for idx, assumption in enumerate(report["assumptions"], start=1):
        st.markdown(f"{idx}. {assumption}")


def render_memo_page() -> None:
    st.subheader("One-Page Executive Memo & Recommendations")
    if MEMO_PATH.exists():
        st.markdown(MEMO_PATH.read_text(encoding="utf-8"))
    else:
        st.warning(f"Memo file not found at `{MEMO_PATH}`.")


def main() -> None:
    if not (PROCESSED_DIR / "learners_clean.parquet").exists():
        st.error(
            "Processed data files were not found in `data/processed/`. "
            "Run `python src/download_data.py` and `python src/build_dataset.py` first."
        )
        st.stop()

    learners, weekly, activity, assess, report = load_data()

    st.title("Where Do Learners Drop Off?")
    st.caption(
        "Open University Learning Analytics Dataset (OULAD) | 29,496 active-course enrolments across 7 courses & 4 terms"
    )

    with st.sidebar:
        st.header("Navigation")
        page = st.radio(
            "Select View",
            options=[
                "Overview & Drop-Off Funnel",
                "Course, Assessments & Activity",
                "What-If Simulator",
                "Numbers Check",
                "One-Page Memo",
            ],
            index=0,
        )

        st.divider()
        st.header("Cohort Filters")
        all_courses = sorted(learners["code_module"].unique().tolist())
        selected_courses = st.multiselect("Course (Module)", options=all_courses, default=all_courses)

        intake_choice = st.radio("Intake Term Type", options=["All", "Feb (B)", "Oct (J)"], horizontal=True)
        term_series = (
            learners.loc[learners["term_intake"].eq(intake_choice), "code_presentation"]
            if intake_choice != "All"
            else learners["code_presentation"]
        )
        avail_terms = sorted(term_series.unique().tolist())
        selected_terms = st.multiselect("Term (Presentation)", options=avail_terms, default=avail_terms)
        selected_groups = st.multiselect("Learner Group", options=GROUP_ORDER, default=GROUP_ORDER)

        with st.expander("Learner Group Rules", expanded=False):
            st.markdown(
                "- **Completed:** `Pass` or `Distinction`.\n"
                "- **Engaged:** Non-completer with `>=15` active days, `>=2` assessments submitted, and `>=150` clicks.\n"
                "- **At-Risk:** Non-completer below one or more Engaged thresholds."
            )

    if not selected_courses or not selected_terms or not selected_groups:
        st.warning("Select at least one Course, Term, and Learner Group in the sidebar.")
        st.stop()

    f_learners, f_weekly, f_activity, f_assess = _filter_data(
        learners, weekly, activity, assess, selected_courses, selected_terms, selected_groups
    )

    if page == "Overview & Drop-Off Funnel":
        render_overview_page(f_learners, f_weekly)
    elif page == "Course, Assessments & Activity":
        render_deep_dive_page(f_learners, f_activity, f_assess)
    elif page == "What-If Simulator":
        render_what_if_page(f_learners)
    elif page == "Numbers Check":
        render_numbers_check_page(report, learners)
    elif page == "One-Page Memo":
        render_memo_page()


if __name__ == "__main__":
    main()
