"""
Problem:
For each neighborhood, find which stations can reach it within
T minutes, and answer that question quickly.

Input:
    dist_from: Dictionary {station: {neighborhood: minutes}}.
        Unreachable neighborhoods use math.inf.
    nodes: List of all neighborhood IDs.
    limit: The time limit T in minutes.

Output:
    A CoverageIndex. index.stations_for(node) returns the list of
    stations that reach the node within T minutes.

Design:
    A hash table (Python dict) maps every neighborhood to the list of
    stations that cover it. The table is built once by checking every
    station against every neighborhood. After that, a lookup is a
    single dictionary access, and the number of covering stations is
    the length of the list. A neighborhood is covered when its list
    is not empty.

Time Complexity:
    Build: O(s * n) for s stations and n neighborhoods.
    Lookup: O(1) on average.

Space Complexity:
    O(n + s * n) in the worst case, when every station covers
    every neighborhood.
"""


class CoverageIndex:
    """Hash index from neighborhood to the stations that cover it."""

    def __init__(self, dist_from, nodes, limit):

        self.limit = limit
        self.nodes = list(nodes)
        self.table = {node: [] for node in self.nodes}

        for station, distances in dist_from.items():

            for node in self.nodes:

                if distances.get(node, float("inf")) <= limit:
                    self.table[node].append(station)

    def stations_for(self, node):
        """Stations that reach the node within T minutes."""

        return self.table[node]

    def is_covered(self, node):
        """True if at least one station reaches the node within T."""

        return len(self.table[node]) > 0

    def covered_nodes(self):
        """List of neighborhoods covered by at least one station."""

        return [node for node in self.nodes if self.table[node]]

    def coverage_percent(self, population):
        """Share of the population that is covered, from 0 to 100."""

        total = sum(population[node] for node in self.nodes)

        if total == 0:
            return 0.0

        covered = sum(
            population[node]
            for node in self.nodes
            if self.table[node]
        )

        return 100 * covered / total
