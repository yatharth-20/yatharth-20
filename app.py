"""Interactive Streamlit dashboard for the synthetic UPI analysis."""

import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_DIR = Path(__file__).parent
DATA_PATH = PROJECT_DIR / "data" / "transactions.csv"
SQL_DIR = PROJECT_DIR / "sql"


@st.cache_data
def load_transactions() -> pd.DataFrame:
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found at {DATA_PATH}. Run `python generate_data.py` first."
        )
    return pd.read_csv(DATA_PATH, parse_dates=["timestamp"])


def build_database(transactions: pd.DataFrame) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    transactions.to_sql("transactions", connection, if_exists="append", index=False)
    connection.executescript((SQL_DIR / "analysis.sql").read_text(encoding="utf-8"))
    return connection


st.set_page_config(page_title="UPI Spend & Anomaly Analysis", layout="wide")
st.title("UPI Spending & Transaction Anomaly Analysis")
st.caption(
    "Business question: Can a personal-spend outlier rule identify payments "
    "worth a step-up check without creating excessive false alerts?"
)
st.warning(
    "Synthetic portfolio dataset only — no real customer or payment data. "
    "Evaluation results should not be treated as production fraud performance."
)

data = load_transactions()
connection = build_database(data)
min_date = data["timestamp"].min().date()
max_date = data["timestamp"].max().date()
all_categories = sorted(data["merchant_category"].unique().tolist())

with st.sidebar:
    st.header("Filters")
    selected_dates = st.date_input(
        "Transaction dates",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
        start_date, end_date = selected_dates
    else:
        start_date = end_date = selected_dates
    selected_categories = st.multiselect(
        "Merchant categories",
        options=all_categories,
        default=all_categories,
    )

if not selected_categories:
    st.info("Select at least one merchant category to view the analysis.")
    st.stop()

category_marks = ", ".join("?" for _ in selected_categories)
transaction_filter = (
    f"date(timestamp) BETWEEN ? AND ? "
    f"AND merchant_category IN ({category_marks})"
)
filter_params = [start_date.isoformat(), end_date.isoformat(), *selected_categories]

kpis = pd.read_sql_query(
    f"""
    SELECT
        COUNT(*) AS transaction_count,
        COALESCE(SUM(amount_inr), 0) AS spend_inr
    FROM transactions
    WHERE status = 'SUCCESS'
      AND {transaction_filter}
    """,
    connection,
    params=filter_params,
)
anomaly_summary = pd.read_sql_query(
    f"""
    SELECT
        COUNT(*) AS evaluated_count,
        SUM(is_flagged) AS flagged_count,
        SUM(CASE WHEN is_flagged = 1 AND is_synthetic_anomaly = 1 THEN 1 ELSE 0 END) AS true_positive,
        SUM(CASE WHEN is_flagged = 1 AND is_synthetic_anomaly = 0 THEN 1 ELSE 0 END) AS false_positive,
        SUM(CASE WHEN is_flagged = 0 AND is_synthetic_anomaly = 1 THEN 1 ELSE 0 END) AS false_negative,
        SUM(is_synthetic_anomaly) AS injected_anomalies
    FROM v_transaction_anomalies
    WHERE date(timestamp) BETWEEN ? AND ?
      AND merchant_category IN ({category_marks})
    """,
    connection,
    params=filter_params,
).fillna(0)

summary = anomaly_summary.iloc[0]
precision = summary["true_positive"] / summary["flagged_count"] if summary["flagged_count"] else 0
recall = summary["true_positive"] / summary["injected_anomalies"] if summary["injected_anomalies"] else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Successful payments", f"{int(kpis.iloc[0]['transaction_count']):,}")
col2.metric("Successful spend", f"₹{kpis.iloc[0]['spend_inr']:,.0f}")
col3.metric("Payments flagged", f"{int(summary['flagged_count']):,}")
col4.metric("Rule precision / recall", f"{precision:.1%} / {recall:.1%}")

st.subheader("Spending patterns")
daily = pd.read_sql_query(
    f"""
    SELECT substr(timestamp, 1, 10) AS transaction_date,
           COUNT(*) AS successful_transactions,
           ROUND(SUM(amount_inr), 2) AS spend_inr
    FROM transactions
    WHERE status = 'SUCCESS'
      AND {transaction_filter}
    GROUP BY transaction_date
    ORDER BY transaction_date
    """,
    connection,
    params=filter_params,
)
category_spend = pd.read_sql_query(
    f"""
    SELECT merchant_category,
           COUNT(*) AS successful_transactions,
           ROUND(SUM(amount_inr), 2) AS spend_inr,
           ROUND(AVG(amount_inr), 2) AS average_payment_inr
    FROM transactions
    WHERE status = 'SUCCESS'
      AND {transaction_filter}
    GROUP BY merchant_category
    ORDER BY spend_inr DESC
    """,
    connection,
    params=filter_params,
)
hourly_spend = pd.read_sql_query(
    f"""
    SELECT CAST(strftime('%H', timestamp) AS INTEGER) AS hour,
           COUNT(*) AS successful_transactions,
           ROUND(SUM(amount_inr), 2) AS spend_inr
    FROM transactions
    WHERE status = 'SUCCESS'
      AND {transaction_filter}
    GROUP BY hour
    ORDER BY hour
    """,
    connection,
    params=filter_params,
)

left, right = st.columns(2)
with left:
    st.plotly_chart(
        px.line(daily, x="transaction_date", y="spend_inr", markers=True,
                title="Successful UPI spend by day"),
        width="stretch",
    )
with right:
    st.plotly_chart(
        px.bar(category_spend, x="merchant_category", y="spend_inr",
               title="Successful spend by merchant category"),
        width="stretch",
    )
st.plotly_chart(
    px.bar(hourly_spend, x="hour", y="successful_transactions",
           title="Successful transaction volume by hour"),
    width="stretch",
)

st.subheader("Anomaly rule evaluation")
st.write(
    "Rule: flag a successful payment of at least ₹10,000 that is more than "
    "5× the user's median successful payment."
)
st.write(
    f"Within the selected filters, the rule flagged {int(summary['flagged_count']):,} "
    f"of {int(summary['evaluated_count']):,} successful payments. "
    f"Of {int(summary['injected_anomalies']):,} injected anomaly labels, "
    f"{int(summary['true_positive']):,} were flagged and "
    f"{int(summary['false_negative']):,} were missed."
)
st.info(
    "Recommendation: pilot the rule as a step-up verification signal in shadow "
    "mode; measure confirmed fraud and customer friction before considering any "
    "automated payment action."
)

flagged = pd.read_sql_query(
    f"""
    SELECT transaction_id, user_id, timestamp, amount_inr, merchant_category,
           city, user_median_amount_inr, is_synthetic_anomaly
    FROM v_transaction_anomalies
    WHERE is_flagged = 1
      AND date(timestamp) BETWEEN ? AND ?
      AND merchant_category IN ({category_marks})
    ORDER BY amount_inr DESC
    LIMIT 100
    """,
    connection,
    params=filter_params,
)
with st.expander("Inspect up to 100 flagged payments"):
    st.dataframe(flagged, width="stretch", hide_index=True)

st.caption("Amounts are in INR. Failed payments are excluded from spend metrics.")
connection.close()
