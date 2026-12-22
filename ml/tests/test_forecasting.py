import numpy as np
import pandas as pd
import pytest
import joblib

from ml.src.preprocessing import add_features, clean_data
from ml.src.evaluation import regression_metrics
from ml.src.predict import predict_demand


class RecordingModel:
    calls = []

    def __init__(self):
        pass

    def predict(self, frame):
        type(self).calls.append(frame.iloc[0].to_dict())
        return np.array([10.0])


def test_lags_and_rolling_use_past_only():
    frame = pd.DataFrame({"route_id": ["R1"] * 26, "timestamp": pd.date_range("2024-01-01", periods=26, freq="h"), "passenger_count": np.arange(26)})
    featured = add_features(frame)
    assert featured.loc[25, "lag_1"] == 24
    assert featured.loc[25, "lag_24"] == 1
    assert featured.loc[25, "rolling_24"] == pytest.approx(12.5)


def test_cleaning_fills_missing_counts_and_deduplicates():
    frame = pd.DataFrame({"route_id": ["R1", "R1", "R1"], "timestamp": ["2024-01-01", "2024-01-02", "2024-01-02"], "passenger_count": [4, None, 10]})
    result = clean_data(frame)
    assert len(result) == 2
    assert result.passenger_count.notna().all()


def test_missing_count_fill_does_not_use_future_value():
    frame = pd.DataFrame({"route_id": ["R1"] * 3, "timestamp": pd.date_range("2024-01-01", periods=3, freq="h"), "passenger_count": [4, None, 10]})
    assert clean_data(frame).passenger_count.tolist() == [4, 4, 10]


def test_future_prediction_recurses_and_uses_saved_route_code(tmp_path):
    RecordingModel.calls = []
    routes = ["R1", "R2"]
    model = RecordingModel()
    artifact = {"model": model, "metadata": {"routes": routes, "route_codes": {"R1": 0, "R2": 1},
                "feature_names": ["route_code", "weekday", "hour", "is_weekend", "is_peak", "is_holiday", "is_event", "lag_1", "lag_24", "rolling_24"],
                "uncertainty_90_abs_residual": 3.0, "model_version": "test"}}
    model_path, history_path = tmp_path / "model.joblib", tmp_path / "history.csv"
    joblib.dump(artifact, model_path)
    times = pd.date_range("2024-01-01", periods=48, freq="h")
    pd.DataFrame([{"route_id": route, "timestamp": ts, "passenger_count": 5} for route in routes for ts in times]).to_csv(history_path, index=False)

    result = predict_demand("R2", times[-1] + pd.Timedelta(hours=30), artifact_path=model_path, history_path=history_path)

    assert result["predicted_passengers"] == 10
    assert result["prediction_uncertainty"] == 3
    assert len(RecordingModel.calls) == 30
    assert all(row["route_code"] == 1 for row in RecordingModel.calls)


def test_invalid_additional_features_raise_value_error(tmp_path):
    model_path, history_path = tmp_path / "model.joblib", tmp_path / "history.csv"
    joblib.dump({"model": RecordingModel(), "metadata": {"routes": ["R1"], "route_codes": {"R1": 0}, "feature_names": [], "uncertainty_90_abs_residual": 0, "model_version": "test"}}, model_path)
    pd.DataFrame({"route_id": ["R1"], "timestamp": ["2024-01-01"], "passenger_count": [5]}).to_csv(history_path, index=False)
    with pytest.raises(ValueError, match="dictionary or None"):
        predict_demand("R1", "2024-01-02", "bad", model_path, history_path)


def test_metrics():
    assert regression_metrics([1, 2, 3], [2, 2, 5]) == {"mae": pytest.approx(1), "rmse": pytest.approx((5 / 3) ** .5)}
