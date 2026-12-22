"""Generate a reproducible, explicitly simulated passenger demand dataset."""
from pathlib import Path

import numpy as np
import pandas as pd


def generate_dataset(output_path=None, start="2023-01-01", periods=17520, seed=42):
    """Create hourly records for three routes; counts are simulated, not observed."""
    rng = np.random.default_rng(seed)
    times = pd.date_range(start=start, periods=periods, freq="h")
    routes = {"R1": 1.00, "R2": 0.78, "R3": 0.58}
    rows = []
    for route, scale in routes.items():
        for ts in times:
            hour, weekday = ts.hour, ts.day_of_week
            commute = 1.0 + (1.25 if hour in (7, 8, 9, 16, 17, 18) else 0)
            weekend = 0.72 if weekday >= 5 else 1.0
            seasonal = 1 + 0.12 * np.sin(2 * np.pi * ts.day_of_year / 365.25)
            holiday = int((ts.month, ts.day) in {(1, 1), (7, 4), (12, 25)})
            event = int(ts.month == 6 and ts.day in (10, 11))
            level = scale * weekend * seasonal * commute * (0.62 if holiday else 1) * (1.35 if event else 1)
            count = max(0, int(rng.poisson(32 * level) + rng.normal(0, 2)))
            rows.append((route, ts, count, holiday, event, "SIMULATED"))
    frame = pd.DataFrame(rows, columns=["route_id", "timestamp", "passenger_count", "is_holiday", "is_event", "data_source"])
    if output_path is None:
        output_path = Path(__file__).resolve().parents[1] / "data" / "raw" / "synthetic_demand.csv"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False)
    return frame


if __name__ == "__main__":
    data = generate_dataset()
    print(f"Saved {len(data):,} simulated rows")
