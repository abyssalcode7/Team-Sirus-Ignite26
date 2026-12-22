import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.routes import (dataset_info, demand_forecast, disruption_simulation, fleet_optimization,
                            performance_comparison)
from app.schemas.models import ForecastRequest, ScenarioRequest, SimulationRequest


def test_dataset_endpoint_handler_labels_data_synthetic():
    response = dataset_info()
    assert response["synthetic"] is True
    assert response["row_count"] > 0


def test_forecast_endpoint_handler_and_request_validation():
    request = ForecastRequest(items=[{"route_id": "R1", "stop_id": "S1", "time_period": "morning"}])
    response = demand_forecast(request)
    assert response["forecasts"][0]["predicted_demand"] >= 0
    with pytest.raises(ValidationError):
        ForecastRequest(items=[{"route_id": "R1", "stop_id": "S1", "time_period": "night"}])
    with pytest.raises(HTTPException) as error:
        demand_forecast(ForecastRequest(items=[{"route_id": "R1", "stop_id": "S3", "time_period": "morning"}]))
    assert error.value.status_code == 422


def test_optimize_and_compare_endpoint_handlers():
    request = ScenarioRequest(items=[{"route_id": "R1", "stop_id": "S1", "time_period": "morning",
                                     "predicted_demand": 35, "available_buses": 1, "bus_capacity": 40,
                                     "travel_time_minutes": 20}])
    assert fleet_optimization(request)["allocations"][0]["allocated_buses"] == 1
    comparison = performance_comparison(request)
    assert comparison["baseline"]["passenger_demand"] == comparison["optimized"]["passenger_demand"]


def test_disruption_endpoint_handler():
    request = SimulationRequest(
        items=[{"route_id": "R1", "stop_id": "S1", "time_period": "morning", "predicted_demand": 50,
                "available_buses": 2, "bus_capacity": 20, "travel_time_minutes": 20}],
        disruptions=[{"kind": "increased_demand", "factor": 2}],
    )
    response = disruption_simulation(request)
    assert response["normal"]["optimized"]["passenger_demand"] == 50
    assert response["disrupted"]["optimized"]["passenger_demand"] == 100
    assert response["disrupted"]["optimized"]["unserved_demand"] == 60
