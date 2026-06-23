"""
pipeline.py

Main entry point. Orchestrates the full pipeline end to end:

  1. Generate (or load) raw transaction data
  2. Fetch exchange rates via REST API (with retry/error handling)
  3. Enrich transactions with EUR-normalised amounts
  4. Validate and clean the data (reject + log bad rows)
  5. Run Isolation Forest anomaly detection on clean data
  6. Persist clean transactions, rejected rows, and anomaly scores to SQL
  7. Print a short, plain-language summary -- the "non-technical audience"
     view of what the pipeline just did

Run with:  python pipeline.py
"""

import logging
import os
import sys

import config
from src.api_client import ExchangeRateAPIClient
from src.data_generator import generate_transactions
from src.etl import enrich_with_exchange_rates, validate_and_clean
from src.anomaly_detector import detect_anomalies
from src import database


def setup_logging():
    os.makedirs(config.LOG_DIR, exist_ok=True)
    log_file = os.path.join(config.LOG_DIR, "pipeline.log")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main():
    setup_logging()
    logger = logging.getLogger("financial_pipeline.main")
    logger.info("=== Financial Transaction Anomaly & Risk Analytics Pipeline: starting run ===")

    os.makedirs(config.DATA_DIR, exist_ok=True)
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    # 1. Generate synthetic source data (stand-in for a real transactions feed)
    raw_df = generate_transactions(n=1000)

    # 2. Fetch exchange rates via REST API
    logger.info("Fetching exchange rates from REST API...")
    api_client = ExchangeRateAPIClient()
    rates = api_client.get_latest_rates(base_currency="EUR")
    if not rates:
        logger.warning("No exchange rates retrieved -- amount_eur will be null for non-EUR transactions.")
    else:
        logger.info(f"Retrieved exchange rates for {len(rates)} currencies.")

    # 3. Enrich with EUR-normalised amounts
    enriched_df = enrich_with_exchange_rates(raw_df, rates, base_currency="EUR")

    # 4. Validate and clean
    clean_df, rejected_df = validate_and_clean(enriched_df)

    # 5. Anomaly detection on clean data
    scored_df = detect_anomalies(clean_df)

    # 6. Persist to SQL
    database.initialise_schema()
    database.write_clean_transactions(clean_df)
    database.write_rejected_transactions(rejected_df)
    database.write_anomaly_scores(scored_df[[
        "transaction_id", "timestamp", "amount", "currency", "amount_eur",
        "merchant", "account_id", "anomaly_score", "is_anomaly"
    ]])

    # 7. Plain-language summary for non-technical stakeholders
    n_total = len(raw_df)
    n_rejected = len(rejected_df)
    n_flagged = int(scored_df["is_anomaly"].sum()) if not scored_df.empty else 0

    summary = (
        f"\nPipeline run summary\n"
        f"--------------------\n"
        f"Transactions processed:         {n_total}\n"
        f"Rejected (data quality issues): {n_rejected}\n"
        f"Flagged as anomalous:           {n_flagged}\n"
        f"Results stored in:              {config.DATABASE_PATH}\n"
        f"Full log:                       {os.path.join(config.LOG_DIR, 'pipeline.log')}\n"
    )
    logger.info(summary)
    print(summary)

    # Quick interrogation of the results via SQL, demonstrating the
    # "querying, validating, interrogating data" skill directly.
    top_anomalies = database.query_top_anomalies(limit=5)
    if not top_anomalies.empty:
        print("Top 5 most anomalous transactions:")
        print(top_anomalies.to_string(index=False))

    rejection_summary = database.query_rejection_summary()
    if not rejection_summary.empty:
        print("\nRejection breakdown:")
        print(rejection_summary.to_string(index=False))

    logger.info("=== Pipeline run complete ===")


if __name__ == "__main__":
    main()
