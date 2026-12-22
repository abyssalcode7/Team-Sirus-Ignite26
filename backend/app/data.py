"""Deterministic, entirely synthetic sample transport data for demos and tests."""
import pandas as pd

SYNTHETIC_DATA_NOTICE = "All records are generated synthetic examples; no real APSRTC or operational data is included."


def build_dataset() -> pd.DataFrame:
    """Build a small reproducible route/stop/time-period dataset."""
    rows = []
    routes = {"R1": [("S1", 1.0), ("S2", 1.25)], "R2": [("S3", 0.85), ("S4", 1.1)]}
    periods = [("morning", 1.45), ("midday", 0.8), ("evening", 1.3)]
    for route_i, (route, stops) in enumerate(routes.items()):
        for stop_i, (stop, factor) in enumerate(stops):
            for period_i, (period, period_factor) in enumerate(periods):
                demand = int(round((32 + route_i * 8 + stop_i * 11) * factor * period_factor))
                rows.append({"route_id": route, "stop_id": stop, "time_period": period,
                             "passenger_demand": demand, "available_buses": 4 if route == "R1" else 3,
                             "bus_capacity": 40, "travel_time_minutes": 24 + route_i * 7 + stop_i * 4})
    return pd.DataFrame(rows)


DATASET = build_dataset()
