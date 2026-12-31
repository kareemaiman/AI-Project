"""
The main window: map tools on top, the map, a side panel, and playback controls.
"""

from typing import Optional, Tuple
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialog, QHBoxLayout, QLabel, QMainWindow,
                               QSlider, QSplitter, QTabWidget, QVBoxLayout, QWidget)
from core.config_manager import ConfigManager
from ui import dialogs
from ui.controller import Controller
from ui.demand_dialog import DemandDialog
from ui.i18n import bind, is_arabic, retranslate, saved_language, set_language, tr
from ui.import_dialog import ImportDialog
from ui.live_panel import LivePanel
from ui.map_view import MapView
from ui.plan_dialog import PlanDialog
from ui.planner_panel import PlannerPanel
from ui.timeline import Timeline, clock_text
from ui.train_panel import TrainPanel, button

SCHEDULERS = {
    "FIRST_FIT": "First come, first served",
    "GREEDY": "Greedy",
    "PRIORITY_EDF": "Priority (express first)",
    "DYNAMIC_REROUTE": "Dynamic reroute",
}
TOOLS = [("select", "Select", "V"), ("station", "Add station", "S"),
         ("link", "Add track", "T"), ("delete", "Delete", "D")]


class MainWindow(QMainWindow):
    """Arranges the views and runs the frame timer."""

    def __init__(self, cfg: ConfigManager, maps_dir: str = "data/maps"):
        super().__init__()
        self.cfg = cfg
        set_language(saved_language(cfg.get("ui", "language", "en")))
        self.ctl = Controller(cfg, maps_dir)
        bind(self, "setWindowTitle", cfg.get("window", "title", "Smart Rail"))
        self.resize(cfg.get("window", "width", 1280), cfg.get("window", "height", 760))
        self.ask_save_name = self._ask_save_name
        self.confirm = lambda text: dialogs.confirm(self, text)
        self.frames = 0
        self.run_dialog = QDialog.exec

        self.map = MapView(self.ctl)
        self.trains = TrainPanel(self.ctl)
        self.live = LivePanel(self.ctl)
        self.timeline = Timeline(self.ctl)
        self.planner = PlannerPanel(self.ctl, self.plan_service, self.edit_demand)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.trains, tr("Trains"))
        self.tabs.addTab(self.live, tr("Live"))
        self.tabs.addTab(self.planner, tr("Planner"))
        self.tabs.setObjectName("panel")
        self.tabs.setMinimumWidth(cfg.get("window", "panel_width", 370))

        self.vertical = QSplitter(Qt.Vertical)
        self.vertical.addWidget(self.map)
        self.vertical.addWidget(self.timeline)
        self.vertical.setStretchFactor(0, 1)
        self.vertical.setSizes([520, 180])
        horizontal = QSplitter(Qt.Horizontal)
        horizontal.addWidget(self.vertical)
        horizontal.addWidget(self.tabs)
        horizontal.setStretchFactor(0, 1)
        horizontal.setCollapsible(0, False)
        horizontal.setCollapsible(1, False)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._top_bar())
        layout.addWidget(horizontal, 1)
        layout.addWidget(self._transport_bar())
        self.setCentralWidget(central)
        self._shortcuts()

        self.map.station_clicked.connect(self._station_clicked)
        self.ctl.network_changed.connect(self._sync_maps)
        self.ctl.state_changed.connect(self._sync_state)
        for signal in (self.ctl.history_changed, self.ctl.state_changed):
            signal.connect(lambda: self.btn_undo.setEnabled(self.ctl.can_undo))
        self.timer = QTimer(self, interval=1000 // cfg.get("window", "target_fps", 60))
        self.timer.timeout.connect(self.tick)
        self.timer.start()

        names = self.ctl.map_names()
        self.ctl.load_map("EGYPT" if "EGYPT" in names or not names else names[0])
        self.map.setFocus()

    # --- Construction ---
    def _bar(self, name: str) -> Tuple[QWidget, QHBoxLayout]:
        bar = QWidget(objectName=name)
        bar.setAttribute(Qt.WA_StyledBackground)
        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(8)
        return bar, row

    def _top_bar(self) -> QWidget:
        bar, row = self._bar("bar")
        row.addWidget(bind(QLabel(objectName="muted"), "setText", "Map"))
        self.map_pick = QComboBox()
        self.map_pick.setMinimumWidth(180)
        self.map_pick.textActivated.connect(self.open_map)
        row.addWidget(self.map_pick)
        self.btn_random = button("Random", self.random_map, tip="Generate a new network")
        self.btn_save = button("Save…", self.save_map, tip="Save this map (Ctrl+S)")
        row.addWidget(self.btn_random)
        row.addWidget(self.btn_save)
        self.btn_import = button("Import…", self.import_city, tip="Get a real railway from OpenStreetMap")
        row.addWidget(self.btn_import)
        row.addSpacing(24)
        self.tools = QButtonGroup(self)
        self.tool_buttons = {}
        for tool, label, key in TOOLS:
            btn = button(label, lambda t=tool: self.set_tool(t), tip=f"{label} ({key})")
            btn.setCheckable(True)
            self.tools.addButton(btn)
            self.tool_buttons[tool] = btn
            row.addWidget(btn)
        self.tool_buttons["select"].setChecked(True)
        row.addSpacing(8)
        self.btn_undo = button("Undo", self.ctl.undo, tip="Take back the last edit (Ctrl+Z)")
        self.btn_undo.setEnabled(False)
        row.addWidget(self.btn_undo)
        row.addStretch()
        row.addWidget(button("−", lambda: self.map.zoom(1 / 1.2), tip="Zoom out"))
        row.addWidget(button("+", lambda: self.map.zoom(1.2), tip="Zoom in"))
        row.addWidget(button("Fit", self.map.fit, tip="Show the whole network (F)"))
        self.btn_language = button("", self.toggle_language)
        row.addWidget(self.btn_language)
        self._sync_language_button()
        return bar

    def _transport_bar(self) -> QWidget:
        bar, row = self._bar("transport")
        self.btn_play = button("▶  Play", self.ctl.play_pause, "primary", "Play or pause (Space)")
        self.btn_play.setMinimumWidth(110)
        self.btn_stop = button("■  Stop", self.ctl.stop, tip="End the run and edit again")
        row.addWidget(self.btn_play)
        row.addWidget(self.btn_stop)
        row.addSpacing(16)
        self.clock = QLabel(objectName="clock")
        self.clock.setMinimumWidth(150)
        row.addWidget(self.clock)
        row.addWidget(bind(QLabel(objectName="muted"), "setText", "Speed"))
        self.speed = QSlider(Qt.Horizontal, minimum=1, maximum=100)
        self.speed.setFixedWidth(160)
        self.speed_label = QLabel()
        self.speed_label.setMinimumWidth(40)
        self.speed.valueChanged.connect(self._speed_moved)
        self.speed.setValue(round(self.ctl.engine.sim_speed * 10))
        self._speed_moved(self.speed.value())
        row.addWidget(self.speed)
        row.addWidget(self.speed_label)
        row.addStretch()
        row.addWidget(bind(QLabel(objectName="muted"), "setText", "Scheduler"))
        self.scheduler = QComboBox()
        for key, label in SCHEDULERS.items():
            self.scheduler.addItem(tr(label), key)
        self.scheduler.activated.connect(lambda i: self.ctl.set_algorithm(self.scheduler.itemData(i)))
        row.addWidget(self.scheduler)
        self.btn_plan = button("Plan service…", self.plan_service, tip="Find the best routes and timetable")
        row.addWidget(self.btn_plan)
        self.btn_timeline = button("Timeline", self.toggle_timeline, tip="Show or hide track occupancy")
        self.btn_timeline.setCheckable(True)
        self.btn_timeline.setChecked(True)
        row.addWidget(self.btn_timeline)
        return bar

    def _shortcuts(self) -> None:
        keys = [("Space", self.ctl.play_pause), ("F", self.map.fit), ("Ctrl+S", self.save_map), ("Ctrl+Z", self.ctl.undo),
                ("Escape", lambda: self.set_tool("select"))]
        keys += [(key, lambda t=tool: self.set_tool(t)) for tool, _, key in TOOLS]
        for key, action in keys:
            QShortcut(QKeySequence(key), self, activated=action)

    # --- Actions ---
    def set_tool(self, tool: str) -> None:
        """Chooses a map tool; editing tools need the simulation stopped."""
        if tool != "select" and not self.ctl.editing:
            return
        self.tool_buttons[tool].setChecked(True)
        self.map.set_tool(tool)

    def may_discard(self) -> bool:
        """Asks before throwing away unsaved edits."""
        return not self.ctl.unsaved or self.confirm(tr("Discard unsaved changes to this map?"))

    def open_map(self, name: str) -> None:
        """Opens the map picked in the list."""
        if self.may_discard():
            self.ctl.load_map(name)
        else:
            self._sync_maps()

    def random_map(self) -> None:
        """Replaces the map with a generated one."""
        if not self.may_discard():
            return
        chosen = self.trains.ask_fleet()
        if chosen:
            self.ctl.random_map(*chosen)

    def _ask_save_name(self) -> Optional[str]:
        suggestion = f"custom_map_{len(self.ctl.map_names()) + 1}"
        name = dialogs.ask_text(self, "Save map", "Map name:", suggestion)
        return name if name and name.strip() else None

    def save_map(self) -> None:
        """Saves under a chosen name, asking before overwriting."""
        name = self.ask_save_name()
        if name and (not self.ctl.map_exists(name) or self.confirm(tr("Replace the map “{name}”?", name=name))):
            self.ctl.save_map(name)

    def import_city(self) -> None:
        """Opens the import window and then the map it made."""
        if not self.may_discard():
            return
        dialog = ImportDialog(self.cfg, self.ctl.scenario_mgr.maps_dir, self)
        if self.run_dialog(dialog) and dialog.saved_name:
            self.ctl.load_map(dialog.saved_name)

    def toggle_language(self) -> None:
        """Switches between English and Arabic and remembers the choice."""
        set_language("en" if is_arabic() else "ar", remember=True)
        retranslate(self)
        self._sync_language_button()
        for i, label in enumerate(("Trains", "Live", "Planner")):
            self.tabs.setTabText(i, tr(label))
        for i, label in enumerate(SCHEDULERS.values()):
            self.scheduler.setItemText(i, tr(label))
        self.trains.relabel()
        self.live.relabel()
        self.planner.relabel()
        self._sync_clock()
        self.map.toast.hide()
        self.map.update()
        self.timeline.canvas.update()

    def _sync_language_button(self) -> None:
        self.btn_language.setText("English" if is_arabic() else "العربية")

    def plan_service(self) -> None:
        """Opens the planner."""
        self.run_dialog(PlanDialog(self.ctl, self))

    def edit_demand(self) -> None:
        """Opens the station demand editor."""
        self.run_dialog(DemandDialog(self.ctl, self))

    def toggle_timeline(self) -> None:
        """Shows or hides the timeline."""
        self.timeline.setVisible(self.btn_timeline.isChecked())

    def _station_clicked(self, name: str) -> None:
        if self.ctl.editing and self.tabs.currentWidget() is self.trains:
            self.trains.add_stop(name)

    def _speed_moved(self, value: int) -> None:
        self.ctl.set_speed(value / 10)
        self.speed_label.setText(f"{value / 10:g}×")

    # --- Refreshing ---
    def _sync_maps(self) -> None:
        names = self.ctl.map_names()
        if self.ctl.scenario_name not in names:
            names = names + [self.ctl.scenario_name]
        self.map_pick.clear()
        self.map_pick.addItems(names)
        self.map_pick.setCurrentText(self.ctl.scenario_name)

    def _sync_clock(self) -> None:
        day = self.ctl.engine.sim_time // 86400 + 1
        self.clock.setText(tr("Day {day}  {time}", day=day, time=clock_text(self.ctl.engine.sim_time)))

    def _sync_state(self) -> None:
        state, editing = self.ctl.state, self.ctl.editing
        bind(self.btn_play, "setText", {"stopped": "▶  Play", "running": "❚❚  Pause", "paused": "▶  Resume"}[state])
        self.btn_stop.setEnabled(not editing)
        self.scheduler.setEnabled(editing)
        self.btn_plan.setEnabled(editing)
        self.planner.setEnabled(editing)
        for tool, btn in self.tool_buttons.items():
            btn.setEnabled(editing or tool == "select")
        if not editing:
            self.set_tool("select")
        if state == "running" and self.btn_stop.isEnabled() and self.ctl.engine.sim_time == 0:
            self.tabs.setCurrentWidget(self.live)
        self._sync_clock()
        self.map.update()

    def tick(self) -> None:
        """One frame: advance time and redraw what moved."""
        if not self.ctl.advance_frame():
            return
        self.frames += 1
        self._sync_clock()
        self.map.update()
        self.timeline.canvas.update()
        if self.frames % 6 == 0:  # The table need not redraw every frame
            self.live.refresh()

    def closeEvent(self, event) -> None:
        if self.may_discard():
            event.accept()
        else:
            event.ignore()
