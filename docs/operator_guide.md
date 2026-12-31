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
| `python -m tools.import_city "Alexandria, Egypt"` | Downloads a place's railway from OpenStreetMap (Nominatim and Overpass; servers set under `import` in `data/config.json`). `--urban` adds metro and trams. No timetable is included. |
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
- Arabic names (`local_name`, shown in Arabic mode) for the other stations were
  fetched from OpenStreetMap on 2026-12-31 and matched by English name; junction
  names are translations.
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

## Planning a service

`python -m tools.plan MAP --trains N [--seconds S] [--csv FILE] [--save NEW_MAP]`,
or **Plan service…** in the window. It picks lines that trains shuttle along,
shares the trains between them, books the best candidates in the scheduler and
reports waiting, riding, changes and time trains are held.

### The Planner tab

Every number the planner uses has a control there. Changes apply at once and are
kept in `data/planner_settings.json`; `tools/plan.py` reads the same file. The
"Trains and track" values also change how the simulation itself runs, from the
next time you press Play.

### Search methods

| Method | How it searches |
|---|---|
| Local search | Adds trains one at a time, then keeps making small changes |
| Evolution (default) | Breeds a population of plans: tournaments, crossover, mutation |
| Evolution + decision tree / random forest / small neural net | As above, but a model trained on the plans rated so far guesses which children are worth rating |

The models learn from the current map during one search and are then thrown away.
They do not learn from passengers or from earlier runs.

Evolution is the default because, over three maps (Egypt, Cairo-Alexandria,
Alexandria; 60 seconds, 10 seeds each), it averaged about 0.5% behind the best
method and needs no model training. Evolution with a decision tree did equally
well. On Cairo-Alexandria no method was reliably better than another. Different
random seeds still give somewhat different plans (scores of 241 to 278 there),
so on a large map it is worth trying a few.

The planner does that itself: **Searches run side by side** (default 4) starts
that many searches with different seeds, each for the full search time, and
keeps the best plans of all. Set it no higher than your processor has threads.
The gain is small: on Cairo-Alexandria (30 trains, 20 seconds, 10 seeds), going
from 1 to 4 moved the average score from 256 to 254 and the worst from 272 to
263, and four searches did better in 6 seeds of 10. Compare the methods on
your own map with `python -m tools.benchmark egypt:8 --seconds 20 --seeds 3`.

What the figures assume:

- There is no passenger data. Every pair of stations counts equally unless you
  set station weights (**Planner** tab, **Station demand…**; 1 is normal, 0
  means nobody). They are saved with the map.
- Trains only fill up if you give **Passengers a day** (or `--passengers`). Then
  set **Passengers per train**, and how much busier the busiest hour is than the
  average. The defaults (1000 seats, flat day) are placeholders, not data.
  Riders who do not fit cost 120 minutes each. They are not sent another way,
  and lines sharing a track do not share the load, so treat the figures as a
  sign of where seats run short, not a forecast. Counting loads roughly halves
  the number of plans tried in the same time.
- Passengers arrive at random, take the line that looks quickest, and a change
  costs 5 minutes on top of the wait. Lines sharing a section are not combined.
- Averages cover a whole 24-hour day of service.
- Trains call at every station on their line. There are no express patterns,
  depots, crew limits or rush hours.
- A line may follow any of the 5 quickest paths between its ends, up to 1.5
  times the quickest (**Routes tried per station pair**, **Longest detour**). On
  20-second searches over 10 seeds this improved the score on Cairo-Alexandria
  (261 to 248) and London (606 to 587) but made Egypt worse (536 to 552), where
  trains held each other up more. Try 1 if held time is high.
- Only a limited number of candidate routes is considered. Every station with
  track is on at least one of them.
- The search is a heuristic. It finds good plans, not provably the best, and a
  longer search can find a better one.
