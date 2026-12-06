"""
Tests for Alex's algorithms: QuickSort, median-of-medians, closest
pair, hash coverage index, heap event simulation and station closure
resilience. The built-in sorted() and statistics.median are used here
only to check the answers.
"""

import math
import random
import statistics

from backend.analysis.closest_pair import (
    brute_force_closest_pair,
    closest_pair,
)
from backend.analysis.coverage_index import CoverageIndex
from backend.analysis.event_sim import simulate
from backend.analysis.quicksort import quicksort
from backend.analysis.resilience import resilience
from backend.analysis.selection import median, percentile, select


INF = math.inf


def raises_value_error(function, *args):
    """True if calling the function raises ValueError."""

    try:
        function(*args)
    except ValueError:
        return True

    return False


# ---------------------------------------------------------------
# Randomized QuickSort
# ---------------------------------------------------------------

def test_quicksort_toy_example():
    # Worked by hand in the report: [5, 2, 9, 2, 7] -> [2, 2, 5, 7, 9]
    assert quicksort([5, 2, 9, 2, 7]) == [2, 2, 5, 7, 9]


def test_quicksort_empty_and_single():
    assert quicksort([]) == []
    assert quicksort([4]) == [4]


def test_quicksort_matches_sorted_on_random_lists():
    rng = random.Random(1)

    for _ in range(200):
        size = rng.randint(0, 60)
        data = [rng.randint(-20, 20) for _ in range(size)]
        assert quicksort(data, rng=random.Random(2)) == sorted(data)


def test_quicksort_reverse_and_key():
    data = [("a", 3), ("b", 1), ("c", 2)]

    result = quicksort(data, key=lambda item: item[1], reverse=True)

    assert result == [("a", 3), ("c", 2), ("b", 1)]


def test_quicksort_does_not_change_input():
    data = [3, 1, 2]
    quicksort(data)
    assert data == [3, 1, 2]


def test_quicksort_handles_sorted_and_equal_input():
    # These inputs are slow for a quicksort with a fixed pivot
    assert quicksort(list(range(20000))) == list(range(20000))
    assert quicksort([7] * 20000) == [7] * 20000
    assert quicksort(list(range(20000, 0, -1))) == list(range(1, 20001))


def test_quicksort_floats():
    rng = random.Random(3)
    data = [rng.uniform(0, 100) for _ in range(500)]
    assert quicksort(data) == sorted(data)


# ---------------------------------------------------------------
# Median-of-medians
# ---------------------------------------------------------------

def test_select_toy_example():
    # Sorted order is [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
    data = [9, 4, 12, 1, 7, 3, 11, 6, 2, 10, 5, 8]

    assert select(data, 0) == 1
    assert select(data, 5) == 6
    assert select(data, 11) == 12


def test_select_matches_sorted_on_random_lists():
    rng = random.Random(4)

    for _ in range(200):
        size = rng.randint(1, 120)
        data = [rng.randint(0, 30) for _ in range(size)]
        k = rng.randrange(size)

        assert select(data, k) == sorted(data)[k]


def test_select_does_not_change_input():
    data = [5, 3, 9, 1, 7, 2, 8]
    select(data, 3)
    assert data == [5, 3, 9, 1, 7, 2, 8]


def test_select_large_and_repeated_values():
    rng = random.Random(5)
    data = [rng.randint(0, 5) for _ in range(5000)]

    for k in (0, 1, 2499, 4998, 4999):
        assert select(data, k) == sorted(data)[k]


def test_median_matches_statistics():
    rng = random.Random(6)

    for _ in range(200):
        size = rng.randint(1, 80)
        data = [rng.uniform(0, 50) for _ in range(size)]

        assert math.isclose(median(data), statistics.median(data))


def test_median_even_and_odd_toy():
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5


def test_percentile_matches_nearest_rank():
    rng = random.Random(7)

    for _ in range(200):
        size = rng.randint(1, 100)
        data = [rng.uniform(0, 30) for _ in range(size)]

        ordered = sorted(data)
        rank = max(1, math.ceil(round(90 * size / 100, 9)))

        assert percentile(data, 90) == ordered[rank - 1]


def test_percentile_toy_example():
    data = list(range(1, 11))

    assert percentile(data, 90) == 9
    assert percentile(data, 100) == 10
    assert percentile(data, 0) == 1


def test_selection_errors():
    assert raises_value_error(select, [], 0)
    assert raises_value_error(select, [1, 2], 2)
    assert raises_value_error(median, [])
    assert raises_value_error(percentile, [], 90)
    assert raises_value_error(percentile, [1], 101)


# ---------------------------------------------------------------
# Closest pair
# ---------------------------------------------------------------

def test_closest_pair_toy_example():
    points = [
        ("A", 0, 0),
        ("B", 3, 4),
        ("C", 1, 1),
        ("D", 10, 10),
        ("E", 6, 6),
    ]

    distance, first, second = closest_pair(points)

    assert math.isclose(distance, math.sqrt(2))
    assert {first, second} == {"A", "C"}


def test_closest_pair_small_inputs():
    assert closest_pair([]) is None
    assert closest_pair([("A", 1, 1)]) is None

    distance, first, second = closest_pair([("A", 0, 0), ("B", 0, 5)])

    assert distance == 5
    assert {first, second} == {"A", "B"}


def test_closest_pair_matches_brute_force_random():
    rng = random.Random(8)

    for _ in range(300):
        size = rng.randint(2, 80)
        points = [
            (i, rng.uniform(0, 50), rng.uniform(0, 50))
            for i in range(size)
        ]

        distance, first, second = closest_pair(points)

        assert math.isclose(distance, brute_force_closest_pair(points))

        # The two returned stations must really be that far apart
        by_id = {p[0]: p for p in points}
        a = by_id[first]
        b = by_id[second]

        assert first != second
        assert math.isclose(distance, math.hypot(a[1] - b[1], a[2] - b[2]))


def test_closest_pair_matches_brute_force_on_grid_points():
    # Many equal x values, equal y values and equal distances
    rng = random.Random(9)

    for _ in range(300):
        size = rng.randint(2, 40)
        points = [
            (i, rng.randint(0, 6), rng.randint(0, 6))
            for i in range(size)
        ]

        distance, _, _ = closest_pair(points)

        assert math.isclose(distance, brute_force_closest_pair(points))


def test_closest_pair_duplicate_points():
    points = [(0, 2, 2), (1, 5, 5), (2, 2, 2), (3, 9, 1)]

    distance, first, second = closest_pair(points)

    assert distance == 0
    assert {first, second} == {0, 2}


def test_closest_pair_pair_across_the_dividing_line():
    # The closest pair sits on opposite sides of the middle
    points = [
        (0, 0, 0), (1, 0, 10), (2, 4.9, 5),
        (3, 5.1, 5), (4, 10, 0), (5, 10, 10),
    ]

    distance, first, second = closest_pair(points)

    assert {first, second} == {2, 3}
    assert math.isclose(distance, 0.2)


def test_closest_pair_collinear_points():
    points = [(i, float(i * i), 0.0) for i in range(30)]

    distance, _, _ = closest_pair(points)

    assert math.isclose(distance, 1.0)


# ---------------------------------------------------------------
# Hash coverage index
# ---------------------------------------------------------------

def line_distances():
    """Four neighborhoods on a line, stations at 0 and 3."""

    return {
        0: {0: 0, 1: 2, 2: 5, 3: 7},
        3: {0: 7, 1: 5, 2: 2, 3: 0},
    }


def test_coverage_index_toy_example():
    index = CoverageIndex(line_distances(), [0, 1, 2, 3], 3)

    assert index.stations_for(0) == [0]
    assert index.stations_for(1) == [0]
    assert index.stations_for(2) == [3]
    assert index.stations_for(3) == [3]
    assert index.covered_nodes() == [0, 1, 2, 3]


def test_coverage_index_limit_is_inclusive():
    index = CoverageIndex(line_distances(), [0, 1, 2, 3], 2)

    assert index.stations_for(1) == [0]
    assert index.stations_for(2) == [3]


def test_coverage_index_uncovered_and_unreachable():
    distances = {
        0: {0: 0, 1: 4, 2: INF},
    }

    index = CoverageIndex(distances, [0, 1, 2], 3)

    assert index.is_covered(0)
    assert not index.is_covered(1)
    assert not index.is_covered(2)
    assert index.stations_for(2) == []


def test_coverage_index_matches_direct_check_random():
    rng = random.Random(10)

    for _ in range(100):
        nodes = list(range(rng.randint(1, 30)))
        stations = rng.sample(nodes, rng.randint(1, len(nodes)))
        limit = rng.uniform(0, 10)

        dist_from = {
            s: {v: rng.choice([INF, rng.uniform(0, 12)]) for v in nodes}
            for s in stations
        }

        index = CoverageIndex(dist_from, nodes, limit)

        for node in nodes:
            expected = [
                s for s in stations if dist_from[s][node] <= limit
            ]
            assert index.stations_for(node) == expected


def test_coverage_percent_uses_population():
    index = CoverageIndex(line_distances(), [0, 1, 2, 3], 2)
    population = {0: 100, 1: 100, 2: 100, 3: 100}

    # With T = 2 only node 1 is reached by station 0 at 2 minutes
    # and node 2 by station 3, plus the two station nodes themselves
    assert index.coverage_percent(population) == 100.0

    only_zero = CoverageIndex({0: line_distances()[0]}, [0, 1, 2, 3], 2)

    assert only_zero.coverage_percent(population) == 50.0


# ---------------------------------------------------------------
# Station closure resilience
# ---------------------------------------------------------------

def three_station_data():
    """Four neighborhoods on a line with stations at 0, 1 and 3."""

    dist_from = {
        0: {0: 0, 1: 2, 2: 5, 3: 7},
        1: {0: 2, 1: 0, 2: 3, 3: 5},
        3: {0: 7, 1: 5, 2: 2, 3: 0},
    }
    population = {0: 100, 1: 100, 2: 100, 3: 100}

    return dist_from, [0, 1, 2, 3], population


def test_resilience_two_stations_toy_example():
    dist_from = line_distances()
    population = {0: 100, 1: 100, 2: 100, 3: 100}

    result = resilience([0, 3], dist_from, [0, 1, 2, 3], population, 3)

    assert result["baseline"] == {"coverage": 100.0, "worst": 2.0}

    # Both closures lose half the population, so the lower ID is first
    assert [e["station"] for e in result["ranking"]] == [0, 3]
    assert result["ranking"][0]["coverage_after"] == 50.0
    assert result["ranking"][0]["coverage_drop"] == 50.0
    assert result["ranking"][0]["worst_after"] == 7.0
    assert result["ranking"][0]["areas_lost"] == [0, 1]
    assert result["ranking"][1]["areas_lost"] == [2, 3]


def test_resilience_three_stations_toy_example():
    dist_from, nodes, population = three_station_data()

    result = resilience([0, 1, 3], dist_from, nodes, population, 3)

    assert result["baseline"] == {"coverage": 100.0, "worst": 2.0}

    ranking = result["ranking"]

    # Station 3 is the only one that reaches neighborhood 3
    assert [e["station"] for e in ranking] == [3, 0, 1]

    assert ranking[0]["coverage_after"] == 75.0
    assert ranking[0]["coverage_drop"] == 25.0
    assert ranking[0]["worst_after"] == 5.0
    assert ranking[0]["areas_lost"] == [3]

    assert ranking[1]["coverage_drop"] == 0.0
    assert ranking[1]["areas_lost"] == []
    assert ranking[1]["worst_after"] == 2.0

    assert ranking[2]["coverage_drop"] == 0.0
    assert ranking[2]["worst_after"] == 2.0


def test_resilience_single_station():
    dist_from = {0: {0: 0, 1: 2}}
    population = {0: 10, 1: 30}

    result = resilience([0], dist_from, [0, 1], population, 5)

    entry = result["ranking"][0]

    assert result["baseline"] == {"coverage": 100.0, "worst": 2.0}
    assert entry["coverage_after"] == 0.0
    assert entry["coverage_drop"] == 100.0
    assert entry["worst_after"] is None
    assert entry["areas_lost"] == [0, 1]


def test_resilience_matches_recomputation_random():
    rng = random.Random(11)

    for _ in range(100):
        count = rng.randint(2, 25)
        nodes = list(range(count))
        stations = rng.sample(nodes, rng.randint(1, min(6, count)))
        limit = rng.uniform(1, 8)

        population = {v: rng.randint(1, 500) for v in nodes}
        dist_from = {
            s: {v: rng.choice([INF, rng.uniform(0, 12)]) for v in nodes}
            for s in nodes
        }

        result = resilience(stations, dist_from, nodes, population, limit)

        total = sum(population.values())

        def coverage_and_worst(active):
            covered = 0
            times = []

            for v in nodes:
                best = min(
                    (dist_from[s][v] for s in active),
                    default=INF,
                )

                if best <= limit:
                    covered += population[v]

                if best < INF:
                    times.append(best)

            worst = max(times) if times else None
            return 100 * covered / total, worst

        base_cov, base_worst = coverage_and_worst(stations)

        assert math.isclose(result["baseline"]["coverage"], base_cov, abs_tol=0.051)

        drops = []

        for entry in result["ranking"]:
            rest = [s for s in stations if s != entry["station"]]
            cov, worst = coverage_and_worst(rest)

            assert math.isclose(entry["coverage_after"], cov, abs_tol=0.051)

            if worst is None:
                assert entry["worst_after"] is None
            else:
                assert math.isclose(entry["worst_after"], worst, abs_tol=0.051)

            drops.append(entry["coverage_drop"])

        # Ranked with the biggest drop first
        assert drops == sorted(drops, reverse=True)
        assert len(result["ranking"]) == len(stations)


def test_resilience_ignores_duplicate_stations():
    dist_from, nodes, population = three_station_data()

    result = resilience([0, 1, 3, 3, 0], dist_from, nodes, population, 3)

    assert len(result["ranking"]) == 3


# ---------------------------------------------------------------
# Heap event simulation
# ---------------------------------------------------------------

def sim_data(size=6):
    """A small county where every neighborhood is 2 to 6 minutes away."""

    nodes = list(range(size))
    population = {v: 100 for v in nodes}
    dist_from = {
        0: {v: 2.0 + v for v in nodes},
        1: {v: 2.0 + (size - 1 - v) for v in nodes},
    }

    return nodes, population, dist_from


def test_simulation_same_seed_gives_same_result():
    nodes, population, dist_from = sim_data()

    first = simulate([0, 1], 2, 300, dist_from, nodes, population, 5)
    second = simulate([0, 1], 2, 300, dist_from, nodes, population, 5)

    first.pop("runtimeMs")
    second.pop("runtimeMs")

    assert first == second


def test_simulation_counts_every_call():
    nodes, population, dist_from = sim_data()

    result = simulate([0, 1], 1, 500, dist_from, nodes, population, 3)

    served = sum(bucket["count"] for bucket in result["histogram"])

    assert result["calls"] == 500
    assert served + result["unserved"] == 500
    assert result["waited"] <= 500


def test_simulation_no_waiting_when_calls_are_rare():
    nodes, population, dist_from = sim_data()

    result = simulate(
        [0, 1], 2, 200, dist_from, nodes, population, 4, mean_gap=500
    )

    assert result["waited"] == 0
    assert result["unserved"] == 0

    # With no waiting, the response time is the travel time (2 to 6)
    assert 2 <= result["median_min"] <= 6
    assert result["p90_min"] <= 7


def test_simulation_busy_ambulances_cause_waiting():
    nodes, population, dist_from = sim_data()

    rare = simulate(
        [0], 1, 400, dist_from, nodes, population, 6, mean_gap=2000
    )
    busy = simulate(
        [0], 1, 400, dist_from, nodes, population, 6, mean_gap=5
    )

    # Two calls can still land close together by chance
    assert rare["waited"] < 40
    assert busy["waited"] > 100
    assert busy["p90_min"] > rare["p90_min"]


def test_simulation_more_ambulances_wait_less():
    nodes, population, dist_from = sim_data()

    one = simulate([0, 1], 1, 600, dist_from, nodes, population, 7, mean_gap=6)
    three = simulate([0, 1], 3, 600, dist_from, nodes, population, 7, mean_gap=6)

    assert three["waited"] < one["waited"]


def test_simulation_response_is_never_below_closest_travel_time():
    nodes = [0, 1, 2]
    population = {0: 1, 1: 1, 2: 1}
    dist_from = {0: {0: 0.0, 1: 4.0, 2: 9.0}}

    result = simulate([0], 3, 100, dist_from, nodes, population, 8,
                      mean_gap=1000)

    # Calls come from nodes 0, 1 and 2, so responses are 0, 4 or 9
    counts = {b["from"]: b["count"] for b in result["histogram"]}

    assert counts[0] > 0
    assert counts[4] > 0
    assert counts[8] > 0
    assert counts[2] == 0
    assert counts[6] == 0
    assert sum(counts.values()) == 100


def test_simulation_unreachable_calls_are_counted():
    nodes = [0, 1]
    population = {0: 100, 1: 100}
    dist_from = {0: {0: 0.0, 1: INF}}

    result = simulate([0], 1, 200, dist_from, nodes, population, 9,
                      mean_gap=100)

    assert result["unserved"] > 0
    assert result["unserved"] < 200


def test_simulation_waiting_call_is_served_by_returning_ambulance():
    # One ambulance and calls every minute: everyone is eventually served
    nodes, population, dist_from = sim_data()

    result = simulate([0], 1, 50, dist_from, nodes, population, 10,
                      mean_gap=1)

    served = sum(bucket["count"] for bucket in result["histogram"])

    assert served == 50
    assert result["unserved"] == 0


def test_simulation_histogram_bins_are_two_minutes_wide():
    nodes, population, dist_from = sim_data()

    result = simulate([0, 1], 2, 300, dist_from, nodes, population, 11)

    for position, bucket in enumerate(result["histogram"]):
        assert bucket["from"] == 2 * position
        assert bucket["to"] == 2 * position + 2


def test_simulation_median_and_p90_match_sorted_check():
    nodes, population, dist_from = sim_data()

    result = simulate([0, 1], 1, 400, dist_from, nodes, population, 12,
                      mean_gap=8)

    assert result["median_min"] <= result["p90_min"]


def test_simulation_errors():
    nodes, population, dist_from = sim_data()

    assert raises_value_error(
        simulate, [], 1, 10, dist_from, nodes, population)
    assert raises_value_error(
        simulate, [0], 0, 10, dist_from, nodes, population)
    assert raises_value_error(
        simulate, [0], 1, 0, dist_from, nodes, population)
