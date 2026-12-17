# Project 1: Where Do Learners Drop Off? (OULAD)

An end-to-end learning analytics project using the public **Open University Learning Analytics Dataset (OULAD)** (CC-BY 4.0) to diagnose when, where, and why online learners disengage, built exclusively with free open-source tools (**Python, Pandas, Plotly, Streamlit**).

---

## Project Structure

```text
project_1_learner_dropoff/
├── data/
│   ├── raw/                        # Original OULAD anonymisedData.zip & 7 CSVs
│   └── processed/                  # Cleaned Parquet analytics tables & validation_report.json
├── docs/
│   ├── one_page_memo.md            # Executive memo with 3 practical recommendations
│   ├── data_notes_and_assumptions.md
│   ├── data_dictionary.md
│   └── walkthrough_recording_guide.md
├── src/
│   ├── download_data.py            # Reproducible public OULAD downloader
│   ├── build_dataset.py            # Cleaning, validation, learner grouping & aggregation
│   ├── charts.py                   # 8 Plotly chart builders + dynamic takeaways
│   └── app.py                      # Interactive Streamlit dashboard + What-If + Numbers Check
├── tests/
│   └── test_pipeline.py            # Automated pytest verification suite
├── requirements.txt
└── README.md
```

---

## Reproducible Rebuild Instructions

### 1. Prerequisites
- Python 3.10+ (verified on Python 3.14)
- Internet access for initial dataset download (no paid APIs or credentials required)

### 2. Install Dependencies
```powershell
cd project_1_learner_dropoff
pip install -r requirements.txt
```

### 3. Download Public OULAD Dataset (`data/raw/`)
```powershell
python src/download_data.py
```
This fetches `anonymisedData.zip` from the public academic Figshare OULAD mirror (with UCI ML Repository fallback) and extracts all 7 CSV files into `data/raw/`.

### 4. Clean, Validate & Build Processed Datasets (`data/processed/`)
```powershell
python src/build_dataset.py
```
This runs referential-integrity checks, removes 787,170 exact `studentVle.csv` duplicates and 3,097 pre-start unregistrations (`date_unregistration <= 0`), classifies all 29,496 active learners into `Completed`, `Engaged`, and `At-Risk`, and outputs Parquet tables plus `validation_report.json`.

### 5. Run Automated Verification Tests
```powershell
pytest -v
```

### 6. Launch the Interactive Streamlit Dashboard
```powershell
streamlit run src/app.py
```
Then open `http://localhost:8501` in your browser. Use the sidebar filters (`Course`, `Intake Term Type`, `Term`, `Learner Group`) and navigate across:
- **Overview & Drop-Off Funnel** (Charts 1–4 + takeaways)
- **Course, Assessments & Activity** (Charts 5–8 + takeaways + Course × Term matrix)
- **What-If Simulator** (Intervention lift simulator & threshold sensitivity explorer)
- **Numbers Check** (Row counts, removed rows, missing values, integrity checks & assumptions)
- **One-Page Memo** (Executive brief & 3 practical recommendations)
