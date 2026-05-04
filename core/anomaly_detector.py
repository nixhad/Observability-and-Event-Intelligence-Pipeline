"""
Isolation Forest Anomaly Detector
Learns normal log behavior → detects statistical anomalies
"""

import numpy as np
import pandas as pd
import joblib
import os
from datetime import datetime, timedelta
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "isolation_forest.pkl")
SCALER_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "scaler.pkl")


class AnomalyDetector:
    def __init__(self, contamination: float = 0.05, n_estimators: int = 100):
        """
        contamination: expected fraction of anomalies (0.05 = 5%)
        n_estimators: number of trees in the forest
        """
        self.contamination = contamination
        self.n_estimators = n_estimators
        self.model = IsolationForest(
            contamination=contamination,
            n_estimators=n_estimators,
            random_state=42,
        )
        self.scaler = StandardScaler()
        self.is_trained = False
        self.trained_at = None
        self.feature_names = [
            "error_count",
            "warn_count",
            "info_count",
            "total_logs",
            "error_ratio",
            "warn_ratio",
            "unique_messages",
            "burst_score",
        ]

    # ── Feature Engineering ───────────────────────────────────────────────────
    @staticmethod
    def extract_features(df: pd.DataFrame, window_minutes: int = 5) -> pd.DataFrame:
        """
        Convert raw log DataFrame into time-windowed feature vectors.
        Each row = one time window.
        """
        if df.empty:
            return pd.DataFrame()

        df = df.copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["window"] = df["timestamp"].dt.floor(f"{window_minutes}min")

        records = []
        for window, group in df.groupby("window"):
            total = len(group)
            errors = (group["level"] == "ERROR").sum()
            warns  = (group["level"] == "WARN").sum()
            infos  = (group["level"] == "INFO").sum()

            # Burst score: ratio of this window vs rolling mean
            burst = total / max(df.groupby(df["timestamp"].dt.floor(f"{window_minutes}min")).size().mean(), 1)

            records.append({
                "window": window,
                "error_count":     int(errors),
                "warn_count":      int(warns),
                "info_count":      int(infos),
                "total_logs":      int(total),
                "error_ratio":     round(errors / max(total, 1), 4),
                "warn_ratio":      round(warns  / max(total, 1), 4),
                "unique_messages": group["message"].nunique(),
                "burst_score":     round(burst, 4),
            })

        return pd.DataFrame(records)

    # ── Training ──────────────────────────────────────────────────────────────
    def train(self, log_df: pd.DataFrame, window_minutes: int = 5) -> dict:
        """Train Isolation Forest on historical log data."""
        features_df = self.extract_features(log_df, window_minutes)
        if features_df.empty or len(features_df) < 10:
            return {"success": False, "error": "Not enough data to train (need ≥ 10 time windows)"}

        X = features_df[self.feature_names].values
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        self.is_trained = True
        self.trained_at = datetime.utcnow()

        # Save model
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        joblib.dump(self.scaler, SCALER_PATH)

        return {
            "success": True,
            "trained_on": len(features_df),
            "trained_at": self.trained_at,
        }

    def load(self) -> bool:
        """Load saved model from disk."""
        try:
            if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
                self.model = joblib.load(MODEL_PATH)
                self.scaler = joblib.load(SCALER_PATH)
                self.is_trained = True
                self.trained_at = datetime.utcfromtimestamp(os.path.getmtime(MODEL_PATH))
                return True
        except Exception:
            pass
        return False

    # ── Prediction ────────────────────────────────────────────────────────────
    def predict(self, log_df: pd.DataFrame, window_minutes: int = 5) -> pd.DataFrame:
        """
        Predict anomaly scores for each time window.
        Returns DataFrame with columns: window, features..., anomaly_score, is_anomaly
        """
        if not self.is_trained:
            self.load()
        if not self.is_trained:
            return pd.DataFrame()

        features_df = self.extract_features(log_df, window_minutes)
        if features_df.empty:
            return pd.DataFrame()

        X = features_df[self.feature_names].values
        X_scaled = self.scaler.transform(X)

        features_df["anomaly_score"] = self.model.decision_function(X_scaled)
        features_df["is_anomaly"] = self.model.predict(X_scaled) == -1
        # Normalize score to 0-1 range (1 = most anomalous)
        features_df["anomaly_score_norm"] = 1 - (
            (features_df["anomaly_score"] - features_df["anomaly_score"].min()) /
            (features_df["anomaly_score"].max() - features_df["anomaly_score"].min() + 1e-9)
        )
        return features_df

    def score_current(self, recent_df: pd.DataFrame) -> dict:
        """Get anomaly score for the most recent window."""
        preds = self.predict(recent_df)
        if preds.empty:
            return {"is_anomaly": False, "score": 0.0, "reason": "No data"}

        latest = preds.sort_values("window").iloc[-1]
        reason = self._explain(latest)
        return {
            "is_anomaly": bool(latest["is_anomaly"]),
            "score": round(float(latest["anomaly_score_norm"]), 3),
            "raw_score": round(float(latest["anomaly_score"]), 4),
            "error_count": int(latest["error_count"]),
            "error_ratio": float(latest["error_ratio"]),
            "burst_score": float(latest["burst_score"]),
            "reason": reason,
        }

    @staticmethod
    def _explain(row) -> str:
        reasons = []
        if row["error_ratio"] > 0.3:
            reasons.append(f"High error ratio ({row['error_ratio']*100:.0f}%)")
        if row["burst_score"] > 3:
            reasons.append(f"Log volume spike (burst={row['burst_score']:.1f}x normal)")
        if row["error_count"] > 20:
            reasons.append(f"High error count ({int(row['error_count'])} errors)")
        return " | ".join(reasons) if reasons else "Statistical deviation from baseline"


# ── Demo anomaly data ─────────────────────────────────────────────────────────
def generate_demo_anomaly_scores(n_points: int = 48) -> pd.DataFrame:
    """Generate sample anomaly score timeline for demo mode."""
    import random
    now = datetime.utcnow()
    rows = []
    for i in range(n_points):
        t = now - timedelta(hours=n_points - i)
        # Inject 3 anomalies
        if i in [10, 28, 40]:
            score = round(random.uniform(0.72, 0.95), 3)
            is_anomaly = True
        else:
            score = round(random.uniform(0.05, 0.35), 3)
            is_anomaly = False
        rows.append({
            "window": t,
            "anomaly_score_norm": score,
            "is_anomaly": is_anomaly,
            "error_count": random.randint(20, 60) if is_anomaly else random.randint(0, 5),
            "error_ratio": round(random.uniform(0.3, 0.7), 2) if is_anomaly else round(random.uniform(0, 0.05), 2),
            "burst_score": round(random.uniform(3, 6), 1) if is_anomaly else round(random.uniform(0.8, 1.5), 1),
        })
    return pd.DataFrame(rows)
