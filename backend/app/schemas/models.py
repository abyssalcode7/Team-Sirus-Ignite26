from typing import Literal

from pydantic import BaseModel, Field


class ForecastItem(BaseModel):
    route_id: str = Field(min_length=1)
    stop_id: str = Field(min_length=1)
    time_period: Literal["morning", "midday", "evening"]


class ForecastRequest(BaseModel):
    items: list[ForecastItem] = Field(min_length=1, max_length=100)


class ScenarioItem(ForecastItem):
    predicted_demand: int = Field(ge=0, le=100000)
    available_buses: int = Field(ge=0, le=1000)
    bus_capacity: int = Field(gt=0, le=500)
    travel_time_minutes: float = Field(gt=0, le=1000)


class ScenarioRequest(BaseModel):
    items: list[ScenarioItem] = Field(min_length=1, max_length=100)


class Disruption(BaseModel):
    kind: Literal["route_disruption", "reduced_bus_availability", "increased_demand", "increased_travel_time"]
    route_id: str | None = Field(default=None, min_length=1)
    factor: float = Field(default=1.0, ge=0, le=5)


class SimulationRequest(BaseModel):
    items: list[ScenarioItem] = Field(min_length=1, max_length=100)
    disruptions: list[Disruption] = Field(min_length=1, max_length=20)
