"""
src/etl.py

ETL logic: cleans, validates, and transforms raw transaction data before it's
stored and scored for anomalies.

This is the "troubleshoot pipeline and data issues" / "data validation"
portion of the pipeline -- every row that fails a check is logged with a
specific reason, not just silently dropped, so issues are traceable.
"""

import logging
import pandas as pd

import config

logger = logging.getLogger("financial_pipeline.etl")


def enrich_with_exchange_rates(df: pd.DataFrame, rates: dict, base_currency: str = "EUR") -> pd.DataFrame:
    """
    Adds an `amount_eur` column using exchange rates fetched from the REST API.
    If rates are unavailable (e.g. API failed), the column is left null and
    affected rows are flagged rather than the pipeline crashing.
    """
    df = df.copy()

    def convert(row):
        if row["currency"] == base_currency:
            return row["amount"]
        rate = rates.get(row["currency"])
        if rate is None or pd.isna(row["amount"]):
            return None
        # rates are quoted as "1 base_currency = rate target_currency",
        # so converting back to base currency means dividing.
        return round(row["amount"] / rate, 2)

    df["amount_eur"] = df.apply(convert, axis=1)
    return df


def validate_and_clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validates each transaction against data quality rules. Returns a tuple of
    (clean_df, rejected_df) -- rejected rows carry a `rejection_reason` column
    so issues can be reviewed and reconciled rather than silently dropped.
    """
    df = df.copy()
    rejection_reasons = pd.Series([None] * len(df), index=df.index, dtype="object")

    # Rule 1: amount must be present
    missing_amount = df["amount"].isna()
    rejection_reasons[missing_amount] = "missing_amount"

    # Rule 2: amount must be within a plausible range
    out_of_range = (~missing_amount) & (
        (df["amount"] < config.MIN_VALID_AMOUNT) | (df["amount"] > config.MAX_VALID_AMOUNT)
    )
    rejection_reasons[out_of_range & rejection_reasons.isna()] = "amount_out_of_range"

    # Rule 3: currency must be one of the supported, known codes
    bad_currency = ~df["currency"].isin(config.VALID_CURRENCIES)
    rejection_reasons[bad_currency & rejection_reasons.isna()] = "invalid_currency"

    # Rule 4: transaction_id must be unique (duplicates are a data integrity issue)
    duplicate_mask = df["transaction_id"].duplicated(keep="first")
    rejection_reasons[duplicate_mask & rejection_reasons.isna()] = "duplicate_transaction_id"

    df["rejection_reason"] = rejection_reasons

    clean_df = df[df["rejection_reason"].isna()].drop(columns=["rejection_reason"]).copy()
    rejected_df = df[df["rejection_reason"].notna()].copy()

    logger.info(f"Validation complete: {len(clean_df)} clean rows, {len(rejected_df)} rejected rows")
    if len(rejected_df) > 0:
        reason_counts = rejected_df["rejection_reason"].value_counts().to_dict()
        logger.warning(f"Rejection breakdown: {reason_counts}")

    return clean_df, rejected_df
