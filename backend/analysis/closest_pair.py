"""
Problem:
Find the two stations that are closest to each other, to warn
about stations placed too close together.

Input:
    points: List of (id, x, y) tuples, for example station IDs
    with their map coordinates.

Output:
    (distance, id_a, id_b) for the closest pair, or None if there
    are fewer than two points.

Design:
    Divide and conquer.
    1. Sort the points by x once.
    2. Split them into a left half and a right half.
    3. Find the closest pair inside each half. Let d be the smaller.
    4. A closer pair must have one point in each half and both points
       within d of the dividing line. Take those points in the strip,
       ordered by y. Each point only needs to be compared with the
       next few points whose y is within d (at most 7).
    The halves come back sorted by y and are merged, so no extra
    sort is needed at each level.

Time Complexity:
    T(n) = 2T(n/2) + O(n), so O(n log n) by the master method
    (a = 2, b = 2, f(n) = O(n), case 2).

Space Complexity:
    O(n) for the sorted lists and the strip.
"""

import math

from backend.analysis.quicksort import quicksort


def closest_pair(points):
    """Return (distance, id_a, id_b) for the closest pair of points."""

    if len(points) < 2:
        return None

    by_x = quicksort(points, key=lambda p: (p[1], p[2], p[0]))

    squared, a, b, _ = _solve(by_x)

    return math.sqrt(squared), a, b


def _squared(p, q):
    """Squared distance between two (id, x, y) points."""

    dx = p[1] - q[1]
    dy = p[2] - q[2]

    return dx * dx + dy * dy


def _merge_by_y(left, right):
    """Merge two lists that are already sorted by y."""

    merged = []
    i = 0
    j = 0

    while i < len(left) and j < len(right):

        if left[i][2] <= right[j][2]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    merged.extend(left[i:])
    merged.extend(right[j:])

    return merged


def _solve(by_x):
    """
    Return (squared distance, id_a, id_b, points sorted by y)
    for a list of at least two points sorted by x.
    """

    n = len(by_x)

    # Base case: compare every pair, then sort by y
    if n <= 3:

        best = math.inf
        best_a = None
        best_b = None

        for i in range(n):
            for j in range(i + 1, n):

                d = _squared(by_x[i], by_x[j])

                if d < best:
                    best = d
                    best_a = by_x[i][0]
                    best_b = by_x[j][0]

        by_y = list(by_x)

        for i in range(1, len(by_y)):

            current = by_y[i]
            j = i - 1

            while j >= 0 and by_y[j][2] > current[2]:
                by_y[j + 1] = by_y[j]
                j -= 1

            by_y[j + 1] = current

        return best, best_a, best_b, by_y

    middle = n // 2
    line_x = by_x[middle][1]

    left_d, left_a, left_b, left_y = _solve(by_x[:middle])
    right_d, right_a, right_b, right_y = _solve(by_x[middle:])

    if left_d <= right_d:
        best, best_a, best_b = left_d, left_a, left_b
    else:
        best, best_a, best_b = right_d, right_a, right_b

    by_y = _merge_by_y(left_y, right_y)

    # Points close enough to the dividing line, ordered by y
    strip = [
        p for p in by_y
        if (p[1] - line_x) ** 2 < best
    ]

    for i in range(len(strip)):

        j = i + 1

        while (
            j < len(strip)
            and (strip[j][2] - strip[i][2]) ** 2 < best
        ):

            d = _squared(strip[i], strip[j])

            if d < best:
                best = d
                best_a = strip[i][0]
                best_b = strip[j][0]

            j += 1

    return best, best_a, best_b, by_y


def brute_force_closest_pair(points):
    """Check every pair. Used by the tests to verify closest_pair."""

    if len(points) < 2:
        return None

    best = math.inf

    for i in range(len(points)):
        for j in range(i + 1, len(points)):

            d = _squared(points[i], points[j])

            if d < best:
                best = d

    return math.sqrt(best)
