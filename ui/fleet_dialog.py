"""
Asks how many random trains to make and how long their routes are.
"""

from typing import Optional, Tuple
from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QSpinBox
from ui.i18n import bind, tr
from ui.train_panel import button


class FleetDialog(QDialog):
    """Three numbers: trains, fewest stations, most stations."""

    def __init__(self, most_trains: int, values: Tuple[int, int, int], note: str, parent=None):
        super().__init__(parent)
        bind(self, "setWindowTitle", "Random trains")
        self.setMinimumWidth(340)
        layout = QFormLayout(self)
        layout.setSpacing(10)
        self.count = QSpinBox(minimum=1, maximum=most_trains)
        self.low = QSpinBox(minimum=2, maximum=99)
        self.high = QSpinBox(minimum=2, maximum=99)
        for label, box, value in zip(
                ("Number of trains", "Fewest stations per route", "Most stations per route"),
                (self.count, self.low, self.high), values):
            box.setValue(value)
            layout.addRow(tr(label), box)
        # Keep fewest <= most whichever one is changed
        self.low.valueChanged.connect(lambda v: self.high.setValue(max(v, self.high.value())))
        self.high.valueChanged.connect(lambda v: self.low.setValue(min(v, self.low.value())))
        if note:
            layout.addRow(QLabel(note, objectName="muted", wordWrap=True))
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Cancel", self.reject))
        generate = button("Generate", self.accept, "primary")
        generate.setDefault(True)
        actions.addWidget(generate)
        layout.addRow(actions)

    def values(self) -> Tuple[int, int, int]:
        """(trains, fewest stations, most stations)."""
        return self.count.value(), self.low.value(), self.high.value()


def ask_fleet(parent, most_trains: int, values: tuple, note: str = "") -> Optional[tuple]:
    """Shows the dialog; None if cancelled."""
    dialog = FleetDialog(most_trains, values, note, parent)
    return dialog.values() if dialog.exec() == QDialog.Accepted else None
