"""Chronological model comparison and artifact creation."""
from pathlib import Path
import json

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor

from .evaluation import regression_metrics, save_evaluation
from .preprocessing import FEATURES, load_and_preprocess


def train(data_path=None, artifact_dir=None, report_dir=None):
    root = Path(__file__).resolve().parents[1]
    artifact_dir = Path(artifact_dir or root / "models")
    report_dir = Path(report_dir or root / "reports")
    df = load_and_preprocess(data_path)
    # Global timestamp boundaries ensure validation/test are strictly later in time.
    timestamps = sorted(df.timestamp.unique())
    train_end, val_end = timestamps[int(len(timestamps) * .70)], timestamps[int(len(timestamps) * .85)]
    train_df, val_df, test_df = df[df.timestamp < train_end], df[(df.timestamp >= train_end) & (df.timestamp < val_end)], df[df.timestamp >= val_end]
    models = {
        "RandomForestRegressor": RandomForestRegressor(n_estimators=120, min_samples_leaf=2, max_features=0.9, n_jobs=-1, random_state=42),
        "HistGradientBoostingRegressor": HistGradientBoostingRegressor(max_iter=140, learning_rate=0.08, max_leaf_nodes=20, l2_regularization=1.0, random_state=42),
    }
    comparisons = {}
    fitted = {}
    for name, model in models.items():
        model.fit(train_df[FEATURES], train_df.passenger_count)
        pred = model.predict(val_df[FEATURES])
        comparisons[name] = regression_metrics(val_df.passenger_count, pred)
        fitted[name] = model
    selected_name = min(comparisons, key=lambda name: comparisons[name]["mae"])
    selected = fitted[selected_name]
    val_residuals = (val_df.passenger_count.to_numpy() - selected.predict(val_df[FEATURES])).tolist()
    # Test data is touched only after validation-based model selection.
    test_pred = selected.predict(test_df[FEATURES])
    test_metrics = save_evaluation(test_df.passenger_count.to_numpy(), test_pred, report_dir, "test")
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "model_comparison.json").write_text(json.dumps({"validation": comparisons, "selected_model": selected_name, "test": test_metrics}, indent=2), encoding="utf-8")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    metadata = {"model_version": "1.0.0", "model_name": selected_name, "feature_names": FEATURES, "routes": sorted(df.route_id.unique().tolist()), "route_codes": {r: i for i, r in enumerate(sorted(df.route_id.unique()))}, "uncertainty_90_abs_residual": float(pd.Series(val_residuals).abs().quantile(.90)), "residuals": val_residuals}
    joblib.dump({"model": selected, "metadata": metadata}, artifact_dir / "demand_model.joblib")
    (artifact_dir / "metadata.json").write_text(json.dumps({k: v for k, v in metadata.items() if k != "residuals"}, indent=2), encoding="utf-8")
    return {"validation": comparisons, "selected_model": selected_name, "test": test_metrics}


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
