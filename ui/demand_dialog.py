"""
Editing how busy each station is.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)
from analysis.service_model import stations_of
from ui.controller import Controller
from ui.i18n import bind, tr
from ui.train_panel import button


class DemandDialog(QDialog):
    """One weight per station; a journey's demand is the product of its two ends."""

    def __init__(self, controller: Controller, parent=None):
        super().__init__(parent)
        self.ctl = controller
        bind(self, "setWindowTitle", "Station demand")
        self.setMinimumSize(420, 560)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("How busy each station is compared with the others: 2 is twice as "
                                   "busy as 1, and 0 means nobody travels to or from it."),
                                objectName="muted", wordWrap=True))
        names = sorted(stations_of(controller.graph), key=controller.shown)
        self.table = QTableWidget(len(names), 2)
        self.table.setHorizontalHeaderLabels([tr("Station"), tr("Demand")])
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.fields = {}
        for row, name in enumerate(names):
            item = QTableWidgetItem(controller.shown(name))
            item.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(row, 0, item)
            box = QDoubleSpinBox(decimals=1, maximum=1000.0)
            box.setValue(controller.graph.demand.get(name, 1.0))
            self.table.setCellWidget(row, 1, box)
            self.fields[name] = box
        layout.addWidget(self.table)
        actions = QHBoxLayout()
        actions.addWidget(button("Make all equal", self.equalise))
        actions.addStretch()
        actions.addWidget(button("Cancel", self.reject))
        actions.addWidget(button("Apply", self.apply, "primary"))
        layout.addLayout(actions)

    def equalise(self) -> None:
        """Sets every station to 1."""
        for box in self.fields.values():
            box.setValue(1.0)

    def apply(self) -> None:
        """Stores the weights on the map."""
        self.ctl.set_demand({name: box.value() for name, box in self.fields.items()})
        self.accept()
