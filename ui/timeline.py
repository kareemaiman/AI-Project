"""
The 24-hour timeline: when each track section is occupied, and by which train.
"""

from typing import List, Optional, Tuple
from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QScrollArea, QToolTip, QWidget
from core.models import ScheduleEvent
from ui.controller import Controller
from ui.i18n import arrow, is_arabic, tr
from ui.theme import qcolor

DAY = 86400
ROW, HEADER, LABELS = 24, 24, 190


def clock_text(seconds: int) -> str:
    """HH:MM within the day."""
    return f"{seconds % DAY // 3600:02d}:{seconds % 3600 // 60:02d}"


def day_pieces(event: ScheduleEvent) -> List[Tuple[int, int]]:
    """The event's span within one day; a run over midnight gives two pieces."""
    start = event.start_time % DAY
    end = start + event.end_time - event.start_time
    return [(a, b) for a, b in ((start, min(end, DAY)), (0, end - DAY)) if b > a]


class TimelineCanvas(QWidget):
    """Draws one row per track section."""

    def __init__(self, controller: Controller, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.ctl = controller
        self.rows: List[Tuple[str, str]] = []
        self.bars: List[Tuple[QRectF, ScheduleEvent]] = []
        self.setMinimumWidth(600)

    def rebuild(self) -> None:
        """Matches the rows to the network."""
        self.rows = sorted(tuple(sorted(edge)) for edge in self.ctl.graph.get_all_edges())
        self.setMinimumHeight(HEADER + ROW * len(self.rows) + 6)
        self.update()

    def x_of(self, seconds: float) -> float:
        """Horizontal position of a time of day."""
        x = LABELS + seconds / DAY * (self.width() - LABELS - 30)
        return self.width() - x if is_arabic() else x

    def paintEvent(self, event) -> None:
        cfg = self.ctl.cfg
        p = QPainter(self)
        p.fillRect(self.rect(), qcolor(cfg, "bg"))
        for hour in range(0, 25, 3):
            x = self.x_of(hour * 3600)
            p.setPen(qcolor(cfg, "timeline_grid"))
            p.drawLine(int(x), HEADER, int(x), self.height())
            p.setPen(qcolor(cfg, "text_muted"))
            p.drawText(QRectF(x - 24, 4, 48, 18), Qt.AlignHCenter, f"{hour:02d}:00" if hour < 24 else tr("24h"))
        index = {row: i for i, row in enumerate(self.rows)}
        for i, (a, b) in enumerate(self.rows):
            y = HEADER + i * ROW
            p.setPen(qcolor(cfg, "timeline_grid"))
            p.drawLine(0, y, self.width(), y)
            p.setPen(qcolor(cfg, "text"))
            label = p.fontMetrics().elidedText(f"{self.ctl.shown(a)} – {self.ctl.shown(b)}", Qt.ElideRight,
                                               LABELS - 16)
            left = self.width() - LABELS + 6 if is_arabic() else 10
            p.drawText(QRectF(left, y, LABELS - 16, ROW), Qt.AlignVCenter, label)
        self.bars = []
        for booking in self.ctl.planned_events:
            row = index.get(tuple(sorted((booking.source, booking.target))))
            if row is None:
                continue
            for start, end in day_pieces(booking):
                left, right = sorted((self.x_of(start), self.x_of(end)))  # Time runs leftwards in Arabic
                bar = QRectF(left, HEADER + row * ROW + 5, max(2.0, right - left), ROW - 10)
                self.bars.append((bar, booking))
                p.fillRect(bar, QColor(*booking.color))
                if booking.train_id == self.ctl.selected_train:
                    p.setPen(QPen(qcolor(cfg, "text"), 1.5))
                    p.drawRect(bar.adjusted(-1, -2, 1, 2))
        if not self.ctl.editing:
            x = int(self.x_of(self.ctl.engine.sim_time % DAY))
            p.setPen(QPen(qcolor(cfg, "danger"), 2))
            p.drawLine(x, HEADER - 4, x, self.height())
        elif not self.bars:
            p.setPen(qcolor(cfg, "text_muted"))
            p.drawText(QRectF(0 if is_arabic() else LABELS, HEADER, self.width() - LABELS, 40), Qt.AlignCenter,
                       tr("Press Play to book the day's trips."))

    def booking_at(self, x: float, y: float) -> Optional[ScheduleEvent]:
        """The booking drawn under a point."""
        for bar, booking in self.bars:
            if bar.adjusted(-2, -3, 2, 3).contains(x, y):
                return booking
        return None

    def mousePressEvent(self, event) -> None:
        booking = self.booking_at(event.position().x(), event.position().y())
        if booking:
            self.ctl.select_train(booking.train_id)

    def describe(self, x: float, y: float) -> str:
        """Text for the booking under a point, or an empty string."""
        booking = self.booking_at(x, y)
        if booking:
            return (f"{tr('Train {id}', id=booking.train_id)}: {self.ctl.shown(booking.source)} {arrow()} "
                    f"{self.ctl.shown(booking.target)}\n"
                    f"{clock_text(booking.start_time)} – {clock_text(booking.end_time)}")
        return ""

    def event(self, event) -> bool:
        if event.type() == QEvent.ToolTip:
            text = self.describe(event.pos().x(), event.pos().y())
            if text:
                QToolTip.showText(event.globalPos(), text, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(event)


class Timeline(QScrollArea):
    """Scrollable timeline."""

    def __init__(self, controller: Controller, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.canvas = TimelineCanvas(controller)
        self.setWidget(self.canvas)
        self.setWidgetResizable(True)
        for signal in (controller.network_changed, controller.state_changed):
            signal.connect(self.canvas.rebuild)
        controller.selection_changed.connect(self.canvas.update)
