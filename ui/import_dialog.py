"""
The import window: type a place, pick the right match, get its railway.
"""

import threading
from typing import Callable, Optional
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QVBoxLayout
from core.config_manager import ConfigManager
from core.logger import get_logger
from importers.online import ImportFailed, import_place, search_places
from ui.i18n import bind, language, tr
from ui.train_panel import button


class ImportDialog(QDialog):
    """Searches for a place and imports its railway without freezing the window."""

    finished_work = Signal(object, object)  # (what to do with the result, result or error)

    def __init__(self, cfg: ConfigManager, maps_dir, parent=None):
        super().__init__(parent)
        self.cfg, self.maps_dir = cfg, maps_dir
        self.places: list = []
        self.saved_name: Optional[str] = None
        self.busy = False
        bind(self, "setWindowTitle", "Import a railway")
        self.setMinimumSize(520, 380)

        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.query = QLineEdit()
        bind(self.query, "setPlaceholderText", "City, region or country, e.g. Alexandria")
        self.btn_search = button("Search", self.search, "primary")
        self.btn_search.setAutoDefault(False)
        self.query.returnPressed.connect(self.search)
        row.addWidget(self.query, 1)
        row.addWidget(self.btn_search)
        layout.addLayout(row)
        self.results = QListWidget()
        self.results.currentRowChanged.connect(lambda _: self._sync())
        self.results.itemDoubleClicked.connect(lambda _: self.start_import())
        layout.addWidget(self.results, 1)
        self.urban = bind(QCheckBox(), "setText", "Include metro, light rail and trams")
        layout.addWidget(self.urban)
        self.status = QLabel(tr("Data © OpenStreetMap contributors. It has no timetables, so add your own trains."),
                             objectName="muted", wordWrap=True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = button("Cancel", self.reject)
        self.btn_import = button("Import", self.start_import, "primary")
        for widget in (cancel, self.btn_import):
            widget.setAutoDefault(False)
            actions.addWidget(widget)
        layout.addLayout(actions)
        self.finished_work.connect(self._finish)
        self._sync()

    def run_in_background(self, work: Callable, done: Callable) -> None:
        """Runs work on another thread and hands its result to done on this one."""
        def task():
            try:
                result = work()
            except ImportFailed as error:
                result = error
            except Exception as error:  # Never leave the window stuck
                get_logger().exception("Import failed")
                result = ImportFailed("Import failed: {error}", error=error)
            self.finished_work.emit(done, result)

        threading.Thread(target=task, daemon=True).start()

    def _start(self, note: str, work: Callable, done: Callable) -> None:
        self.busy = True
        self.status.setText(note)
        self._sync()
        self.run_in_background(work, done)

    def _finish(self, done: Callable, result) -> None:
        self.busy = False
        if isinstance(result, ImportFailed):
            self.status.setText(tr(result.template, **result.values))
        else:
            done(result)
        self._sync()

    def _sync(self) -> None:
        self.btn_search.setEnabled(not self.busy)
        self.btn_import.setEnabled(not self.busy and self.results.currentRow() >= 0)

    def search(self) -> None:
        """Looks the typed name up."""
        text = self.query.text().strip()
        if text and not self.busy:
            code = language()
            self._start(tr("Searching…"), lambda: search_places(self.cfg, text, language=code),
                        self._show_places)

    def _show_places(self, places: list) -> None:
        self.places = places
        self.results.clear()
        self.results.addItems([p.label for p in places])
        self.results.setCurrentRow(0 if places else -1)
        self.status.setText(tr("Pick the right place, then press Import." if places else "Nothing by that name."))

    def start_import(self) -> None:
        """Downloads and converts the highlighted place."""
        row = self.results.currentRow()
        if row < 0 or self.busy:
            return
        place, urban = self.places[row], self.urban.isChecked()
        self._start(tr("Downloading {place}. A large area can take a few minutes…", place=place.short_name),
                    lambda: import_place(self.cfg, place, self.maps_dir, urban), self._imported)

    def _imported(self, result) -> None:
        path, _ = result
        self.saved_name = path.stem.upper()
        self.accept()
