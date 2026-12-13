"""Build static web assets (dashboard-data.js) from SQLite analysis views."""

import csv
import json
import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).parent
DATA_PATH = PROJECT_DIR / "data" / "transactions.csv"
SQL_DIR = PROJECT_DIR / "sql"
OUTPUT_JS = PROJECT_DIR / "dashboard-data.js"


def query_dicts(conn: sqlite3.Connection, sql: str) -> list[dict[str, object]]:
    cursor = conn.execute(sql)
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def build_static_data() -> dict[str, object]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found at {DATA_PATH}. Run `python generate_data.py` first."
        )

    conn = sqlite3.connect(":memory:")
    conn.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))

    with DATA_PATH.open("r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        rows = [
            (
                r["transaction_id"],
                r["user_id"],
                r["timestamp"],
                float(r["amount_inr"]),
                r["merchant_category"],
                r["merchant_id"],
                r["city"],
                r["payment_method"],
                r["status"],
                r["device_id"],
                r["beneficiary_id"],
                int(r["is_synthetic_anomaly"]),
            )
            for r in reader
        ]

    conn.executemany(
        "INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.executescript((SQL_DIR / "analysis.sql").read_text(encoding="utf-8"))

    daily_category = query_dicts(
        conn,
        """
        SELECT
            substr(timestamp, 1, 10) AS date,
            merchant_category AS category,
            COUNT(*) AS tx_count,
            ROUND(SUM(amount_inr), 2) AS spend_inr,
            SUM(is_flagged) AS flagged_count,
            SUM(CASE WHEN is_flagged = 1 AND is_synthetic_anomaly = 1 THEN 1 ELSE 0 END) AS tp,
            SUM(CASE WHEN is_flagged = 1 AND is_synthetic_anomaly = 0 THEN 1 ELSE 0 END) AS fp,
            SUM(CASE WHEN is_flagged = 0 AND is_synthetic_anomaly = 1 THEN 1 ELSE 0 END) AS fn,
            SUM(is_synthetic_anomaly) AS injected
        FROM v_transaction_anomalies
        GROUP BY date, category
        ORDER BY date, category
        """,
    )

    hourly_category = query_dicts(
        conn,
        """
        SELECT
            substr(timestamp, 1, 10) AS date,
            merchant_category AS category,
            CAST(strftime('%H', timestamp) AS INTEGER) AS hour,
            COUNT(*) AS tx_count,
            ROUND(SUM(amount_inr), 2) AS spend_inr
        FROM transactions
        WHERE status = 'SUCCESS'
        GROUP BY date, category, hour
        ORDER BY hour
        """,
    )

    flagged_rows = query_dicts(
        conn,
        """
        SELECT
            transaction_id,
            user_id,
            timestamp,
            substr(timestamp, 1, 10) AS date,
            ROUND(amount_inr, 2) AS amount_inr,
            merchant_category,
            city,
            payment_method,
            user_median_amount_inr,
            is_synthetic_anomaly
        FROM v_transaction_anomalies
        WHERE is_flagged = 1
        ORDER BY amount_inr DESC
        """,
    )

    totals = conn.execute(
        """
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS success_rows,
            MIN(substr(timestamp, 1, 10)) AS min_date,
            MAX(substr(timestamp, 1, 10)) AS max_date
        FROM transactions
        """
    ).fetchone()

    categories = [
        row[0]
        for row in conn.execute(
            "SELECT DISTINCT merchant_category FROM transactions ORDER BY merchant_category"
        ).fetchall()
    ]
    conn.close()

    return {
        "meta": {
            "total_rows": int(totals[0]),
            "success_rows": int(totals[1]),
            "min_date": totals[2],
            "max_date": totals[3],
            "categories": categories,
        },
        "daily_category": daily_category,
        "hourly_category": hourly_category,
        "flagged": flagged_rows,
    }


def main() -> None:
    payload = build_static_data()
    serialized = json.dumps(payload, separators=(",", ":"))
    OUTPUT_JS.write_text(
        f"window.UPI_DASHBOARD_DATA = {serialized};\n",
        encoding="utf-8",
    )
    size_kb = OUTPUT_JS.stat().st_size / 1024
    print(f"Generated {OUTPUT_JS.name} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
