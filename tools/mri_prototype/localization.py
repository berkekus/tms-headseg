"""Translate presentation text while retaining the original model and widget state."""

from pathlib import Path
import re
import sys

from PySide6.QtCore import QLibraryInfo, QSettings, QSignalBlocker, QTranslator, Qt
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QComboBox, QGroupBox, QLabel, QLineEdit, QListWidget,
    QMenu, QPlainTextEdit, QProgressBar, QTabWidget, QToolButton, QWidget,
)

from turkish import TR


# Match whole display messages. Keep runtime values (including paths and view
# names) separate from the translated words surrounding them.
_TEMPLATES = [
    (re.compile('(.*?)'.join(map(re.escape, key.split('{}')))), translation)
    for key, translation in sorted(TR.items(), key=lambda pair: -len(pair[0]))
    if '{}' in key
]
_SEPARATORS = re.compile(r'(\n| &nbsp; › &nbsp; |   \|   | · |(?<=\.) (?=[A-Z]))')
_SOURCE_ROLE = Qt.ItemDataRole.UserRole + 101


def language():
    app = QApplication.instance()
    return (app and app.property("workbenchLanguage")) or "en"


def translate(text):
    if not text or language() != "tr":
        return text
    return _turkish(text)


def _turkish(text):
    if not text:
        return text
    if text in TR:
        return TR[text]
    if text.endswith("...") and text[:-3] in TR:
        return TR[text[:-3]] + "..."
    if text.startswith(("Building 3D view · ", "Creating head model · ")):
        title, _, detail = text.partition(" · ")
        return TR[title] + " · " + _turkish(detail)
    if " &nbsp; › &nbsp; " in text:
        return " &nbsp; › &nbsp; ".join(_turkish(part) for part in text.split(" &nbsp; › &nbsp; "))
    if not text.strip() or not any(c.isalpha() for c in text):
        return text
    if text != text.strip():
        return text.replace(text.strip(), _turkish(text.strip()))
    if text.startswith(("/", "file:", "https:")) and not text.startswith("/    Opposite side "):
        return text
    if text.startswith("<") or "<span " in text:
        return re.sub(r'(^|>)([^<>]+)', lambda m: m[1] + _turkish(m[2]), text)
    if text.endswith(" (hidden)"):
        return _turkish(text[:-9]) + " (gizli)"
    if " selected. Choose your MRI, then click " in text:
        message, separator, restriction = text.partition(" segmentation. ")
        if separator:
            return _turkish(message + separator.rstrip()) + " " + _turkish(restriction)
    if text.startswith("Technical Team only; the Physician model stays unchanged. "):
        first, _, rest = text.partition(". ")
        return _turkish(first + ".") + " " + _turkish(rest)
    if text.startswith("#") and "  " in text:
        prefix, _, name = text.partition("  ")
        number, _, study = prefix.partition(" ")
        return number + " " + _turkish(study) + "  " + _turkish(name)
    if text.startswith("Left ") or text.startswith("Right "):
        side, name = text.split(" ", 1)
        return TR[side] + " " + _turkish(name)
    if len(text) <= 1024:
        for pattern, target in _TEMPLATES:
            match = pattern.fullmatch(text)
            if match:
                values = match.groups()
                if text.startswith(("View saved · ", "Restored view · ", "Source T1 MRI · ", "Study ",
                                    "Save the camera,", "Open this path manually:")):
                    return target.format(*values)
                return target.format(*(_turkish(value) for value in values))
    if "\n" in text:
        return "\n".join(_turkish(line) for line in text.split("\n"))
    parts = _SEPARATORS.split(text)
    if len(parts) > 1:
        return ''.join(_turkish(part) if i % 2 == 0 else part for i, part in enumerate(parts))
    for prefix in ("Could not load: ", "Could not export: ", "Cannot start inference: ",
                   "Cannot start batch: ", "Cannot read batch status: ", "Cannot cancel: "):
        if text.startswith(prefix):
            return _turkish(prefix.rstrip()) + " " + _turkish(text[len(prefix):])
    return text


def set_ui(widget, source, field="text"):
    """Remember the English source of dynamic labels so switching back is lossless."""
    shown = translate(source)
    widget.setProperty("source_" + field, source)
    widget.setProperty("shown_" + field, shown)
    getattr(widget, "set" + field[0].upper() + field[1:])(shown)


def _refresh(widget, field):
    current = getattr(widget, field)()
    if not current:
        return
    source = widget.property("source_" + field) if current == widget.property("shown_" + field) else current
    if source:
        set_ui(widget, source, field)


def source_text(widget):
    return widget.property("source_text") if widget.property("shown_text") == widget.text() else widget.text()


def translate_region(name):
    return _turkish(name)


def combo_source(combo, index):
    return combo.itemData(index, _SOURCE_ROLE) or combo.itemText(index)


def set_combo_text(combo, index, source):
    combo.setItemData(index, source, _SOURCE_ROLE)
    combo.setItemText(index, translate(source))


def set_item_text(item, source):
    item.setData(_SOURCE_ROLE, source)
    item.setText(translate(source))


def item_source(item):
    return item.data(_SOURCE_ROLE) or item.text()


def translate_items(widget):
    with QSignalBlocker(widget):
        for i in range(widget.count()):
            if isinstance(widget, QComboBox):
                source = combo_source(widget, i)
                set_combo_text(widget, i, source)
            else:
                item = widget.item(i)
                source = item_source(item)
                set_item_text(item, source)


def localize(root):
    """Rebind only display properties. Never change editor values or selection."""
    for widget in [root, *root.findChildren(QWidget), *root.findChildren(QAction)]:
        if widget.property("literalText"):
            continue
        if isinstance(widget, QAction):
            if not widget.menu():
                _refresh(widget, "text")
                _refresh(widget, "toolTip")
            continue
        if isinstance(widget, LanguageButton):
            widget.setText("Türkçe" if language() == "tr" else "English")
            widget.menu().actions()[int(language() == "tr")].setChecked(True)
        elif isinstance(widget, (QLabel, QAbstractButton)):
            _refresh(widget, "text")
        elif isinstance(widget, (QLineEdit, QPlainTextEdit)):
            _refresh(widget, "placeholderText")
        elif isinstance(widget, (QGroupBox, QMenu)):
            _refresh(widget, "title")
        elif isinstance(widget, QProgressBar):
            _refresh(widget, "format")
        elif isinstance(widget, (QComboBox, QListWidget)):
            translate_items(widget)
        elif isinstance(widget, QTabWidget):
            for i in range(widget.count()):
                page = widget.widget(i)
                for field, getter, setter in (("tabName", widget.tabText, widget.setTabText),
                                              ("tabHint", widget.tabToolTip, widget.setTabToolTip)):
                    source = page.property(field) or getter(i)
                    page.setProperty(field, source)
                    setter(i, translate(source))
        for field in ("toolTip", "accessibleName", "accessibleDescription"):
            _refresh(widget, field)
    _refresh(root, "windowTitle")


def use_language(code):
    app = QApplication.instance()
    previous = getattr(app, "_workbench_translator", None)
    if previous is not None:
        app.removeTranslator(previous)
        previous.deleteLater()
        app._workbench_translator = None
    app.setProperty("workbenchLanguage", code)
    if code == "tr":
        translator = QTranslator(app)
        directory = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(
            QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
        if translator.load(str(directory / "qtbase_tr.qm")):
            app.installTranslator(translator)
            app._workbench_translator = translator


def load_language():
    use_language("tr" if QSettings().value("ui/language") == "tr" else "en")


class LanguageButton(QToolButton):
    def __init__(self, window):
        super().__init__(window)
        self.setObjectName("importOptions")
        self.setAccessibleName("Language")
        self.setToolTip("Language")
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        menu.setObjectName("settingsMenu")
        self.setMenu(menu)
        group = QActionGroup(self)
        for code, name in (("en", "English"), ("tr", "Türkçe")):
            action = menu.addAction(name)
            group.addAction(action)
            action.setCheckable(True)
            action.setChecked(code == language())
            action.triggered.connect(lambda checked, value=code: self.select(value))
        self.setText("Türkçe" if language() == "tr" else "English")

    def select(self, code):
        if code == language():
            return
        use_language(code)
        QSettings().setValue("ui/language", code)
        window = self.window()
        localize(window)
        window.update()
