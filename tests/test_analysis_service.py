"""
Tests for the logic behind /simulate and /resilience, without the web
server. The endpoint tests are in tests/test_api.py.
"""

from backend.api.analysis_service import (
    get_map,
    run_resilience,
    run_simulation,
)


def candidate_stations(count, n=100, seed=42):
    county = get_map(n, seed)

    return [
        node["id"]
        for node in county["neighborhoods"]
        if node["is_candidate"]
    ][:count]


def raises_value_error(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except ValueError:
        return True

    return False


def test_map_is_cached_and_repeatable():
    assert get_map(100, 42) is get_map(100, 42)
    assert get_map(100, 42) is not get_map(100, 43)


def test_simulation_result_shape():
    stations = candidate_stations(3)

    result = run_simulation(stations, 2, 200, "normal", 100, 42, 1)

    assert set(result) == {
        "calls", "waited", "unserved", "median_min", "p90_min",
        "histogram", "runtimeMs",
    }
    assert result["calls"] == 200
    assert sum(b["count"] for b in result["histogram"]) + result["unserved"] == 200


def test_simulation_is_repeatable_for_same_inputs():
    stations = candidate_stations(3)

    first = run_simulation(stations, 2, 200, "normal", 100, 42, 7)
    second = run_simulation(stations, 2, 200, "normal", 100, 42, 7)

    first.pop("runtimeMs")
    second.pop("runtimeMs")

    assert first == second


def test_rush_hour_is_not_faster_than_normal():
    stations = candidate_stations(4)

    normal = run_simulation(stations, 3, 400, "normal", 100, 42, 5)
    rush = run_simulation(stations, 3, 400, "rush", 100, 42, 5)

    assert rush["median_min"] >= normal["median_min"]


def test_resilience_result_shape_and_order():
    stations = candidate_stations(5)

    result = run_resilience(stations, 8, "normal", 100, 42)

    assert set(result["baseline"]) == {"coverage", "worst"}
    assert len(result["ranking"]) == len(stations)

    drops = [entry["coverage_drop"] for entry in result["ranking"]]

    assert drops == sorted(drops, reverse=True)

    for entry in result["ranking"]:
        assert set(entry) == {
            "station", "coverage_after", "coverage_drop",
            "worst_after", "areas_lost",
        }
        assert entry["coverage_after"] <= result["baseline"]["coverage"]


def test_resilience_removing_a_station_never_helps():
    stations = candidate_stations(5)

    result = run_resilience(stations, 8, "normal", 100, 42)

    for entry in result["ranking"]:
        assert entry["coverage_drop"] >= 0

        if entry["worst_after"] is not None and result["baseline"]["worst"] is not None:
            assert entry["worst_after"] >= result["baseline"]["worst"]


def test_bad_input_is_rejected():
    stations = candidate_stations(2)

    assert raises_value_error(run_resilience, [], 8, "normal", 100, 42)
    assert raises_value_error(run_resilience, [99999], 8, "normal", 100, 42)
    assert raises_value_error(run_resilience, stations, 0, "normal", 100, 42)
    assert raises_value_error(run_resilience, stations, 8, "snow", 100, 42)
    assert raises_value_error(run_resilience, stations, 8, "normal", 0, 42)
    assert raises_value_error(run_simulation, stations, 0, 10, "normal", 100, 42, 1)
    assert raises_value_error(run_simulation, stations, 1, 0, "normal", 100, 42, 1)
    assert raises_value_error(run_simulation, [99999], 1, 10, "normal", 100, 42, 1)


def test_real_county_matches_today_numbers():
    # Same data the website uses: today's 40 stations reach 97.2% of people within 8 minutes.
    from backend.api.analysis_service import get_real_county

    today = get_real_county()["today"]
    result = run_resilience(today, 8, "normal", 500, 42, county="real")
    assert result["baseline"]["coverage"] == 97.2
    assert len(result["ranking"]) == 40

    sim = run_simulation(today, 1, 500, "normal", 500, 42, 1, 5.0, county="real")
    assert sim["calls"] == 500


def test_real_county_rejects_a_non_site():
    assert raises_value_error(run_resilience, [99999], 8, "normal", 500, 42, county="real")
