"""
src/database.py

Handles all SQL storage for the pipeline: schema creation, writing clean
transactions, writing rejected rows for review, and writing anomaly scores.

Uses SQLite so the project runs anywhere with zero setup -- but every query
is written in standard ANSI SQL with no SQLite-only syntax, specifically so
it ports cleanly to Azure SQL or Snowflake (see README "Cloud Deployment
Notes" for the small set of changes that would be needed).
"""

import logging
import os
import sqlite3
import pandas as pd

import config

logger = logging.getLogger("financial_pipeline.database")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(PROJECT_ROOT, "sql", "schema.sql")


def get_connection() -> sqlite3.Connection:
    return sqlite3.connect(config.DATABASE_PATH)


def initialise_schema():
    """Creates tables if they don't already exist. Safe to run repeatedly."""
    with get_connection() as conn:
        with open(SCHEMA_PATH) as f:
            schema_sql = f.read()
        conn.executescript(schema_sql)
        logger.info("Database schema initialised.")


def write_clean_transactions(df: pd.DataFrame):
    with get_connection() as conn:
        df.to_sql("transactions_clean", conn, if_exists="append", index=False)
    logger.info(f"Wrote {len(df)} clean transactions to transactions_clean.")


def write_rejected_transactions(df: pd.DataFrame):
    if df.empty:
        return
    # transactions_rejected has a fixed schema (see sql/schema.sql) that
    # doesn't include amount_eur, since rejected rows haven't passed
    # validation and their EUR-converted amount isn't trustworthy yet.
    columns_to_write = ["transaction_id", "timestamp", "amount", "currency",
                         "merchant", "account_id", "rejection_reason"]
    df_to_write = df[[c for c in columns_to_write if c in df.columns]]
    with get_connection() as conn:
        df_to_write.to_sql("transactions_rejected", conn, if_exists="append", index=False)
    logger.info(f"Wrote {len(df_to_write)} rejected transactions to transactions_rejected.")


def write_anomaly_scores(df: pd.DataFrame):
    with get_connection() as conn:
        df.to_sql("transaction_anomaly_scores", conn, if_exists="append", index=False)
    logger.info(f"Wrote {len(df)} anomaly-scored transactions to transaction_anomaly_scores.")


def query_top_anomalies(limit: int = 10) -> pd.DataFrame:
    """
    Example of the 'querying, validating, and interrogating data' skill the
    JD calls out directly -- a plain SQL query against the stored results.
    """
    query = """
        SELECT transaction_id, timestamp, amount, currency, amount_eur,
               merchant, account_id, anomaly_score, is_anomaly
        FROM transaction_anomaly_scores
        WHERE is_anomaly = 1
        ORDER BY anomaly_score ASC
        LIMIT ?
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=(limit,))


def query_rejection_summary() -> pd.DataFrame:
    query = """
        SELECT rejection_reason, COUNT(*) AS count
        FROM transactions_rejected
        GROUP BY rejection_reason
        ORDER BY count DESC
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)
