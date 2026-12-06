"""
Problem:
Simulate random emergency calls over time. An ambulance that is out
on a call cannot take the next one, so busy stations make some
callers wait.

Input:
    stations: List of station neighborhood IDs.
    ambulances_per_station: Ambulances at every station.
    calls: Number of emergency calls to simulate.
    dist_from: {station: {neighborhood: minutes}}, from Dijkstra.
    nodes: List of all neighborhood IDs.
    population: {neighborhood: residents}. Calls are more likely
        in bigger neighborhoods.
    rng_seed: Seed for the random numbers, so a run can be repeated.
    mean_gap: Average minutes between two calls.

Output:
    A dictionary with the number of calls, how many waited, how many
    could not be reached, the median and 90th percentile response
    time, a histogram of response times and the run time.

Design:
    Discrete event simulation with a min-heap (heapq) ordered by time.
    There are two kinds of events: a call arrives, or an ambulance
    comes back to its station.
    - A call picks a neighborhood with probability proportional to
      its population. The closest station that has a free ambulance
      sends one. If every ambulance is out, the call joins a waiting
      line.
    - A returning ambulance takes the oldest waiting call it can
      reach, or becomes free again.
    An ambulance is busy for the trip there, the time on scene
    (10 to 30 minutes) and the trip back.
    Response time is the waiting time plus the trip there.

Time Complexity:
    O(c log c + c * s) for c calls and s stations. Every event goes
    through the heap once (O(log c)) and a call looks at every
    station once to find the closest free one.

Space Complexity:
    O(c) for the stored response times, plus O(s) for the heap
    and the waiting line.
"""

import heapq
import math
import random
import time
from bisect import bisect_left
from collections import deque
from itertools import accumulate

from backend.analysis.selection import median, percentile

# Event types. A return is handled before a call at the same time.
RETURN = 0
CALL = 1

HISTOGRAM_WIDTH = 2


def simulate(
    stations,
    ambulances_per_station,
    calls,
    dist_from,
    nodes,
    population,
    rng_seed=1,
    mean_gap=15.0,
):
    """Run the dispatch simulation and return summary statistics."""

    if not stations:
        raise ValueError("At least one station is required.")

    if ambulances_per_station < 1:
        raise ValueError("Each station needs at least one ambulance.")

    if calls < 1:
        raise ValueError("At least one call is required.")

    started = time.perf_counter()

    rng = random.Random(rng_seed)

    nodes = list(nodes)
    stations = list(dict.fromkeys(stations))

    # Cumulative population, used to pick a call location by weight
    cumulative = list(accumulate(population[node] for node in nodes))
    total_population = cumulative[-1]

    free = {station: ambulances_per_station for station in stations}

    heap = []
    counter = 0
    waiting = deque()

    responses = []
    waited = 0
    unserved = 0
    generated = 0

    def travel(station, node):
        return dist_from[station].get(node, math.inf)

    def push(when, kind, data):
        nonlocal counter
        heapq.heappush(heap, (when, kind, counter, data))
        counter += 1

    def new_call(now):
        """Schedule the next call after a random gap."""
        nonlocal generated

        if total_population > 0:
            pick = rng.random() * total_population
            node = nodes[min(bisect_left(cumulative, pick), len(nodes) - 1)]
        else:
            node = nodes[rng.randrange(len(nodes))]

        push(now + rng.expovariate(1 / mean_gap), CALL, node)
        generated += 1

    def dispatch(station, node, arrival, now):
        """Send one ambulance from a station to a call."""

        minutes = travel(station, node)
        free[station] -= 1

        responses.append((now - arrival) + minutes)

        busy = minutes + rng.uniform(10, 30) + minutes
        push(now + busy, RETURN, station)

    new_call(0.0)

    while heap:

        now, kind, _, data = heapq.heappop(heap)

        if kind == RETURN:

            station = data
            free[station] += 1

            # Take the oldest waiting call this station can reach
            for position, (node, arrival) in enumerate(waiting):

                if travel(station, node) < math.inf:
                    del waiting[position]
                    dispatch(station, node, arrival, now)
                    break

        else:

            node = data

            if generated < calls:
                new_call(now)

            # Closest station that has a free ambulance
            best_station = None
            best_time = math.inf
            reachable = False

            for station in stations:

                minutes = travel(station, node)

                if minutes < math.inf:
                    reachable = True

                if free[station] > 0 and minutes < best_time:
                    best_station = station
                    best_time = minutes

            if best_station is not None:
                dispatch(best_station, node, now, now)

            elif reachable:
                waited += 1
                waiting.append((node, now))

            else:
                unserved += 1

    if responses:

        top = int(max(responses) // HISTOGRAM_WIDTH)
        counts = [0] * (top + 1)

        for value in responses:
            counts[int(value // HISTOGRAM_WIDTH)] += 1

        histogram = [
            {
                "from": index * HISTOGRAM_WIDTH,
                "to": (index + 1) * HISTOGRAM_WIDTH,
                "count": count,
            }
            for index, count in enumerate(counts)
        ]

        median_min = round(median(responses), 2)
        p90_min = round(percentile(responses, 90), 2)

    else:
        histogram = []
        median_min = None
        p90_min = None

    return {
        "calls": calls,
        "waited": waited,
        "unserved": unserved,
        "median_min": median_min,
        "p90_min": p90_min,
        "histogram": histogram,
        "runtimeMs": round((time.perf_counter() - started) * 1000, 3),
    }
