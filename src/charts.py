"""Reusable Plotly chart builders and dynamic takeaways for the OULAD Drop-Off Dashboard."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

GROUP_ORDER = ["Completed", "Engaged", "At-Risk"]
GROUP_COLORS = {
    "Completed": "#16A34A",  # emerald green
    "Engaged": "#F59E0B",    # amber
    "At-Risk": "#DC2626",    # crimson red
}
RESULT_COLORS = {
    "Distinction": "#15803D",
    "Pass": "#22C55E",
    "Fail": "#F97316",
    "Withdrawn": "#DC2626",
}
W0_4_BAND_ORDER = ["0 clicks", "1-50", "51-150", "151-300", "301-600", "600+"]


def _base_layout(fig: go.Figure, title: str, height: int = 410) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=16)),
        height=height,
        margin=dict(l=40, r=25, t=55, b=45),
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    return fig


def _empty_figure(title: str, message: str = "No records match the current filter selection.") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=14, color="#64748B"),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base_layout(fig, title)


def chart_1_group_and_outcome_breakdown(learners: pd.DataFrame) -> tuple[go.Figure, str]:
    """Chart 1: Learner-group distribution decomposed by official OULAD final_result."""
    if learners.empty:
        return _empty_figure("1. Learner Segment & Final Outcome Breakdown"), "No learners match the active filters."

    counts = (
        learners.groupby(["learner_group", "final_result"], as_index=False)
        .agg(learners=("id_student", "count"))
    )
    total = int(counts["learners"].sum())
    counts["pct"] = (counts["learners"] / total * 100).round(1)

    fig = px.bar(
        counts,
        x="learners",
        y="learner_group",
        color="final_result",
        orientation="h",
        category_orders={
            "learner_group": GROUP_ORDER,
            "final_result": ["Distinction", "Pass", "Fail", "Withdrawn"],
        },
        color_discrete_map=RESULT_COLORS,
        text=counts.apply(lambda r: f"{r['learners']:,} ({r['pct']:.1f}%)", axis=1),
        labels={"learners": "Active Enrolments", "learner_group": "Learner Group", "final_result": "Final Result"},
    )
    fig.update_traces(textposition="inside", insidetextanchor="middle")
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(GROUP_ORDER)))
    _base_layout(fig, "1. Learner Segment & Official Outcome Breakdown")

    grp = learners["learner_group"].value_counts()
    comp_pct = grp.get("Completed", 0) / total * 100
    eng_pct = grp.get("Engaged", 0) / total * 100
    risk_pct = grp.get("At-Risk", 0) / total * 100
    takeaway = (
        f"Of {total:,} filtered active enrolments, {comp_pct:.1f}% Completed, "
        f"{eng_pct:.1f}% were Engaged non-completers (sustained activity yet Fail/Withdrawn), "
        f"and {risk_pct:.1f}% were At-Risk early drop-offs."
    )
    return fig, takeaway


def chart_2_weekly_engagement_trajectory(
    weekly_df: pd.DataFrame, learners: pd.DataFrame
) -> tuple[go.Figure, str]:
    """Chart 2: Weekly % of learners active in VLE across Weeks -3 to 38 by group."""
    if weekly_df.empty or learners.empty:
        return _empty_figure("2. Weekly VLE Activity Trajectory (% Active Learners)"), "No weekly VLE data matches the active filters."

    # Recompute cohort denominator cleanly for the active filter slice
    cohort_by_group = (
        learners.groupby("learner_group", as_index=False)
        .agg(cohort_learners=("id_student", "count"))
    )
    # Note: active_learners is additive across disjoint (code_module, code_presentation, learner_group) slices
    # because each id_student+module+presentation belongs to exactly one learner_group.
    wk = (
        weekly_df[weekly_df["week"].between(-3, 38)]
        .groupby(["learner_group", "week"], as_index=False)
        .agg(active_learners=("active_learners", "sum"), total_clicks=("total_clicks", "sum"))
        .merge(cohort_by_group, on="learner_group", how="inner")
    )
    if wk.empty:
        return _empty_figure("2. Weekly VLE Activity Trajectory (% Active Learners)"), "No weekly VLE points in Weeks -3 to 38."

    wk["active_pct"] = (wk["active_learners"] / wk["cohort_learners"] * 100).round(2)

    fig = px.line(
        wk,
        x="week",
        y="active_pct",
        color="learner_group",
        category_orders={"learner_group": GROUP_ORDER},
        color_discrete_map=GROUP_COLORS,
        markers=False,
        labels={"week": "Course Week (0 = Official Start)", "active_pct": "Active Learners (%)", "learner_group": "Learner Group"},
    )
    fig.add_vrect(x0=0, x1=4, fillcolor="#FEE2E2", opacity=0.35, line_width=0, annotation_text="Weeks 0-4 Cliff", annotation_position="top left")
    fig.update_traces(line=dict(width=2.6))
    _base_layout(fig, "2. Weekly VLE Engagement Trajectory (% Active per Week)")

    med_weeks = learners.groupby("learner_group")["last_active_week"].median()
    parts = [f"{g}: Week {med_weeks[g]:.0f}" for g in GROUP_ORDER if g in med_weeks.index and pd.notna(med_weeks[g])]
    takeaway = (
        "Activity separates sharply after Day 0: median last active week is "
        + (", ".join(parts) if parts else "N/A")
        + ". At-Risk attrition happens during onboarding (Weeks 0-4), whereas Engaged non-completers drift mid-term."
    )
    return fig, takeaway


def chart_3_dropoff_timing_gap(learners: pd.DataFrame) -> tuple[go.Figure, str]:
    """Chart 3: Last Active VLE Week vs Formal Unregistration Week for non-completers."""
    non_comp = learners[learners["learner_group"] != "Completed"].copy()
    if non_comp.empty:
        return (
            _empty_figure("3. Silent Drop-Off vs Formal Unregistration Timing", "Select Engaged or At-Risk learners to view drop-off timing."),
            "Filter includes only Completed learners; select Engaged or At-Risk to inspect drop-off timing.",
        )

    last_wk = non_comp["last_active_week"].dropna()
    last_wk = last_wk[last_wk.between(-2, 38)]
    unreg_wk = non_comp["unreg_week"].dropna()
    unreg_wk = unreg_wk[unreg_wk.between(0, 38)]

    fig = go.Figure()
    if not last_wk.empty:
        fig.add_trace(
            go.Histogram(
                x=last_wk,
                name="Last Active VLE Week",
                marker_color="#F97316",
                opacity=0.65,
                xbins=dict(start=-2, end=39, size=1),
            )
        )
    if not unreg_wk.empty:
        fig.add_trace(
            go.Histogram(
                x=unreg_wk,
                name="Formal Unregistration Week",
                marker_color="#6366F1",
                opacity=0.60,
                xbins=dict(start=-2, end=39, size=1),
            )
        )
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(title_text="Course Week (0 = Official Start)")
    fig.update_yaxes(title_text="Non-Completing Learners")
    _base_layout(fig, "3. Silent Disengagement (Last Click) vs Formal Unregistration Week")

    med_last = last_wk.median() if not last_wk.empty else np.nan
    med_unreg = unreg_wk.median() if not unreg_wk.empty else np.nan
    zero_vle_n = int(non_comp["zero_vle_flag"].sum())
    takeaway = (
        f"Among {len(non_comp):,} non-completing learners, {zero_vle_n:,} never recorded a single VLE click. "
        + (
            f"For active non-completers, median last click occurs around Week {med_last:.0f} "
            f"and formal unregistration (for withdrawn learners) around Week {med_unreg:.0f}."
            if pd.notna(med_last) and pd.notna(med_unreg)
            else "Silent VLE inactivity precedes formal withdrawal records."
        )
    )
    return fig, takeaway


def chart_4_early_activity_vs_completion(learners: pd.DataFrame) -> tuple[go.Figure, str]:
    """Chart 4: Weeks 0-4 click volume bands vs Completion Rate (%) and cohort count."""
    if learners.empty:
        return _empty_figure("4. Weeks 0-4 Early Activity vs Completion Rate"), "No learners match the active filters."

    band_stats = (
        learners.groupby("w0_4_click_band", as_index=False)
        .agg(
            learners=("id_student", "count"),
            completed=("learner_group", lambda s: int((s == "Completed").sum())),
        )
    )
    band_stats["w0_4_click_band"] = pd.Categorical(
        band_stats["w0_4_click_band"], categories=W0_4_BAND_ORDER, ordered=True
    )
    band_stats = band_stats.sort_values("w0_4_click_band")
    band_stats["completion_rate"] = (band_stats["completed"] / band_stats["learners"] * 100).round(1)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=band_stats["w0_4_click_band"].astype(str),
            y=band_stats["learners"],
            name="Learners",
            marker_color="#CBD5E1",
            yaxis="y1",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=band_stats["w0_4_click_band"].astype(str),
            y=band_stats["completion_rate"],
            name="Completion Rate (%)",
            mode="lines+markers+text",
            text=[f"{v:.1f}%" for v in band_stats["completion_rate"]],
            textposition="top center",
            line=dict(color="#16A34A", width=3),
            marker=dict(size=9),
            yaxis="y2",
        )
    )
    fig.update_layout(
        yaxis=dict(title="Learners", showgrid=False),
        yaxis2=dict(title="Completion Rate (%)", overlaying="y", side="right", range=[0, 105]),
        xaxis=dict(title="Total VLE Clicks in Weeks 0-4 (Days 0-28)"),
    )
    _base_layout(fig, "4. First-4-Week Click Volume vs Course Completion Rate")

    low_row = band_stats[band_stats["w0_4_click_band"] == "0 clicks"]
    high_row = band_stats[band_stats["w0_4_click_band"] == "600+"]
    low_rate = f"{low_row['completion_rate'].iloc[0]:.1f}%" if not low_row.empty else "N/A"
    high_rate = f"{high_row['completion_rate'].iloc[0]:.1f}%" if not high_row.empty else "N/A"
    takeaway = (
        f"Early momentum strongly predicts completion: learners with 0 clicks in Weeks 0-4 complete at {low_rate}, "
        f"compared with {high_rate} for learners reaching 600+ early clicks."
    )
    return fig, takeaway


def chart_5_course_and_term_dropoff(learners: pd.DataFrame) -> tuple[go.Figure, str]:
    """Chart 5: Segment share (%) by Course (code_module) sorted by At-Risk + Engaged drop-off."""
    if learners.empty:
        return _empty_figure("5. Learner Segment Mix by Course"), "No learners match the active filters."

    course_grp = (
        learners.groupby(["code_module", "learner_group"], as_index=False)
        .agg(learners=("id_student", "count"))
    )
    course_tot = course_grp.groupby("code_module")["learners"].transform("sum")
    course_grp["pct"] = (course_grp["learners"] / course_tot * 100).round(1)

    comp_order = (
        course_grp[course_grp["learner_group"] == "Completed"]
        .sort_values("pct", ascending=True)["code_module"]
        .tolist()
    )
    # Include modules that might have 0% Completed under a narrow filter
    for m in sorted(course_grp["code_module"].unique()):
        if m not in comp_order:
            comp_order.append(m)

    fig = px.bar(
        course_grp,
        x="code_module",
        y="pct",
        color="learner_group",
        category_orders={"code_module": comp_order, "learner_group": GROUP_ORDER},
        color_discrete_map=GROUP_COLORS,
        text=course_grp["pct"].map(lambda v: f"{v:.0f}%"),
        labels={"code_module": "Course Module", "pct": "Share of Cohort (%)", "learner_group": "Learner Group"},
    )
    fig.update_layout(barmode="stack")
    fig.update_traces(textposition="inside")
    _base_layout(fig, "5. Completion & Drop-Off Share by Course Module")

    by_mod = learners.groupby("code_module").agg(
        total=("id_student", "count"),
        non_comp_pct=("learner_group", lambda s: (s != "Completed").mean() * 100),
    )
    worst_mod = by_mod["non_comp_pct"].idxmax()
    best_mod = by_mod["non_comp_pct"].idxmin()
    takeaway = (
        f"Course {worst_mod} has the highest non-completion rate ({by_mod.loc[worst_mod, 'non_comp_pct']:.1f}% across "
        f"{by_mod.loc[worst_mod, 'total']:,} learners), whereas {best_mod} has the lowest "
        f"({by_mod.loc[best_mod, 'non_comp_pct']:.1f}%)."
    )
    return fig, takeaway


def chart_6_assessment_milestone_dropoff(
    assess_df: pd.DataFrame, learners: pd.DataFrame
) -> tuple[go.Figure, str]:
    """Chart 6: Submission rate (%) across sequential assessment milestones by learner group."""
    if assess_df.empty or learners.empty:
        return _empty_figure("6. Assessment Milestone Submission Curve"), "No assessment milestone data matches the active filters."

    # Denominator for milestone k counts only courses that actually have assessment_seq >= k
    eligible = (
        assess_df[assess_df["assessment_seq"] <= 12]
        .groupby(["assessment_seq", "learner_group"], as_index=False)
        .agg(eligible_learners=("cohort_learners", "sum"), total_subs=("submissions", "sum"))
    )
    eligible = eligible[eligible["eligible_learners"] > 0].copy()
    if eligible.empty:
        return _empty_figure("6. Assessment Milestone Submission Curve"), "No eligible assessment milestones for current filters."

    eligible["submission_rate_pct"] = (eligible["total_subs"] / eligible["eligible_learners"] * 100).round(1)

    fig = px.line(
        eligible,
        x="assessment_seq",
        y="submission_rate_pct",
        color="learner_group",
        category_orders={"learner_group": GROUP_ORDER},
        color_discrete_map=GROUP_COLORS,
        markers=True,
        labels={
            "assessment_seq": "Sequential Assessment Milestone (#1, #2, ...)",
            "submission_rate_pct": "Submission Rate (%)",
            "learner_group": "Learner Group",
        },
    )
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(range=[0, 105])
    _base_layout(fig, "6. Assessment Milestone Submission Drop-Off Curve")

    m1 = eligible[eligible["assessment_seq"] == 1].set_index("learner_group")["submission_rate_pct"]
    m2 = eligible[eligible["assessment_seq"] == 2].set_index("learner_group")["submission_rate_pct"]
    risk_m1 = f"{m1.get('At-Risk', np.nan):.1f}%" if "At-Risk" in m1.index else "N/A"
    eng_m1 = f"{m1.get('Engaged', np.nan):.1f}%" if "Engaged" in m1.index else "N/A"
    eng_m2 = f"{m2.get('Engaged', np.nan):.1f}%" if "Engaged" in m2.index else "N/A"
    takeaway = (
        f"Assignment #1 is the decisive early filter: At-Risk submission rate at Milestone #1 is {risk_m1}, "
        f"versus {eng_m1} for Engaged learners (who stay active through Milestone #2 at {eng_m2} before tapering later)."
    )
    return fig, takeaway


def chart_7_vle_activity_profile(
    activity_df: pd.DataFrame, learners: pd.DataFrame
) -> tuple[go.Figure, str]:
    """Chart 7: Average VLE clicks per learner across top activity types by learner group."""
    if activity_df.empty or learners.empty:
        return _empty_figure("7. VLE Activity-Type Engagement Profile"), "No VLE activity-type data matches the active filters."

    cohort_by_group = (
        learners.groupby("learner_group", as_index=False)
        .agg(cohort_learners=("id_student", "count"))
    )
    act = (
        activity_df.groupby(["activity_type", "learner_group"], as_index=False)
        .agg(total_clicks=("total_clicks", "sum"))
        .merge(cohort_by_group, on="learner_group", how="inner")
    )
    act["clicks_per_learner"] = (act["total_clicks"] / act["cohort_learners"]).round(1)

    top_types = (
        act.groupby("activity_type")["total_clicks"]
        .sum()
        .sort_values(ascending=False)
        .head(8)
        .index.tolist()
    )
    act_top = act[act["activity_type"].isin(top_types)].copy()

    fig = px.bar(
        act_top,
        x="clicks_per_learner",
        y="activity_type",
        color="learner_group",
        barmode="group",
        orientation="h",
        category_orders={"activity_type": top_types, "learner_group": GROUP_ORDER},
        color_discrete_map=GROUP_COLORS,
        labels={
            "clicks_per_learner": "Mean Clicks per Learner",
            "activity_type": "VLE Activity Type",
            "learner_group": "Learner Group",
        },
    )
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(top_types)))
    _base_layout(fig, "7. Mean VLE Clicks per Learner by Resource Type (Top 8)")

    top_3 = ", ".join(top_types[:3])
    takeaway = (
        f"Engagement concentrates in {top_3}. Completed learners generate vastly more clicks in interactive "
        f"content and quizzes than At-Risk learners, whereas Engaged non-completers participate substantially in forums/quizzes yet stall late."
    )
    return fig, takeaway


def chart_8_demographic_and_prior_attempts_risk(learners: pd.DataFrame) -> tuple[go.Figure, str]:
    """Chart 8: Completion vs At-Risk rate by previous attempts and credit load."""
    if learners.empty:
        return _empty_figure("8. Drop-Off Risk by Prior Attempts & Credit Load"), "No learners match the active filters."

    df = learners.copy()
    df["prev_attempts_band"] = np.where(
        df["num_of_prev_attempts"] == 0,
        "0 prior attempts",
        np.where(df["num_of_prev_attempts"] == 1, "1 prior attempt", "2+ prior attempts"),
    )
    df["credit_band"] = pd.cut(
        df["studied_credits"],
        bins=[-1, 60, 90, 120, 1000],
        labels=["<=60 credits", "61-90 credits", "91-120 credits", "120+ credits"],
    ).astype(str)

    seg = (
        df.groupby(["prev_attempts_band", "credit_band"], as_index=False)
        .agg(
            learners=("id_student", "count"),
            non_comp_rate=("learner_group", lambda s: round((s != "Completed").mean() * 100, 1)),
            comp_rate=("learner_group", lambda s: round((s == "Completed").mean() * 100, 1)),
        )
    )

    fig = px.bar(
        seg,
        x="credit_band",
        y="non_comp_rate",
        color="prev_attempts_band",
        barmode="group",
        category_orders={
            "credit_band": ["<=60 credits", "61-90 credits", "91-120 credits", "120+ credits"],
            "prev_attempts_band": ["0 prior attempts", "1 prior attempt", "2+ prior attempts"],
        },
        color_discrete_sequence=["#3B82F6", "#F59E0B", "#DC2626"],
        text=seg["non_comp_rate"].map(lambda v: f"{v:.0f}%"),
        labels={
            "credit_band": "Concurrent Studied Credit Load",
            "non_comp_rate": "Non-Completion Rate (%)",
            "prev_attempts_band": "Prior Attempts",
        },
    )
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, 105])
    _base_layout(fig, "8. Non-Completion Risk by Prior Attempts & Credit Load")

    first_timers = df[df["num_of_prev_attempts"] == 0]
    repeaters = df[df["num_of_prev_attempts"] >= 1]
    ft_rate = f"{(first_timers['learner_group'] != 'Completed').mean() * 100:.1f}%" if not first_timers.empty else "N/A"
    rp_rate = f"{(repeaters['learner_group'] != 'Completed').mean() * 100:.1f}%" if not repeaters.empty else "N/A"
    takeaway = (
        f"Structural risk compounds drop-off: repeat learners (1+ prior attempts) have a {rp_rate} non-completion rate "
        f"versus {ft_rate} for first-time attempters, with overload above 90+ credits amplifying attrition."
    )
    return fig, takeaway
