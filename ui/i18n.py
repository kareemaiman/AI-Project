"""
Interface language: English or Arabic.

Text is looked up by its English wording. Widgets given text through `bind`
keep the English in a property so `retranslate` can redo them when the language
changes; text built on the fly calls `tr` each time it is drawn.
"""

import json
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget
from ui.arabic import ARABIC

_language = "en"
preference_path = Path("data/preferences.json")  # The user's choice, not in the repository


def language() -> str:
    """'en' or 'ar'."""
    return _language


def is_arabic() -> bool:
    """True in Arabic mode."""
    return _language == "ar"


def tr(text: str, **values) -> str:
    """The text in the current language, with any {placeholders} filled in."""
    if is_arabic():
        text = ARABIC.get(text, text)
    return text.format(**values) if values else text


def arrow() -> str:
    """Points from one stop to the next in reading order."""
    return "←" if is_arabic() else "→"


def set_language(code: str, remember: bool = False) -> None:
    """Switches language and reading direction, optionally saving the choice."""
    global _language
    _language = "ar" if code == "ar" else "en"
    app = QApplication.instance()
    if app:
        app.setLayoutDirection(Qt.RightToLeft if is_arabic() else Qt.LeftToRight)
    if remember:
        preference_path.parent.mkdir(parents=True, exist_ok=True)
        preference_path.write_text(json.dumps({"language": _language}), encoding="utf-8")


def saved_language(default: str = "en") -> str:
    """The language chosen last time."""
    try:
        return json.loads(preference_path.read_text(encoding="utf-8")).get("language", default)
    except (OSError, ValueError, AttributeError):
        return default


def bind(widget: QWidget, setter: str, text: str) -> QWidget:
    """Sets translated text through a setter such as 'setText' and remembers it."""
    widget.setProperty(f"i18n_{setter}", text)
    getattr(widget, setter)(tr(text))
    return widget


def retranslate(root: QWidget) -> None:
    """Redoes every bound text under a widget."""
    for widget in [root, *root.findChildren(QWidget)]:
        for name in widget.dynamicPropertyNames():
            key = bytes(name).decode()
            if key.startswith("i18n_"):
                getattr(widget, key[5:])(tr(widget.property(key)))


def station_name(graph, name: str) -> str:
    """The station's Arabic name in Arabic mode, if it has one."""
    local = graph.local_names.get(name, "")
    return local if is_arabic() and any("\u0600" <= c <= "\u06ff" for c in local) else name
