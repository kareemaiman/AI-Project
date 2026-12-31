"""
Colours, fonts and the application style sheet, all taken from the configuration.
"""

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication
from core.config_manager import ConfigManager


def qcolor(cfg: ConfigManager, name: str, alpha: int = 255) -> QColor:
    """A configured colour, optionally translucent."""
    color = QColor(*cfg.get_color(name))
    color.setAlpha(alpha)
    return color


def stylesheet(cfg: ConfigManager) -> str:
    """The style sheet for every widget."""
    c = {name: qcolor(cfg, name).name() for name in (
        "bg", "panel", "panel_border", "input_bg", "text", "text_muted", "accent", "danger")}
    hover = qcolor(cfg, "input_bg").lighter(135).name()
    return f"""
    QWidget {{ color: {c['text']}; }}
    QMainWindow, QDialog, #panel {{ background: {c['panel']}; }}
    #bar {{ background: {c['panel']}; border-bottom: 1px solid {c['panel_border']}; }}
    #transport {{ background: {c['panel']}; border-top: 1px solid {c['panel_border']}; }}
    #muted {{ color: {c['text_muted']}; }}
    #heading {{ font-weight: 600; }}
    #clock {{ font-size: 20px; font-weight: 600; }}
    QPushButton {{ background: {c['input_bg']}; border: 1px solid {c['panel_border']};
        border-radius: 6px; padding: 6px 12px; }}
    QPushButton:hover {{ background: {hover}; }}
    QPushButton:checked, QPushButton#primary {{ background: {c['accent']}; border-color: {c['accent']}; color: white; }}
    QPushButton#danger {{ color: {c['danger']}; }}
    QPushButton:disabled {{ color: {c['text_muted']}; background: {c['panel']}; }}
    QLineEdit, QComboBox {{ background: {c['input_bg']}; border: 1px solid {c['panel_border']};
        border-radius: 6px; padding: 5px 8px; }}
    QLineEdit:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
    QListWidget, QTreeWidget, QScrollArea {{ background: {c['bg']}; border: 1px solid {c['panel_border']};
        border-radius: 8px; outline: none; }}
    QListWidget::item, QTreeWidget::item {{ padding: 5px 4px; }}
    QListWidget::item:selected, QTreeWidget::item:selected {{ background: {hover}; color: {c['text']}; }}
    QHeaderView::section {{ background: {c['panel']}; color: {c['text_muted']}; border: none; padding: 6px; }}
    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{ background: transparent; color: {c['text_muted']}; padding: 9px 18px;
        border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ color: {c['text']}; border-bottom-color: {c['accent']}; }}
    QSplitter::handle {{ background: {c['panel_border']}; }}
    QToolTip {{ background: {c['input_bg']}; color: {c['text']}; border: 1px solid {c['panel_border']}; }}
    """


def apply_theme(app: QApplication, cfg: ConfigManager) -> None:
    """Styles the whole application."""
    app.setStyle("Fusion")
    font = QFont(cfg.get("typography", "font_family", "Inter"))
    font.setPixelSize(cfg.get("typography", "font_size", 13))
    app.setFont(font)
    palette = QPalette()
    for role, name in ((QPalette.Window, "panel"), (QPalette.WindowText, "text"), (QPalette.Base, "input_bg"),
                       (QPalette.Text, "text"), (QPalette.Button, "input_bg"), (QPalette.ButtonText, "text"),
                       (QPalette.Highlight, "accent"), (QPalette.PlaceholderText, "text_muted")):
        palette.setColor(role, qcolor(cfg, name))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(cfg))
