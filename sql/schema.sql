-- sql/schema.sql
-- Standard ANSI SQL -- ports to Azure SQL / Snowflake with minimal changes.
-- See README "Cloud Deployment Notes" for the specific differences.

CREATE TABLE IF NOT EXISTS transactions_clean (
    transaction_id   TEXT PRIMARY KEY,
    timestamp        TEXT NOT NULL,
    amount           REAL NOT NULL,
    currency         TEXT NOT NULL,
    amount_eur       REAL,
    merchant         TEXT,
    account_id       TEXT
);

CREATE TABLE IF NOT EXISTS transactions_rejected (
    transaction_id    TEXT,
    timestamp         TEXT,
    amount            REAL,
    currency          TEXT,
    merchant          TEXT,
    account_id        TEXT,
    rejection_reason  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transaction_anomaly_scores (
    transaction_id   TEXT PRIMARY KEY,
    timestamp        TEXT NOT NULL,
    amount           REAL NOT NULL,
    currency         TEXT NOT NULL,
    amount_eur       REAL,
    merchant         TEXT,
    account_id       TEXT,
    anomaly_score    REAL NOT NULL,
    is_anomaly       INTEGER NOT NULL  -- 1 = flagged anomaly, 0 = normal
);

CREATE INDEX IF NOT EXISTS idx_anomaly_flag ON transaction_anomaly_scores (is_anomaly);
CREATE INDEX IF NOT EXISTS idx_rejection_reason ON transactions_rejected (rejection_reason);
