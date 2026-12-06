"""
FastAPI routes for /simulate and /resilience.

Add them to the app in backend/api/main.py with:

    from backend.api.analysis_routes import router as analysis_router
    app.include_router(analysis_router)
"""

from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.api.analysis_service import run_resilience, run_simulation

router = APIRouter()


class SimulateRequest(BaseModel):
    stations: List[int]
    ambulances_per_station: int = 2
    calls: int = 1000
    traffic: str = "normal"
    n: int = 500
    seed: int = 42
    rng_seed: int = 1
    mean_gap: float = 15.0
    county: str = "generated"  # or "real" for Montgomery County


class ResilienceRequest(BaseModel):
    stations: List[int]
    T: float = 8
    traffic: str = "normal"
    n: int = 500
    seed: int = 42
    county: str = "generated"  # or "real" for Montgomery County


@router.post("/simulate")
def simulate_endpoint(body: SimulateRequest):
    """Heap event simulation of ambulance dispatch."""

    try:
        return run_simulation(
            body.stations,
            body.ambulances_per_station,
            body.calls,
            body.traffic,
            body.n,
            body.seed,
            body.rng_seed,
            body.mean_gap,
            body.county,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/resilience")
def resilience_endpoint(body: ResilienceRequest):
    """Remove each station in turn and rank the damage."""

    try:
        return run_resilience(
            body.stations,
            body.T,
            body.traffic,
            body.n,
            body.seed,
            body.county,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
