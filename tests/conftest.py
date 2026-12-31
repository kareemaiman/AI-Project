"""
Shared test setup: run from the project root with a headless display.
"""

import logging
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.chdir(ROOT)


@pytest.fixture(autouse=True)
def english(tmp_path, monkeypatch):
    """Every test starts in English and never touches the user's saved choice."""
    from ui import i18n
    monkeypatch.setattr(i18n, "preference_path", tmp_path / "preferences.json")
    from analysis import variables
    monkeypatch.setattr(variables, "settings_path", tmp_path / "planner_settings.json")
    i18n.set_language("en")
    yield
    i18n.set_language("en")


@pytest.fixture
def cfg():
    """The project configuration."""
    from core.config_manager import ConfigManager
    return ConfigManager("data/config.json")


@pytest.fixture
def line():
    """Builds a straight line of stations 100 km apart."""
    from core.models import RailwayGraph

    def build(names="ABC", **track):
        graph = RailwayGraph()
        for i, name in enumerate(names):
            graph.add_station(name, i * 100, 0)
        for a, b in zip(names, names[1:]):
            graph.add_track(a, b, **track)
        return graph

    return build


@pytest.fixture(autouse=True)
def restore_logging():
    """Command-line tools silence logging; undo that after each test."""
    yield
    logging.disable(logging.NOTSET)
