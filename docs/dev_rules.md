# Development Rules & Architectural Standards (dev_rules.md)

This document establishes the safety baseline, coding standards, and architectural constraints for **Smart Rail**.

---

## 1. File Size & Modularity Constraints
* **Line Limit:** Every source code file MUST be strictly **under 400 lines of code**.
* **Package Structure:**
  - **`core/`:** Configuration, logging, network, physics, models, map format, engine, replay and validator.
  - **`algorithms/`:** Pathfinders and schedulers, one per file, plus bookings and journey search.
  - **`analysis/`:** Delay studies, optimisers and validation against recorded data.
  - **`tools/`:** Command-line programs only; logic belongs in the packages above.
  - **`importers/`, `generators/`, `ui/`:** Data import, random networks and the interface.
* **Tests:** Every function and class is exercised from `tests/` (`python tests/check_coverage.py`). Tests never write into `data/`.

---

## 2. Configuration & Parameter Centralization
* Never hardcode magic numbers, dimensions, colors, font sizes, or simulation constants inside application code.
* All configuration must reside in `data/config.json` and be accessed programmatically via `ConfigManager`.

---

## 3. Error Handling, Logging & User Feedback
* **Structured Logging:** All major lifecycle events, file I/O operations, and errors must be logged via `core.logger.get_logger()`.
* **Graceful Degradation:** Malformed JSON files or corrupted configs must trigger automatic fallback to default configurations without crashing.
* **Safe State Access:** Always validate inputs, bounds, and dictionary keys before mutation.

---

## 4. Documentation & Automated Mapping
* **Inline Documentation:** Every class, method, and function must include clean docstrings with type annotations.
* **Automated Sync:** Whenever files or functions are added or modified, run `python scripts/parse_functions.py` (local script, not in the repository) to regenerate `functions.md`.
