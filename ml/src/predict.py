"""Load the saved model and return a stable structured demand prediction."""
from pathlib import Path

import joblib
import pandas as pd

from .preprocessing import add_features

ROOT = Path(__file__).resolve().parents[1]


def predict_demand(route_id, timestamp, additional_features=None, artifact_path=None, history_path=None):
    """Predict one route/hour using only history preceding the requested timestamp."""
    artifact = joblib.load(artifact_path or ROOT / "models/demand_model.joblib")
    metadata = artifact["metadata"]
    if route_id not in metadata["routes"]:
        raise ValueError(f"Unknown route_id {route_id!r}; valid routes: {metadata['routes']}")
    try:
        ts = pd.Timestamp(timestamp)
    except Exception as exc:
        raise ValueError("timestamp must be a valid date/time") from exc
    if pd.isna(ts):
        raise ValueError("timestamp must be a valid date/time")
    if ts.tz is not None:
        ts = ts.tz_localize(None)
    if ts != ts.floor("h"):
        raise ValueError("timestamp must be aligned to an hour")
    history_path = Path(history_path or ROOT / "data/raw/synthetic_demand.csv")
    history = pd.read_csv(history_path)
    if not {"route_id", "timestamp", "passenger_count"}.issubset(history.columns):
        raise ValueError("history file must contain route_id, timestamp, and passenger_count")
    history["timestamp"] = pd.to_datetime(history.timestamp, errors="coerce")
    history = history[(history.route_id == route_id) & (history.timestamp < ts)].copy()
    if history.empty:
        raise ValueError("No historical data exists before timestamp for this route")
    if additional_features is not None and not isinstance(additional_features, dict):
        raise ValueError("additional_features must be a dictionary or None")
    extra = additional_features or {}
    if any(key not in {"is_holiday", "is_event"} for key in extra):
        raise ValueError("additional_features supports only is_holiday and is_event")
    history = history.dropna(subset=["timestamp"]).sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    history["passenger_count"] = pd.to_numeric(history.passenger_count, errors="coerce").ffill().fillna(0).clip(lower=0)
    counts = history.set_index("timestamp").passenger_count
    last_ts = counts.index[-1]
    if last_ts != last_ts.floor("h"):
        raise ValueError("historical timestamps must be aligned to an hour")
    # Roll the model forward hour by hour so every lag represents the matching
    # preceding hour, even when the requested date is well beyond stored history.
    hourly = counts.reindex(pd.date_range(counts.index[0], last_ts, freq="h")).ffill().fillna(0)
    route_code = metadata["route_codes"][route_id]
    value = None
    current = last_ts
    while current < ts:
        current += pd.Timedelta(hours=1)
        past = hourly.loc[hourly.index < current].tail(24).to_numpy(dtype=float)
        lag_1 = float(past[-1]) if len(past) else 0.0
        lag_24 = float(past[-24]) if len(past) >= 24 else 0.0
        is_requested_hour = current == ts
        holiday = extra.get("is_holiday", int((current.month, current.day) in {(1, 1), (7, 4), (12, 25)})) if is_requested_hour else int((current.month, current.day) in {(1, 1), (7, 4), (12, 25)})
        event = extra.get("is_event", 0) if is_requested_hour else 0
        row = {"route_code": route_code, "weekday": current.day_of_week, "hour": current.hour,
               "is_weekend": int(current.day_of_week >= 5), "is_peak": int(current.hour in [7, 8, 9, 16, 17, 18]),
               "is_holiday": holiday, "is_event": event, "lag_1": lag_1, "lag_24": lag_24,
               "rolling_24": float(past.mean()) if len(past) else 0.0}
        x = pd.DataFrame([{name: row[name] for name in metadata["feature_names"]}], columns=metadata["feature_names"])
        value = max(0.0, float(artifact["model"].predict(x)[0]))
        hourly.loc[current] = value
    return {"route_id": route_id, "timestamp": ts.isoformat(), "predicted_passengers": round(value, 2),
            "prediction_uncertainty": round(float(metadata["uncertainty_90_abs_residual"]), 2), "model_version": metadata["model_version"]}
