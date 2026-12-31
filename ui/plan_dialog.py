"""
The planning window: find lines and a timetable for a number of trains, compare
them with the current trains, then use or export them.
"""

import threading
from copy import deepcopy
from typing import Callable, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                               QListWidget, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout)
from analysis.plan_check import Plan, make_plan, write_timetable
from analysis.variables import METHODS
from core.logger import get_logger
from ui.controller import Controller
from ui.i18n import arrow, bind, tr
from ui.train_panel import button

ROWS = [  # (label, value from a Measured, unit)
    ("Average journey (wait + ride)", lambda m: m.passengers.journey / 60, "min"),
    ("Average wait at stations", lambda m: m.passengers.wait / 60, "min"),
    ("Average time on trains", lambda m: m.passengers.ride / 60, "min"),
    ("Longest journey", lambda m: m.passengers.longest / 60, "min"),
    ("Changes of train per journey", lambda m: m.passengers.changes, ""),
    ("Journeys that are possible", lambda m: m.passengers.served * 100, "%"),
    ("Train held per trip", lambda m: m.hold / 60, "min"),
]
CROWDING_ROWS = [  # Shown when a passenger total is set
    ("Passengers who do not fit", lambda m: m.passengers.left * 100, "%"),
    ("Fullest section, share of seats", lambda m: m.passengers.busiest * 100, "%"),
]


class PlanDialog(QDialog):
    """Runs the planner on another thread so the window stays usable."""

    finished_work = Signal(object)  # A Plan, None, or the exception
    stage = Signal(str)

    def __init__(self, controller: Controller, parent=None):
        super().__init__(parent)
        self.ctl = controller
        self.plan: Optional[Plan] = None
        self.busy = False
        self.stopped = threading.Event()
        bind(self, "setWindowTitle", "Plan the service")
        self.setMinimumSize(620, 620)
        layout = QVBoxLayout(self)
        intro = QLabel(tr("Finds routes and a timetable that get passengers from any station to any "
                          "other soonest. Every journey counts equally unless the map gives stations "
                          "a demand weight."), objectName="muted", wordWrap=True)
        layout.addWidget(intro)
        form = QFormLayout()
        self.trains = QSpinBox(minimum=1, maximum=controller.cfg.get("simulation", "max_random_trains", 60))
        self.trains.setValue(controller.cfg.get("planner", "trains") or len(controller.trains) or 8)
        self.seconds = QSpinBox(minimum=2, maximum=600, value=controller.cfg.get("planner", "seconds", 20))
        form.addRow(tr("Trains available"), self.trains)
        form.addRow(tr("Seconds to search"), self.seconds)
        form.addRow(tr("Search method"), QLabel(tr(METHODS[controller.cfg.get("planner", "method", "local")])))
        layout.addLayout(form)
        self.status = QLabel(wordWrap=True)
        layout.addWidget(self.status)
        self.table = QTreeWidget()
        self.table.setHeaderLabels([tr("Measure"), tr("Current trains"), tr("Plan")])
        self.table.setRootIsDecorated(False)
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        layout.addWidget(self.table, 3)
        self.lines = QListWidget()
        self.lines.setWordWrap(True)
        self.lines.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lines.setResizeMode(QListWidget.Adjust)
        layout.addWidget(self.lines, 2)

        actions = QHBoxLayout()
        self.btn_find = button("Find plan", self.start, "primary")
        self.btn_export = button("Export timetable…", self.export)
        self.btn_use = button("Use this plan", self.use)
        for widget in (self.btn_find, self.btn_export, self.btn_use):
            widget.setAutoDefault(False)
        actions.addWidget(self.btn_find)
        actions.addStretch()
        actions.addWidget(button("Close", self.reject))
        actions.addWidget(self.btn_export)
        actions.addWidget(self.btn_use)
        layout.addLayout(actions)
        self.finished_work.connect(self._finish)
        self.stage.connect(lambda text: self.status.setText(tr(text)))
        self.finished.connect(lambda _: self.stopped.set())
        self.ask_path = lambda: QFileDialog.getSaveFileName(
            self, tr("Export timetable…"), "timetable.csv", "CSV (*.csv)")[0]
        self._sync()

    def _sync(self) -> None:
        self.btn_find.setEnabled(not self.busy)
        self.btn_export.setEnabled(not self.busy and self.plan is not None)
        self.btn_use.setEnabled(not self.busy and self.plan is not None and self.ctl.editing)

    def run_in_background(self, work: Callable) -> None:
        """Runs work on another thread and reports its result on this one."""
        def task():
            try:
                result = work()
            except Exception as error:  # Never leave the window stuck
                get_logger().exception("Planning failed")
                result = error
            self.finished_work.emit(result)

        threading.Thread(target=task, daemon=True).start()

    def start(self) -> None:
        """Begins a search on a copy of the network."""
        if self.busy:
            return
        graph, current = deepcopy(self.ctl.graph), deepcopy(self.ctl.trains)
        cfg, algorithm = self.ctl.cfg, self.ctl.engine.algorithm_name
        trains, seconds = self.trains.value(), self.seconds.value()
        self.busy, self.plan = True, None
        self.stopped.clear()
        self.table.clear()
        self.lines.clear()
        self._sync()
        self.run_in_background(lambda: make_plan(
            graph, cfg, trains, seconds, current, algorithm,
            stop=self.stopped.is_set, progress=self.stage.emit))

    def _finish(self, result) -> None:
        self.busy = False
        if isinstance(result, Exception):
            self.status.setText(tr("Planning failed: {error}", error=result))
        elif result is None:
            self.status.setText(tr("No plan found. The map needs at least two linked stations."))
        else:
            self.plan = result
            self._show(result)
        self._sync()

    def _show(self, plan: Plan) -> None:
        crowded = self.ctl.cfg.get("planner", "daily_passengers", 0) > 0
        for label, value, unit in ROWS + (CROWDING_ROWS if crowded else []):
            cells = [tr(label)]
            for measured in (plan.current, plan.result):
                cells.append("–" if measured is None else
                             f"{value(measured):.{0 if unit else 2}f} {tr(unit) if unit else ''}".strip())
            self.table.addTopLevelItem(QTreeWidgetItem(cells))
        first = min(plan.trains)
        for line in plan.lines:
            train = plan.trains[first]
            gap = plan.trains[first + 1].start_delay - train.start_delay if line.trains > 1 else None
            every = tr("every {minutes} min", minutes=round(gap / 60)) if gap else tr("one train")
            names = f" {arrow()} ".join(self.ctl.shown(s) for s in line.stops)
            which = (tr("Train {id}", id=first) if line.trains == 1 else
                     tr("Trains {first}–{last}", first=first, last=first + line.trains - 1))
            self.lines.addItem(f"{which}, {every}: {names}")
            first += line.trains
        note = tr("Done after trying {count} plans. Press Use this plan, then Play to watch it.", count=plan.rated)
        if plan.idle:
            note += " " + tr("{count} trains are left out: adding them would only cause queues.",
                             count=plan.idle)
        self.status.setText(note)

    def use(self) -> None:
        """Puts the planned trains on the map."""
        if self.plan and self.ctl.apply_plan(self.plan.trains):
            self.accept()

    def export(self) -> None:
        """Saves the day's timetable as CSV."""
        path = self.ask_path() if self.plan else ""
        if path:
            try:
                write_timetable(path, self.plan)
                self.status.setText(tr("Timetable saved to {path}", path=path))
            except OSError as error:
                self.status.setText(str(error))
