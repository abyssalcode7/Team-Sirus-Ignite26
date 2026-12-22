"""Integer fleet allocation using OR-Tools CP-SAT."""
from ortools.sat.python import cp_model
from collections import defaultdict


def _groups(items):
    grouped = defaultdict(list)
    for index, row in enumerate(items):
        grouped[(row["route_id"], row["time_period"])].append(index)
    for key, indices in grouped.items():
        inventory = {items[i]["available_buses"] for i in indices}
        if len(inventory) != 1:
            raise ValueError(f"available_buses must be consistent within route/time period {key}")
        yield key, indices, inventory.pop()


def optimize(items):
    if not items:
        raise ValueError("At least one scenario item is required")
    if any(row["available_buses"] < 0 or row["predicted_demand"] < 0 or row["bus_capacity"] <= 0
           or row["travel_time_minutes"] <= 0 for row in items):
        raise ValueError("Demand and bus availability must be non-negative; capacity and travel time must be positive")
    model = cp_model.CpModel()
    allocations = [model.new_int_var(0, row["available_buses"], f"buses_{i}") for i, row in enumerate(items)]
    groups = list(_groups(items))
    for _, indices, inventory in groups:
        model.add(sum(allocations[i] for i in indices) <= inventory)
    # Maximize accommodated passengers; a secondary bus penalty favors fewer vehicles at ties.
    served_terms = []
    for i, row in enumerate(items):
        served = model.new_int_var(0, row["predicted_demand"], f"served_{i}")
        model.add(served <= row["bus_capacity"] * allocations[i])
        served_terms.append(served)
    # One extra served passenger must outweigh any possible change in bus count.
    total_inventory = sum(inventory for _, _, inventory in groups)
    model.maximize(sum(served_terms) * (total_inventory + 1) - sum(allocations))
    solver = cp_model.CpSolver()
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"Fleet allocation solver failed: {solver.status_name(status)}")
    result = []
    for i, row in enumerate(items):
        buses = solver.value(allocations[i])
        served = min(row["predicted_demand"], buses * row["bus_capacity"])
        unserved = row["predicted_demand"] - served
        if row["predicted_demand"] == 0:
            explanation = "No predicted demand, so no buses are needed."
        elif buses == row["available_buses"] and unserved:
            explanation = (f"Allocated all {buses} available buses; capacity is {buses * row['bus_capacity']} "
                           f"passengers, leaving {unserved} passengers unserved because the local bus limit binds.")
        elif unserved:
            explanation = (f"Allocated {buses} buses for capacity of {buses * row['bus_capacity']} passengers; "
                           f"{unserved} remain unserved because adding buses would not improve the solver objective "
                           "under the available fleet and other demand.")
        else:
            explanation = (f"Allocated {buses} buses to cover all {served} predicted passengers "
                           f"at {row['bus_capacity']} seats per bus.")
        route_period_inventory = next(inventory for key, indices, inventory in groups if i in indices)
        constraints = [f"0 <= allocated_buses <= available_buses ({row['available_buses']})",
                       f"sum allocations for {row['route_id']}/{row['time_period']} <= shared route fleet ({route_period_inventory})",
                       f"demand_served <= allocated_buses * bus_capacity ({row['bus_capacity']})",
                       "each time period is solved with the route inventory available for that period"]
        result.append({**row, "allocated_buses": buses, "demand_served": served,
                       "unserved_demand": unserved, "solver_status": solver.status_name(status),
                       "explanation": explanation, "constraints": constraints})
    return {"solver_status": solver.status_name(status), "allocations": result}


def compare(items):
    """Compare shared route-period inventory: round-robin vs demand-optimized allocation."""
    if not items:
        raise ValueError("At least one scenario item is required")
    optimized = optimize(items)["allocations"]
    baseline_buses = [0] * len(items)
    groups = list(_groups(items))
    # Fair baseline: equal round-robin distribution within each route and time period.
    for _, indices, inventory in groups:
        remaining = inventory
        while remaining:
            progressed = False
            for i in indices:
                if remaining and baseline_buses[i] < items[i]["available_buses"]:
                    baseline_buses[i] += 1
                    remaining -= 1
                    progressed = True
            if not progressed:
                break
    available_assignments = sum(inventory for _, _, inventory in groups)
    def metrics(allocations):
        demand = sum(r["predicted_demand"] for r in items)
        served = sum(min(r["predicted_demand"], n * r["bus_capacity"]) for r, n in zip(items, allocations))
        used = sum(allocations)
        wait_numerator = sum((r["travel_time_minutes"] / (2 * n) if n else r["travel_time_minutes"])
                             * min(r["predicted_demand"], n * r["bus_capacity"])
                             for r, n in zip(items, allocations))
        return {"passenger_demand": demand, "demand_served": served, "unserved_demand": demand - served,
                "fleet_utilization": used / available_assignments if available_assignments else 0.0,
                "estimated_waiting_time_minutes": wait_numerator / served if served else 0.0}
    return {"baseline": metrics(baseline_buses), "optimized": metrics([r["allocated_buses"] for r in optimized]),
            "optimized_allocations": optimized,
            "waiting_time_method": "Demand-weighted half-headway estimate: travel_time_minutes / (2 * allocated_buses); unserved passengers excluded."}
