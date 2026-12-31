"""
The Trains tab: the list of trains and the form that adds or edits one.
"""

from typing import Optional, Tuple
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QColorDialog, QComboBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget)
from ui import dialogs
from ui.controller import Controller
from ui.i18n import arrow, bind, tr

PRIORITIES = ["Express", "Standard", "Freight"]


def dot_icon(rgb: Tuple[int, int, int], size: int = 14) -> QIcon:
    """A filled circle used to identify a train."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(*rgb))
    painter.drawEllipse(1, 1, size - 2, size - 2)
    painter.end()
    return QIcon(pixmap)


def button(text: str, action, name: str = "", tip: str = "") -> QPushButton:
    """A push button wired to an action."""
    widget = QPushButton()
    bind(widget, "setText", text)
    bind(widget, "setToolTip", tip)
    widget.setObjectName(name)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(lambda *_: action())
    return widget


class TrainPanel(QWidget):
    """Lists trains and edits the selected one."""

    def __init__(self, controller: Controller, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.ctl = controller
        self.train_id = 101
        self.color = controller.cfg.get_preset_train_colors()[0]
        self.confirm = lambda text: dialogs.confirm(self, text)
        self.fleet_values = (8, 2, 5)  # Trains, fewest and most stations; last used
        self.ask_fleet = self._ask_fleet

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        self.list = QListWidget()
        self.list.setTextElideMode(Qt.ElideRight)  # The tooltip has the whole route
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self._picked)
        self.list.setMinimumHeight(130)
        layout.addWidget(self.list, 2)
        row = QHBoxLayout()
        self.btn_new = button("+ New train", self.new_train)
        self.btn_clear = button("Delete all", self.clear_all, "danger")
        self.btn_random = button("Random…", self.random_fleet, tip="Make random trains for this map")
        row.addWidget(self.btn_new)
        row.addWidget(self.btn_random)
        row.addStretch()
        row.addWidget(self.btn_clear)
        layout.addLayout(row)

        self.form = QWidget()
        form = QVBoxLayout(self.form)
        form.setContentsMargins(0, 6, 0, 0)
        form.setSpacing(8)
        self.title = QLabel(objectName="heading")
        form.addWidget(self.title)

        swatches = QHBoxLayout()
        self.swatches = []
        for rgb in controller.cfg.get_preset_train_colors():
            swatch = button("", lambda c=rgb: self.set_color(c))
            swatch.setFixedSize(26, 26)
            self.swatches.append((swatch, rgb))
            swatches.addWidget(swatch)
        swatches.addWidget(button("…", self.pick_color, tip="Custom colour"))
        swatches.addStretch()
        form.addLayout(swatches)

        options = QHBoxLayout()
        self.priority = QComboBox()
        self.priority.addItems([tr(p) for p in PRIORITIES])
        self.priority.setCurrentIndex(1)
        self.delay = QSpinBox(maximum=24 * 60)
        bind(self.delay, "setSuffix", " min")
        bind(self.delay, "setPrefix", "Departs +")
        options.addWidget(self.priority)
        options.addWidget(self.delay)
        form.addLayout(options)

        route_hint = QLabel(objectName="muted", wordWrap=True)
        form.addWidget(bind(route_hint, "setText", "Route · drag to reorder, or click stations on the map"))
        self.stops = QListWidget()
        self.stops.setDragDropMode(QListWidget.InternalMove)
        self.stops.setMinimumHeight(56)
        form.addWidget(self.stops, 1)
        adder = QHBoxLayout()
        self.station_pick = QComboBox()
        self.station_pick.activated.connect(lambda _: self.add_stop(self.station_pick.currentData()))
        adder.addWidget(self.station_pick, 1)
        adder.addWidget(button("Remove stop", self.remove_stop))
        form.addLayout(adder)

        actions = QHBoxLayout()
        self.btn_delete = button("Delete train", self.delete, "danger")
        self.btn_save = button("Add train", self.save, "primary")
        actions.addWidget(self.btn_delete)
        actions.addStretch()
        actions.addWidget(self.btn_save)
        form.addLayout(actions)
        layout.addWidget(self.form, 3)

        controller.trains_changed.connect(self.refresh)
        controller.network_changed.connect(self.refresh_stations)
        controller.state_changed.connect(self._lock)
        controller.selection_changed.connect(self._follow_selection)
        controller.map_replaced.connect(self.new_train)

    # --- List ---
    def refresh(self) -> None:
        """Rebuilds the list of trains."""
        self.list.blockSignals(True)
        self.list.clear()
        for tid, train in sorted(self.ctl.trains.items()):
            route = f" {arrow()} ".join(self.ctl.shown(s) for s in train.stops)
            item = QListWidgetItem(dot_icon(train.color), f"{tid}  ·  {tr(PRIORITIES[train.priority - 1])}\n{route}")
            item.setData(Qt.UserRole, tid)
            item.setToolTip(route)
            self.list.addItem(item)
            if tid == self.ctl.selected_train:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        if self.ctl.selected_train in self.ctl.trains:
            self.show_train(self.ctl.selected_train)
        else:
            self.new_train()

    def refresh_stations(self) -> None:
        """Offers the stations of the current network."""
        self.station_pick.clear()
        self.station_pick.addItem(tr("Add a stop…"))
        for name in sorted(self.ctl.graph.cached_pos, key=self.ctl.shown):
            self.station_pick.addItem(self.ctl.shown(name), name)
        for row in reversed(range(self.stops.count())):
            if not self.ctl.graph.has_station(self.stops.item(row).data(Qt.UserRole)):
                self.stops.takeItem(row)

    def _picked(self, item, _previous=None) -> None:
        if item:
            tid = item.data(Qt.UserRole)
            self.ctl.select_train(tid)
            self.show_train(tid)

    def _follow_selection(self) -> None:
        if self.ctl.selected_train is None:
            self.list.setCurrentRow(-1)
        for row in range(self.list.count()):
            if self.list.item(row).data(Qt.UserRole) == self.ctl.selected_train:
                self.list.setCurrentRow(row)

    # --- Form ---
    def show_train(self, tid: int) -> None:
        """Fills the form from a train."""
        train = self.ctl.trains[tid]
        self.train_id = tid
        self.title.setText(tr("Train {id}", id=tid))
        self.priority.setCurrentIndex(train.priority - 1)
        self.delay.setValue(train.start_delay // 60)
        self.stops.clear()
        for name in train.stops:
            self._append(name)
        self.set_color(train.color)
        bind(self.btn_save, "setText", "Save changes")
        self.btn_delete.setVisible(True)

    def new_train(self) -> None:
        """Empties the form ready for another train."""
        self.list.setCurrentItem(None)
        self.ctl.select_train(None)
        self.train_id = self.ctl.next_train_id()
        self.title.setText(tr("New train {id}", id=self.train_id))
        presets = self.ctl.cfg.get_preset_train_colors()
        self.set_color(presets[len(self.ctl.trains) % len(presets)])
        self.priority.setCurrentIndex(1)
        self.delay.setValue(0)
        self.stops.clear()
        bind(self.btn_save, "setText", "Add train")
        self.btn_delete.setVisible(False)

    def set_color(self, rgb: Tuple[int, int, int]) -> None:
        """Chooses the train's colour."""
        self.color = tuple(rgb)
        for swatch, preset in self.swatches:
            ring = "white" if preset == self.color else "transparent"
            swatch.setStyleSheet(f"background: rgb{preset}; border: 2px solid {ring}; border-radius: 13px;")

    def pick_color(self) -> None:
        """Opens the system colour picker."""
        chosen = QColorDialog.getColor(QColor(*self.color), self)
        if chosen.isValid():
            self.set_color(chosen.getRgb()[:3])

    def add_stop(self, name: str) -> None:
        """Appends a station to the route."""
        route = self.route()
        if self.ctl.editing and name and self.ctl.graph.has_station(name) and route[-1:] != [name]:
            self._append(name)
        self.station_pick.setCurrentIndex(0)

    def remove_stop(self) -> None:
        """Removes the highlighted stop, or the last one."""
        row = self.stops.currentRow()
        self.stops.takeItem(row if row >= 0 else self.stops.count() - 1)

    def _append(self, name: str) -> None:
        item = QListWidgetItem(self.ctl.shown(name))
        item.setData(Qt.UserRole, name)
        self.stops.addItem(item)

    def relabel(self) -> None:
        """Redraws names and wording after a language change, keeping the form."""
        route = self.route()
        self.priority.blockSignals(True)
        for i, priority in enumerate(PRIORITIES):
            self.priority.setItemText(i, tr(priority))
        self.priority.blockSignals(False)
        self.refresh_stations()
        self.list.blockSignals(True)
        for row in range(self.list.count()):
            item = self.list.item(row)
            train = self.ctl.trains[item.data(Qt.UserRole)]
            names = f" {arrow()} ".join(self.ctl.shown(s) for s in train.stops)
            item.setText(f"{train.train_id}  ·  {tr(PRIORITIES[train.priority - 1])}\n{names}")
            item.setToolTip(names)
        self.list.blockSignals(False)
        key = "Train {id}" if self.train_id in self.ctl.trains else "New train {id}"
        self.title.setText(tr(key, id=self.train_id))
        self.stops.clear()
        for name in route:
            self._append(name)

    def route(self) -> list:
        """The stops in the form."""
        return [self.stops.item(i).data(Qt.UserRole) for i in range(self.stops.count())]

    def save(self) -> None:
        """Adds or updates the train."""
        self.ctl.save_train(self.train_id, self.route(), self.color,
                            self.delay.value(), self.priority.currentIndex() + 1)

    def delete(self) -> None:
        """Deletes the train in the form."""
        self.ctl.delete_train(self.train_id)

    def _ask_fleet(self, note: str = "") -> Optional[tuple]:
        from ui.fleet_dialog import ask_fleet  # It uses this module's buttons
        chosen = ask_fleet(self, self.ctl.cfg.get("simulation", "max_random_trains", 60),
                           self.fleet_values, note)
        self.fleet_values = chosen or self.fleet_values
        return chosen

    def random_fleet(self) -> None:
        """Asks for the numbers and replaces the trains."""
        note = tr("This replaces the trains on this map. Undo brings them back.") if self.ctl.trains else ""
        chosen = self.ask_fleet(note)
        if chosen:
            self.ctl.random_trains(*chosen)

    def clear_all(self) -> None:
        """Deletes every train after asking."""
        if self.ctl.trains and self.confirm("Delete all trains?"):
            self.ctl.clear_trains()

    def _lock(self) -> None:
        self.form.setEnabled(self.ctl.editing)
        self.btn_new.setEnabled(self.ctl.editing)
        self.btn_random.setEnabled(self.ctl.editing)
        self.btn_clear.setEnabled(self.ctl.editing)
