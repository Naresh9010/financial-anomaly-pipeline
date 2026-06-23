# Financial Transaction Anomaly & Risk Analytics Pipeline

A Python pipeline that ingests transaction data, enriches it with live exchange
rates pulled from a REST API, validates and cleans it, flags anomalous
transactions using an Isolation Forest model, and stores everything in a SQL
database for querying and reporting.

## What this project demonstrates

This was built specifically to show real, runnable proficiency in the areas
below -- not just resume keywords:

| Skill | Where it shows up |
|---|---|
| Production-level Python | `pipeline.py`, `src/` modules -- structured, logged, error-handled |
| Consuming REST APIs (errors, auth, retries) | `src/api_client.py` |
| Building/maintaining ETL pipelines | `src/etl.py`, `pipeline.py` |
| Writing & optimising SQL | `sql/schema.sql`, queries in `src/database.py` |
| Troubleshooting data issues | Every rejected row is logged with a specific reason, not silently dropped |
| Documentation for technical & non-technical audiences | This README + the plain-language summary the pipeline prints on every run |
| Git / version control | This repo |

## How it works

```
Synthetic transaction data  ──┐
                               ├──► ETL (validate, clean, enrich) ──► Isolation Forest ──► SQL (SQLite)
Exchange Rate REST API ───────┘                                                              │
                                                                                               ▼
                                                                                   Query results / reporting
```

1. **`src/data_generator.py`** generates a synthetic transaction dataset (no
   real financial data is used anywhere in this project), with deliberately
   injected data quality issues and a small number of unusually large
   ("anomalous") transactions, so there's something real for the pipeline to
   catch.
2. **`src/api_client.py`** fetches live exchange rates from a free public REST
   API (frankfurter.app), with retry logic (exponential backoff), timeout
   handling, and support for API-key/Bearer-token authentication (not needed
   for this particular API, but the same client pattern is what you'd use for
   an authenticated CRM/ERP/payments API).
3. **`src/etl.py`** validates every transaction against explicit rules
   (missing amounts, out-of-range amounts, invalid currency codes, duplicate
   transaction IDs) and converts amounts to EUR using the fetched rates.
   Rejected rows are kept (with a reason), not discarded.
4. **`src/anomaly_detector.py`** fits an Isolation Forest on the clean data
   and flags the most unusual transactions.
5. **`src/database.py`** writes clean transactions, rejected transactions, and
   anomaly scores to a SQL database, and includes example queries
   ("interrogating data" -- top anomalies, rejection breakdown by reason).
6. **`pipeline.py`** orchestrates all of the above and prints a short,
   plain-language summary at the end -- the kind of output a non-technical
   stakeholder could read and understand without seeing any code.

## Running it

```bash
pip install -r requirements.txt
python pipeline.py
```

Example output:

```
Pipeline run summary
--------------------
Transactions processed:         1000
Rejected (data quality issues): 20
Flagged as anomalous:           30
Results stored in:              data/transactions.db
Full log:                       logs/pipeline.log
```

You can then query `data/transactions.db` directly with any SQLite client, or
extend `src/database.py` with more queries.

## Project structure

```
financial-anomaly-pipeline/
├── pipeline.py              # main entry point / orchestration
├── config.py                # all configuration in one place
├── requirements.txt
├── sql/
│   └── schema.sql           # table definitions (standard ANSI SQL)
├── src/
│   ├── api_client.py        # REST API consumption, retries, auth
│   ├── data_generator.py    # synthetic data generation
│   ├── etl.py                # validation, cleaning, enrichment
│   ├── anomaly_detector.py  # Isolation Forest model
│   └── database.py          # SQL read/write + example queries
├── data/                    # SQLite DB lives here (gitignored)
├── logs/                    # pipeline.log (gitignored)
└── output/                  # reserved for exported reports
```

## Cloud deployment notes (Azure / Snowflake)

The SQL in `sql/schema.sql` is written in plain ANSI SQL specifically so it
ports to a real cloud data warehouse with minimal changes:

- **Azure SQL**: swap `src/database.py`'s `sqlite3.connect()` for `pyodbc` or
  SQLAlchemy with the `mssql+pyodbc` driver; the schema and queries need no
  changes. `amount_eur REAL` would become `FLOAT` in T-SQL.
- **Snowflake**: swap the connection for the `snowflake-connector-python`
  package; the `INTEGER`/`TEXT`/`REAL` types map directly to Snowflake's
  `NUMBER`/`VARCHAR`/`FLOAT`.

This wasn't built directly against Azure/Snowflake (no cloud account was used
for this project), but the schema and query layer were deliberately kept
portable rather than relying on SQLite-specific syntax.

## Honest limitations

- Uses synthetic transaction data, not a real banking/payments feed.
- The exchange-rate API used (frankfurter.app) doesn't require authentication
  -- the auth support in `api_client.py` is written generically so it would
  work against an authenticated API, but it hasn't been tested against one.
- Isolation Forest flags *statistically* unusual transactions; it has no
  concept of actual fraud and would need labelled data and proper evaluation
  before being treated as a fraud detector in a real system.
