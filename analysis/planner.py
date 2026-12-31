"""
Searches for the lines and train allocation that get passengers around soonest.

First adds one train at a time wherever it helps most, then keeps trying small
changes until the time budget runs out. It is a heuristic: it finds good plans,
not provably the best one.
"""

import random
import time
from typing import Callable, List, Optional, Tuple
import networkx as nx
from analysis.lines import Line, Timing
from analysis.routes import alternatives
from analysis.service_model import Demand, score
from core.config_manager import ConfigManager
from core.models import RailwayGraph


class Search:
    """One planning run over one network."""

    def __init__(self, graph: RailwayGraph, cfg: ConfigManager, seed: Optional[int] = None):
        self.settings = dict(cfg.data["planner"])
        if seed is not None:
            self.settings["seed"] = seed
        self.rng = random.Random(self.settings["seed"])
        self.timing = Timing(graph, cfg)
        everyone = Demand(graph)
        n = len(everyone.stations)
        most = self.settings["sample_origins"]  # Larger networks are rated from this many stations
        sample = self.rng.sample(range(n), most) if n > most else None
        self.demand = Demand(graph, sample, self.settings)
        self.candidates = self._candidates(graph)
        self.best: List[Tuple[float, tuple]] = []  # Cheapest distinct plans seen
        self.rated = 0  # Plans rated so far

    def _candidates(self, graph: RailwayGraph) -> List[tuple]:
        """
        Station lists a line could follow: quickest paths between pairs of stations.

        A random part of them is kept, plus whatever it takes for every linked
        station to be on at least one, since no plan could serve a station left out.
        """
        stations = self.demand.stations
        paths = dict(nx.all_pairs_dijkstra_path(graph.graph, weight="weight"))
        ends, others = {}, {}
        for i, a in enumerate(stations):
            for b in stations[i + 1:]:
                if b not in paths.get(a, {}):
                    continue
                stops = tuple(n for n in paths[a][b] if n not in graph.junctions)
                key_pair = graph.graph.degree(a) != 2 and graph.graph.degree(b) != 2
                (ends if key_pair else others)[stops] = None
        ends, others = list(ends), list(others)
        self.rng.shuffle(ends)
        self.rng.shuffle(others)
        ends.sort(key=len, reverse=True)  # The long end-to-end lines are always worth a look
        limit = self.settings["max_candidates"]
        chosen = ends[:limit * 2 // 3]
        chosen += others[:limit - len(chosen)]
        missing = set(stations) - set().union(*map(set, chosen))
        spare = sorted(ends + others, key=len, reverse=True)
        while missing:
            best = max(spare, key=lambda c: len(missing & set(c)), default=())
            if not missing & set(best):
                break  # What is left has no track to anywhere
            chosen.append(best)
            missing -= set(best)
        return chosen + self._detours(graph, chosen)

    def _detours(self, graph: RailwayGraph, chosen: list) -> list:
        """Other sensible ways between the ends of the candidates, where the map has any."""
        count = self.settings["route_choices"]
        if count < 2:
            return []
        known, extra = set(chosen) | {c[::-1] for c in chosen}, []
        for route in chosen:
            for path in alternatives(graph.graph, route[0], route[-1], count, self.settings["max_detour"]):
                stops = tuple(n for n in path if n not in graph.junctions)
                if stops not in known:
                    known |= {stops, stops[::-1]}
                    extra.append(stops)
        return extra

    def cost(self, lines: tuple) -> float:
        """Average passenger cost of a plan, remembering the best ones."""
        services = [s for line in lines for s in self.timing.services(line)]
        rated = score(self.demand, services, penalty=self.settings["change_penalty_seconds"],
                      unserved=3600 * self.settings["unserved_hours"])
        value = rated.cost + self.settings["overload_cost"] * self.timing.overload(list(lines))
        self.rated += 1
        keep = self.settings["finalists"]
        if len(self.best) < keep or value < self.best[-1][0]:
            if all(set(lines) != set(other) for _, other in self.best):
                self.best = sorted(self.best + [(value, lines)], key=lambda x: x[0])[:keep]
        return value

    def connected_share(self, lines: tuple) -> float:
        """Share of station pairs that can reach each other, changing as needed."""
        groups: List[set] = []
        for line in lines:
            merged = set(line.stops)
            for group in [g for g in groups if g & merged]:
                merged |= group
                groups.remove(group)
            groups.append(merged)
        n = len(self.demand.stations)
        return sum(len(g) * (len(g) - 1) for g in groups) / max(1, n * (n - 1))

    def search(self, trains: int, seconds: float, stop: Callable[[], bool] = lambda: False) -> List[tuple]:
        """Runs the method chosen in the settings."""
        method = self.settings["method"]
        if method == "local":
            return self.run(trains, seconds, stop)
        from analysis.evolution import evolve
        model = None
        if method != "genetic":
            from analysis.surrogate import Surrogate  # Loads scikit-learn only when used
            model = Surrogate(method, self)
        return evolve(self, trains, seconds, stop, model)

    def build(self, trains: int, deadline: float, stop: Callable[[], bool]) -> Tuple[float, tuple]:
        """Adds trains one at a time where each helps most."""
        lines: tuple = ()
        value = float("inf")
        for used in range(trains):
            if stop():
                break
            share = max(0.02, (deadline - time.time()) / (trains - used))
            until = time.time() + share
            options = [lines[:i] + (Line(x.stops, x.trains + 1),) + lines[i + 1:] for i, x in enumerate(lines)]
            fresh = self.rng.sample(self.candidates, len(self.candidates))
            if not lines:
                fresh.sort(key=len, reverse=True)
            options += [lines + (Line(c, 1),) for c in fresh]
            found = None
            for option in options:
                c = self.cost(option)
                if found is None or c < found[0]:
                    found = (c, option)
                if time.time() > until:
                    break
            if found is None:
                break
            value, lines = found  # Even if worse: the improvement phase can drop it again
        return value, lines

    def cover(self, trains: int) -> Tuple[float, tuple]:
        """
        Another starting plan: connected lines that reach as many stations as
        possible, with the trains shared out between them.
        """
        lines: list = []
        reached: set = set()
        while len(lines) < trains:
            linked = [c for c in self.candidates if not lines or reached & set(c)]
            gain = max(linked, key=lambda c: len(set(c) - reached), default=None)
            if gain is None or not set(gain) - reached:
                break
            lines.append(Line(gain, 1))
            reached |= set(gain)
        if not lines:
            return float("inf"), ()
        for extra in range(trains - len(lines)):  # Longest wait first
            i = max(range(len(lines)), key=lambda k: self.timing.headway(lines[k]))
            lines[i] = Line(lines[i].stops, lines[i].trains + 1)
        return self.cost(tuple(lines)), tuple(lines)

    def neighbour(self, lines: tuple, trains: int) -> Optional[tuple]:
        """A small random change to a plan."""
        items = list(lines)
        used = sum(x.trains for x in items)
        move = self.rng.choice(["replace", "shift", "merge", "split", "drop", "add"])
        i = self.rng.randrange(len(items))
        if move == "replace":
            items[i] = Line(self.rng.choice(self.candidates), items[i].trains)
        elif move == "shift" and len(items) > 1:
            j = self.rng.choice([k for k in range(len(items)) if k != i])
            items[j] = Line(items[j].stops, items[j].trains + 1)
            items[i] = Line(items[i].stops, items[i].trains - 1)
        elif move == "merge" and len(items) > 1:
            j = self.rng.choice([k for k in range(len(items)) if k != i])
            items[j] = Line(items[j].stops, items[j].trains + items[i].trains)
            items[i] = Line(items[i].stops, 0)
        elif move == "split" and items[i].trains > 1:
            items[i] = Line(items[i].stops, items[i].trains - 1)
            items.append(Line(self.rng.choice(self.candidates), 1))
        elif move == "drop" and used > 1:
            items[i] = Line(items[i].stops, items[i].trains - 1)  # Idle trains can beat a jam
        elif move == "add" and used < trains:
            items.append(Line(self.rng.choice(self.candidates), 1))
        else:
            return None
        merged: dict = {}
        for x in items:
            if x.trains:
                stops = min(x.stops, x.stops[::-1])
                merged[stops] = merged.get(stops, 0) + x.trains
        return tuple(Line(s, n) for s, n in merged.items()) or None

    def run(self, trains: int, seconds: float, stop: Callable[[], bool] = lambda: False,
            progress: Callable[[float], None] = lambda value: None) -> List[tuple]:
        """The best few plans found, cheapest first."""
        if trains < 1 or not self.candidates:
            return []
        start = time.time()
        covered = self.cover(trains)
        value, lines = min(covered, self.build(trains, start + seconds * 0.5, stop), key=lambda x: x[0])
        stale = 0
        while lines and time.time() < start + seconds and stale < 4000 and not stop():
            option = self.neighbour(lines, trains)
            c = self.cost(option) if option else float("inf")
            if c < value - 1e-6:
                value, lines, stale = c, option, 0
                progress(value)
            else:
                stale += 1
            if stale and stale % 600 == 0 and self.best:  # Restart from another good plan
                value, lines = self.rng.choice(self.best)
        return [plan for _, plan in self.best]
