# Smart Rail: an honest assessment, and how it compares

31 December 2026. Written by Claude Code, which also wrote much of the recent
code and the experiment paper, so treat it as a self-review, not an independent
audit.

## Verdict

**Transit officials should not use it to make decisions today.** It is a good
learning and demonstration project, and a reasonable start for a small research
testbed. It is not a planning tool an agency could rely on.

| Use | Ready? |
|---|---|
| Learning, portfolio, coursework | Yes |
| Showing how lines, headways and single track interact | Yes |
| Research testbed for search methods | Partly: competitive on one small benchmark |
| Sketching ideas with a planner who knows its limits | Not yet: needs demand and capacity |
| Service or investment decisions | No |
| Dispatching or signalling | No, and it should never be presented that way |

## Why, in order of seriousness

1. **It does not know where people want to go.** No map has demand figures, so
   every pair of stations counts equally. A "best" plan is best for a country in
   which every trip is as popular as every other. This alone rules out real use.
2. **Trains never fill up.** There is no capacity, crowding or left-behind
   passenger. It cannot say whether a plan can carry the people.
3. **Nothing is validated.** No result has been compared with a real timetable
   or real running.
4. **The map data is thin.** On the three maps checked, every section has the
   same 100 km/h limit and there is no platform data. Single or double track on
   the imported Cairo–Alexandria map is inferred (83 of 140 sections single).
   The Egypt map is hand-drawn, with no real track lengths.
5. **The plans are not services anyone would run.** Measured with final
   settings, one run each:

   | Map, trains | Time between trains |
   |---|---|
   | Egypt, 8 | 3.5 to 4.8 hours |
   | Cairo–Alexandria, 30 | 75 to 260 minutes |
   | Alexandria, 6 | 31 to 108 minutes |

   There are no round-number departure times, rush hours or express trains.
   Some of this is simply too few trains for the area, but the tool does not
   say that a plan is impractical.
6. **The search is more optimistic than the simulator.** What the search
   predicts and what the booked day gives differ:

   | Map | Predicted journey | Booked journey |
   |---|---|---|
   | Egypt | 420 min | 512 min |
   | Cairo–Alexandria | 213 min | 244 min |
   | Alexandria | 51 min | 54 min |

   The search therefore chooses plans using figures up to about 20% too good.
   Trains waiting for each other is the likely cause; this was not isolated.
7. **No money or people.** No operating cost, energy, crew, depots, maintenance
   or mixed fleet. An official cannot weigh a plan without cost.
8. **It is not yet a product.** No licence file (so others have no clear right
   to reuse it), no users, desktop only, manual test cases not run by hand.
9. **The README claims more than the code does.** "AI-driven conflict
   resolution" and "multi-agent" describe schedulers that book trains one after
   another and retry later departures. The learned models are in the planner,
   not the scheduler, and gave no reliable gain.

## What is genuinely good

- One path from a city's name to a map, a plan, a timetable and an animation.
- Plans are booked in a scheduler and checked by a separate validator, not only
  scored by a formula.
- English and Arabic.
- Small and readable: about 11,000 lines of Python, with 173 passing tests.
- The documents state most limits openly.

Passing tests show the code does what the tests expect. They do not show that
the model matches a railway.

## Similar projects

"Read" means the official page was opened. "Search" means only search result
summaries were available, so check before relying on it. A blank claim means the
source did not say, not that the feature is absent.

### Closest in purpose

| Project | What it is | Compared with Smart Rail | Source |
|---|---|---|---|
| [LinTim](https://www.lintim.net/) | Academic open-source toolbox since 2007: line planning, timetabling, delay management, vehicle scheduling, tariffs; realistic datasets and benchmarks | **The nearest match, and far ahead on optimisation.** We are easier to see and try: map import, animation, a window | Read |
| [Netzgrafik-Editor](https://github.com/OpenRailAssociation/netzgrafik-editor-frontend) | Open-source (Apache 2.0) editor for regular-interval timetables, begun at Swiss Federal Railways | It produces the clock-face, connected timetables we lack. We search for lines automatically; its page mentions no optimiser | Read |
| [OSRD](https://github.com/OpenRailAssociation/osrd) | Open-source (LGPL 3) infrastructure design, capacity analysis, timetabling and simulation, sponsored by SNCF Réseau among others. Its own README says it is still in development and not for production | Far deeper on infrastructure and capacity. Its page mentions no line planning or demand | Read |

### Commercial rail tools

| Project | What it is | Compared with Smart Rail | Source |
|---|---|---|---|
| [OpenTrack](https://www.opentrack.ch/opentrack/opentrack_e/opentrack_e.html) | Detailed railway simulation from an ETH Zürich research project: signalling including ETCS, delays, energy. Used by operators and consultancies | A different league for simulation. It does not describe line planning | Read |
| RailSys (RMCon) | Infrastructure, timetable, conflict detection and delay simulation | Same, plus capacity studies used in industry | Search |
| [Viriato](https://sma-partner.com/en/software/viriato) | Timetable planning with vehicle rosters and platform charts; reports over 60 customers | What a timetable planner actually works in | Search |

### Public transport planning and modelling

| Project | What it is | Compared with Smart Rail | Source |
|---|---|---|---|
| PTV Visum | Strategic transport demand modelling | Starts from demand, which we lack | Search |
| [MATSim](https://matsim.org/) | Open-source agent-based simulation of travellers, including public transport | Models people's choices; we assume them | Search |
| [Eclipse SUMO](https://github.com/eclipse-sumo/sumo) | Open-source microscopic multimodal traffic simulation; newer work builds rail scenarios from OSM and GTFS | Stronger simulation engine; not a line planner | Search |
| [Conveyal](https://github.com/conveyal/r5) | Open-source scenario comparison by what people can reach, from OSM and GTFS | Answers a better question for officials than average journey time | Search |
| [Optibus](https://optibus.com/product/planning/), [HASTUS](https://www.giro.ca/en/solutions/network-planning), Remix | Commercial network planning and scheduling used by agencies (HASTUS names Los Angeles Metro) | Built around agency data, costs and staff. Remix was not researched | Search |

### Research

Choosing routes and frequencies is a long-studied problem (the *transit network
design and frequency setting problem*). Genetic algorithms, which our default
resembles, are common in it, and there is a standard small test network
(Mandl's) on which published methods are compared. See the survey by
[Durán-Micco and Vansteenwegen (2022)](https://repository.tudelft.nl/record/uuid:bacf93fb-c136-4481-ac77-6d403dd97609).
Separately, the Swiss railway's
[Flatland challenge](https://arxiv.org/abs/2012.05893) studies reinforcement
learning for rescheduling trains.

So **our methods are not new**, and the experiment paper is a project report,
not research that would pass review.

### Result on Mandl's benchmark

Added after the first version of this report. Six routes of 2 to 8 stops, a
5-minute penalty per change, no waiting or capacity; 20 seconds per search,
10 seeds. Lower average journey is better; no route set can beat 10.01 minutes,
the average if everyone rode the quickest path with no changes.

| Routes the search may use | Mean journey across the five methods | Best single run | Trips with no change |
|---|---|---|---|
| Any path | 10.31 to 10.42 | 10.25 | 93 to 96% |
| Quickest paths only (what the planner did then) | 10.76 to 10.92 | 10.71 | 85 to 87% |

Published passenger-focused results for the same case, from
[Table 4.2 of Holliday's thesis](https://arxiv.org/pdf/2502.17758):

| Method | Average journey | Trips with no change |
|---|---|---|
| Ahmed et al. (2019) | 10.18 | 97.17% |
| Hüsselmann et al. (2023), NSGA-II | 10.19 | 97.36% |
| John et al. (2014) | 10.25 | not given |
| Mumford (2013) | 10.27 | 95.38% |
| Kılıç and Gök (2014) | 10.29 | 95.5% |
| RC-EA | 10.32 | 94.15% |
| NEA | 10.47 | 91.89% |

- **The search itself is competent.** Allowed any route, it lands inside the
  published range, though behind the best methods.
- **The planner's shortcut is costly.** Offering only quickest paths (105 routes
  instead of 1,291) gives results worse than every published method above. The next section
  is what was done about it.
- **The learned models still make no clear difference.**

This tests only the choice of routes, not frequencies, train numbers or the
timetable. The published figures may be single best runs or averages, so small
differences should not be read into. The data came from a
[third-party copy](https://github.com/IA-Avanzada-2013/UTRP-MO) of the benchmark
files; it matches the published size (15 stops, 15,570 trips, 21 streets; the
thesis counts 20). Reproduce with `python -m tools.mandl`.

### After widening the planner's routes

The planner now tries the 5 quickest paths between each pair of stations, up to
1.5 times the quickest. On Mandl (evolution, 10 seeds) the average journey fell
from 10.87 to 10.41 minutes. On our maps (20-second searches, 10 seeds, score in
minutes, lower is better):

| Map | 1 route | 3 routes | 5 routes |
|---|---|---|---|
| Cairo–Alexandria, 30 trains | 261.4 | 264.8 | 248.0 |
| London, 8 trains | 606.1 | 589.3 | 587.1 |
| Egypt, 8 trains | 535.5 | 546.1 | 552.1 |

With 5 routes, Cairo–Alexandria and London improved by more than chance would
explain, and Egypt got worse. On Egypt the time trains were held rose from 40 to
80 minutes per trip; the search does not predict holding well (item 6 above),
which is the likely reason.

### After adding demand and capacity

Stations can now be weighted in the app, and with a daily passenger total the
planner counts who does not fit. This answers items 1 and 2 above only in part:
**the tool can now use demand figures, but none exist for any map.**

Plans made with and without knowledge of crowding, both then rated with it
(made-up totals, busiest hour 3 times the average, 1000 per train, 20-second
searches, 10 seeds):

| Map, trains, passengers a day | Do not fit: without | With | Seeds where it helped |
|---|---|---|---|
| London, 8, 25,000 | 37.2% | 35.8% | 8 of 10 |
| Egypt, 8, 8,000 | 4.6% | 4.8% | 3 of 10 |
| Cairo–Alexandria, 30, 30,000 | 0.0% | 0.1% | nothing to fix |

It helped on London and made no useful difference elsewhere. With totals far
beyond what the trains can carry (53 to 80% not fitting) it also achieved
little. Riders are not rerouted when a train is full.

## What to do about it

Do not try to compete with OSRD or OpenTrack on simulation. A realistic niche is
a **quick, open tool for sketching rail services from OpenStreetMap, in English
and Arabic**, aimed at students and early-stage studies.

In order:

1. **Choose a licence** and tone down the README.
2. **Predict holding in the search.** It is why wider routes can backfire, as on
   Egypt.
3. **Get real or estimated origin-destination figures.** The app can now take
   station weights and a daily total.
4. **Add operating cost**, and let riders take another line when one is full.
5. **Validate one corridor** against a published timetable.
6. **Show it to a transit planner** before building more. Nobody who would use it
   has seen it, as far as this project records.

Steps 2 to 4 would make it a credible sketching tool. Steps 5 and 6 are what it
would take before an official could give any of its numbers weight.

## How this was checked

The project figures come from the code, the experiment data in [data/](data/)
and one new run per map for items 4 to 6. The comparison used web searches and,
for five pages, the official page itself. No competing tool was installed or
tried, so the comparisons are of stated features, not measured performance.
