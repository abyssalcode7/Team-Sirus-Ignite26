"""Regression metrics and diagnostic report/plot helpers."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error


def regression_metrics(actual, predicted):
    return {"mae": float(mean_absolute_error(actual, predicted)), "rmse": float(np.sqrt(mean_squared_error(actual, predicted)))}


def save_evaluation(actual, predicted, report_dir, prefix="test"):
    path = Path(report_dir)
    path.mkdir(parents=True, exist_ok=True)
    metrics = regression_metrics(actual, predicted)
    (path / f"{prefix}_metrics.json").write_text(__import__("json").dumps(metrics, indent=2), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(actual, predicted, alpha=0.25, s=9)
    bounds = [min(float(np.min(actual)), float(np.min(predicted))), max(float(np.max(actual)), float(np.max(predicted)))]
    ax.plot(bounds, bounds, "r--")
    ax.set(xlabel="Actual passengers", ylabel="Predicted passengers", title=f"{prefix.title()} actual vs predicted")
    fig.tight_layout()
    fig.savefig(path / f"{prefix}_actual_vs_predicted.png", dpi=140)
    plt.close(fig)
    return metrics
