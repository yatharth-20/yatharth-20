import sqlite3
import unittest
from pathlib import Path

from generate_data import generate_transactions

PROJECT_DIR = Path(__file__).parents[1]


class AnalysisTests(unittest.TestCase):
    def test_seeded_data_and_sql_detector(self) -> None:
        rows = generate_transactions()
        self.assertEqual(len(rows), 12_000)
        self.assertEqual(sum(row["is_synthetic_anomaly"] for row in rows), 120)

        connection = sqlite3.connect(":memory:")
        connection.executescript(
            (PROJECT_DIR / "sql" / "schema.sql").read_text(encoding="utf-8")
        )
        connection.executemany(
            "INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [tuple(row.values()) for row in rows],
        )
        connection.executescript(
            (PROJECT_DIR / "sql" / "analysis.sql").read_text(encoding="utf-8")
        )
        evaluated, true_positives, false_negatives = connection.execute(
            """
            SELECT COUNT(*),
                   SUM(CASE WHEN is_flagged = 1 AND is_synthetic_anomaly = 1 THEN 1 ELSE 0 END),
                   SUM(CASE WHEN is_flagged = 0 AND is_synthetic_anomaly = 1 THEN 1 ELSE 0 END)
            FROM v_transaction_anomalies
            """
        ).fetchone()

        self.assertGreater(evaluated, 0)
        self.assertEqual(true_positives, 120)
        self.assertEqual(false_negatives, 0)
        connection.close()


if __name__ == "__main__":
    unittest.main()
