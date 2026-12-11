-- Successful customer spend by calendar date. Failed payments are excluded.
CREATE VIEW IF NOT EXISTS v_daily_spend AS
SELECT
    substr(timestamp, 1, 10) AS transaction_date,
    COUNT(*) AS successful_transactions,
    ROUND(SUM(amount_inr), 2) AS spend_inr
FROM transactions
WHERE status = 'SUCCESS'
GROUP BY substr(timestamp, 1, 10);

-- Category-level spend for successful payments.
CREATE VIEW IF NOT EXISTS v_category_spend AS
SELECT
    merchant_category,
    COUNT(*) AS successful_transactions,
    ROUND(SUM(amount_inr), 2) AS spend_inr,
    ROUND(AVG(amount_inr), 2) AS average_payment_inr
FROM transactions
WHERE status = 'SUCCESS'
GROUP BY merchant_category;

-- Flag payments above both the fixed floor and a user's personal median rule.
-- The median is calculated only from that user's successful payments.
CREATE VIEW IF NOT EXISTS v_transaction_anomalies AS
WITH successful AS (
    SELECT *
    FROM transactions
    WHERE status = 'SUCCESS'
),
ranked AS (
    SELECT
        successful.*,
        ROW_NUMBER() OVER (
            PARTITION BY user_id
            ORDER BY amount_inr, transaction_id
        ) AS amount_rank,
        COUNT(*) OVER (PARTITION BY user_id) AS user_payment_count
    FROM successful
),
user_medians AS (
    SELECT
        user_id,
        AVG(amount_inr) AS median_amount_inr
    FROM ranked
    WHERE amount_rank IN (
        (user_payment_count + 1) / 2,
        (user_payment_count + 2) / 2
    )
    GROUP BY user_id
)
SELECT
    payment.transaction_id,
    payment.user_id,
    payment.timestamp,
    payment.amount_inr,
    payment.merchant_category,
    payment.merchant_id,
    payment.city,
    payment.payment_method,
    payment.device_id,
    payment.beneficiary_id,
    payment.is_synthetic_anomaly,
    ROUND(user_medians.median_amount_inr, 2) AS user_median_amount_inr,
    CASE
        WHEN payment.amount_inr >= 10000
         AND payment.amount_inr > 5 * user_medians.median_amount_inr
        THEN 1
        ELSE 0
    END AS is_flagged
FROM successful AS payment
JOIN user_medians USING (user_id);
