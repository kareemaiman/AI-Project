"""
Smart Rail: Multi-Train AI Scheduling & Conflict Resolution Simulator.

Top-level application entry point: configuration, logging and the main window.
"""

import sys
from PySide6.QtWidgets import QApplication
from core.config_manager import ConfigManager
from core.logger import setup_logger
from ui import MainWindow, apply_theme


def create_app() -> QApplication:
    """The Qt application, made once per process."""
    return QApplication.instance() or QApplication(sys.argv)


def main() -> int:
    """Runs the simulator until its window is closed."""
    cfg = ConfigManager("data/config.json")
    logger = setup_logger(log_file=cfg.get("logging", "log_file", "smart_rail.log"),
                          level=cfg.get("logging", "level", "INFO"))
    app = create_app()
    apply_theme(app, cfg)
    window = MainWindow(cfg)
    window.show()
    code = app.exec()
    logger.info("Application exited.")
    return code


if __name__ == "__main__":
    sys.exit(main())
