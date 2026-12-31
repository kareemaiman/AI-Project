"""
The network canvas: draws stations, tracks and trains, and handles map editing.

Positions are in map units; markers and labels keep a fixed size on screen.
"""

import math
from typing import Optional, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QWidget
from ui import dialogs
from ui.controller import Controller
from ui.i18n import tr
from ui.map_paint import MapPainter
from ui.theme import qcolor

HIT_PIXELS = 14


class MapView(MapPainter, QWidget):
    """Interactive drawing of the railway."""

    station_clicked = Signal(str)  # A station clicked with the select tool

    def __init__(self, controller: Controller, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.ctl = controller
        self.tool = "select"
        self.scale, self.offset = 1.0, QPointF(0, 0)
        self.link_from: Optional[str] = None
        self.hover: Optional[str] = None
        self.picked: Optional[tuple] = None  # A station name, or the two ends of a track
        self._press: Optional[QPointF] = None  # Where an empty-space click began
        self.mouse = QPointF(0, 0)
        self._drag_from: Optional[QPointF] = None
        self._fit_pending = True
        self._labels: tuple = (None, {})  # What the label positions were worked out for
        self.ask_name = self._ask_station_name
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setMinimumSize(360, 240)
        self.toast = QLabel(self)
        self.toast.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.toast.setStyleSheet(f"background: {qcolor(controller.cfg, 'input_bg').name()};"
                                 f"border: 1px solid {qcolor(controller.cfg, 'panel_border').name()};"
                                 "border-radius: 8px; padding: 8px 14px;")
        self.toast.hide()
        self.toast_timer = QTimer(self, singleShot=True, interval=3500)
        self.toast_timer.timeout.connect(self.toast.hide)
        controller.message.connect(self.show_message)
        controller.map_replaced.connect(self.unpick)
        controller.map_replaced.connect(self.fit)
        for signal in (controller.network_changed, controller.trains_changed,
                       controller.state_changed, controller.selection_changed):
            signal.connect(self.refresh)

    # --- View ---
    def to_screen(self, x: float, y: float) -> QPointF:
        """Map units to widget pixels."""
        return QPointF(x * self.scale + self.offset.x(), y * self.scale + self.offset.y())

    def to_world(self, point: QPointF) -> Tuple[float, float]:
        """Widget pixels to map units."""
        return (point.x() - self.offset.x()) / self.scale, (point.y() - self.offset.y()) / self.scale

    def fit(self) -> None:
        """Centres the whole network in the view."""
        self.link_from = None
        self._fit_pending = not self.isVisible()
        points = list(self.ctl.graph.cached_pos.values())
        if not points:
            self.scale, self.offset = 1.0, QPointF(0, 0)
        else:
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            width, height = max(1, max(xs) - min(xs)), max(1, max(ys) - min(ys))
            margin = 60
            self.scale = max(0.05, min(3.0, (self.width() - 2 * margin) / width,
                                       (self.height() - 2 * margin) / height))
            self.offset = QPointF(self.width() / 2 - (min(xs) + max(xs)) / 2 * self.scale,
                                  self.height() / 2 - (min(ys) + max(ys)) / 2 * self.scale)
        self.update()

    def zoom(self, factor: float, around: Optional[QPointF] = None) -> None:
        """Scales the view, keeping the point under the cursor still."""
        around = around if around is not None else QPointF(self.width() / 2, self.height() / 2)
        new_scale = max(0.05, min(8.0, self.scale * factor))
        self.offset = around - (around - self.offset) * (new_scale / self.scale)
        self.scale = new_scale
        self.update()

    def unpick(self) -> None:
        """Forgets the selected station or track."""
        self.picked = None
        self.update()

    def set_tool(self, tool: str) -> None:
        """Chooses what a click does."""
        self.tool, self.link_from = tool, None
        self.setCursor(Qt.ArrowCursor if tool == "select" else Qt.CrossCursor)
        self.update()

    def show_message(self, text: str) -> None:
        """Shows a short notice over the map."""
        self.toast.setText(text)
        self.toast.adjustSize()
        self._place_toast()
        self.toast.show()
        self.toast.raise_()
        self.toast_timer.start()

    def refresh(self) -> None:
        """Forgets removed stations and redraws."""
        if self.link_from and not self.ctl.graph.has_station(self.link_from):
            self.link_from = None
        if not self.ctl.editing:
            self.link_from = None
        graph = self.ctl.graph
        if isinstance(self.picked, str) and not graph.has_station(self.picked):
            self.picked = None
        if isinstance(self.picked, tuple) and not graph.graph.has_edge(*self.picked):
            self.picked = None
        self.update()

    def _place_toast(self) -> None:
        self.toast.move((self.width() - self.toast.width()) // 2, self.height() - self.toast.height() - 44)

    # --- Hit testing ---
    def station_at(self, point: QPointF) -> Optional[str]:
        """The station under a widget position."""
        best, best_d = None, HIT_PIXELS
        for name, pos in self.ctl.graph.cached_pos.items():
            d = math.dist(self.to_screen(*pos).toTuple(), point.toTuple())
            if d < best_d:
                best, best_d = name, d
        return best

    def track_at(self, point: QPointF) -> Optional[Tuple[str, str]]:
        """The track section under a widget position."""
        for u, v in self.ctl.graph.get_all_edges():
            a, b = self.to_screen(*self.ctl.graph.get_pos(u)), self.to_screen(*self.ctl.graph.get_pos(v))
            d = b - a
            length = d.x() ** 2 + d.y() ** 2
            if not length:
                continue
            t = max(0.0, min(1.0, QPointF.dotProduct(point - a, d) / length))
            if math.dist((a + d * t).toTuple(), point.toTuple()) < HIT_PIXELS / 2:
                return u, v
        return None

    def train_at(self, point: QPointF) -> Optional[int]:
        """The moving or waiting train under a widget position."""
        for tid, agent in self.ctl.train_agents.items():
            if agent.on_network and math.dist(self.to_screen(*agent.visual_pos).toTuple(),
                                              point.toTuple()) < HIT_PIXELS:
                return tid
        return None

    # --- Input ---
    def _ask_station_name(self) -> Optional[str]:
        number = len(self.ctl.graph.cached_pos) + 1
        return dialogs.ask_text(self, "New station", "Station name:", tr("Station {number}", number=number))

    def mousePressEvent(self, event) -> None:
        point = event.position()
        station = self.station_at(point)
        if event.button() == Qt.RightButton:  # Cancel a half-drawn track
            self.link_from = None
        elif event.button() == Qt.MiddleButton:
            self._drag_from = point
        elif not self.ctl.editing or self.tool == "select":
            train = self.train_at(point)
            if train is not None:
                self.picked = None
                self.ctl.select_train(train)
            elif station:
                self.picked = station
                self.station_clicked.emit(station)
            elif self.track_at(point):
                self.picked = self.track_at(point)
            else:
                self._drag_from = self._press = point
        elif self.tool == "station" and not station:
            name = self.ask_name()
            if name:
                self.ctl.add_station(name, *self.to_world(point))
        elif self.tool == "link" and station:
            if self.link_from is None:
                self.link_from = station
            else:
                if station != self.link_from:
                    self.ctl.add_track(self.link_from, station)
                self.link_from = None
        elif self.tool == "delete":
            track = None if station else self.track_at(point)
            if station:
                self.ctl.delete_station(station)
            elif track:
                self.ctl.delete_track(*track)
        else:
            self._drag_from = point
        self.update()

    def mouseMoveEvent(self, event) -> None:
        point = event.position()
        if self._drag_from is not None:
            self.offset += point - self._drag_from
            self._drag_from = point
        self.mouse = point
        self.hover = self.station_at(point)
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self._press is not None and (event.position() - self._press).manhattanLength() < 4:
            self.picked = None  # A click on nothing, not a drag
            self.ctl.select_train(None)
            self.update()
        self._drag_from = self._press = None

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.picked:
            if isinstance(self.picked, str):
                self.ctl.delete_station(self.picked)
            else:
                self.ctl.delete_track(*self.picked)
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event) -> None:
        self.zoom(1.0015 ** event.angleDelta().y(), event.position())

    def resizeEvent(self, event) -> None:
        if self._fit_pending:
            self.fit()
        self._place_toast()

    def showEvent(self, event) -> None:
        if self._fit_pending:
            self.fit()
