"""
Routes a line could follow between two places, beyond just the quickest one.
"""

from itertools import islice
from typing import List
import networkx as nx


def path_time(graph: nx.Graph, path) -> float:
    """Seconds to run along a path."""
    return sum(graph.edges[a, b]["weight"] for a, b in zip(path, path[1:]))


def alternatives(graph: nx.Graph, start: str, end: str, count: int, max_detour: float) -> List[list]:
    """
    Up to `count` loop-free paths, quickest first.

    Paths slower than `max_detour` times the quickest are left out.
    """
    found: List[list] = []
    limit = 0.0
    for path in islice(nx.shortest_simple_paths(graph, start, end, weight="weight"), count):
        seconds = path_time(graph, path)
        if not found:
            limit = seconds * max_detour
        elif seconds > limit:
            break
        found.append(path)
    return found
