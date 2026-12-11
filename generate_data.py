"""Creates a deterministic sample UPI transaction CSV for local analysis."""

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROW_COUNT = 12_000
ANOMALY_COUNT = 120
USER_COUNT = 120
SEED = 20261211
START = datetime(2026, 9, 1, tzinfo=timezone.utc)

CATEGORIES = {
    "groceries": (0.25, 550),
    "food": (0.22, 380),
    "shopping": (0.16, 1_200),
    "utilities": (0.10, 1_450),
    "transport": (0.12, 260),
    "entertainment": (0.08, 620),
    "health": (0.04, 950),
    "travel": (0.03, 2_500),
}
CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"]
PAYMENT_METHODS = ["UPI QR", "UPI ID", "Collect Request"]
STATUSES = ["SUCCESS", "SUCCESS", "SUCCESS", "SUCCESS", "SUCCESS", "FAILED"]
FIELDS = [
    "transaction_id",
    "user_id",
    "timestamp",
    "amount_inr",
    "merchant_category",
    "merchant_id",
    "city",
    "payment_method",
    "status",
    "device_id",
    "beneficiary_id",
    "is_synthetic_anomaly",
]


def generate_transactions() -> list[dict[str, object]]:
    """Build ROW_COUNT seeded transaction records with injected high-value outliers."""
    rng = random.Random(SEED)
    user_ids = [f"USR{i:04d}" for i in range(1, USER_COUNT + 1)]
    categories = list(CATEGORIES)
    weights = [CATEGORIES[name][0] for name in categories]
    transactions: list[dict[str, object]] = []

    def make_transaction(index: int, anomaly: bool) -> dict[str, object]:
        user_id = rng.choice(user_ids)
        category = rng.choices(categories, weights=weights, k=1)[0]
        median_amount = CATEGORIES[category][1]
        if anomaly:
            amount = round(rng.uniform(12_000, 60_000), 2)
        else:
            amount = round(rng.lognormvariate(0, 0.7) * median_amount, 2)
        timestamp = START + timedelta(
            days=rng.randrange(90),
            seconds=rng.randrange(24 * 60 * 60),
        )
        return {
            "transaction_id": f"TXN{index:06d}",
            "user_id": user_id,
            "timestamp": timestamp.isoformat(timespec="seconds"),
            "amount_inr": amount,
            "merchant_category": category,
            "merchant_id": f"MER{rng.randrange(1, 401):04d}",
            "city": rng.choice(CITIES),
            "payment_method": rng.choice(PAYMENT_METHODS),
            "status": "SUCCESS" if anomaly else rng.choice(STATUSES),
            "device_id": f"DEV{rng.randrange(1, 181):04d}",
            "beneficiary_id": f"BEN{rng.randrange(1, 901):04d}",
            "is_synthetic_anomaly": int(anomaly),
        }

    normal_count = ROW_COUNT - ANOMALY_COUNT
    transactions.extend(make_transaction(i, False) for i in range(1, normal_count + 1))
    transactions.extend(
        make_transaction(i, True)
        for i in range(normal_count + 1, ROW_COUNT + 1)
    )
    rng.shuffle(transactions)
    return transactions


def main() -> None:
    output = Path(__file__).parent / "data" / "transactions.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    transactions = generate_transactions()
    with output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(transactions)
    print(f"Saved {len(transactions):,} transactions to {output}")


if __name__ == "__main__":
    main()
