# Walkthrough Recording Instructions (2–3 Minutes)

Use this short click-path script to record a crisp walkthrough of the dashboard for stakeholders.

## Pre-Recording Checklist
1. Start the app from `project_1_learner_dropoff/`:
   ```powershell
   streamlit run src/app.py
   ```
2. Open the local URL (`http://localhost:8501`) in a clean browser window at 1280×800+ resolution and keep the sidebar expanded.

---

## Shot-by-Shot Script (~2 min 30 sec)

1. **0:00–0:30 | Overview & Drop-Off Funnel (Default All-Course View)**
   - Show the 5 top KPIs: **29,496** active learners, **52.2%** Completed, **21.8%** Engaged non-completers, **26.0%** At-Risk, and **Week 13** median drop-off last click.
   - Highlight **Chart 1** (segment decomposition) and **Chart 2** (weekly VLE trajectory showing the Weeks 0–4 cliff for At-Risk vs mid-term drift for Engaged).
   - Point out **Chart 3** (silent inactivity precedes formal withdrawal) and **Chart 4** (0 clicks in Weeks 0–4 = 12.0% completion vs 75.8% at 600+ clicks).

2. **0:30–1:10 | Course, Assessments & Activity Deep Dive + Interactive Filtering**
   - Switch to **Course, Assessments & Activity** in the sidebar.
   - Highlight **Chart 5** (`CCC` and `DDD` have the highest non-completion) and **Chart 6** (At-Risk drops from 49.5% at Assignment #1 to 18.4% at #2; Engaged drops between Milestones #3–#5).
   - Demonstrate live sidebar filtering: select Course **`CCC`** and **`DDD`**, or toggle Intake Term **`Feb (B)`** vs **`Oct (J)`**, then reset filters back to All.

3. **1:10–1:50 | What-If Intervention Simulator**
   - Open **What-If Simulator**.
   - Adjust **Weeks 1–4 Onboarding Rescue** (`15%`) and **Mid-Course Assessment Support** (`25%`) to show completion rising from **52.2% to 61.5%** (**+2,761** learners saved).
   - Briefly show the **Engagement Threshold Sensitivity Explorer** tab.

4. **1:50–2:30 | Numbers Check & One-Page Memo**
   - Open **Numbers Check** to show raw vs cleaned counts (`32,593 -> 29,496` after removing `3,097` pre-start unregistrations; `787,170` exact VLE duplicates removed), missing-value treatments, and `0`-violation integrity checks.
   - End on **One-Page Memo** summarizing the 3 operational recommendations.
