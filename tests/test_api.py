"""
Endpoint tests for the FastAPI server, using the FastAPI TestClient.
"""

from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)

N = 100
SEED = 42


def candidate_stations(count):
    nodes = client.get("/map", params={"n": N, "seed": SEED}).json()["nodes"]

    return [node["id"] for node in nodes if node["is_candidate"]][:count]


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_every_origin():
    # The website is opened as a file, so the browser sends Origin: null
    response = client.get("/health", headers={"Origin": "null"})

    assert response.headers["access-control-allow-origin"] == "*"


def test_cors_preflight():
    response = client.options(
        "/simulate",
        headers={
            "Origin": "null",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"


def test_map_format():
    data = client.get("/map", params={"n": N, "seed": SEED}).json()

    assert len(data["nodes"]) == N
    assert {"id", "x", "y", "population", "area", "is_candidate",
            "vulnerability"} <= set(data["nodes"][0])
    assert {"u", "v", "minutes", "rush_minutes"} <= set(data["edges"][0])


def test_map_is_the_same_for_the_same_seed():
    first = client.get("/map", params={"n": N, "seed": SEED}).json()
    second = client.get("/map", params={"n": N, "seed": SEED}).json()

    assert first == second


def test_travel_from():
    body = {"node_id": 0, "traffic": "normal", "n": N, "seed": SEED}

    minutes = client.post("/travel-from", json=body).json()["minutes"]

    assert len(minutes) == N
    assert minutes[0] == 0.0


def test_simulate():
    body = {
        "stations": candidate_stations(3),
        "ambulances_per_station": 2,
        "calls": 300,
        "traffic": "normal",
        "n": N,
        "seed": SEED,
        "rng_seed": 1,
    }

    response = client.post("/simulate", json=body)
    data = response.json()

    assert response.status_code == 200
    assert data["calls"] == 300
    assert {"waited", "median_min", "p90_min", "histogram",
            "runtimeMs"} <= set(data)
    assert data["median_min"] <= data["p90_min"]


def test_simulate_same_rng_seed_gives_same_result():
    body = {
        "stations": candidate_stations(3),
        "ambulances_per_station": 2,
        "calls": 300,
        "traffic": "normal",
        "n": N,
        "seed": SEED,
        "rng_seed": 9,
    }

    first = client.post("/simulate", json=body).json()
    second = client.post("/simulate", json=body).json()

    first.pop("runtimeMs")
    second.pop("runtimeMs")

    assert first == second


def test_simulate_rejects_unknown_station():
    body = {"stations": [999999], "n": N, "seed": SEED}

    response = client.post("/simulate", json=body)

    assert response.status_code == 400


def test_resilience():
    stations = candidate_stations(4)
    body = {
        "stations": stations,
        "T": 8,
        "traffic": "normal",
        "n": N,
        "seed": SEED,
    }

    response = client.post("/resilience", json=body)
    data = response.json()

    assert response.status_code == 200
    assert {"coverage", "worst"} <= set(data["baseline"])
    assert len(data["ranking"]) == len(stations)

    drops = [entry["coverage_drop"] for entry in data["ranking"]]

    assert drops == sorted(drops, reverse=True)


def test_resilience_rejects_empty_station_list():
    body = {"stations": [], "T": 8, "n": N, "seed": SEED}

    response = client.post("/resilience", json=body)

    assert response.status_code == 400
