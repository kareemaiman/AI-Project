# Operator guide: offline what-if studies

Smart Rail is an **offline planning** tool for questions such as "what if we add two
trains, or a passing loop here?". It must not be used for live dispatching or
signalling: that needs formal safety certification.

## Tools

Run these from the project root.

| Command | What it does |
| :--- | :--- |
| `python -m tools.simulate egypt --runs 200` | Plans a day, replays it under random delays, reports punctuality and capacity use. Give several maps to compare scenarios. |
| `python -m tools.simulate egypt --close "Cairo,Tanta,360,480"` | Same, with a section (or station) closed between two times, in minutes. |
| `python -m tools.optimise hub --iterations 300` | Searches for a better booking order than the baseline orders. |
| `.venv/bin/python -m tools.optimise hub --exact` | Exact CP-SAT plan against first-fit. Install with `pip install -r requirements-exact.txt`. |
| `python -m tools.validate egypt observed.csv` | Compares simulated arrivals with recorded ones (`train_id,station,arrival`). |
| `python -m tools.import_map osm\|gtfs\|railml SOURCE TARGET` | Converts a local file into a map file. |
| `python -m tools.check_schedules --days 7` | Re-checks every map and solver with the independent validator. |

## Map file

Times in map files are minutes; lengths are kilometres or metres as named.

| Item | Keys |
| :--- | :--- |
| Station | `name`, `x`, `y`, `platforms`, `platform_lengths_m`, `sidings_m`, `junction` |
| Track | `from`, `to`, `length_km`, `speed_kmh`, `tracks`, `blocks`, `gradient_permille`, `bidirectional` |
| Closure | `track: [a, b]` or `station: name`, `from_min`, `to_min` |
| Train | `id`, `stops`, `start_delay_min`, `priority`, `max_speed_kmh`, `acceleration_ms2`, `braking_ms2`, `length_m`, `calls`, `connections`, `repeat` |
| Call | `stop_index`, `dwell_min`, `arrive_min`, `depart_min` |
| Connection | `station`, `from_train`, `min_transfer_min` |

## How delays are modelled

Planned run times include a recovery margin (`recovery_allowance_fraction`, 7%) that a
late train can use. Turnarounds can shrink to `min_turnaround_seconds`. The random
delay figures in `data/config.json` under `disruption` are **assumptions, not measured
data**; replace them with recorded figures before quoting punctuality.

## Exact planner

`--exact` plans one trip of each train over the shortest path for each leg, choosing
departures, stops, running lines and station tracks together. "Proven optimal" means
optimal for that model only. It is practical for small cases: ten trains along
Cairo - Alexandria reached the time limit with a wide gap to the proven bound.

## The Cairo - Alexandria map

`data/maps/cairo_alexandria.json` was imported from OpenStreetMap (ODbL) on
2026-12-30. The shortest path Ramses - Misr Station is 208 km, close to the published
figure. It is otherwise unchecked:

- No speed limits are tagged, so 100 km/h is assumed everywhere.
- Track counts are inferred from lines drawn side by side; check them.
- Nameless stations are left out; stations named only in Arabic appear as
  `Station N`, with the original in `local_name`.
- Platform counts, signalling, gradients, trains and the timetable are missing.

## Limits

- **Not validated.** No result has been compared with real running. Until
  `validate.py` shows a small error on a real line, treat results as relative
  comparisons at best.
- **The other shipped maps are illustrative.** Their lengths, track counts and speeds
  are not real, including the `egypt` map.
- **Importers:** OpenStreetMap has been tried on one real extract; GTFS and railML only
  on small hand-made files. GTFS has no track layout, so it is inferred.
- **The default optimiser is a heuristic** over booking order.
- Junctions are modelled as points; signalling is a number of equal blocks per section.

## Next steps that need outside input

1. Speed limits, platforms and track counts checked against a reliable source.
2. A real timetable and a few weeks of recorded arrivals.

It is also worth looking at [OSRD](https://osrd.fr), an open-source tool in this
space, before building more infrastructure modelling here.
