"""
src/data_generator.py

Generates a synthetic transaction dataset to stand in for a real source system
(e.g. a payments platform or banking API). This is clearly synthetic data --
no real financial data is used or implied anywhere in this project.

Includes deliberately injected data quality issues (missing fields, duplicate
transaction IDs, out-of-range amounts) and a small number of deliberately
anomalous transactions, so the ETL validation and anomaly detection stages
downstream have something real to catch.
"""

import random
import uuid
import logging
from datetime import datetime, timedelta

import pandas as pd

import config

logger = logging.getLogger("financial_pipeline.data_generator")

random.seed(config.RANDOM_SEED)

MERCHANTS = [
    "Grocery Mart", "Tech Store Online", "City Transit", "Coffee House",
    "Utility Co", "Streaming Service", "Pharmacy Plus", "Hardware Supply",
    "Bookshop Central", "Fuel Station",
]


def _random_timestamp(days_back: int = 90) -> str:
    delta = timedelta(
        days=random.randint(0, days_back),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
    )
    return (datetime.utcnow() - delta).isoformat()


def generate_transactions(n: int = 1000, anomaly_rate: float = 0.03) -> pd.DataFrame:
    """
    Generates n synthetic transactions, with a small proportion of anomalies
    (unusually large amounts) and a small proportion of data quality issues
    (missing values, duplicate IDs, invalid currencies, out-of-range amounts).
    """
    records = []
    n_anomalies = int(n * anomaly_rate)

    for i in range(n):
        txn_id = str(uuid.uuid4())
        amount = round(random.uniform(5, 500), 2)
        currency = random.choice(list(config.VALID_CURRENCIES))
        merchant = random.choice(MERCHANTS)
        timestamp = _random_timestamp()

        records.append({
            "transaction_id": txn_id,
            "timestamp": timestamp,
            "amount": amount,
            "currency": currency,
            "merchant": merchant,
            "account_id": f"ACC{random.randint(1000, 1050)}",
        })

    # Inject anomalies: unusually large transactions
    for _ in range(n_anomalies):
        idx = random.randint(0, n - 1)
        records[idx]["amount"] = round(random.uniform(5000, 50000), 2)

    # Inject data quality issues deliberately, so the ETL stage has real
    # problems to catch rather than validating against clean data only.
    quality_issue_count = max(1, int(n * 0.02))
    for _ in range(quality_issue_count):
        idx = random.randint(0, n - 1)
        issue_type = random.choice(["missing_amount", "duplicate_id", "bad_currency", "negative_amount"])

        if issue_type == "missing_amount":
            records[idx]["amount"] = None
        elif issue_type == "duplicate_id":
            other_idx = random.randint(0, n - 1)
            records[idx]["transaction_id"] = records[other_idx]["transaction_id"]
        elif issue_type == "bad_currency":
            records[idx]["currency"] = "XYZ"  # not a real currency code
        elif issue_type == "negative_amount":
            records[idx]["amount"] = -abs(records[idx]["amount"] or 10)

    df = pd.DataFrame(records)
    logger.info(f"Generated {len(df)} synthetic transactions "
                f"({n_anomalies} amount anomalies, {quality_issue_count} data quality issues injected)")
    return df
