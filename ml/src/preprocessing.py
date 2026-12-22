"""Cleaning and leakage-safe temporal feature engineering."""
from pathlib import Path

import numpy as np
import pandas as pd

FEATURES = ["route_code", "weekday", "hour", "is_weekend", "is_peak", "is_holiday", "is_event", "lag_1", "lag_24", "rolling_24"]


def clean_data(frame):
    frame = frame.copy()
    required = {"route_id", "timestamp", "passenger_count"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame["passenger_count"] = pd.to_numeric(frame["passenger_count"], errors="coerce")
    frame = frame.dropna(subset=["route_id", "timestamp"]).sort_values(["route_id", "timestamp"])
    frame = frame.drop_duplicates(["route_id", "timestamp"], keep="last")
    # Forward-fill only from earlier observations; leading missing counts become zero.
    frame["passenger_count"] = frame.groupby("route_id")["passenger_count"].ffill().fillna(0).clip(lower=0)
    for col in ("is_holiday", "is_event"):
        if col not in frame:
            frame[col] = 0
        frame[col] = pd.to_numeric(frame[col], errors="coerce").fillna(0).astype(int)
    return frame.reset_index(drop=True)


def add_features(frame):
    """Lag/rolling values use only counts at earlier timestamps."""
    frame = clean_data(frame)
    frame["weekday"] = frame.timestamp.dt.day_of_week
    frame["hour"] = frame.timestamp.dt.hour
    frame["is_weekend"] = (frame.weekday >= 5).astype(int)
    frame["is_peak"] = frame.hour.isin([7, 8, 9, 16, 17, 18]).astype(int)
    routes = {route: idx for idx, route in enumerate(sorted(frame.route_id.unique()))}
    frame["route_code"] = frame.route_id.map(routes).astype(int)
    grouped = frame.groupby("route_id", sort=False)["passenger_count"]
    frame["lag_1"] = grouped.shift(1)
    frame["lag_24"] = grouped.shift(24)
    frame["rolling_24"] = grouped.transform(lambda s: s.shift(1).rolling(24, min_periods=1).mean())
    return frame


def load_and_preprocess(input_path=None, output_path=None):
    root = Path(__file__).resolve().parents[1]
    input_path = Path(input_path or root / "data/raw/synthetic_demand.csv")
    output_path = Path(output_path or root / "data/processed/demand_features.csv")
    featured = add_features(pd.read_csv(input_path))
    featured = featured.dropna(subset=["lag_1", "lag_24", "rolling_24"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    featured.to_csv(output_path, index=False)
    return featured
