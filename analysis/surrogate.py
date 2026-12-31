"""
Small learned models that guess a plan's cost from a description of it, so the
search can skip rating plans that look poor.
"""

import math
import warnings
from typing import List, Optional
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

FIRST_TRAINING = 60  # Rated plans needed before a model is trusted at all
MOST_REMEMBERED = 3000


class Surrogate:
    """A decision tree, random forest or small neural net over plan features."""

    def __init__(self, kind: str, search):
        self.kind, self.search = kind, search
        self.settings = search.settings
        self.rows: List[np.ndarray] = []
        self.targets: List[float] = []
        self.model = None
        self.scaler: Optional[StandardScaler] = None
        self.fitted_at = 0
        self.seen = 0

    def features(self, plan: tuple) -> np.ndarray:
        """Trains an hour past each station, and a few figures about the whole plan."""
        stations = self.search.demand.index
        hourly = np.zeros(len(stations))
        gaps, lengths = [], []
        for line in plan:
            gap = self.search.timing.headway(line)
            gaps.append(gap)
            lengths.append(len(line.stops))
            for stop in line.stops:
                hourly[stations[stop]] += 3600 / gap
        reached = (hourly > 0).mean()
        overall = [len(plan), sum(x.trains for x in plan), np.mean(gaps) / 3600, max(gaps) / 3600,
                   np.mean(lengths), reached, self.search.timing.overload(list(plan)),
                   self.search.connected_share(plan)]
        return np.concatenate([hourly, overall])

    def remember(self, plan: tuple, cost: float) -> None:
        """Adds a rated plan to the training data."""
        self.rows.append(self.features(plan))
        self.targets.append(math.log(max(cost, 1.0)))
        self.seen += 1
        del self.rows[:-MOST_REMEMBERED], self.targets[:-MOST_REMEMBERED]

    def _new_model(self):
        s, seed = self.settings, self.settings["seed"]
        if self.kind == "tree":
            return DecisionTreeRegressor(max_depth=s["tree_depth"], random_state=seed)
        if self.kind == "forest":
            return RandomForestRegressor(n_estimators=s["forest_trees"], max_depth=s["tree_depth"],
                                         max_features=0.5, random_state=seed)
        return MLPRegressor(hidden_layer_sizes=(s["hidden_units"], s["hidden_units"]), learning_rate_init=s["learning_rate"],
                            max_iter=120, random_state=seed)

    def ready(self) -> bool:
        """Trains or retrains when due; True once there is a model."""
        due = self.model is None or self.seen - self.fitted_at >= self.settings["retrain_every"]
        if self.seen >= FIRST_TRAINING and due:
            x, y = np.array(self.rows), np.array(self.targets)
            self.scaler = StandardScaler().fit(x)
            self.model = self._new_model()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)  # A short training run is enough
                self.model.fit(self.scaler.transform(x), (y - y.mean()) / (y.std() or 1.0))
            self.fitted_at = self.seen
        return self.model is not None

    def pick(self, plans: list, count: int) -> list:
        """The plans predicted cheapest, keeping a few at random so it can be proven wrong."""
        random_share = max(1, count // 5)
        guesses = self.model.predict(self.scaler.transform(np.array([self.features(p) for p in plans])))
        order = np.argsort(guesses, kind="stable")
        chosen = [plans[i] for i in order[:count - random_share]]
        rest = [plans[i] for i in order[count - random_share:]]
        return chosen + self.search.rng.sample(rest, min(random_share, len(rest)))
