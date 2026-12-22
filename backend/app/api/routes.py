from fastapi import APIRouter, HTTPException

from app.data import DATASET, SYNTHETIC_DATA_NOTICE
from app.schemas.models import ForecastRequest, ScenarioRequest, SimulationRequest
from app.services.forecasting import evaluation_metrics, forecast
from app.services.optimization import compare, optimize
from app.services.simulation import simulate

router = APIRouter()


@router.get("/dataset")
def dataset_info():
    return {"synthetic": True, "notice": SYNTHETIC_DATA_NOTICE, "row_count": len(DATASET),
            "availability_semantics": "available_buses is route inventory, repeated on that route's stop/time rows; allocations share it across stops within each route and time period.",
            "routes": sorted(DATASET.route_id.unique()), "stops": sorted(DATASET.stop_id.unique()),
            "time_periods": sorted(DATASET.time_period.unique()), "columns": list(DATASET.columns),
            "records": DATASET.to_dict(orient="records")}


@router.post("/forecast")
def demand_forecast(request: ForecastRequest):
    try:
        return {"synthetic_training_data": True, "forecasts": forecast([i.model_dump() for i in request.items]),
                "evaluation_metrics": evaluation_metrics()}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/optimize")
def fleet_optimization(request: ScenarioRequest):
    try:
        return optimize([i.model_dump() for i in request.items])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/compare")
def performance_comparison(request: ScenarioRequest):
    try:
        return compare([i.model_dump() for i in request.items])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/simulate")
def disruption_simulation(request: SimulationRequest):
    try:
        return simulate([i.model_dump() for i in request.items],
                        [d.model_dump() for d in request.disruptions])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
