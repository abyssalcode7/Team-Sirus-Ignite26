from app.data import DATASET
from app.services.forecasting import evaluation_metrics, forecast
import pytest

from app.services.optimization import compare, optimize
from app.services.simulation import simulate


def test_synthetic_dataset_has_documented_fields():
    assert len(DATASET) > 0
    assert {"route_id", "stop_id", "time_period", "passenger_demand", "available_buses",
            "bus_capacity", "travel_time_minutes"}.issubset(DATASET.columns)


def test_forecast_and_metrics():
    items = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning"}]
    result = forecast(items)
    assert result[0]["predicted_demand"] >= 0
    metrics = evaluation_metrics()
    assert metrics["method"] == "leave_one_out_cross_validation"
    assert metrics["mae"] >= 0 and metrics["rmse"] >= 0


def test_forecast_rejects_stop_on_wrong_route():
    try:
        forecast([{"route_id": "R1", "stop_id": "S3", "time_period": "morning"}])
    except ValueError as exc:
        assert "not on route" in str(exc)
    else:
        raise AssertionError("invalid route/stop pair should be rejected")


def test_optimizer_respects_bus_limits_and_capacity():
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 75,
             "available_buses": 2, "bus_capacity": 40, "travel_time_minutes": 30}]
    result = optimize(rows)
    allocation = result["allocations"][0]
    assert 0 <= allocation["allocated_buses"] <= 2
    assert allocation["demand_served"] <= allocation["allocated_buses"] * 40
    assert allocation["explanation"]
    assert "available_buses" in allocation["constraints"][0]


def test_optimizer_shares_route_inventory_between_stops_in_same_period():
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 10,
             "available_buses": 1, "bus_capacity": 40, "travel_time_minutes": 20},
            {"route_id": "R1", "stop_id": "S2", "time_period": "morning", "predicted_demand": 40,
             "available_buses": 1, "bus_capacity": 40, "travel_time_minutes": 20}]
    optimized = optimize(rows)["allocations"]
    assert sum(row["allocated_buses"] for row in optimized) <= 1
    result = compare(rows)
    assert result["baseline"]["demand_served"] == 10
    assert result["optimized"]["demand_served"] == 40


def test_optimizer_handles_zero_fleet_and_zero_demand_boundaries():
    no_fleet = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 7,
                 "available_buses": 0, "bus_capacity": 40, "travel_time_minutes": 20}]
    allocation = optimize(no_fleet)["allocations"][0]
    assert allocation["allocated_buses"] == allocation["demand_served"] == 0
    assert allocation["unserved_demand"] == 7
    empty_demand = [{**no_fleet[0], "predicted_demand": 0, "available_buses": 2}]
    allocation = optimize(empty_demand)["allocations"][0]
    assert allocation["allocated_buses"] == allocation["demand_served"] == allocation["unserved_demand"] == 0


def test_optimizer_rejects_inconsistent_route_period_inventory():
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 10,
             "available_buses": 2, "bus_capacity": 40, "travel_time_minutes": 20},
            {"route_id": "R1", "stop_id": "S2", "time_period": "morning", "predicted_demand": 10,
             "available_buses": 1, "bus_capacity": 40, "travel_time_minutes": 20}]
    with pytest.raises(ValueError, match="consistent"):
        optimize(rows)


def test_comparison_uses_same_demand_and_reports_metrics():
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 75,
             "available_buses": 2, "bus_capacity": 40, "travel_time_minutes": 30},
            {"route_id": "R2", "stop_id": "S3", "time_period": "evening", "predicted_demand": 20,
             "available_buses": 1, "bus_capacity": 40, "travel_time_minutes": 25}]
    result = compare(rows)
    assert result["baseline"]["passenger_demand"] == result["optimized"]["passenger_demand"] == 95
    assert result["baseline"]["demand_served"] + result["baseline"]["unserved_demand"] == 95
    assert result["optimized"]["demand_served"] + result["optimized"]["unserved_demand"] == 95


def test_simulation_applies_all_disruption_types_without_mutating_original():
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 35,
             "available_buses": 3, "bus_capacity": 20, "travel_time_minutes": 20},
            {"route_id": "R2", "stop_id": "S3", "time_period": "evening", "predicted_demand": 30,
             "available_buses": 2, "bus_capacity": 20, "travel_time_minutes": 25}]
    disruptions = [{"kind": "route_disruption", "route_id": "R1"},
                   {"kind": "reduced_bus_availability", "route_id": "R2", "factor": 0.5},
                   {"kind": "increased_demand", "route_id": "R2", "factor": 1.5},
                   {"kind": "increased_travel_time", "route_id": "R2", "factor": 2}]
    result = simulate(rows, disruptions)
    assert rows[0]["available_buses"] == 3 and rows[1]["predicted_demand"] == 30
    assert result["disrupted_items"][0]["available_buses"] == 0
    assert result["disrupted_items"][1]["available_buses"] == 1
    assert result["disrupted_items"][1]["predicted_demand"] == 45
    assert result["disrupted_items"][1]["travel_time_minutes"] == 50
    assert result["normal"]["optimized"]["demand_served"] != result["disrupted"]["optimized"]["demand_served"]


def test_simulation_requires_valid_target_and_factor():
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 10,
             "available_buses": 1, "bus_capacity": 20, "travel_time_minutes": 20}]
    try:
        simulate(rows, [{"kind": "route_disruption", "route_id": "R9"}])
    except ValueError as exc:
        assert "not present" in str(exc)
    else:
        raise AssertionError("unknown route must be rejected")


@pytest.mark.parametrize("disruption,expected_field,expected_value", [
    ({"kind": "route_disruption", "route_id": "R1"}, "available_buses", 0),
    ({"kind": "reduced_bus_availability", "route_id": "R1", "factor": 0.5}, "available_buses", 1),
    ({"kind": "increased_demand", "route_id": "R1", "factor": 1.5}, "predicted_demand", 15),
    ({"kind": "increased_travel_time", "route_id": "R1", "factor": 2}, "travel_time_minutes", 40),
])
def test_each_disruption_type_individually(disruption, expected_field, expected_value):
    rows = [{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 10,
             "available_buses": 2, "bus_capacity": 20, "travel_time_minutes": 20}]
    result = simulate(rows, [disruption])
    assert result["disrupted_items"][0][expected_field] == expected_value
    assert result["normal"]["optimized"]["passenger_demand"] == 10
    assert result["disrupted"]["optimized"]["passenger_demand"] == result["disrupted_items"][0]["predicted_demand"]
