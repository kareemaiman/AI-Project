"""
How full trains get, and who does not fit.

Everyone takes their quickest journey even if the train is full: riders do not
switch to another line, and two lines over the same track are not shared out. So
this shows where seats run short rather than predicting where people go instead.
"""

from typing import List, Tuple
import numpy as np


def node_flows(distance: np.ndarray, previous: np.ndarray, trips: np.ndarray) -> np.ndarray:
    """
    Trips passing through each node of the journey graph, one row per origin.

    Args:
        distance, previous: Shortest-path trees from each origin.
        trips: Trips from each origin to each of the first nodes (the stations).
    """
    origins, nodes = distance.shape
    reached = np.isfinite(distance)
    flow = np.zeros(distance.size + 1)  # One extra slot takes what is handed past the origin
    first = np.zeros(distance.shape)
    first[:, :trips.shape[1]] = trips
    flow[:-1] = np.where(reached, first, 0).ravel()
    above = np.where(previous >= 0, previous + nodes * np.arange(origins)[:, None], distance.size)
    above = np.append(above.ravel(), distance.size)
    # Each round doubles how far up the tree riders have been counted.
    while (above[:-1] != distance.size).any():
        flow += np.bincount(above, weights=flow, minlength=len(flow))
        flow[-1] = 0
        above = above[above]
    return flow[:-1].reshape(distance.shape)


def crowding(flow: np.ndarray, previous: np.ndarray, spans: List[Tuple[int, int, float]],
             peak: float) -> Tuple[float, float]:
    """
    Riders a day who do not fit, and the busiest section as a share of its seats.

    Args:
        spans: For each direction of each line, its first node, number of stops
            and seats it offers in a day.
        peak: Busiest hour's demand compared with the average hour.
    """
    left, busiest = 0.0, 0.0
    for first, stops, seats in spans:
        if stops < 2:
            continue
        nodes = np.arange(first + 1, first + stops)
        riding = previous[:, nodes] == nodes - 1  # Arrived by staying on this train
        load = (flow[:, nodes] * riding).sum(axis=0) * peak
        if seats <= 0:
            continue
        busiest = max(busiest, float(load.max()) / seats)
        left += max(0.0, float(load.max()) - seats) / peak
    return left, busiest
