# UPI Spending & Anomaly Detection Dashboard

## Overview

This project explores UPI transaction behavior and tests a simple, explainable outlier rule for spotting unusually high payments. The goal is to catch abnormally large transfers for an extra verification step without flooding regular users with false alerts.

All core aggregations and anomaly logic live in SQL views (`sql/schema.sql` and `sql/analysis.sql`), while `app.py` provides an interactive Streamlit dashboard on top of an in-memory SQLite database.

## Data Summary

- **Size:** 12,000 simulated UPI payments spanning 90 days and 120 users (`data/transactions.csv`).
- **Columns:** `transaction_id`, `user_id`, `timestamp`, `amount_inr`, `merchant_category`, `merchant_id`, `city`, `payment_method`, `status`, `device_id`, `beneficiary_id`, and `is_synthetic_anomaly`.
- **Reproducibility:** Generated with a fixed random seed in `generate_data.py` so every run produces the exact same dataset.

## Methodology

1. **Data generation:** Normal spending is sampled per merchant category using a log-normal distribution, with 120 high-value outliers injected as ground-truth labels for testing.
2. **SQL modeling:** Raw CSV rows are loaded into SQLite (`sql/schema.sql`), and `sql/analysis.sql` defines views for daily totals, category breakdowns, and per-user median baselines.
3. **Detection rule:** A completed (`SUCCESS`) payment is flagged when its amount is **at least ₹10,000** and exceeds **5× that user's median successful transaction**.
4. **Evaluation:** Flagged rows are checked against the injected labels to calculate precision, recall, and false-positive volume.

## Key Results

- **Completed transactions:** 9,968 of 12,000 payments succeeded, totaling **₹13,745,725**.
- **Top category:** Shopping led total volume at **₹3,186,627** (23.2% of completed spend).
- **Rule performance:** Out of 9,968 completed payments, **129 (1.3%)** were flagged—capturing all **120** injected anomalies with **9** false positives (**93.0% precision**, **100% recall**).

Because legitimate large purchases can still trigger the rule, it works best as a soft trigger (such as step-up OTP/biometric confirmation) rather than an automatic block. Before deploying on live traffic, the threshold should be shadow-tested and calibrated against real chargeback or fraud labels.

## Running Locally

### Quick start (Windows)

Double-click or run [`run_dashboard.bat`](./run_dashboard.bat). It sets up `.venv`, installs dependencies if missing, and launches the app at `http://localhost:8501`.

### Manual setup

```powershell
cd .\upi-spending-analysis
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

### Regenerating the dataset

```powershell
python .\generate_data.py
```

### Running tests

```powershell
python -m unittest discover -s tests
```

## Static Web Deployment (Hostinger Business Web Hosting)

A standalone static web version (`index.html` + `dashboard-data.js`) is included in the repository root so it can be hosted directly on Hostinger Business Web Hosting (or any static host) without needing a Python server.

- **Regenerate static data after changing `data/transactions.csv`:**
  ```powershell
  python .\build_static.py
  ```
- **Deploy via Hostinger hPanel → Git:** Connect `https://github.com/yatharth-20/yatharth-20.git` on branch `main` and deploy directly to `public_html`.
- **Or upload manually:** Upload `index.html` and `dashboard-data.js` into `public_html` using Hostinger File Manager.

