# Passenger demand forecasting

This module creates an explicitly **SIMULATED** hourly passenger dataset, compares two scikit-learn regressors, and offers a reusable prediction function. Synthetic counts are for development and demonstration; they are not actual transit measurements and model scores do not establish real-world performance.

## Windows setup

From the repository root in PowerShell, use Python 3.15 (the current implementation was run with the repository's Python 3.15 environment):

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r ml\requirements.txt
```

Run the following commands from the repository root:

```powershell
python -m ml.src.data_generator
python -m ml.src.train
python -m pytest ml\tests -q
```

Training preprocesses the raw data, makes chronological 70/15/15 train/validation/test splits, chooses the model with the lower validation MAE, then evaluates the selected model on the later test period. Lag and rolling features use prior counts only. Artifacts are written to `ml/models/`, processed data to `ml/data/processed/`, and metrics/plots to `ml/reports/`.

## Prediction integration

After generating data and training, import and call:

```python
from ml.src.predict import predict_demand

result = predict_demand("R1", "2024-12-31T10:00:00", {"is_event": 0})
print(result)
```

The model uses the saved artifact plus raw route history strictly earlier than the requested hour. `additional_features` accepts optional `is_holiday` and `is_event` values. Unknown routes, malformed or non-hour-aligned timestamps, and absent prior history raise `ValueError` with a clear reason. The uncertainty field is the validation set's 90th percentile absolute residual, a symmetric typical error radius rather than a calibrated probabilistic interval.

Example output shape (values below are illustrative, not reported model output):

```json
{
  "route_id": "R1",
  "timestamp": "2024-12-31T10:00:00",
  "predicted_passengers": 34.12,
  "prediction_uncertainty": 12.5,
  "model_version": "1.0.0"
}
```

`ml/reports/model_comparison.json` contains measured validation and test MAE/RMSE after a successful training run. The actual-versus-predicted scatter plot is saved as `ml/reports/test_actual_vs_predicted.png`.
