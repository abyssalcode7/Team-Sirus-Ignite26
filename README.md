# TRANSITMIND

TRANSITMIND is a public transportation demand forecasting and fleet planning prototype. It combines a React dashboard, a FastAPI service, a synthetic-data regression baseline, and an OR-Tools fleet allocator. The included records are deterministic **synthetic examples only**. They are not real APSRTC data or operational measurements.

## Architecture and features

- **Dashboard:** React and Vite provide five sections: overview, demand forecasting, fleet optimization, performance comparison, and disruption simulation. Recharts renders demand and comparison charts; Lucide React supplies interface icons.
- **API:** FastAPI exposes the dataset, forecast, optimization, comparison, and disruption simulation endpoints. Pydantic validates request shapes and service-level validation checks route/stop combinations and consistent route-period inventory.
- **Forecasting:** scikit-learn linear regression is trained on the bundled synthetic data. MAE, RMSE, and R² are reported using leave-one-out cross-validation.
- **Optimization:** OR-Tools CP-SAT maximizes passengers served while sharing each route's bus inventory across stops in a time period. The comparison baseline distributes that inventory round-robin.
- **Simulation:** Route outages, reduced bus availability, increased demand, and increased travel time apply to a copied scenario and are compared with the unchanged normal case.
- **Explanations:** Allocation rows return bus counts, capacity and fleet constraints, served/unserved demand, and a text explanation.

Data flow: `frontend → FastAPI schemas/routes → forecasting or optimization/simulation services → JSON result → dashboard`. The dashboard does not substitute local mock metrics if the backend request fails.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, JavaScript, Vite, Recharts, Lucide React |
| API | FastAPI, Pydantic, Uvicorn |
| Data and forecasting | Pandas, NumPy, scikit-learn |
| Optimization | Google OR-Tools CP-SAT |
| Verification | pytest, live HTTP requests, Vite production build |

## Requirements

Python 3.10 or newer is recommended. Backend dependencies are declared in `backend/requirements.txt` (FastAPI, Uvicorn, Pandas, NumPy, scikit-learn, OR-Tools, and test dependencies). No packages are installed by this repository's startup instructions.

## Install and run

From the repository root, create and activate a Python environment, then install the declared backend requirements:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

The API runs at `http://127.0.0.1:8000`; interactive API documentation is at `/docs`.

## Frontend dashboard

The React/Vite dashboard is in `frontend/`. Start the API in one terminal, then run:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`. The dashboard calls the live FastAPI service and does not substitute mock data when requests fail. To use another backend origin, set `VITE_API_URL` to its `/api` base URL before starting Vite.

## Tests

```powershell
python -m pytest
```

## API overview

- `GET /api/dataset` — synthetic dataset records, schema, and explicit synthetic-data notice.
- `POST /api/forecast` — forecast demand for one or more known route/stop/time-period combinations. Body: `{"items":[{"route_id":"R1","stop_id":"S1","time_period":"morning"}]}`.
- `POST /api/optimize` — allocate buses to scenario cells. Each item requires route, stop, period, `predicted_demand`, `available_buses`, `bus_capacity`, and `travel_time_minutes`.
- `POST /api/compare` — compare the same scenario against a round-robin baseline and the OR-Tools allocation.
- `POST /api/simulate` — apply one or more route, availability, demand, or travel-time disruptions to a copied scenario, then compare normal and disrupted outcomes.

## Demo workflow

1. Open **Overview** to see the synthetic demand distribution and the current forecast-based service totals returned from the API.
2. In **Demand forecasting**, choose a route, stop, and time period, then run a forecast. Review the returned passenger prediction and cross-validation scores with the synthetic-data notice.
3. In **Fleet optimization**, run the OR-Tools solver and inspect per-stop bus allocation, available route inventory, served and unserved passengers, solver status, and explanations.
4. Open **Performance** and recalculate the round-robin baseline against the optimized allocation. Compare calculated served demand, unserved demand, fleet utilization, and waiting-time estimates; results may improve, stay equal, or regress.
5. In **Disruption simulator**, select a route outage and run it. Compare the normal and disrupted figures and inspect the affected allocations.
6. Reconfigure the disruption or remove the outage and run again. The service re-optimizes from the original scenario copy, so the result reflects the chosen disruption rather than compounding prior runs.

The forecast is a linear regression trained on the bundled synthetic records. Its reported MAE, RMSE, and R² are leave-one-out cross-validation scores on that small synthetic dataset; they are not evidence of real-world predictive accuracy. The waiting-time estimate is demand-weighted half-headway (`travel_time_minutes / (2 × allocated_buses)`) for served passengers. Unserved demand is reported separately and excluded from the waiting-time average.

`available_buses` represents route inventory and must be consistent for rows sharing a route and time period. The optimizer shares that inventory across the route's stops in that period; separate time periods reuse the route fleet. The baseline distributes each route-period's inventory round-robin across its stops. Both strategies use the same demand and availability inputs. Results are demonstration estimates, not a dispatch plan.

Disruptions operate on a deep copy of the submitted scenario. A route disruption makes that route's buses unavailable; reduced availability multiplies route inventory by a factor from 0 to 1; increased demand and travel time use multipliers of at least 1. Demand increases scale the supplied forecasted demand; the model is not retrained or reforecast for what-if scenarios.
