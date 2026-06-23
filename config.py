"""
config.py
Central configuration for the Financial Transaction Anomaly & Risk Analytics Pipeline.

Keeping configuration in one place (rather than scattered magic numbers/strings
through the codebase) is a basic but important production practice -- it's the
first thing a new developer reading this codebase should be able to find.
"""

import os

# --- API Configuration -------------------------------------------------
# Frankfurter is a free, keyless public exchange-rate API -- used here so the
# project runs end-to-end without requiring anyone to sign up for an API key.
# The APIClient below is written generically enough to support an API-key /
# Bearer-token authenticated API as well (see src/api_client.py), since most
# real business-system APIs (CRM/ERP/payment gateways) require auth.
EXCHANGE_RATE_API_BASE_URL = "https://api.frankfurter.app"
API_KEY = os.environ.get("EXCHANGE_RATE_API_KEY", None)  # optional, not required for Frankfurter

# --- Retry / Reliability Configuration ---------------------------------
API_MAX_RETRIES = 3
API_RETRY_BACKOFF_SECONDS = 2  # exponential backoff multiplier
API_TIMEOUT_SECONDS = 10

# --- Database Configuration ---------------------------------------------
# SQLite is used here so the project runs anywhere with zero setup. The schema
# (see sql/schema.sql) is written in standard ANSI SQL so it ports directly to
# Azure SQL or Snowflake with minimal changes -- see README "Cloud Deployment Notes".
DATABASE_PATH = os.path.join(os.path.dirname(__file__), "data", "transactions.db")

# --- Data Quality Thresholds ---------------------------------------------
MIN_VALID_AMOUNT = 0.01
MAX_VALID_AMOUNT = 1_000_000.00
VALID_CURRENCIES = {"EUR", "USD", "GBP", "CHF", "JPY"}

# --- Anomaly Detection Configuration -------------------------------------
ISOLATION_FOREST_CONTAMINATION = 0.03  # expected proportion of anomalous transactions
RANDOM_SEED = 42

# --- Paths ----------------------------------------------------------------
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
