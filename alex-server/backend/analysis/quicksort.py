"""
Problem:
Sort items by a numeric key, for example to rank the slowest
neighborhoods or the stations whose closure hurts the most.

Input:
    items: List of items.
    key: Function that returns the sort key of an item.
    reverse: True for largest first.
    rng: Optional random.Random, so tests can repeat a run.

Output:
    A new sorted list. The input list is not changed.

Design:
    Randomized QuickSort. A random pivot is chosen, the range is
    split into smaller, equal and larger keys (three-way partition),
    and the smaller and larger parts are sorted the same way.
    The equal part is already in place, so many repeated keys
    do not slow the sort down. The loop continues on the larger
    part and recurses on the smaller part, so the recursion depth
    stays O(log n).

Time Complexity:
    O(n log n) expected for any input. The worst case is O(n^2)
    but a random pivot makes it very unlikely.

Space Complexity:
    O(n) for the copy, plus O(log n) for the recursion.
"""

import random


def quicksort(items, key=None, reverse=False, rng=None):
    """Return a sorted copy of items."""

    if rng is None:
        rng = random.Random()

    if key is None:
        pairs = [(item, item) for item in items]
    else:
        pairs = [(key(item), item) for item in items]

    _sort_range(pairs, 0, len(pairs) - 1, rng)

    result = [item for _, item in pairs]

    if reverse:
        result.reverse()

    return result


def _sort_range(pairs, low, high, rng):
    """Sort pairs[low..high] in place by the first value of each pair."""

    while low < high:

        pivot = pairs[rng.randint(low, high)][0]

        # Three-way partition:
        # pairs[low..less-1] < pivot
        # pairs[less..i-1] == pivot
        # pairs[greater+1..high] > pivot
        less = low
        i = low
        greater = high

        while i <= greater:

            value = pairs[i][0]

            if value < pivot:
                pairs[less], pairs[i] = pairs[i], pairs[less]
                less += 1
                i += 1

            elif value > pivot:
                pairs[i], pairs[greater] = pairs[greater], pairs[i]
                greater -= 1

            else:
                i += 1

        # Recurse on the smaller side, loop on the larger side
        if less - low < high - greater:
            _sort_range(pairs, low, less - 1, rng)
            low = greater + 1
        else:
            _sort_range(pairs, greater + 1, high, rng)
            high = less - 1
