"""
Question and text prompts with buttons in the interface language.
"""

from typing import Optional
from PySide6.QtWidgets import QDialog, QInputDialog, QMessageBox, QWidget
from ui.i18n import tr


def confirm(parent: QWidget, text: str) -> bool:
    """Asks a yes or no question."""
    box = QMessageBox(QMessageBox.Question, tr("Confirm"), text, QMessageBox.Yes | QMessageBox.No, parent)
    box.button(QMessageBox.Yes).setText(tr("Yes"))
    box.button(QMessageBox.No).setText(tr("No"))
    return box.exec() == QMessageBox.Yes


def ask_text(parent: QWidget, title: str, label: str, suggestion: str) -> Optional[str]:
    """Asks for a line of text; None if cancelled."""
    box = QInputDialog(parent)
    box.setWindowTitle(tr(title))
    box.setLabelText(tr(label))
    box.setTextValue(suggestion)
    box.setOkButtonText(tr("OK"))
    box.setCancelButtonText(tr("Cancel"))
    return box.textValue() if box.exec() == QDialog.Accepted else None
