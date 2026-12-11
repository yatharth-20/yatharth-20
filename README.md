# UPI Spending & Transaction Anomaly Analysis
 
## Business question

Can a payments team surface unusually large UPI payments early enough to add a
friction step, while keeping false alerts low enough that customers are not
needlessly interrupted?

This project answers that question with a reproducible, interactive analysis
dashboard and SQL that can be inspected independently of the charts.

## Dataset and scope

- **12,000 synthetic UPI transactions** across 120 synthetic users and 90 days.
- Each row includes timestamp, INR amount, merchant category, city, payment
  method, status, device, beneficiary, and a synthetic anomaly label.
- The fixed-seed generator makes the dataset reproducible. It contains no real
  customer or payment data. The label is used only to evaluate the detector.

## Approach

1. Generate a representative transaction sample with normal spending and
   injected high-value anomalies.
2. Load it into an in-memory SQLite database and derive successful spend by
   day, category, and hour.
3. Flag a successful payment when its amount is **both at least ₹10,000 and
   more than 5× that user's median successful payment**.
4. Compare flags with the synthetic labels to show precision and recall. This
   is an evaluation on synthetic data, not a claim about real-world fraud
   performance.

The schema and reusable SQL views are in [`sql/schema.sql`](sql/schema.sql)
and [`sql/analysis.sql`](sql/analysis.sql). The Streamlit dashboard issues
additional parameterized SQL queries against these views.

## Findings and recommendation

On the checked-in sample, **9,968 of 12,000 payments succeeded**, representing
**₹13,745,725** in successful spend. Shopping was the largest category at
**₹3,186,627** (23.2% of successful spend).

The rule flagged **129 of 9,968 successful payments** (1.3%). Against the 120
injected anomaly labels, it caught all 120 and produced 9 false positives:
**93.0% precision and 100% recall** on this synthetic sample. In this
simulation, that means 129 payments would be routed for an additional check;
the false positives illustrate why the signal should not automatically block
payments. The result is not a forecast of real-world performance.

**Recommendation:** treat the amount rule as a candidate step-up verification
signal, not an automatic decline rule. Pilot it in shadow mode first, measure
customer friction and confirmed fraud outcomes, and tune the threshold against
real labeled data before production use.

## Dashboard

The interactive dashboard runs locally with Streamlit. A public Power BI or
Tableau link is not included; publishing would require an account and a
destination workspace.

```powershell
cd .\upi-spending-analysis
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Use the sidebar to filter by date and merchant category. The dashboard includes
headline KPIs, daily successful spend, category and hourly patterns, an
anomaly-evaluation summary, and a sample of flagged payments.

On Windows, run [`run_dashboard.bat`](./run_dashboard.bat) to create the
environment if needed, install missing dashboard dependencies, and start the
app at http://localhost:8501.

## Reproduce the data

```powershell
python .\generate_data.py
```

The generator overwrites `data\transactions.csv` with the same 12,000 rows on
each run.
