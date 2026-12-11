CREATE TABLE IF NOT EXISTS transactions (
    transaction_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    amount_inr REAL NOT NULL CHECK (amount_inr > 0),
    merchant_category TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    city TEXT NOT NULL,
    payment_method TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('SUCCESS', 'FAILED')),
    device_id TEXT NOT NULL,
    beneficiary_id TEXT NOT NULL,
    is_synthetic_anomaly INTEGER NOT NULL CHECK (is_synthetic_anomaly IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_transactions_timestamp
    ON transactions(timestamp);
CREATE INDEX IF NOT EXISTS idx_transactions_user_status
    ON transactions(user_id, status);
CREATE INDEX IF NOT EXISTS idx_transactions_category_status
    ON transactions(merchant_category, status);
