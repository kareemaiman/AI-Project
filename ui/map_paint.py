"""
How the map view draws itself: grid, tracks, stations, trains and selection.
"""

import math
import networkx as nx
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from ui.i18n import language, tr
from ui.theme import qcolor

HINTS = {
    "select": "Drag to move · scroll to zoom · click a train or station",
    "station": "Click empty space to place a station",
    "link": "Click two stations to join them with track",
    "delete": "Click a station or track to delete it",
}


class MapPainter:
    """Painting half of the map view, which supplies the state and `to_screen`."""

    # --- Drawing ---
    def paintEvent(self, event) -> None:
        cfg = self.ctl.cfg
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), qcolor(cfg, "bg"))
        self._paint_grid(p)
        self._paint_route(p)
        self._paint_tracks(p)
        self._paint_stations(p)
        self._paint_trains(p)
        p.setPen(qcolor(cfg, "text_muted"))
        if not self.ctl.graph.cached_pos:
            p.drawText(self.rect(), Qt.AlignCenter,
                       tr("This map is empty.\nPick the Station tool and click to add your first station."))
        hint = tr(HINTS[self.tool] if self.ctl.editing else "Simulation loaded · press Stop to edit the network")
        p.drawText(QRectF(14, 10, self.width() - 28, 20), Qt.AlignLeft, hint)
        if self.picked:
            p.setPen(qcolor(cfg, "node_selected"))
            p.drawText(QRectF(14, 32, self.width() - 28, 20), Qt.AlignLeft, self.describe_picked())

    def describe_picked(self) -> str:
        """A line about the selected station or track."""
        graph = self.ctl.graph
        if isinstance(self.picked, str):
            text = tr("{name} · {count} tracks", name=self.ctl.shown(self.picked),
                      count=graph.graph.degree(self.picked))
        else:
            a, b = self.picked
            text = tr("{a} – {b} · {km} km", a=self.ctl.shown(a), b=self.ctl.shown(b),
                      km=f"{graph.graph.edges[a, b]['length_km']:.1f}")
        return f"{text} · {tr('press Delete to remove')}" if self.ctl.editing else text

    def route_edges(self) -> list:
        """The sections the selected train travels."""
        train = self.ctl.trains.get(self.ctl.selected_train)
        graph, edges = self.ctl.graph, []
        for a, b in zip(train.stops, train.stops[1:]) if train else ():
            if graph.has_station(a) and graph.has_station(b) and nx.has_path(graph.graph, a, b):
                path = nx.shortest_path(graph.graph, a, b, weight="weight")
                edges += zip(path, path[1:])
        return edges

    def _paint_route(self, p: QPainter) -> None:
        train = self.ctl.trains.get(self.ctl.selected_train)
        if train:
            color = QColor(*train.color)
            color.setAlpha(110)
            p.setPen(QPen(color, 14, Qt.SolidLine, Qt.RoundCap))
            for a, b in self.route_edges():
                p.drawLine(self.to_screen(*self.ctl.graph.get_pos(a)), self.to_screen(*self.ctl.graph.get_pos(b)))

    def _paint_grid(self, p: QPainter) -> None:
        step = self.ctl.cfg.get("simulation", "grid_size_pixels", 40) * self.scale
        while step < 24:
            step *= 2
        p.setPen(QPen(qcolor(self.ctl.cfg, "grid"), 2))
        x = self.offset.x() % step
        while x < self.width():
            y = self.offset.y() % step
            while y < self.height():
                p.drawPoint(QPointF(x, y))
                y += step
            x += step

    def _paint_tracks(self, p: QPainter) -> None:
        cfg, graph = self.ctl.cfg, self.ctl.graph
        active = {frozenset((a.current_event.source, a.current_event.target)): a.color
                  for a in self.ctl.train_agents.values() if a.current_event and a.status == "MOVING"}
        for u, v in graph.get_all_edges():
            a, b = self.to_screen(*graph.get_pos(u)), self.to_screen(*graph.get_pos(v))
            color = qcolor(cfg, "edge_active" if frozenset((u, v)) in active else "edge")
            double = graph.graph.edges[u, v]["tracks"] > 1
            offsets = [QPointF(0, 0)]
            if double:
                length = max(1.0, math.dist(a.toTuple(), b.toTuple()))
                side = QPointF(-(b.y() - a.y()) / length, (b.x() - a.x()) / length) * 3.5
                offsets = [side, -side]
            p.setPen(QPen(color, 2.5 if double else 4, Qt.SolidLine, Qt.RoundCap))
            for offset in offsets:
                p.drawLine(a + offset, b + offset)
        if isinstance(self.picked, tuple):
            p.setPen(QPen(qcolor(cfg, "node_selected"), 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(self.to_screen(*graph.get_pos(self.picked[0])), self.to_screen(*graph.get_pos(self.picked[1])))
        if self.link_from:
            p.setPen(QPen(qcolor(cfg, "node_selected"), 2, Qt.DashLine))
            p.drawLine(self.to_screen(*graph.get_pos(self.link_from)), self.mouse)

    def _label(self, p: QPainter, text: str, area: QRectF) -> None:
        """Draws outlined text in an area."""
        path = QPainterPath()
        path.addText(area.x(), area.y() + p.fontMetrics().ascent(), p.font(), text)
        p.strokePath(path, QPen(qcolor(self.ctl.cfg, "bg"), 4))
        p.fillPath(path, qcolor(self.ctl.cfg, "text"))

    def label_areas(self, metrics) -> dict:
        """
        Where each station name goes: below, beside or above its marker, clear of
        other markers and names. Names with no free place are left out.
        """
        graph = self.ctl.graph
        view = (self.scale, self.offset.x(), self.offset.y(), self.width(), self.height(), self.hover,
                metrics.height(), tuple(graph.cached_pos.items()), graph.graph.number_of_edges(), language())
        if view == self._labels[0]:
            return self._labels[1]
        degree = dict(graph.graph.degree)
        screen = QRectF(self.rect()).adjusted(-100, -40, 100, 40)
        centres = {name: self.to_screen(*pos) for name, pos in graph.cached_pos.items()}
        centres = {name: c for name, c in centres.items() if screen.contains(c)}
        taken = [QRectF(c.x() - 9, c.y() - 9, 18, 18) for c in centres.values()]
        areas = {}
        for name in sorted(centres, key=lambda n: -degree.get(n, 0)):  # Busier stations first
            c, w, h = centres[name], metrics.horizontalAdvance(self.ctl.shown(name)), metrics.height()
            for x, y in ((c.x() - w / 2, c.y() + 11), (c.x() + 13, c.y() - h / 2),
                         (c.x() - 13 - w, c.y() - h / 2), (c.x() - w / 2, c.y() - 11 - h)):
                area = QRectF(x, y, w, h)
                if not any(area.intersects(other) for other in taken):
                    areas[name] = area
                    taken.append(area)
                    break
        if self.hover in centres and self.hover not in areas:  # Always name the one pointed at
            c, w = centres[self.hover], metrics.horizontalAdvance(self.ctl.shown(self.hover))
            areas[self.hover] = QRectF(c.x() - w / 2, c.y() + 11, w, metrics.height())
        self._labels = (view, areas)
        return areas

    def _paint_stations(self, p: QPainter) -> None:
        cfg, graph = self.ctl.cfg, self.ctl.graph
        for name, pos in graph.cached_pos.items():
            radius = 4 if name in graph.junctions else 7
            chosen = name == self.picked
            if chosen:
                p.setPen(Qt.NoPen)
                p.setBrush(qcolor(cfg, "node_selected", 70))
                p.drawEllipse(self.to_screen(*pos), 17, 17)
            marked = chosen or name in (self.link_from, self.hover)
            p.setPen(QPen(qcolor(cfg, "node_selected" if marked else "node"), 3))
            p.setBrush(qcolor(cfg, "node_selected" if chosen else "bg"))
            p.drawEllipse(self.to_screen(*pos), radius + 2 * marked, radius + 2 * marked)
        for name, area in self.label_areas(p.fontMetrics()).items():
            self._label(p, self.ctl.shown(name), area)

    def _paint_trains(self, p: QPainter) -> None:
        cfg = self.ctl.cfg
        stacked: dict = {}  # Trains at one place sit side by side
        for tid, agent in sorted(self.ctl.train_agents.items()):
            if not agent.on_network:
                continue
            centre = self.to_screen(*agent.visual_pos)
            key = (round(centre.x() / 8), round(centre.y() / 8))
            centre += QPointF(stacked.get(key, 0) * 18, 0)
            stacked[key] = stacked.get(key, 0) + 1
            if tid == self.ctl.selected_train:
                p.setPen(QPen(qcolor(cfg, "node_selected"), 2))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(centre, 14, 14)
            p.setPen(QPen(qcolor(cfg, "text"), 2))
            p.setBrush(QColor(*agent.color))
            p.drawEllipse(centre, 9, 9)
            width = p.fontMetrics().horizontalAdvance(str(tid))
            self._label(p, str(tid), QRectF(centre.x() - width / 2, centre.y() - 28, width, 16))

