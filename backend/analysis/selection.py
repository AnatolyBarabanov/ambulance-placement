"""
Problem:
Find the median and the 90th percentile response time without
sorting all the values.

Input:
    values: List of numbers.
    k: Rank wanted, counting from 0 (0 is the smallest).
    percent: Percentile between 0 and 100.

Output:
    The k-th smallest value, the median, or the percentile value.

Design:
    Median-of-medians selection.
    1. Split the values into groups of five and take the median
       of each group.
    2. Find the median of those medians by calling select again.
       This is the pivot.
    3. Split the values into smaller, equal and larger than the pivot.
    4. Continue only in the part that holds rank k.
    The pivot always has at least 30 percent of the values on each
    side, so every step removes a constant fraction of the input.

Time Complexity:
    O(n) in the worst case, from T(n) <= T(n/5) + T(7n/10) + O(n).

Space Complexity:
    O(n) for the partition lists.

Percentiles use the nearest-rank method: the value at rank
ceil(percent / 100 * n), counting from 1.
"""

import math


def select(values, k):
    """Return the k-th smallest value (k counts from 0)."""

    if not values:
        raise ValueError("Cannot select from an empty list.")

    if k < 0 or k >= len(values):
        raise ValueError("Rank k is out of range.")

    return _select(list(values), k)


def _insertion_sort(group):
    """Sort a very small list in place and return it."""

    for i in range(1, len(group)):

        current = group[i]
        j = i - 1

        while j >= 0 and group[j] > current:
            group[j + 1] = group[j]
            j -= 1

        group[j + 1] = current

    return group


def _select(items, k):
    """Median-of-medians selection on a list that may be changed."""

    while True:

        if len(items) <= 5:
            return _insertion_sort(items)[k]

        # Median of every group of five
        medians = []

        for start in range(0, len(items), 5):
            group = _insertion_sort(items[start:start + 5])
            medians.append(group[len(group) // 2])

        # The pivot is the median of the medians
        pivot = _select(medians, len(medians) // 2)

        smaller = []
        equal = []
        larger = []

        for value in items:

            if value < pivot:
                smaller.append(value)
            elif value > pivot:
                larger.append(value)
            else:
                equal.append(value)

        if k < len(smaller):
            items = smaller

        elif k < len(smaller) + len(equal):
            return pivot

        else:
            k -= len(smaller) + len(equal)
            items = larger


def median(values):
    """Return the median of a list of numbers."""

    n = len(values)

    if n == 0:
        raise ValueError("Cannot take the median of an empty list.")

    if n % 2 == 1:
        return select(values, n // 2)

    low = select(values, n // 2 - 1)
    high = select(values, n // 2)

    return (low + high) / 2


def percentile(values, percent):
    """Return the nearest-rank percentile of a list of numbers."""

    n = len(values)

    if n == 0:
        raise ValueError("Cannot take a percentile of an empty list.")

    if percent < 0 or percent > 100:
        raise ValueError("Percent must be between 0 and 100.")

    # Rounding first avoids float noise such as 27.000000000000004
    rank = math.ceil(round(percent * n / 100, 9))
    rank = max(1, rank)

    return select(values, rank - 1)
