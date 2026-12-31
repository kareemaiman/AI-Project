# Planning train lines for short passenger journeys: experiments so far

Kareem Aiman, Smart Rail project. 31 December 2026. Code, experiments and draft
prepared with Claude Code.

## Abstract

Given a railway map and a number of trains, we search for the lines the trains
should shuttle along so that passengers reach any station from any other
quickly. We compare local search, an evolutionary search, and three versions of
the evolutionary search screened by a learned model (decision tree, random
forest, small neural network). The methods are close: over three maps the plain
evolutionary search averaged about 0.5% behind the best method on each map. The
largest effect found was a fault in how candidate routes were chosen, not the
choice of method: a station left off every candidate made some random seeds
produce much worse plans. Running four searches side by side gave a further
gain too small to separate from chance. All figures are from a model with no
real passenger data and have not been validated against a real railway.

## 1. Problem

A **line** is an ordered list of stations; trains shuttle along it, calling at
every station. A **plan** is a set of lines and a number of trains on each,
using no more than the trains available. Routes are quickest paths between pairs
of stations.

With `n` trains on a line, one-way time `T` and turnaround `L` (600 s), the time
between trains is `h = 2(T + L) / n`. `T` is running time plus 7% spare plus a
120 s stop at each intermediate station.

## 2. Rating a plan

**During the search** each direction of each line is added to a graph. Boarding
costs `h/2` of waiting plus a 300 s penalty for each change of train; riding
costs the running and stopping time. Shortest paths give every journey. Demand
between two stations is the product of their weights, all 1 unless a map says
otherwise. An impossible journey costs 72 hours. Sections asked to carry more
than 0.8 of their capacity add a penalty. Maps with more than 50 stations are
rated from a sample of 50 origins.

**Afterwards** the cheapest few plans (6 by default) are booked for a whole day
in the simulator's own scheduler, which must find no rule violations. Waits are
recalculated from the booked departures, as `sum(gap²) / (2 × day)`, and rides
from booked arrivals. The **score** reported below is the passenger cost plus a
quarter of the average time a train is held by other trains, in minutes. Lower
is better. It includes penalties, so it is larger than the journey time.

## 3. Search methods

| Method | Description |
|---|---|
| Local search | Start from lines covering the map or added one train at a time, then keep small changes that help. Stops early after 4,000 tries without improvement |
| Evolution | Population 40, 4 kept unchanged, tournaments of 3, crossover 0.7, mutation 0.9 |
| + decision tree | Six children bred per place; a tree (depth 8) predicts which to rate, with a fifth chosen at random |
| + random forest | The same with 30 trees |
| + neural net | The same with two layers of 32 neurons |

The models learn from the plans rated during one search, are retrained every 200
ratings, and are then discarded. Their inputs are how often trains serve each
station and a few figures about the whole plan.

## 4. Experiments

Maps: Egypt (15 stations, 8 trains; hand-drawn, **no real track lengths**),
Cairo–Alexandria (108 passenger stations, 30 trains; from OpenStreetMap) and
Alexandria (16 stations, 6 trains; from OpenStreetMap). Machine: Intel
i7-1255U, 12 threads. The main comparison used 60 s of search, seeds 1–10, one
search per run, six runs at a time. Intervals are on the difference from the
best method, paired by seed (t, 9 degrees of freedom), not adjusted for making
several comparisons.

### 4.1 A first, short comparison

With 20 s and 3 seeds, evolution came first on Egypt (520, against 529 to 542)
and evolution with a random forest first on Cairo–Alexandria (297, against 300
to 304). The second result did not survive more runs.

### 4.2 Egypt and Alexandria

**Egypt**

| Method | Mean score | SD | Range | Mean journey (min) | Behind best (95% CI) | Plans tried |
|---|---|---|---|---|---|---|
| Evolution | 527.8 | 16.7 | 511–558 | 516.1 | best | 95,791 |
| Evolution + decision tree | 529.2 | 20.2 | 497–558 | 518.1 | 1.3 ± 21.9 | 35,285 |
| Evolution + neural net | 534.0 | 18.2 | 511–558 | 522.2 | 6.2 ± 19.4 | 19,238 |
| Evolution + random forest | 539.0 | 21.7 | 487–558 | 526.1 | 11.1 ± 18.3 | 24,910 |
| Local search | 539.8 | 0.0 | 540–540 | 521.4 | 12.0 ± 12.0 | 74,972 |

**Alexandria**

| Method | Mean score | SD | Range | Mean journey (min) | Behind best (95% CI) | Plans tried |
|---|---|---|---|---|---|---|
| Evolution | 56.0 | 1.9 | 54–60 | 54.7 | best | 84,384 |
| Evolution + random forest | 56.4 | 1.9 | 55–60 | 55.2 | 0.4 ± 2.2 | 21,486 |
| Evolution + neural net | 56.4 | 2.4 | 54–60 | 55.1 | 0.4 ± 1.9 | 16,024 |
| Evolution + decision tree | 56.5 | 2.2 | 54–60 | 55.1 | 0.5 ± 2.2 | 30,586 |
| Local search | 58.5 | 0.0 | 58–58 | 57.0 | 2.5 ± 1.3 | 69,110 |

Local search gave the same score for all ten seeds on both maps, and on average
stopped before its time was up. On Alexandria it was reliably behind evolution.

### 4.3 Why seeds disagreed on the large map

On Cairo–Alexandria, scores in the first 60 s comparison ran from 238 to 343.
Only 250 candidate routes are considered, partly chosen at random. In a
diagnostic of ten seeds (20 s each), every plan that could not serve all stations
came from a seed whose candidates left one station out.

| 10 seeds, 20 s | Before | After |
|---|---|---|
| Seeds with a station on no candidate | 5 | 0 |
| Plans serving every station | 5 | 10 |
| Search cost, minutes | 212–295 | 212–230 |

The fix adds routes until every station with track is on at least one. Egypt and
Alexandria keep all their candidates, so their results above are unaffected.

### 4.4 Cairo–Alexandria after the fix

| Method | Mean score | SD | Range | Mean journey (min) | Behind best (95% CI) | Plans tried |
|---|---|---|---|---|---|---|
| Local search | 253.6 | 11.5 | 242–278 | 245.5 | best | 10,046 |
| Evolution + decision tree | 254.5 | 8.7 | 243–273 | 246.5 | 0.9 ± 5.4 | 5,561 |
| Evolution + random forest | 256.3 | 5.4 | 247–263 | 248.0 | 2.6 ± 6.0 | 4,552 |
| Evolution + neural net | 257.1 | 8.3 | 241–273 | 248.9 | 3.5 ± 7.0 | 4,538 |
| Evolution | 257.5 | 7.5 | 247–272 | 249.2 | 3.9 ± 6.9 | 13,887 |

No method is reliably better than another here. Scores across all 50 runs fell
from 238–343 to 241–278.

### 4.5 Four searches side by side

Evolution, 20 s, seeds 1–10. Each search has its own seed and the full time; the
cheapest plans of all go to the scheduler.

| Searches | Mean score | SD | Range |
|---|---|---|---|
| 1 | 256.5 | 8.4 | 247–272 |
| 4 | 253.7 | 6.2 | 244–263 |

Four did better on 6 seeds, worse on 3 and equal on 1. The mean paired gain,
2.8, is smaller than its uncertainty. Four searches also rated about 2.6 times
as many plans as one, not 4 times.

### 4.6 Planned service against existing trains

Final defaults (evolution, 4 searches, 20 s), one run each. Averages cover only
journeys that are possible.

| Map, trains | Service | Journey (min) | Wait | Ride | Journeys possible | Held per trip |
|---|---|---|---|---|---|---|
| Egypt, 5 | the map's trains | 883 | 579 | 303 | 100% | 27 |
| Egypt, 5 | planned | 570 | 322 | 247 | 100% | 8 |
| Cairo–Alexandria, 30 | random routes | 299 | 230 | 69 | 13% | 1 |
| Cairo–Alexandria, 30 | planned | 249 | 135 | 114 | 100% | 16 |

The random routes on Cairo–Alexandria are a weak baseline, and because they
serve only 13% of journeys their times are not comparable with the plan's. The
Egypt minutes only compare one plan with another.

## 5. Defaults chosen

Evolution, four searches side by side. Evolution with a decision tree did about
as well; plain evolution needs no model training.

## 6. Limitations

- No passenger demand data; every pair of stations counts equally.
- No express or skip-stop trains, depots, crew limits or rush hours.
- Only quickest paths are candidate routes.
- Three maps, one machine, ten seeds: small differences cannot be resolved.
- The score's weights (change penalty, train holding, impossible journeys) are
  choices, not measurements, and the ranking may change with them.
- The methods are heuristics. How far the plans are from the best possible is
  unknown.
- Nothing has been validated against real running.

## 7. Next steps

1. Real or estimated demand per station.
2. Express trains that skip stations.
3. A lower bound, or exact answers on small maps, to measure the gap to optimal.
4. One model trained on many maps and reused.

## 8. Reproducing

```bash
python -m tools.benchmark egypt:8 cairo_alexandria:30 alexandria:6 --seconds 60 --seeds 10
```

Results depend on processor speed because searches are limited by time. Raw
per-run results are in [data/](data/).
