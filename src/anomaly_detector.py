"""
src/anomaly_detector.py

Applies an Isolation Forest model to flag anomalous transactions based on
amount (in EUR, after currency normalisation) and a couple of derived
features. Isolation Forest is well suited here because it doesn't require
labelled fraud/anomaly data -- it learns what "normal" looks like and flags
points that are easy to isolate (i.e. unusual) from the rest.
"""

import logging
import pandas as pd
from sklearn.ensemble import IsolationForest

import config

logger = logging.getLogger("financial_pipeline.anomaly_detector")


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Builds the feature set the model trains on. Kept deliberately simple and
    explainable: transaction amount, and how far the amount deviates from
    that account's typical transaction size.
    """
    features = pd.DataFrame(index=df.index)
    features["amount_eur"] = df["amount_eur"]

    account_avg = df.groupby("account_id")["amount_eur"].transform("mean")
    features["deviation_from_account_avg"] = (df["amount_eur"] - account_avg).abs()

    return features.fillna(0)


def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fits an Isolation Forest on the transaction set and returns the input
    DataFrame with two new columns: anomaly_score and is_anomaly.

    anomaly_score: lower (more negative) = more anomalous.
    is_anomaly: 1 if flagged, 0 otherwise.
    """
    if df.empty:
        logger.warning("No clean transactions available for anomaly detection.")
        return df.assign(anomaly_score=pd.Series(dtype=float), is_anomaly=pd.Series(dtype=int))

    features = _build_features(df)

    model = IsolationForest(
        contamination=config.ISOLATION_FOREST_CONTAMINATION,
        random_state=config.RANDOM_SEED,
        n_estimators=200,
    )
    model.fit(features)

    scores = model.decision_function(features)
    predictions = model.predict(features)  # -1 = anomaly, 1 = normal

    result = df.copy()
    result["anomaly_score"] = scores
    result["is_anomaly"] = (predictions == -1).astype(int)

    n_flagged = result["is_anomaly"].sum()
    logger.info(f"Anomaly detection complete: {n_flagged} of {len(result)} transactions flagged "
                f"({n_flagged / len(result):.1%}).")

    return result
