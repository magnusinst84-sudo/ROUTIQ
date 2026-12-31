# Crime Processing & Evaluation Pipeline (`scripts/crime/process/`)

Organized by purpose:

- **Core extraction & export**
  - `export_labels.py` — Exports a reproducible 50-article sample from `articles.db` for manual annotation.
  - `structure_articles_gemini.py` — Runs Gemini structured extraction (`ArticleExtraction` v4) with exact span-grounding validation.
- **`adjudication/`** — Pending-case extraction (`extract_*_pending.py`) and staged dataset builders (`build_adjudicated_v2.py` through `v5.py`) producing `labels_adjudicated_v2.csv`–`v5.csv` and `adjudication_decisions_v2.csv`–`v5.csv`.
- **`evaluation/`** — `evaluate_predictions.py` (compares Gemini V4 predictions against `labels_adjudicated_v5.csv`) and `analyze_evaluation_errors.py` (generates `gemini_v4_error_analysis.txt`).
- **`archive/`** — Historical/superseded scripts (`structure_articles_gemini_backup.py`).
