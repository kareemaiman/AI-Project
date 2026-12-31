"""
The Live tab: what every train is doing, plus scheduler figures.
"""

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget
from ui.controller import Controller
from ui.i18n import arrow, tr
from ui.theme import qcolor
from ui.train_panel import dot_icon


COLUMNS = ["Train", "Status", "Where", "Legs"]


class LivePanel(QWidget):
    """Status of the running trains."""

    def __init__(self, controller: Controller, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.ctl = controller
        layout = QVBoxLayout(self)
        self.summary = QLabel(objectName="muted", wordWrap=True)
        layout.addWidget(self.summary)
        self.table = QTreeWidget()
        self.table.setHeaderLabels([tr(h) for h in COLUMNS])
        self.table.setRootIsDecorated(False)
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.currentItemChanged.connect(self._picked)
        layout.addWidget(self.table)
        controller.state_changed.connect(self.refresh)
        self.refresh()

    def _picked(self, item, _previous=None) -> None:
        if item:
            self.ctl.select_train(item.data(0, Qt.UserRole))

    def relabel(self) -> None:
        """Redraws wording after a language change."""
        self.table.setHeaderLabels([tr(h) for h in COLUMNS])
        self.refresh()

    def refresh(self) -> None:
        """Updates the figures and one row per train."""
        engine, agents = self.ctl.engine, self.ctl.train_agents
        if self.ctl.editing:
            self.summary.setText(tr("Press Play to see the trains run."))
        else:
            self.summary.setText(tr(
                "{trips} trips booked in {ms} ms · {retries} departure retries · {errors} schedule errors",
                trips=engine.scheduling_ops, ms=f"{engine.total_scheduling_time:.0f}",
                retries=engine.total_departure_retries, errors=len(engine.violations)))
        if [self.table.topLevelItem(i).data(0, Qt.UserRole)
                for i in range(self.table.topLevelItemCount())] != sorted(agents):
            self.table.clear()
            for tid in sorted(agents):
                item = QTreeWidgetItem([str(tid)])
                item.setData(0, Qt.UserRole, tid)
                item.setIcon(0, dot_icon(agents[tid].color))
                self.table.addTopLevelItem(item)
        for i, tid in enumerate(sorted(agents)):
            agent, item = agents[tid], self.table.topLevelItem(i)
            if tid in engine.unroutable_trains:
                status, where = "No route", self.ctl.shown(agent.current_node)
            else:
                status = agent.status.capitalize()
                event = agent.current_event
                where = (f"{self.ctl.shown(event.source)} {arrow()} {self.ctl.shown(event.target)}" if event
                         else self.ctl.shown(agent.current_node))
            key = "delayed" if status == "No route" else agent.status.lower()
            item.setText(1, tr(status))
            item.setForeground(1, qcolor(self.ctl.cfg, f"status_{key}"))
            item.setText(2, where)
            item.setToolTip(2, where)
            item.setText(3, str(agent.trips_completed))
