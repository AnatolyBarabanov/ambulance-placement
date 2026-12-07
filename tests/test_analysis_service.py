"""
Tests for the logic behind /simulate and /resilience, without the web
server. The endpoint tests are in tests/test_api.py.

FakeCounty copies the parts of County (backend/api/main.py) that the
service uses: the neighborhoods, the reachable IDs and Dijkstra rows.
"""

from functools import lru_cache

from backend.api.analysis_service import (
    check_settings,
    real_county,
    run_resilience,
    run_simulation,
)
from backend.graph.dijkstra import dijkstra
from backend.graph.generator import generate_map
from backend.graph.traversal import bfs_components, build_adjacency


class FakeCounty:

    def __init__(self, n, seed):
        self.map = generate_map(n, seed)
        self.nodes = self.map["neighborhoods"]
        self.adj = {
            "normal": build_adjacency(self.map),
            "rush": build_adjacency(self.map, rush_hour=True),
        }
        main = max(bfs_components(self.adj["normal"]), key=len)
        self.ids = sorted(main)
        self.candidates = [
            v["id"] for v in self.nodes
            if v["is_candidate"] and v["id"] in main
        ]
        self.rows = {"normal": {}, "rush": {}}

    def dist_of(self, traffic):
        t = "rush" if traffic == "rush" else "normal"

        def row(site):
            if site not in self.rows[t]:
                self.rows[t][site] = dijkstra(self.adj[t], site)
            return self.rows[t][site]

        return row


@lru_cache(maxsize=2)
def county(n=100, seed=42):
    return FakeCounty(n, seed)


def candidate_stations(count):
    return county().candidates[:count]


def raises_value_error(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except ValueError:
        return True

    return False

def test_simulation_result_shape():
    stations = candidate_stations(3)

    result = run_simulation(county(), stations, 2, 200, "normal", 1)

    assert set(result) == {
        "calls", "waited", "unserved", "median_min", "p90_min",
        "histogram", "runtimeMs",
    }
    assert result["calls"] == 200
    assert sum(b["count"] for b in result["histogram"]) + result["unserved"] == 200


def test_simulation_is_repeatable_for_same_inputs():
    stations = candidate_stations(3)

    first = run_simulation(county(), stations, 2, 200, "normal", 7)
    second = run_simulation(county(), stations, 2, 200, "normal", 7)

    first.pop("runtimeMs")
    second.pop("runtimeMs")

    assert first == second


def test_rush_hour_is_not_faster_than_normal():
    stations = candidate_stations(4)

    normal = run_simulation(county(), stations, 3, 400, "normal", 5)
    rush = run_simulation(county(), stations, 3, 400, "rush", 5)

    assert rush["median_min"] >= normal["median_min"]


def test_resilience_result_shape_and_order():
    stations = candidate_stations(5)

    result = run_resilience(county(), stations, 8, "normal")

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

    result = run_resilience(county(), stations, 8, "normal")

    for entry in result["ranking"]:
        assert entry["coverage_drop"] >= 0

        if entry["worst_after"] is not None and result["baseline"]["worst"] is not None:
            assert entry["worst_after"] >= result["baseline"]["worst"]


def test_only_reachable_neighborhoods_are_counted():
    stations = candidate_stations(3)

    result = run_simulation(county(), stations, 2, 300, "normal", 1)

    # Calls only come from neighborhoods reachable by road
    assert result["unserved"] == 0


def test_settings_are_checked():
    assert raises_value_error(check_settings, 100, "snow")
    assert raises_value_error(check_settings, 0, "normal")
    assert raises_value_error(check_settings, 5000, "normal")
    assert not raises_value_error(check_settings, 100, "rush")


def test_bad_input_is_rejected():
    c = county()
    stations = candidate_stations(2)

    assert raises_value_error(run_resilience, c, [], 8, "normal")
    assert raises_value_error(run_resilience, c, [99999], 8, "normal")
    assert raises_value_error(run_resilience, c, stations, 0, "normal")
    assert raises_value_error(run_simulation, c, stations, 0, 10, "normal", 1)
    assert raises_value_error(run_simulation, c, stations, 1, 0, "normal", 1)
    assert raises_value_error(run_simulation, c, [99999], 1, 10, "normal", 1)


def test_rush_hour_coverage_is_not_higher():
    stations = candidate_stations(5)

    normal = run_resilience(county(), stations, 8, "normal")
    rush = run_resilience(county(), stations, 8, "rush")

    assert rush["baseline"]["coverage"] <= normal["baseline"]["coverage"]


def test_real_county_matches_today_numbers():
    # Same data the website uses: today's 40 stations reach 97.2% within 8 minutes.
    real = real_county()

    result = run_resilience(real, real.today, 8, "normal")
    assert result["baseline"]["coverage"] == 97.2
    assert len(result["ranking"]) == 40

    sim = run_simulation(real, real.today, 1, 500, "normal", 1, 5.0)
    assert sim["calls"] == 500
    assert sim["unserved"] == 0


def test_real_county_rejects_a_non_site():
    assert raises_value_error(run_resilience, real_county(), [99999], 8, "normal")
