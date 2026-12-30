# Todo: next session

## Needs information or a decision from the owner
- [ ] Get a real Cairo - Alexandria timetable and some weeks of recorded arrivals.
- [ ] Review `feat/trustworthy-realistic-sim` and merge it into `main`.
- [ ] Choose a licence and add `LICENSE` (the README assumes MIT).
- [ ] Decide whether `scripts/` should be committed. Documentation depends on it, but it is ignored by git.

## Data quality
- [ ] Check speed limits, track counts and platforms on the Cairo - Alexandria map against a reliable source.
- [ ] Add trains to that map from the real timetable.
- [ ] Run `python -m tools.validate` against recorded arrivals and tune until the error is small.
- [ ] Replace the assumed delay settings in `data/config.json` with measured ones.
- [ ] Try the GTFS and railML importers on real feeds.

## Checks
- [ ] Run the tests in `docs/manual_tests.csv` by hand in the window.

## Improvements
- [ ] Fit the whole map in the window when it loads (part of `egypt` starts off screen).
- [ ] Draw station labels after all station dots, so dots do not cover them.
- [ ] Speed up planning (500 trains on 400 stations: 6.7 s; target about 1 s).
- [ ] CP-SAT: choose routes, plan return trips, and get tighter bounds on larger cases.
- [ ] Replace the archived technical report (needs `reportlab` and an updated local script).
