"""
The planner tab: a control for every variable the planner depends on.
"""

from typing import Callable
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QScrollArea,
                               QSpinBox, QVBoxLayout, QWidget)
from analysis import variables
from ui.controller import Controller
from ui.i18n import bind, tr
from ui.train_panel import button


class PlannerPanel(QWidget):
    """Edits take effect at once and are remembered."""

    def __init__(self, controller: Controller, open_planner: Callable[[], None],
                 open_demand: Callable[[], None]):
        super().__init__()
        self.ctl, cfg = controller, controller.cfg
        self.defaults = variables.snapshot(cfg)
        variables.load_saved(cfg, variables.settings_path)
        self.fields = {}

        outer = QVBoxLayout(self)
        self.method = QComboBox()
        for key, label in variables.METHODS.items():
            self.method.addItem(tr(label), key)
        top = QFormLayout()
        top.addRow(bind(QLabel(), "setText", "Search method"), self.method)
        outer.addLayout(top)

        body = QWidget()
        column = QVBoxLayout(body)
        self.groups = {}
        for variable in variables.VARIABLES:
            if variable.group not in self.groups:
                box = QWidget()
                self.groups[variable.group] = (box, QFormLayout(box))
                self.groups[variable.group][1].setContentsMargins(0, 0, 0, 8)
                column.addWidget(bind(QLabel(objectName="muted"), "setText", variable.group))
                column.addWidget(box)
            field = self._field(variable)
            label = bind(QLabel(wordWrap=True), "setText", variable.label)
            self.groups[variable.group][1].addRow(label, field)
        column.addStretch()
        scroll = QScrollArea(widgetResizable=True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self.btn_demand = button("Station demand…", open_demand)
        outer.addWidget(self.btn_demand)

        actions = QHBoxLayout()
        self.btn_reset = button("Reset to defaults", self.reset)
        self.btn_open = button("Plan service…", open_planner, "primary")
        actions.addWidget(self.btn_reset)
        actions.addStretch()
        actions.addWidget(self.btn_open)
        outer.addLayout(actions)
        self.method.currentIndexChanged.connect(self._method_changed)
        self.sync()

    def _field(self, variable: variables.Variable):
        box = QDoubleSpinBox(decimals=variable.decimals) if variable.decimals else QSpinBox()
        kind = float if variable.decimals else int
        box.setRange(kind(variable.low), kind(variable.high))
        box.setSingleStep(kind(variable.step))
        box.setMinimumWidth(100)
        box.valueChanged.connect(lambda value, v=variable: self._changed(v.section, v.key, value))
        self.fields[f"{variable.section}.{variable.key}"] = box
        return box

    def sync(self) -> None:
        """Shows the values now in use."""
        values = variables.snapshot(self.ctl.cfg)
        for name, box in self.fields.items():
            box.blockSignals(True)
            box.setValue(values[name])
            box.blockSignals(False)
        self.method.blockSignals(True)
        self.method.setCurrentIndex(self.method.findData(values["planner.method"]))
        self.method.blockSignals(False)
        self._enable_groups()

    def _enable_groups(self) -> None:
        method = self.method.currentData()
        self.groups["Evolution"][0].setEnabled(method != "local")
        self.groups["Learned models"][0].setEnabled(method in ("tree", "forest", "ann"))

    def _changed(self, section: str, key: str, value) -> None:
        variables.set_value(self.ctl.cfg, section, key, value)
        variables.save(self.ctl.cfg, variables.settings_path)

    def _method_changed(self) -> None:
        self._enable_groups()
        self._changed("planner", "method", self.method.currentData())

    def reset(self) -> None:
        """Returns every control to the configuration file's value."""
        variables.apply(self.ctl.cfg, self.defaults)
        variables.save(self.ctl.cfg, variables.settings_path)
        self.sync()

    def relabel(self) -> None:
        """Redoes the list entries after a language change."""
        for i, label in enumerate(variables.METHODS.values()):
            self.method.setItemText(i, tr(label))
