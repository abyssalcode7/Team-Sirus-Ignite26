"""Baseline linear regression trained only on the bundled synthetic dataset."""
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import LeaveOneOut, cross_val_predict

from app.data import DATASET

PERIODS = {"morning": 0, "midday": 1, "evening": 2}
_model = None
_metrics = None


def _features(items):
    rows = []
    for item in items:
        route = item["route_id"]
        stop = item["stop_id"]
        if route not in set(DATASET.route_id) or stop not in set(DATASET.stop_id):
            raise ValueError(f"Unknown synthetic route/stop combination: {route}/{stop}")
        if not ((DATASET.route_id == route) & (DATASET.stop_id == stop)).any():
            raise ValueError(f"Stop {stop} is not on route {route}")
        rows.append([int(route[1:]), int(stop[1:]), PERIODS[item["time_period"]]])
    return np.asarray(rows, dtype=float)


def _trained_model():
    global _model, _metrics
    if _model is None:
        x = np.asarray([[int(r[1:]), int(s[1:]), PERIODS[p]] for r, s, p in
                         zip(DATASET.route_id, DATASET.stop_id, DATASET.time_period)], dtype=float)
        y = DATASET.passenger_demand.to_numpy(dtype=float)
        predictions = cross_val_predict(LinearRegression(), x, y, cv=LeaveOneOut())
        _metrics = {"method": "leave_one_out_cross_validation", "mae": float(mean_absolute_error(y, predictions)),
                    "rmse": float(np.sqrt(mean_squared_error(y, predictions))), "r2": float(r2_score(y, predictions))}
        _model = LinearRegression().fit(x, y)
    return _model


def forecast(items):
    model = _trained_model()
    return [{**item, "predicted_demand": max(0, int(round(value)))}
            for item, value in zip(items, model.predict(_features(items)))]


def evaluation_metrics():
    _trained_model()
    return dict(_metrics)
