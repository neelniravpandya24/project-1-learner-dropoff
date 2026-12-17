# Executive Memo: Where Do Learners Drop Off?

**To:** Academic Operations & Student Success Leadership  
**From:** Learning Analytics Team  
**Dataset:** Open University Learning Analytics Dataset (OULAD) — 29,496 active enrolments across 7 courses (`AAA`–`GGG`) and 4 terms (`2013B`–`2014J`), after excluding 3,097 pre-start unregistrations (`date_unregistration <= 0`).

---

## Key Findings

Out of **29,496** active learners, **52.2% (15,385)** completed their module (`Pass` or `Distinction`), while **47.8% (14,111)** did not complete. Crucially, non-completers split into **two distinct drop-off horizons**:

1. **Early Onboarding Cliff (`At-Risk`, 26.0% | 7,672 learners):** Median total clicks is **86** across **7 active days**, with a median last click in **Week 5** (and **972** active learners recording zero VLE clicks). Submission collapses from **49.5%** at Assessment #1 to **18.4%** at Assessment #2. Early inactivity is decisive: learners with **0 clicks in Weeks 0–4** complete at **12.0%** versus **75.8%** for those reaching **600+ early clicks**.
2. **Mid-Course Drift (`Engaged` Non-Completers, 21.8% | 6,439 learners):** These learners cleared the onboarding hurdle — submitting Assessment #1 (**98.0%**) and #2 (**92.6%**) with a median of **655 clicks** and **41 active days** — before fading between Milestones #3–#5 (**74.7% -> 54.4% -> 43.1%**) around a median last click in **Week 23**.
3. **High-Risk Pockets:** Drop-off concentrates in **CCC** (42.6% completed), **DDD** (46.0% completed), and **BBB** (2,014 At-Risk learners), in **February (`B`)** intakes (48.6% completed vs. 54.4% in October `J`), and among **repeat attempters** (38.3% completed for 1 prior attempt and 31.7% for 2+, vs. 54.4% for first-timers).

---

## Three Practical Recommendations

### 1. Deploy an Automated Week-2 & Week-4 "Zero/Low-Click" Outreach Trigger
- **Target:** Active learners with `<= 50` VLE clicks by Week 2–4 or missing Assessment #1 (focusing first on `BBB`, `CCC`, `DDD`, and Feb `B` cohorts).
- **Action:** Trigger automated advisor check-ins, guided 15-minute VLE navigation walkthroughs, and low-stakes Assignment #1 prep nudges *before* silent inactivity hardens into withdrawal (note: formal unregistration lags last VLE activity).
- **Expected Impact:** In the dashboard What-If Simulator, converting even **15%** of At-Risk learners recovers **+1,151 completions** (+3.9 percentage points overall).

### 2. Insert a Mid-Course "Assignment #3 Checkpoint" for Engaged Strugglers
- **Target:** Learners who completed Milestones #1–#2 (`Engaged` cohort, `n = 6,439`) whose weekly VLE clicks drop >40% or whose Assignment #2/#3 score falls below 65%.
- **Action:** Pair automated early-grade alerts with targeted office hours, worked-example clinics, and quiz/forum micro-tasks (`oucontent`, `quiz`, `forumng` strongly differentiate completers) ahead of Milestone #3, where submission drops from 92.6% to 74.7%.
- **Expected Impact:** Rescuing **25%** of Engaged non-completers yields **+1,610 completions** (+5.5 pp); combined with Recommendation #1, overall completion rises from **52.2% to 61.5%** (+2,761 learners).

### 3. Introduce Pre-Term Credit-Load & Repeat-Attempt Advising Guardrails
- **Target:** Repeat learners (`num_of_prev_attempts >= 1`, `n = 3,736`) and students enrolling in `> 90` concurrent credits in high-attrition modules (`CCC`, `DDD`, `BBB`).
- **Action:** Require a brief readiness review or staggered credit cap recommendation during registration, plus a Week-0 orientation module before Day 0.
- **Expected Impact:** Reduces pre-start churn (`3,097` pre-start withdrawals already occur on/before Day 0) and lowers repeat-attempt attrition (currently 61.7%–68.3% non-completion).
