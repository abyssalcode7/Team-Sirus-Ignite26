"""Apply synthetic what-if disruptions to copied scenario data and compare outcomes."""
from copy import deepcopy
from math import ceil

from app.services.optimization import compare


def simulate(items, disruptions):
    original = deepcopy(items)
    changed = deepcopy(items)
    applied = []
    for disruption in disruptions:
        kind = disruption["kind"]
        route_id = disruption.get("route_id")
        factor = disruption.get("factor", 1.0)
        if kind == "route_disruption":
            if not route_id:
                raise ValueError("route_disruption requires route_id")
            affected = [row for row in changed if row["route_id"] == route_id]
            if not affected:
                raise ValueError(f"route_id {route_id} is not present in the scenario")
            for row in affected:
                row["available_buses"] = 0
                row["route_disrupted"] = True
            applied.append({"kind": kind, "route_id": route_id, "affected_items": len(affected)})
        elif kind == "reduced_bus_availability":
            if not 0 <= factor <= 1:
                raise ValueError("reduced_bus_availability factor must be between 0 and 1")
            affected = _affected(changed, route_id)
            for row in affected:
                row["available_buses"] = int(row["available_buses"] * factor)
            applied.append({"kind": kind, "route_id": route_id, "factor": factor, "affected_items": len(affected)})
        elif kind == "increased_demand":
            if factor < 1:
                raise ValueError("increased_demand factor must be at least 1")
            affected = _affected(changed, route_id)
            for row in affected:
                row["predicted_demand"] = ceil(row["predicted_demand"] * factor)
            applied.append({"kind": kind, "route_id": route_id, "factor": factor, "affected_items": len(affected)})
        elif kind == "increased_travel_time":
            if factor < 1:
                raise ValueError("increased_travel_time factor must be at least 1")
            affected = _affected(changed, route_id)
            for row in affected:
                row["travel_time_minutes"] *= factor
            applied.append({"kind": kind, "route_id": route_id, "factor": factor, "affected_items": len(affected)})
        else:  # Defensive for direct service callers that bypass Pydantic.
            raise ValueError(f"Unsupported disruption kind: {kind}")
    normal = compare(original)
    disrupted = compare(changed)
    return {
        "synthetic_scenario": True,
        "applied_disruptions": applied,
        "normal": normal,
        "disrupted": disrupted,
        "changes": {
            key: disrupted["optimized"][key] - normal["optimized"][key]
            for key in ("demand_served", "unserved_demand", "fleet_utilization", "estimated_waiting_time_minutes")
        },
        "disrupted_items": changed,
    }


def _affected(items, route_id):
    if route_id is None:
        return items
    affected = [row for row in items if row["route_id"] == route_id]
    if not affected:
        raise ValueError(f"route_id {route_id} is not present in the scenario")
    return affected
