"""The window. All data work lives in catalog.py."""
import bisect
import contextlib
import ctypes
import datetime
import functools
import html
import itertools
import math
import os
import pathlib
import re
import subprocess
import sys
import time
import traceback
import unicodedata

from PySide6.QtCore import (QT_TR_NOOP, QAbstractTableModel, QCollator, QItemSelectionModel, QFile, QFileSystemWatcher,
                            QLibraryInfo, QLocale, QLockFile, QMargins, QModelIndex,
                            QEasingCurve, QEvent, QPoint, QPropertyAnimation, QSignalBlocker, QRect, QRectF, QSize, Qt, QThread, QTimer, QTranslator, QUrl,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QActionGroup, QColor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QFontInfo,
                           QFontMetricsF, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPixmap, QPixmapCache,
                           QShortcut, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat,
                           QTextFrameFormat, QTextLength, QTextListFormat, QTextTable)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QSplitter, QStackedLayout, QStackedWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
                               QTableView, QTextBrowser, QTextEdit, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import catalog
from catalog import tr

HERE = pathlib.Path(__file__).parent
BADGES = {"epub": ("#dcfce7", "#166534"), "pdf": ("#fee2e2", "#991b1b"), "mobi": ("#dbeafe", "#1e40af"),
          "docx": ("#ede9fe", "#5b21b6")}
KINDLE_BADGE = ("#fef3c7", "#92400e")
# Texts up here are only marked for translation, tr() is called where they are shown.
STATUS_NAMES = {"unread": QT_TR_NOOP("Nepřečteno"), "reading": QT_TR_NOOP("Rozečteno"), "read": QT_TR_NOOP("Přečteno")}
PUBLISHER = "publisher"  # reader_font: whatever the book asks for
SERIF, SANS = ("Literata", "Vollkorn", "Georgia"), ("Source Sans 3", "Segoe UI")
EDGE = 20  # margin of dialogs
SETTLE_MS = 3000  # wait for copying to finish before looking at a changed folder
# key: (name, ascending, descending, start with descending)
SORTS = {"title": (QT_TR_NOOP("Název"), QT_TR_NOOP("A–Z"), QT_TR_NOOP("Z–A"), False),
         "author": (QT_TR_NOOP("Autor"), QT_TR_NOOP("A–Z"), QT_TR_NOOP("Z–A"), False),
         "year": (QT_TR_NOOP("Rok"), QT_TR_NOOP("od nejstarších"), QT_TR_NOOP("od nejnovějších"), True),
         "rating": (QT_TR_NOOP("Hodnocení"), QT_TR_NOOP("od nejnižšího"), QT_TR_NOOP("od nejvyššího"), True),
         "size": (QT_TR_NOOP("Velikost"), QT_TR_NOOP("od nejmenších"), QT_TR_NOOP("od největších"), True),
         "added": (QT_TR_NOOP("Přidáno"), QT_TR_NOOP("od nejstarších"), QT_TR_NOOP("od nejnovějších"), True)}
COLUMNS = [(QT_TR_NOOP("Název"), "title"), (QT_TR_NOOP("Autor"), "author"), (QT_TR_NOOP("Rok"), "year"),
           (QT_TR_NOOP("Formáty"), None), (QT_TR_NOOP("Stav"), None), (QT_TR_NOOP("Kategorie"), None),
           (QT_TR_NOOP("Velikost"), "size"), (QT_TR_NOOP("Hodnocení"), "rating")]

NUMERIC = ("year", "size")
SHORTCUTS = QT_TR_NOOP("""Knihovna
Ctrl+F\tHledat
F5\tNačíst knihovnu
Ctrl+,\tNastavení
Enter\tPodrobnosti knihy
Ctrl+Enter\tČíst knihu
Ctrl nebo Shift + klik\tVybrat více knih
Ctrl+A\tVybrat všechny knihy
Pravé tlačítko\tNabídka pro vybrané knihy
Ve čtečce
Ctrl+F\tHledat v knize
F3, Shift+F3\tDalší a předchozí výskyt
← a →\tPředchozí a další část
Ctrl++, Ctrl+−, Ctrl+0\tVelikost písma""")

# Neutral greys; the blue of the icon is left for what is active: buttons, progress, the chosen item.
LIGHT = {"window": "#ffffff", "side": "#fbfbfa", "field": "#ffffff", "button": "#f5f5f4", "hover": "#e9eaeb",
         "border": "#d4d4d2", "text": "#1a1a1a", "muted": "#666666", "accent": "#2f5680", "primary": "#35618e",
         "primary_hover": "#4273a5", "primary_down": "#274a6e",
         "selected": "#e3e7eb", "grid": "#e8e8e8", "card": "#ffffff", "blank": "#909396", "star": "#9a5b13", "danger": "#b3261e",
         "page": "#faf9f7"}
DARK = {"window": "#1f1f1f", "side": "#1a1a1a", "field": "#2a2a2a", "button": "#2d2d2d", "hover": "#393a3b",
        "border": "#46484a", "text": "#e6e6e4", "muted": "#a5a7a9", "accent": "#a3c0de", "primary": "#3b638d",
        "primary_hover": "#4a75a3", "primary_down": "#2e4f72",
        "selected": "#373c42", "grid": "#151515", "card": "#262626", "blank": "#505356", "star": "#e0ac55", "danger": "#f59a92",
        "page": "#1c1c1c"}
SEPIA = {**LIGHT, "window": "#f6ecd9", "side": "#f1e5cf", "field": "#fbf4e6", "button": "#efe3cc", "hover": "#e6d8bd",
         "border": "#d8c8a9", "text": "#3b2f22", "muted": "#6b5a43", "selected": "#e8dcc4", "blank": "#9c8c72",
         "star": "#8a4f0e", "page": "#f6ecd9"}
SAGE = {**LIGHT, "window": "#e9efe4", "side": "#e2eadc", "field": "#f3f7f0", "button": "#dfe8d9", "hover": "#d3dfcc",
        "border": "#bfcdb8", "text": "#26302a", "muted": "#52604d", "selected": "#d5e0d2", "blank": "#8a9685",
        "star": "#8a4f0e", "page": "#e9efe4"}
PAGES = {"light": (QT_TR_NOOP("Světlá"), LIGHT), "sepia": (QT_TR_NOOP("Sépiová"), SEPIA),
         "sage": (QT_TR_NOOP("Šalvějová"), SAGE), "dark": (QT_TR_NOOP("Tmavá"), DARK)}  # colours of the reader
ASSETS = (HERE / "assets").as_posix()
colors = dict(LIGHT)  # the active set, changed in place by apply_theme

STYLE = """
* { font-family: 'Segoe UI'; font-size: 13px; color: %(text)s; }
QMainWindow, QDialog, QStatusBar { background: %(window)s; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { border: 1px solid %(border)s; border-radius: 6px; padding: 5px 8px;
    background: %(field)s; selection-background-color: %(primary)s; selection-color: #ffffff; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: %(accent)s; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox::down-arrow, QSpinBox::down-arrow { image: url("%(assets)s/down.svg"); width: 12px; height: 12px; }
QSpinBox::up-arrow { image: url("%(assets)s/up.svg"); width: 12px; height: 12px; }
QSpinBox::up-button, QSpinBox::down-button { border: none; width: 20px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid %(muted)s; border-radius: 3px; background: %(field)s; }
QCheckBox::indicator:focus { border-color: %(accent)s; }
QCheckBox::indicator:checked { background: %(primary)s; image: url("%(assets)s/check.svg"); }
QComboBox QAbstractItemView, QMenu { background: %(field)s; border: 1px solid %(border)s; outline: none;
    selection-background-color: %(selected)s; selection-color: %(text)s; }
QMenu::item { padding: 6px 22px; }
QMenu::item:selected { background: %(selected)s; }
QPushButton, QToolButton { border: 1px solid %(border)s; border-radius: 6px; padding: 5px 11px; background: %(button)s; }
QPushButton:hover, QToolButton:hover { background: %(hover)s; }
QPushButton:pressed, QToolButton:pressed { background: %(border)s; }
QToolButton::menu-button { background: transparent; border: none; border-left: 1px solid rgba(255, 255, 255, 90); width: 24px; }
QToolButton::menu-button:hover { background: rgba(255, 255, 255, 40); }
QToolButton::menu-arrow { image: url("%(assets)s/down-white.svg"); width: 12px; height: 12px; }
QPushButton:focus, QToolButton:focus { border-color: %(accent)s; }
QPushButton:checked { background: %(selected)s; color: %(accent)s; }
QPushButton#primary, QToolButton#primary { background: %(primary)s; color: #ffffff; }
QPushButton#primary:hover, QToolButton#primary:hover { background: %(primary_hover)s; }
QPushButton#primary:pressed, QToolButton#primary:pressed { background: %(primary_down)s; }
QPushButton#primary:disabled, QToolButton#primary:disabled { background: %(button)s; color: %(muted)s; }
QPushButton#menu { padding: 5px 24px 5px 11px; }
QPushButton::menu-indicator { image: url("%(assets)s/down.svg"); width: 12px; height: 12px;
    subcontrol-origin: padding; subcontrol-position: right center; right: 8px; }
QPushButton#icon, QPushButton#left, QPushButton#right, QPushButton#middle, QPushButton#danger { padding: 4px 8px; }
QPushButton#icon::menu-indicator, QPushButton#danger::menu-indicator { image: none; width: 0; }
QPushButton#left { border-top-right-radius: 0; border-bottom-right-radius: 0; }
QPushButton#right { border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: none; }
QPushButton#middle { border-radius: 0; border-left: none; }
QPushButton#danger:hover, QPushButton#danger:focus { border-color: %(danger)s; }
QMenu::indicator { width: 8px; height: 8px; border-radius: 4px; margin-left: 8px; }
QMenu::indicator:checked { background: %(accent)s; }
QLabel#cell, QLabel#head { border: none; border-bottom: 1px solid %(border)s; padding: 7px 24px 7px 0; }
QLabel#head { font-weight: 600; padding-top: 16px; }
QLabel#section { font-weight: 600; padding: 4px 2px 2px; }
QLabel#group { font-size: 15px; font-weight: 600; }
QLabel#blank { background: %(button)s; border: 1px solid %(border)s; border-radius: 6px; color: %(muted)s; }
QScrollBar:vertical { background: transparent; border: none; width: 12px; margin: 0; }
QScrollBar:horizontal { background: transparent; border: none; height: 12px; margin: 0; }
QScrollBar::handle { background: %(blank)s; border-radius: 4px; margin: 2px; }
QScrollBar::handle:vertical { min-height: 32px; }
QScrollBar::handle:horizontal { min-width: 32px; }
QScrollBar::handle:hover { background: %(muted)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QPushButton:disabled { color: %(muted)s; }
QLabel#muted { color: %(muted)s; }
QListWidget, QTreeWidget { border: 1px solid %(side)s; border-radius: 6px; background: %(side)s; outline: none; }
QListWidget:focus, QTreeWidget:focus { border-color: %(accent)s; }
QListWidget::item, QTreeWidget::item { padding: 6px 4px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: %(selected)s; color: %(accent)s; }
QTableView { border: none; background: %(window)s; gridline-color: %(border)s;
    selection-background-color: %(selected)s; selection-color: %(text)s; }
QTableView::item { border: none; border-bottom: 1px solid %(border)s; padding: 0 10px; }
QTableView::item:selected { background: %(selected)s; color: %(text)s; }
QHeaderView::up-arrow { image: url("%(assets)s/up.svg"); width: 12px; height: 12px; }
QHeaderView::down-arrow { image: url("%(assets)s/down.svg"); width: 12px; height: 12px; }
QHeaderView::section { background: %(button)s; border: none; border-bottom: 1px solid %(border)s; padding: 7px 13px; }
QListView#grid { border: none; background: %(grid)s; }
QTextBrowser { background: %(page)s; font-family: Literata, Georgia; font-size: 18px; }
QTextBrowser#found { background: %(side)s; font-family: 'Segoe UI'; font-size: 13px; }
QPushButton#link { border: none; background: transparent; color: %(accent)s; padding: 2px 0; }
QPushButton#link:hover, QPushButton#link:focus { text-decoration: underline; }
QLabel#heading { font-family: Literata, Georgia; font-size: 24px; font-weight: 600; }
QLabel#author { font-size: 15px; }
QPlainTextEdit#prose { border-color: %(window)s; background: %(window)s; padding: 0; font-size: 14px; }
QPlainTextEdit#prose:focus { border-color: %(accent)s; }
QFrame#contents { background: %(side)s; }
QLabel#strong { font-weight: 600; }
QTreeWidget#contents { border-color: %(side)s; }
QTreeWidget#contents:focus { border-color: %(accent)s; }
QTreeWidget#contents::branch:has-children:closed { image: url("%(assets)s/closed.svg"); }
QTreeWidget#contents::branch:has-children:open { image: url("%(assets)s/down.svg"); }
QFrame#end, QFrame#reading { background: %(page)s; }
QPushButton#flat { border-color: transparent; background: transparent; padding: 4px 8px; }
QPushButton#flat:hover { background: %(hover)s; }
QPushButton#flat:checked { background: %(selected)s; }
QPushButton#flat:focus { border-color: %(accent)s; }
QScrollArea#panel { background: %(window)s; border: 1px solid %(border)s; border-radius: 10px; padding: 4px; }
QFrame#note { background: %(page)s; border: 1px solid %(border)s; border-radius: 10px; }
QWidget#sheet { background: %(window)s; }
QToolButton#swatch { padding: 8px 0 6px; }
QToolButton#swatch:checked { border-color: %(accent)s; background: %(selected)s; }
QSlider { min-height: 22px; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: %(border)s; }
QSlider::sub-page:horizontal { border-radius: 2px; background: %(accent)s; }
QSlider::handle:horizontal { width: 14px; height: 14px; margin: -7px 0; border: 2px solid %(accent)s; border-radius: 9px;
    background: %(window)s; }
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus { background: %(accent)s; }
QToolButton#star { border: none; background: transparent; font-size: 22px; padding: 0; color: %(star)s; }
QToolButton#star:hover { background: %(hover)s; }
QToolButton#star:focus { background: %(selected)s; }
"""


def icon(name, color="text", palette=colors):
    """An SVG from assets in a theme colour, in the accent colour while its button is checked."""
    source, result = (HERE / "assets" / f"{name}.svg").read_text("utf-8"), QIcon()
    for state, tint in ((QIcon.State.Off, palette[color]), (QIcon.State.On, palette["accent"])):
        for size in (20, 40):  # normal and scaled displays
            pixmap = QPixmap()
            pixmap.loadFromData(source.replace("currentColor", tint).replace(
                'width="20" height="20"', f'width="{size}" height="{size}"', 1).encode(), "SVG")
            result.addPixmap(pixmap, QIcon.Mode.Normal, state)
    return result


def icon_button(name, text, style="icon", color="text", checkable=False):
    button = QPushButton(objectName=style, checkable=checkable, accessibleName=text, toolTip=text, autoDefault=False)
    button.setIcon(icon(name, color))
    button.setIconSize(QSize(20, 20))
    button.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # a click must not leave a focus frame behind
    return button


@functools.cache
def load_fonts():
    for path in (HERE / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))


def languages():
    """Code and own name of Czech, in which the texts are written, and of every translation in the lang folder."""
    names, own_name = {"cs": "Čeština"}, QT_TR_NOOP("Čeština")  # a translation puts its own name there
    for path in sorted((HERE / "lang").glob("*.qm")):
        translator = QTranslator()
        if translator.load(str(path)):
            names[path.stem] = translator.translate("", own_name) or path.stem
    return names


def set_language(code):
    """code: "system" or a key of languages(). Windows opened before keep their texts."""
    application, known = QApplication.instance(), languages()
    if code not in known:
        code = next((c for c in (name.split("-")[0] for name in QLocale.system().uiLanguages()) if c in known), "en")
    for old in application.findChildren(QTranslator):
        application.removeTranslator(old)
        old.deleteLater()
    qt_texts = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)  # Yes, No and the like
    for name, folder in ((f"qtbase_{code}.qm", qt_texts), (f"{code}.qm", str(HERE / "lang"))):
        translator = QTranslator(application)
        if translator.load(name, folder):
            application.installTranslator(translator)


def theme_files(folder):
    """The user's own Qt style sheets."""
    return sorted((pathlib.Path(folder) / "themes").glob("*.qss"))


def apply_theme(name, folder=None):
    """name: "system", "light", "dark" or the file name of a style sheet in the themes folder."""
    application = QApplication.instance()
    hints = application.styleHints()
    own = next((f for f in theme_files(folder) if f.name == name), None) if folder else None
    # Cards and the reader are not reachable from a style sheet, so its name decides which set they use.
    wanted = ("dark" if "dark" in name.lower() else "light") if own else name
    scheme = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}.get(wanted)
    if scheme:
        hints.setColorScheme(scheme)
    else:
        hints.unsetColorScheme()
    colors.update(DARK if (scheme or hints.colorScheme()) == Qt.ColorScheme.Dark else LIGHT)
    sheet = own.read_text("utf-8-sig", "replace") if own else STYLE % {**colors, "assets": ASSETS}
    if sheet != application.styleSheet():  # restyling every widget is the slow part
        application.setStyleSheet(sheet)
    if application.platformName() == "windows":
        QTimer.singleShot(0, repaint_title_bars)  # Qt passes the new colour to Windows only in the next event


def repaint_title_bars():
    """Windows 10 keeps the old title bar colour until the window is activated again, so pretend that it was."""
    send = ctypes.WinDLL("user32").SendMessageW
    send.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    for window in QApplication.topLevelWidgets():
        if window.isVisible() and window.windowType() in (Qt.WindowType.Window, Qt.WindowType.Dialog):
            active = window.isActiveWindow()
            for state in (not active, active):
                send(int(window.winId()), 0x86, state, 0)  # WM_NCACTIVATE


def show_painted(window):
    """Windows shows a new window white until its first paint, so keep it hidden from the screen until then."""
    if QApplication.platformName() != "windows":
        window.show()
        return
    handle = ctypes.c_void_p(int(window.winId()))

    def cloak(on):
        ctypes.WinDLL("dwmapi").DwmSetWindowAttribute(handle, 13, ctypes.byref(ctypes.c_int(on)), 4)  # DWMWA_CLOAK

    def reveal():
        if window.isVisible() and not window.windowHandle().isExposed():
            QTimer.singleShot(5, window, reveal)  # Windows has not asked for the first paint yet
        else:
            cloak(False)

    cloak(True)
    window.show()
    reveal()


@contextlib.contextmanager
def waiting(length):
    """The hourglass while a section with this many characters is made ready; a short one takes no time."""
    if length > 100_000:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        yield
    finally:
        if length > 100_000:
            QApplication.restoreOverrideCursor()


def folded(text):
    """Lower case without accents, so that 'capek' finds 'Čapek'."""
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").casefold()) if not unicodedata.combining(c))


def decimal(value):
    return f"{value:g}".replace(".", QLocale().decimalPoint())


def flat(text):
    """Folded, but letter for letter, so that a place in the result is the same place in the text."""
    signs = dict(zip("’‘‚“”„«»–—‑", "''\'\"\"\"\"\"---"))
    return text.translate({ord(c): signs.get(c) or (folded(c) if len(folded(c)) == 1 else c) for c in set(text)})


def finder(wanted):
    """A pattern for flat text. Between words is any space, inside them can be marks where they may be divided."""
    return re.compile(r"\s+".join("\xad?".join(map(re.escape, word)) for word in flat(wanted).split()))


def size_text(size):
    return f"{size / 1024:.0f} KB" if size < 1 << 20 else f"{size / (1 << 20):.1f} MB".replace(".", QLocale().decimalPoint())


def stars(rating):
    """Dots mean "not rated yet"; five empty stars would look like a rating of zero."""
    return "★" * rating + "☆" * (5 - rating) if rating else "• • • • •"


def status_text(book):
    """For screen readers, which cannot see the progress bar."""
    name = tr(STATUS_NAMES[book["status"]])
    return f"{name} {max(1, int(book['progress'] * 100))} %" if book["progress"] else name


def draw_progress(painter, track, book, back, color):
    painter.fillRect(track, back)
    painter.fillRect(QRect(track.left(), track.top(), max(4, round(track.width() * book["progress"])), track.height()),
                     QColor(color))


def star_buttons(rate):
    buttons = [QToolButton(objectName="star", accessibleName=tr("Hodnocení {} z 5").format(number)) for number in range(1, 6)]
    for number, button in enumerate(buttons, 1):
        button.setFixedWidth(36)
        button.clicked.connect(lambda _=False, n=number: rate(n))
    return buttons


def show_stars(buttons, rating, palette=colors):
    for number, button in enumerate(buttons, 1):
        button.setText("•" if not rating else "★" if number <= rating else "☆")
        button.setStyleSheet("" if rating else f"color: {palette['muted']};")
        button.setAccessibleDescription(tr("Nyní {} z 5").format(rating) if rating else tr("Zatím bez hodnocení"))


def label(text="", muted=False):
    """Labels guess rich text by default; text from books must never be treated as HTML."""
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    if muted:
        widget.setObjectName("muted")
    return widget


class Heading(QLabel):
    """The title of a book. Only rich text can bring the lines closer, so the title is escaped."""

    def __init__(self, title):
        super().__init__(objectName="heading", textFormat=Qt.TextFormat.RichText, wordWrap=True)
        self.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setText(title)

    def heightForWidth(self, width):
        return super().heightForWidth(width) + 5  # the closer lines would cut off the bottom of p and y, centred ones too

    def setText(self, title):
        super().setText(f'<p style="line-height:87%">{html.escape(title)}</p>')  # 1.3 of the font size, Literata has 1.5


def explain(error):
    """What happened and what to do about it. Takes an exception or the "Type: text" stored with a file."""
    text = error if isinstance(error, str) else f"{type(error).__name__}: {error}"
    kind, _, detail = text.partition(": ")
    if kind == "ValueError":  # our own, already readable
        text, colon, rest = detail.partition(": ")
        text = tr(text) + colon + rest
        return text[:1].upper() + text[1:] + "."
    known = {"PermissionError": tr("Soubor používá jiný program, nebo k němu nemáte přístup. Zavřete ho tam a zkuste to znovu."),
             "FileNotFoundError": tr("Soubor nebo složka teď nejsou dostupné. Zkontrolujte, jestli je disk připojený."),
             "OSError": tr("Disk neodpovídá nebo je plný. Zkontrolujte připojení a volné místo."),
             "OperationalError": tr("Katalog se teď nepodařilo otevřít nebo uložit. Zkuste to za chvíli znovu.")}
    return known.get(kind, tr("Soubor je poškozený nebo neúplný. Zkuste ho stáhnout znovu.")) + "\n\n" + tr("Podrobnosti: {}").format(text)


def run(dialog):
    """Show a dialog and free it afterwards; its parent would keep it until the end."""
    result = dialog.exec()
    dialog.deleteLater()
    return result


def message(parent, title, text, buttons=QMessageBox.StandardButton.Ok, icon=QMessageBox.Icon.Information,
            default=QMessageBox.StandardButton.NoButton):
    box = QMessageBox(icon, title, text, buttons, parent)
    box.setDefaultButton(default)
    box.setTextFormat(Qt.TextFormat.PlainText)
    return run(box)


UNSUPPORTED = {  # what catalog.open_book().unsupported() found
    "fixed": QT_TR_NOOP("Kniha má pevné rozvržení stránek. Čtečka ukáže jen text a obrázky pod sebou."),
    "math": QT_TR_NOOP("V knize jsou vzorce, které čtečka neumí. Třeba zlomek ½ se ukáže jako 12."),
    "right": QT_TR_NOOP("Kniha se čte zprava doleva. Stránky a šipky tu ale jdou zleva doprava.")}


def ask_where(parent, title, found):
    """Where to open a book the reader cannot show properly: "here", "elsewhere", or None for not at all."""
    dialog, sign, chosen = QDialog(parent), QLabel(), []
    dialog.setWindowTitle(title)
    dialog.setFixedWidth(480)
    sign.setPixmap(dialog.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxWarning).pixmap(32))
    heading = label(tr("Čtečka knihu neukáže správně"))
    heading.setObjectName("group")
    dialog.setAccessibleDescription("\n".join([heading.text(), *(tr(UNSUPPORTED[name]) for name in found)]))
    text = QVBoxLayout()
    text.setSpacing(10)
    for widget in (heading, *(label(tr(UNSUPPORTED[name])) for name in found)):
        text.addWidget(widget)
    buttons = QHBoxLayout()
    buttons.setSpacing(8)
    for name, answer in ((tr("Otevřít v jiném programu"), "elsewhere"), (tr("Číst tady"), "here"), (tr("Zrušit"), None)):
        button = QPushButton(name, objectName="primary" if answer == "elsewhere" else "", default=answer == "elsewhere")
        button.clicked.connect(lambda _=False, answer=answer: (chosen.append(answer), dialog.accept()))
        buttons.addWidget(button)
    buttons.addStretch()
    text.addSpacing(24 - text.spacing())  # as above the buttons of the settings
    text.addLayout(buttons)
    layout = QHBoxLayout(dialog)
    layout.setContentsMargins(EDGE, EDGE, EDGE, EDGE)
    layout.setSpacing(16)
    layout.addWidget(sign, 0, Qt.AlignmentFlag.AlignTop)
    layout.addLayout(text, 1)
    run(dialog)
    return chosen[0] if chosen else None


# ── Book list ─────────────────────────────────────────────────────────────

class Books(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def show(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return tr(COLUMNS[section][0])
        if role == Qt.ItemDataRole.TextAlignmentRole and orientation == Qt.Orientation.Horizontal:
            side = Qt.AlignmentFlag.AlignRight if COLUMNS[section][1] in NUMERIC else Qt.AlignmentFlag.AlignLeft
            return side | Qt.AlignmentFlag.AlignVCenter

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        book = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return [book["title"] + (" " + tr("(chybí)") if book["missing"] else ""), book["author"] or "", str(book["year"] or ""),
                    ", ".join(book["formats"]).upper(), tr(STATUS_NAMES[book["status"]]) if book["status"] != "unread" else "",
                    book["category"].replace(os.sep, " / "),
                    size_text(book["size"]), stars(book["rating"])][index.column()]
        if role == Qt.ItemDataRole.TextAlignmentRole and COLUMNS[index.column()][1] in NUMERIC:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if role == Qt.ItemDataRole.ForegroundRole and COLUMNS[index.column()][1] == "rating":
            return QColor(colors["star" if book["rating"] else "muted"])
        if role == Qt.ItemDataRole.AccessibleTextRole and index.column() == 0:  # stands for the whole card
            return ", ".join([book["title"], book["author"] or tr("neznámý autor"), *book["formats"],
                              tr("soubor chybí") if book["missing"] else status_text(book),
                              tr("hodnocení {} z 5").format(book["rating"]) if book["rating"] else tr("bez hodnocení")])


def scaled_cover(book, size):
    pixmap = QPixmap(book["cover"])
    return None if pixmap.isNull() else pixmap.scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation)


def cover_pixmap(book, size):
    if not book["cover"]:
        return None
    key = f"{book['cover_key']}-{size.width()}"
    pixmap = QPixmap()
    if not QPixmapCache.find(key, pixmap):
        if not (pixmap := scaled_cover(book, size)):
            return None
        QPixmapCache.insert(key, pixmap)
    return pixmap


def card_cover(book, size):
    """The whole cover in front of its own blurred enlargement, which fills what the cover leaves free."""
    key, result = f"{book['cover_key']}-card", QPixmap()
    if not book["cover"] or QPixmapCache.find(key, result):
        return result if book["cover"] else None
    if not (cover := scaled_cover(book, size)):
        return None
    smooth = Qt.TransformationMode.SmoothTransformation
    back = cover.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, smooth)
    back = back.copy(QRect(QPoint((back.width() - size.width()) // 2, (back.height() - size.height()) // 2), size))
    for part in (4, 16, 8, 4, 2, 1):  # shrinking and enlarging in steps is a cheap blur
        back = back.scaled(size / part, Qt.AspectRatioMode.IgnoreAspectRatio, smooth)
    result = QPixmap(size)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    top = QPainterPath()  # rounded like the card, but only at the top
    top.addRoundedRect(QRectF(0, 0, size.width(), size.height() + 20), 9, 9)
    painter.setClipPath(top)
    painter.drawPixmap(0, 0, back)
    painter.fillRect(result.rect(), QColor(0, 0, 0, 50))  # keeps the edge of the cover visible
    painter.drawPixmap((size.width() - cover.width()) // 2, (size.height() - cover.height()) // 2, cover)
    painter.end()
    QPixmapCache.insert(key, result)
    return result


class CardDelegate(QStyledItemDelegate):
    CARD = QSize(174, 346)
    GAP = 16
    text_color = None

    def sizeHint(self, option, index):
        return self.CARD + QSize(self.GAP, self.GAP)

    def paint(self, painter, option, index):
        book = index.model().rows[index.row()]
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRect(QPoint(0, 0), self.CARD)
        card.moveCenter(option.rect.center() + QPoint(self.GAP // 2 - 2, 0))  # the free space is on the left, as wide as a gap
        selected = option.state & QStyle.StateFlag.State_Selected
        focused = option.state & QStyle.StateFlag.State_HasFocus
        hover = option.state & QStyle.StateFlag.State_MouseOver
        painter.setPen(QColor(colors["accent" if focused or hover or selected else "border"]))
        painter.setBrush(QColor(colors["selected" if selected else "card"]))
        painter.drawRoundedRect(card, 10, 10)

        area = QRect(card.left() + 1, card.top() + 1, card.width() - 2, 226)
        if book["missing"]:
            painter.setOpacity(0.4)
        if pixmap := card_cover(book, area.size()):
            painter.drawPixmap(area.topLeft(), pixmap)
        else:
            painter.fillRect(area.adjusted(0, 8, 0, 0), QColor(colors["blank"]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors["blank"]))
            painter.drawRoundedRect(area, 9, 9)
            painter.setPen(QColor("white"))
            letter = QFont(SERIF[0])
            letter.setPixelSize(48)
            letter.setWeight(QFont.Weight.Bold)
            painter.setFont(letter)
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, book["title"][:1].upper())
        painter.setOpacity(1)

        if book["missing"]:
            self.badge(painter, area.right() - 5, area.bottom() - 24, tr("Soubor chybí"), "#991b1b", "#ffffff")
        elif book["status"] != "unread":
            self.badge(painter, area.right() - 5, area.bottom() - 24, tr(STATUS_NAMES[book["status"]]), colors["primary"], "#ffffff")
        if book["progress"] and not book["missing"]:
            draw_progress(painter, QRect(area.left(), area.bottom() - 3, area.width(), 4), book, QColor(0, 0, 0, 170), DARK["accent"])

        text = QRect(card.left() + 10, area.bottom() + 8, card.width() - 20, 36)
        color = QColor(self.text_color or colors["text"])
        title_font, small_font = QFont("Segoe UI"), QFont("Segoe UI")
        title_font.setPixelSize(13)
        title_font.setWeight(QFont.Weight.DemiBold)
        small_font.setPixelSize(12)
        self.two_lines(painter, text, title_font, color, book["title"])
        faded = QColor(color)
        faded.setAlpha(190)
        painter.setFont(small_font)
        painter.setPen(faded)
        metrics = QFontMetrics(small_font)
        line = QRect(text.left(), text.bottom() + 4, text.width(), 17)
        painter.drawText(line, Qt.AlignmentFlag.AlignLeft,
                         metrics.elidedText(book["author"] or tr("Neznámý autor"), Qt.TextElideMode.ElideRight, line.width()))
        line.translate(0, 19)
        painter.drawText(line, Qt.AlignmentFlag.AlignLeft, str(book["year"] or ""))
        if book["rating"]:
            painter.setPen(QColor(colors["star"]))
        painter.drawText(line, Qt.AlignmentFlag.AlignRight, stars(book["rating"]))
        x = text.left()
        for fmt in book["formats"]:
            width = self.badge_width(fmt.upper())
            self.badge(painter, x + width, line.bottom() + 5, fmt.upper(), *BADGES.get(fmt, KINDLE_BADGE))
            x += width + 4
        painter.restore()

    @staticmethod
    def two_lines(painter, rect, font, color, text):
        metrics = QFontMetrics(font)
        first, words = "", text.split()
        while words and metrics.horizontalAdvance(f"{first} {words[0]}".strip()) <= rect.width():
            first = f"{first} {words.pop(0)}".strip()
        if not first:
            first, words = metrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width()), []
        rest = metrics.elidedText(" ".join(words), Qt.TextElideMode.ElideRight, rect.width())
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(rect, Qt.AlignmentFlag.AlignLeft, f"{first}\n{rest}")

    @staticmethod
    def badge_font():
        font = QFont("Segoe UI")
        font.setPixelSize(11)
        font.setBold(True)
        return font

    def badge_width(self, text):
        return QFontMetrics(self.badge_font()).horizontalAdvance(text) + 12

    def badge(self, painter, right, top, text, background, foreground):
        width = self.badge_width(text)
        rect = QRect(right - width, top, width, 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(QColor(foreground))
        painter.setFont(self.badge_font())
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


class RowDelegate(QStyledItemDelegate):
    """The list: a small cover next to the title, a progress bar under the status."""
    COVER = QSize(36, 48)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.column() == 0:
            book = index.model().rows[index.row()]
            pixmap = cover_pixmap(book, self.COVER)
            if not pixmap:
                pixmap = QPixmap(self.COVER)
                pixmap.fill(QColor(colors["blank"]))
            option.font.setWeight(QFont.Weight.DemiBold)
            option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
            option.icon = QIcon(pixmap)
            option.decorationSize = self.COVER + QSize(10, 0)  # some room before the title

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        book = index.model().rows[index.row()]
        if COLUMNS[index.column()][0] == "Stav" and book["progress"]:
            area = option.rect
            draw_progress(painter, QRect(area.left() + 13, area.center().y() + 13, area.width() - 30, 4), book,
                          QColor(colors["border"]), colors["accent"])


class CountDelegate(QStyledItemDelegate):
    """Turns "Name  (12)" into a name and a right-aligned number; a long name is shortened, never the number."""

    def paint(self, painter, option, index):
        self.initStyleOption(option, index)
        name, _, count = option.text.rpartition("  (")
        count, metrics, style = count.rstrip(")"), option.fontMetrics, option.widget.style()
        room = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, option, option.widget).adjusted(0, 0, -6, 0)
        room.setRight(option.rect.right() - 8)
        option.text = metrics.elidedText(name, Qt.TextElideMode.ElideRight, room.width() - metrics.horizontalAdvance(count) - 10)
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        painter.setFont(option.font)
        painter.setPen(QColor(colors["accent" if option.state & QStyle.StateFlag.State_Selected else "muted"]))
        painter.drawText(room, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, count)


class Table(QTableView):
    ROW = 60

    def resizeEvent(self, event):
        # The title needs the room more than what the toolbar and the category tree show as well.
        for name, width in (("Velikost", 1110), ("Kategorie", 1025)):
            self.setColumnHidden([c[0] for c in COLUMNS].index(name), self.viewport().width() < width)
        super().resizeEvent(event)


class RightMenu(QMenu):
    """A menu of a button at the right edge. It opens to the left, so that it stays inside the window."""
    def showEvent(self, event):
        super().showEvent(event)
        button = self.parentWidget()
        left = button.mapToGlobal(QPoint(button.width() - self.width(), 0)).x()
        self.move(max(left, button.screen().availableGeometry().left()), self.y())


def animations_enabled():
    """The "Show animations in Windows" setting."""
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(on.value)


class Grid(QListView):
    LINE = 40  # pixels; Windows scrolls three lines per notch

    def __init__(self):
        super().__init__(objectName="grid")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.cards = CardDelegate(self)
        self.setItemDelegate(self.cards)
        self.picture = QPixmap()
        self.scaled = QPixmap()
        self.glide = QPropertyAnimation(self.verticalScrollBar(), b"value", self, duration=180)
        self.glide.setEasingCurve(QEasingCurve.Type.OutCubic)

    def updateGeometries(self):
        super().updateGeometries()
        self.verticalScrollBar().setSingleStep(self.LINE)  # Qt would use the height of a whole card

    def wheelEvent(self, event):
        """A third of a card per notch, and gliding there, so that the eye can follow."""
        turn, bar = event.angleDelta().y(), self.verticalScrollBar()
        if not turn or not animations_enabled():
            super().wheelEvent(event)
            return
        gliding = self.glide.state() == QPropertyAnimation.State.Running
        notch = min(QApplication.wheelScrollLines() * self.LINE, bar.pageStep())
        target = (self.glide.endValue() if gliding else bar.value()) - round(turn / 120 * notch)
        self.glide.stop()
        self.glide.setStartValue(bar.value())
        self.glide.setEndValue(max(bar.minimum(), min(bar.maximum(), target)))
        self.glide.start()
        event.accept()

    def customize(self, picture, background, text):
        self.picture = QPixmap(picture) if picture else QPixmap()
        self.scaled = QPixmap()
        self.cards.text_color = text
        color = QColor(background or "")
        self.setStyleSheet(f"QListView#grid {{ background: {color.name()}; }}" if color.isValid() else "")
        self.viewport().update()

    def paintEvent(self, event):
        if not self.picture.isNull():
            size = self.viewport().size()
            if self.scaled.isNull() or self.scaled.size() != size:
                big = self.picture.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                          Qt.TransformationMode.SmoothTransformation)
                self.scaled = big.copy(QRect(QPoint((big.width() - size.width()) // 2,
                                                    (big.height() - size.height()) // 2), size))
            painter = QPainter(self.viewport())
            painter.drawPixmap(0, 0, self.scaled)
            painter.end()
        super().paintEvent(event)

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        if not self.picture.isNull():
            self.viewport().update()  # the picture stays still while the cards move


# ── Reader ────────────────────────────────────────────────────────────────

class Page(QTextBrowser):
    """Shows book text. Images come from the open book only, never from disk or the network."""
    zoomed = Signal(int)
    leafed = Signal(int)  # the user wants the next or the previous page
    moved = Signal()  # another page is shown
    paged = False  # whole pages instead of scrolling
    pages = None  # (top, bottom) of each in the document, once they are counted
    marks = ()  # where in the text each page begins
    index = mark = 0  # the shown page and the place in the text that must stay on it
    PAGE_MARGIN = 20  # pixels above and under a page
    book = None
    chapter = 0
    turned = 0  # touchpads send many small steps
    touched, swiped = 0, False  # when the last of them came, and whether they have turned a page
    LINE = 68  # letters; longer lines make the eye lose its place
    letters = LINE
    arrows = ()  # the buttons that lie over the left and the right margin
    BIG_PICTURE = 100  # pixels; smaller ones are symbols and initials that belong into the line
    HEADING = 1.3  # line spacing of big text
    AFTER_CAPTION = 28  # pixels, against 12 between paragraphs
    SPACING, SPACINGS = 1.5, (1.3, 1.5, 1.75, 2.0, 2.25, 2.5)
    size_, spacing = 18, SPACING  # height of the text in pixels and of its lines in multiples of it
    publisher = False  # every paragraph can have a font of its own
    captions = headings = ()  # cursors in the captions under pictures and in the big text of headings
    alignment = None  # of the usual text: "left", "justify", or as the book has it
    look = colors
    credits = ()  # (cursor, width of the picture, its limit) of the short lines at the left edge of a picture

    def __init__(self, **options):
        super().__init__(**options)
        self.later = QTimer(self, singleShot=True, interval=150)  # the window is still changing its size
        self.later.timeout.connect(self.settle)
        self.verticalScrollBar().rangeChanged.connect(lambda: self.pages and self.show_page(self.index, self.mark))
        self.verticalScrollBar().valueChanged.connect(self.keep_page)

    def settle(self):
        with waiting(self.document().characterCount()):
            self.pages or self.scroll_to(self.mark)

    def showEvent(self, event):
        place = self.verticalScrollBar().value()
        super().showEvent(event)
        self.verticalScrollBar().setValue(place)  # Qt goes to the cursor, which stands at the foot of a cover

    def resizeEvent(self, event):
        self.pages = None
        if self.paged and self.isVisible():
            self.later.start()
        self.fit()  # first, because Qt breaks the lines for the width it finds here
        super().resizeEvent(event)
        right = self.width() - self.verticalScrollBar().sizeHint().width()
        for button, x in zip(self.arrows, (2, right - 42)):
            button.setGeometry(x, (self.height() - 96) // 2, 40, 96)

    def column(self):
        """Width of the text in pixels, when the window has room for it."""
        sample = "Příliš žluťoučký kůň úpěl ďábelské ódy a nikdo z nás nevěděl proč."
        return QFontMetricsF(self.font()).horizontalAdvance(sample) / len(sample) * self.letters

    def fit(self):
        """Keep the text in a column in the middle, however wide the window is."""
        room = self.width() - self.verticalScrollBar().sizeHint().width()
        side = max(0, int((room - self.column()) / 2 - self.document().documentMargin()))
        edge = self.PAGE_MARGIN if self.paged else 0
        if self.viewportMargins() != QMargins(side, edge, side, edge):
            self.setViewportMargins(side, edge, side, edge)
        room -= 2 * (side + self.document().documentMargin())
        for cursor, width, limit in self.credits:
            edge = max(0, int((room - min(width, limit.value(room))) / 2))
            if cursor.blockFormat().leftMargin() != edge:
                # Qt lays out a long text bit by bit and a change before the end would leave the rest of it out for good.
                self.document().documentLayout().documentSize()
                look = QTextBlockFormat()
                look.setLeftMargin(edge)
                cursor.mergeBlockFormat(look)

    def fit_pictures(self):
        """A picture taller than a page gets as small as the page, with room for its caption."""
        document, layout = self.document(), self.document().documentLayout()
        room, most = self.viewport().width() - 2 * document.documentMargin(), {}
        if self.pictures is None:
            self.pictures, block = [], document.begin()
            while block.isValid():
                parts = block.begin() if "\ufffc" in block.text() else None
                while parts and not parts.atEnd():
                    look = parts.fragment().charFormat()
                    image = document.resource(QTextDocument.ResourceType.ImageResource.value, QUrl(look.toImageFormat().name())) \
                        if look.isImageFormat() else None
                    cursor = QTextCursor(document)
                    cursor.setPosition(parts.fragment().position())
                    if isinstance(image, QImage) and image.width() and not cursor.currentTable():
                        cursor.setPosition(cursor.position() + 1, QTextCursor.MoveMode.KeepAnchor)
                        self.pictures.append((cursor, image.width(), image.height(), look.toImageFormat()))
                    parts += 1
                block = block.next()
        captions = {cursor.blockNumber() for cursor in self.captions}
        changes = QTextCursor(document)
        layout.documentSize()  # as in fit
        changes.beginEditBlock()
        for cursor, width, height, look in self.pictures:
            under = 5 * self.size_ if cursor.blockNumber() + 1 in captions else 0
            widest = (self.viewport().height() - under - self.size_) * width / height
            limit = look.maximumWidth()
            if min(look.width() or width, limit.value(room)) > widest:
                limit = QTextLength(QTextLength.Type.FixedLength, max(1, int(widest)))
            most[cursor.blockNumber()] = limit
            shown = cursor.charFormat().toImageFormat()
            if shown.maximumWidth() != limit:
                shown.setMaximumWidth(limit)
                cursor.setCharFormat(shown)
        changes.endEditBlock()
        self.credits = [(cursor, width, most.get(cursor.blockNumber() - 1, limit)) for cursor, width, limit in self.credits]
        self.fit()

    def paginate(self):
        """Cut the text into pages between lines. A heading stays with its text, a picture with its caption, a small box
        whole, and no page begins or ends with a single line of a paragraph."""
        self.fit_pictures()
        document, layout, height = self.document(), self.document().documentLayout(), self.viewport().height()
        layout.documentSize()  # Qt lays out a long text bit by bit
        captions = {cursor.blockNumber() for cursor in self.captions}
        joined = {cursor.blockNumber() for cursor in self.headings} | {number - 1 for number in captions}
        solid = set()  # tops of pictures
        found, block = [], document.begin()  # (top, bottom, whether the next one belongs to it, position in the text)
        while block.isValid():
            lines, count = block.layout(), block.layout().lineCount()
            if block.text().strip() or block.blockFormat().hasProperty(QTextFormat.Property.BlockTrailingHorizontalRulerWidth.value):
                y = layout.blockBoundingRect(block).top() - lines.boundingRect().top()
                keep = block.blockNumber() in joined or block.blockFormat().headingLevel()
                for i in range(count):
                    line = lines.lineAt(i)
                    if line.height() < 1:
                        continue  # a picture too thin to be seen
                    if "\ufffc" in block.text()[line.textStart():line.textStart() + line.textLength()]:
                        solid.add(y + line.y())
                    found.append((y + line.y(), y + line.y() + line.height(), bool(keep or count > 1 and i in (0, count - 2)),
                                  block.position() + line.textStart()))
            block = block.next()
        frames, whole, places = document.rootFrame().childFrames(), [], [line[3] for line in found]
        for frame in frames:
            frames.extend(frame.childFrames())
            inside = range(bisect.bisect_left(places, frame.firstPosition()), bisect.bisect_right(places, frame.lastPosition()))
            if not isinstance(frame, QTextTable) or not inside:  # pictures are frames too
                continue
            space = frame.cellAt(0, 0).format().toTableCellFormat()  # frameBoundingRect is wrong by it
            upper, lower = min(inside, key=lambda i: found[i][0]), max(inside, key=lambda i: found[i][1])
            found[upper] = found[upper][0] - space.topPadding() - space.topBorder(), *found[upper][1:]
            found[lower] = found[lower][0], found[lower][1] + space.bottomPadding() + space.bottomBorder(), *found[lower][2:]
            if found[lower][1] - found[upper][0] < height / 2:
                whole.append((found[upper][0], found[lower][1], False, frame.firstPosition()))
        rows = []  # what lies side by side is one row: [top, bottom, keep, its lines]
        for top, bottom, keep, position in sorted(found + whole):
            if rows and top < rows[-1][1] - min(bottom - top, rows[-1][1] - rows[-1][0]) / 2:  # lines close together overlap a little
                rows[-1] = [rows[-1][0], max(bottom, rows[-1][1]), keep, rows[-1][3]]
                rows[-1][3].append((top, bottom, position))
            else:
                rows.append([top, bottom, keep, [(top, bottom, position)]])

        def cut(i):
            """Between a row and the one above it."""
            return rows[i][0] if not i or rows[i][0] in solid or rows[i - 1][1] < rows[i][0] else (rows[i - 1][1] + rows[i][0]) / 2
        pages, first, self.marks = [], 0, []
        while first < len(rows):
            top, bottom, keep, lines = rows[first]
            start = cut(first)
            self.marks.append(next((position for y, _, position in lines if y >= top), lines[-1][2]))
            if bottom - start > height + 1:  # a long table; what did not fit whole comes again on the next page
                pages.append((start, start + height))
                rest = min((y for y, end, _ in lines if end > start + height and y > start + 1), default=start + height)
                rows[first] = [min(rest, start + height), bottom, keep, lines]
                if first:
                    rows[first - 1][1] = min(rows[first - 1][1], rows[first][0])
                continue
            after = first + 1
            while after < len(rows) and rows[after][1] - start <= height:
                after += 1
            turn = after
            while after < len(rows) and turn - 1 > first and rows[turn - 1][2]:
                turn -= 1
            if turn - 1 == first and rows[first][2]:
                turn = after  # all of it belongs together, so cut where the page ends
            pages.append((start, min(rows[turn - 1][1], cut(turn)) if turn < len(rows) else rows[turn - 1][1]))
            first = turn
        following = [top for top, _ in pages[1:]] + [math.inf]
        self.pages = [(int(top), int(after) if bottom <= after < bottom + 1 else math.ceil(bottom))  # not a pixel of the next one
                      for (top, bottom), after in zip(pages, following)] or [(0, height)]
        self.marks = self.marks or [0]

    def show_page(self, index, mark=None):
        self.index = min(max(index, 0), len(self.pages) - 1)
        self.mark = self.marks[self.index] if mark is None else mark
        bar, pages, self.pages = self.verticalScrollBar(), self.pages, None  # the bar must not call this again
        bar.setMaximum(pages[-1][0])  # the last page needs not be full
        bar.setValue(pages[self.index][0])
        self.pages = pages
        self.viewport().update()
        self.moved.emit()

    def show_place(self, y, mark=None):
        """The page with this height in the document."""
        index = max(0, bisect.bisect_right(self.pages, (y, math.inf)) - 1)
        self.show_page(index + (y >= self.pages[index][1]), mark)

    def keep_page(self, y):
        """Qt moved the text itself, after a link chosen by Tab or a selection pulled over the edge."""
        if self.pages and y != self.pages[self.index][0]:
            down = y > self.pages[self.index][0]
            self.show_place(y + self.viewport().height() - 1 if down else y)

    def show_anchor(self, name):
        if self.paged:
            self.paginate()
            pages, self.pages = self.pages, None
            self.verticalScrollBar().setMaximum(pages[-1][0])
        self.scrollToAnchor(name)
        if self.paged:
            self.pages = pages
            self.show_place(self.verticalScrollBar().value() + self.size_ // 2)

    def leaf(self, step):
        """Turn a page. False when there is none in this part of the book."""
        if not self.pages:
            self.scroll_to(self.mark)
        if not 0 <= self.index + step < len(self.pages):
            return False
        self.show_page(self.index + step)
        return True

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.pages:  # the beginning of the next page
            top, bottom = self.pages[self.index]
            QPainter(self.viewport()).fillRect(self.viewport().rect().adjusted(0, bottom - top, 0, 0), QColor(self.look["page"]))

    def keyPressEvent(self, event):
        key, back = event.key(), event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        if not self.paged or event.modifiers() & ~Qt.KeyboardModifier.ShiftModifier & ~Qt.KeyboardModifier.KeypadModifier:
            super().keyPressEvent(event)
        elif key in (Qt.Key.Key_PageDown, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_Up, Qt.Key.Key_Space):
            self.leafed.emit(-1 if key in (Qt.Key.Key_PageUp, Qt.Key.Key_Up) or key == Qt.Key.Key_Space and back else 1)
        elif key in (Qt.Key.Key_Home, Qt.Key.Key_End) and self.pages:
            self.show_page(0 if key == Qt.Key.Key_Home else len(self.pages) - 1)
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if not self.pages or event.position().y() < self.pages[self.index][1] - self.pages[self.index][0]:
            super().mousePressEvent(event)  # else on a link of the next page, which is not seen

    def top(self):
        """The position in the text where the shown part begins."""
        return self.marks[self.index] if self.pages else self.cursorForPosition(QPoint(0, 0)).position()

    def scroll_to(self, position, above=0):
        """Show the line with this position at the top, or so many pixels under it, or the page with it."""
        bar, cursor = self.verticalScrollBar(), QTextCursor(self.document())
        cursor.setPosition(min(position, self.document().characterCount() - 1))
        if self.paged:
            if not self.pages:
                self.paginate()
            self.show_place(bar.value() + self.cursorRect(cursor).center().y(), position)
            return
        block, layout = cursor.block(), self.document().documentLayout()
        y = layout.blockBoundingRect(block).top()  # first, because this makes Qt lay the block out
        line = block.layout().lineForTextPosition(cursor.positionInBlock())  # the cursor itself stands at the foot of a picture
        y = int(y + (line.y() if line.isValid() else 0)) - above
        if y > bar.maximum():  # Qt lays out a long text bit by bit and the bar still ends where it got
            bar.setMaximum(int(layout.documentSize().height()) - self.viewport().height())
        bar.setValue(y)

    def wheelEvent(self, event):
        zoom = event.modifiers() == Qt.KeyboardModifier.ControlModifier
        if not zoom and not self.paged:
            super().wheelEvent(event)
            return
        delta, now = event.angleDelta().y(), time.monotonic()
        if not zoom and abs(delta) < 120:  # a touchpad: one swipe turns one page, however long it runs on
            resting, self.touched = now - self.touched < 0.2, now
            if not resting:
                self.turned, self.swiped = 0, False
            elif self.swiped:
                return
        self.turned += delta
        if steps := int(self.turned / 120):
            self.turned -= steps * 120
            self.swiped = True
            self.zoomed.emit(steps) if zoom else self.leafed.emit(-1 if steps > 0 else 1)

    def loadResource(self, kind, url):
        if self.book and kind == QTextDocument.ResourceType.ImageResource.value:
            try:
                data = self.book.resource(self.chapter, url.toString(QUrl.ComponentFormattingOption.FullyEncoded))
            except Exception:
                data = None
            return catalog.read_picture(data) if data else QImage()
        return b""

    def typeset(self, text, normalize, styled):
        self.captions, self.headings, self.credits, self.pages, self.pictures = [], [], [], None, None
        self.setHtml(text)
        changes = QTextCursor(self.document())
        changes.beginEditBlock()  # all at once, or Qt would lay out the whole text after each of them
        self.settle_sizes(styled)
        if "<img" in text.lower():
            self.place_pictures()
            self.find_captions()
        self.find_headings(marked=not normalize)
        self.indent_lists()
        self.rule_tables()
        if self.alignment:
            self.align()
        self.space_lines()
        changes.endEditBlock()
        self.fit()  # the credits need to know the width

    def settle_sizes(self, styled):
        """Qt lets its own size of a heading win over the one in pixels, unless it is taken away. In a text styled by
        the book pixels win everywhere, elsewhere <font> and <small> in a heading keep their size."""
        document, found = self.document(), []
        steps, pixels = QTextFormat.Property.FontSizeAdjustment.value, QTextFormat.Property.FontPixelSize.value
        block = document.begin()
        while block.isValid():
            parts = block.begin()
            while not parts.atEnd():
                look = parts.fragment().charFormat()
                if look.hasProperty(steps) and look.hasProperty(pixels) and (
                        styled or look.intProperty(steps) == 4 - (block.blockFormat().headingLevel() or 9)):
                    look.clearProperty(steps)
                    found.append((parts.fragment().position(), parts.fragment().length(), look))
                parts += 1
            block = block.next()
        for first, count, look in found:
            cursor = QTextCursor(document)
            cursor.setPosition(first)
            cursor.setPosition(first + count, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(look)

    def indent_lists(self):
        """All as much as the widest number needs, so that none sticks out of the column."""
        letters, widest = QFontMetricsF(self.font()), catalog.QUOTE * self.size_
        block = self.document().begin()
        while block.isValid():
            if (items := block.textList()) and items.format().style().value <= QTextListFormat.Style.ListDecimal.value:
                widest = max(widest, letters.horizontalAdvance(items.itemText(block)) + 0.5 * self.size_)
            block = block.next()
        self.document().setIndentWidth(widest)

    def rule_tables(self):
        """A line under the head and thin ones between the rows. A box from catalog.styled is a table with one cell."""
        solid = QTextFrameFormat.BorderStyle.BorderStyle_Solid
        frames = self.document().rootFrame().childFrames()
        for table in frames:
            frames.extend(table.childFrames())
            if not isinstance(table, QTextTable):
                continue
            rows, columns, look = table.rows(), table.columns(), table.format()
            box = rows == columns == 1 and look.border() > 0
            empty = table.firstPosition() == table.lastPosition()
            beside = look.position() != QTextFrameFormat.Position.InFlow and rows == columns == 1  # text flows around it
            look.setCellSpacing(0)
            look.setBorder(0)
            if not box and not beside:
                look.setTopMargin(0.8 * self.size_)
                look.setBottomMargin(0.8 * self.size_)
            table.setFormat(look)
            cells = [cell for row in range(rows) for column in range(columns)
                     if (cell := table.cellAt(row, column)).row() == row and cell.column() == column]
            head = look.headerRowCount() or int(rows > 1 and all(
                cell.format().fontWeight() > 500 for cell in cells if not cell.row()))
            for cell in cells:
                space, last = cell.format().toTableCellFormat(), cell.row() + cell.rowSpan()
                space.setBorder(int(box and not empty))
                space.setBorderBrush(QColor(self.look["border"]))
                space.setBorderStyle(solid)
                space.setPadding(0 if empty or beside and not box else (catalog.BOX if box else 0.6) * self.size_)
                if not box and not beside:
                    space.setTopPadding(0.3 * self.size_)
                    space.setBottomPadding(0.3 * self.size_)
                    if last < rows:
                        space.setBottomBorder(1)
                        space.setBottomBorderBrush(QColor(self.look["muted" if last == head else "border"]))
                cell.setFormat(space)
                self.settle_cell(cell, box)
            if not box:
                self.share_columns(table, cells)

    def share_columns(self, table, cells):
        """Every column gets room for its longest word and the ones with more text more of the rest. Qt breaks words
        in one column while there is space in the next one."""
        look, least, most = table.format(), [0] * table.columns(), [0] * table.columns()
        given = QTextLength.Type.VariableLength
        if table.columns() < 2 or any(width.type() != given for width in look.columnWidthConstraints()):
            return
        for cell in cells:
            block, end = cell.firstCursorPosition().block(), cell.lastCursorPosition().position()
            while cell.columnSpan() == 1 and block.isValid() and block.position() <= end:
                if "\ufffc" in block.text():
                    return  # pictures or tables, Qt knows their size
                if words := block.text().split():
                    letters = QFontMetricsF(block.begin().fragment().charFormat().font())
                    column = cell.column()
                    longest = max(map(len, words))
                    least[column] = max(least[column], *(letters.horizontalAdvance(w) for w in words if len(w) >= longest - 1))
                    most[column] = max(most[column], letters.horizontalAdvance(block.text()))
                block = block.next()
        space, room = 1.3 * self.size_, self.column()  # the padding and a bit more for rounding
        least, most = [width + space for width in least], [min(width + space, room) for width in most]
        if sum(most) <= room:
            return  # everything fits on one line
        limit = room
        while sum(min(low, limit) for low in least) > room and limit > 1:  # one long word must not break all the others
            limit -= 4
        least = [min(low, limit) for low in least]
        rest = max(0, room - sum(least)) / max(1, sum(most) - sum(least))
        widths = [low + rest * (high - low) for low, high in zip(least, most)]
        percent = QTextLength.Type.PercentageLength
        look.setWidth(QTextLength(percent, 100))
        look.setColumnWidthConstraints([QTextLength(percent, 100 * width / sum(widths)) for width in widths])
        table.setFormat(look)

    def settle_cell(self, cell, box):
        """The cell has space of its own, and in a narrow column justified text would have holes."""
        block, last = cell.firstCursorPosition().block(), cell.lastCursorPosition().block()
        first, end = block.position(), last.position()
        while block.isValid() and block.position() <= end:
            look, plain = QTextBlockFormat(), block.blockFormat()
            if block.position() == first and plain.topMargin():
                look.setTopMargin(0)
            if block.position() == end and plain.bottomMargin():
                look.setBottomMargin(0)
            if not box and plain.alignment() & Qt.AlignmentFlag.AlignJustify:
                look.setAlignment(Qt.AlignmentFlag.AlignLeft)
            if look.propertyCount():
                QTextCursor(block).mergeBlockFormat(look)
            block = block.next()

    def align(self):
        """The usual text as the user wants it. What stands in the middle or on the right stays there."""
        side = Qt.AlignmentFlag.AlignJustify if self.alignment == "justify" else Qt.AlignmentFlag.AlignLeft
        look, others = QTextBlockFormat(), {cursor.blockNumber() for cursor in (*self.captions, *self.headings)}
        look.setAlignment(side)
        block = self.document().begin()
        while block.isValid():
            shape, cursor = block.blockFormat(), QTextCursor(block)
            if not (shape.alignment() & (side | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignHCenter) or shape.headingLevel()
                    or shape.nonBreakableLines() or block.blockNumber() in others or cursor.currentTable()):
                cursor.mergeBlockFormat(look)
            block = block.next()

    def space_lines(self):
        # A distance and not a proportion, which would also stretch the space around pictures.
        # Counted from the size of the text, because fonts differ in how much space they add themselves.
        def space(cursor, font, height=self.spacing * self.size_):
            spacing = QTextBlockFormat()
            spacing.setLineHeight(height - QFontMetricsF(font).height(),
                                  QTextBlockFormat.LineHeightTypes.LineDistanceHeight.value)
            cursor.mergeBlockFormat(spacing)

        self.pages = None
        document, base = self.document(), self.font()
        cursor = QTextCursor(document)
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        space(cursor, base)
        if self.publisher:  # every paragraph can have a font of its own
            block, runs = document.begin(), []  # neighbours with the same font go together, one by one would be slow
            while block.isValid():
                parts = block.begin()
                families = None if parts.atEnd() else parts.fragment().charFormat().fontFamilies()
                if not runs or runs[-1][0] != families:
                    runs.append([families, block.position(), 0])
                runs[-1][2] = block.position()
                block = block.next()
            for families, first, last in runs:
                if families:
                    font = QFont(base)
                    font.setFamilies(families)
                    run = QTextCursor(document)
                    run.setPosition(first)
                    run.setPosition(last, QTextCursor.MoveMode.KeepAnchor)
                    space(run, font)
        closer = self.SPACINGS[max(0, self.SPACINGS.index(self.spacing) - 1)]
        for caption in self.captions:  # small print, a step closer than the text
            font = caption.charFormat().font()
            space(caption, font, closer * QFontInfo(font).pixelSize())
        for heading in self.headings:
            font = heading.charFormat().font()
            space(heading, font, self.HEADING * QFontInfo(font).pixelSize())
        cursor.endEditBlock()

    def heading_margins(self, level):
        """Above and below, in pixels: a heading belongs to the text under it."""
        return (round(1.8 * self.size_), round(0.8 * self.size_)) if level < 3 else (round(1.4 * self.size_), round(0.6 * self.size_))

    def find_headings(self, marked):
        """Paragraphs with mostly big text; many books do not mark their headings in any other way. Or just the marked ones.
        Justified, they would have holes between the words."""
        document, sizes = self.document(), {}
        block, above = document.begin(), True  # above: whether a heading or nothing is over the block
        while block.isValid():
            level = block.blockFormat().headingLevel()
            if level and above and block.blockFormat().topMargin() == self.heading_margins(level)[0]:  # not from the book
                closer = QTextBlockFormat()
                closer.setTopMargin(0)
                QTextCursor(block).mergeBlockFormat(closer)
            above = bool(level)
            if marked and not level:
                block = block.next()
                continue
            parts, letters, big = block.begin(), 0, None  # big: letters and end of the longest piece
            while not parts.atEnd():
                part = parts.fragment()
                style, length = part.charFormat(), len(part.text().strip())
                key = (style.fontPointSize(), style.property(QTextFormat.Property.FontPixelSize.value),
                       style.property(QTextFormat.Property.FontSizeAdjustment.value))
                if key not in sizes:
                    sizes[key] = QFontInfo(style.font()).pixelSize()
                if sizes[key] >= 1.15 * self.size_ and not style.isImageFormat():
                    letters += length
                    if not big or length > big[0]:
                        big = length, part.position() + part.length()
                parts += 1
            if big and letters * 2 > len(block.text().strip()):  # a big initial does not make a heading
                cursor = QTextCursor(document)
                cursor.setPosition(big[1])  # behind the last letter, to have its font
                if block.blockFormat().alignment() & Qt.AlignmentFlag.AlignJustify:
                    left = QTextBlockFormat()
                    left.setAlignment(Qt.AlignmentFlag.AlignLeft)
                    cursor.mergeBlockFormat(left)
                self.headings.append(cursor)
            block = block.next()

    def place_pictures(self):
        """Centre pictures that stand alone, or they would move with the edge of the column when it gets wider.
        A big one inside a paragraph gets a line of its own; many books glue the caption to its side.
        A picture is enlarged only when the book gives it a width, see width_limit.
        Qt narrows a wide picture but keeps the height that the book gives it, so forget that height."""
        document, found = self.document(), []
        block = document.begin()
        while block.isValid():
            parts, alone = block.begin(), not block.text().replace("\ufffc", "").strip()
            while not parts.atEnd():
                part = parts.fragment()
                if part.charFormat().isImageFormat():
                    found.append((part.position(), part.position() + part.length(), part.charFormat().toImageFormat(), alone))
                parts += 1
            block = block.next()
        for first, last, picture, alone in reversed(found):  # from the end, so that the positions stay true
            image = document.resource(QTextDocument.ResourceType.ImageResource.value, QUrl(picture.name()))
            width, height = (image.width(), image.height()) if isinstance(image, QImage) else (0, 0)
            sizes = QTextFormat.Property.ImageWidth.value, QTextFormat.Property.ImageHeight.value
            shares = [size for size in sizes if picture.doubleProperty(size) < 0]  # Qt cannot read percents, load takes care of the width
            for size in shares:
                picture.clearProperty(size)
            given = picture.width() or (picture.height() * width / height if height else 0)
            exact = is_exact(picture.maximumWidth())
            if width and (given or exact):
                # Old MOBI files know only pixels and their page is some 500 to 600 wide, so that much is the whole column.
                wanted = 10000 if exact or given > width and given >= 500 else given  # Qt narrows it to the largest allowed width
                width, height = wanted, height * wanted / width
                picture.setWidth(wanted)
                picture.clearProperty(QTextFormat.Property.ImageHeight.value)
            elif not width and picture.width() and not picture.height():
                picture.setHeight(16)  # the file is missing and Qt would make the place for it endlessly high
            if given or exact or shares:
                cursor = QTextCursor(document)
                cursor.setPosition(first)
                cursor.setPosition(last, QTextCursor.MoveMode.KeepAnchor)
                cursor.setCharFormat(picture)
            if alone:
                middle = QTextBlockFormat()
                middle.setAlignment(Qt.AlignmentFlag.AlignHCenter)
                middle.setTextIndent(0)
                middle.setLeftMargin(0)  # else a picture as wide as the column would stick out of it
                middle.setRightMargin(0)
                block = document.findBlock(first)
                QTextCursor(block).mergeBlockFormat(middle)
                before, after = block.text()[:first - block.position()], block.text()[last - block.position():]
                # Hard spaces at the ends of its line would push it off the middle.
                for blank, start in ((re.match(r"[ \xa0]+(?=\u2028|$)", after), last), (re.search(r"(?<![^\u2028])[ \xa0]+$", before), block.position())):
                    if blank:
                        cursor = QTextCursor(document)
                        cursor.setPosition(start + blank.start())
                        cursor.setPosition(start + blank.end(), QTextCursor.MoveMode.KeepAnchor)
                        cursor.removeSelectedText()
            elif min(width, height) * min(1, picture.maximumWidth().value(self.column()) / max(1, width)) >= self.BIG_PICTURE:
                self.own_line(first, last)

    def find_captions(self):
        """One or two paragraphs of small print right under a picture. More of them are not a caption but small text.
        The first of two is short: the source of the picture, set at its left edge. The caption is in the middle."""
        def in_cell(block):
            table = QTextCursor(block).currentTable()
            return table and table.rows() * table.columns() > 1

        def small(block):
            if in_cell(block):
                return False
            parts, found = block.begin(), False
            while not parts.atEnd():
                part = parts.fragment()
                if part.text().strip(" \xa0\u2028\ufffc"):
                    found = True
                    if QFontInfo(part.charFormat().font()).pixelSize() >= self.size_:
                        return False
                parts += 1
            return found and "\ufffc" not in block.text()

        block = self.document().begin()
        while block.isValid():
            picture, block = block, block.next()
            if "\ufffc" not in picture.text() or picture.text().replace("\ufffc", "").strip() or in_cell(picture):
                continue
            lines = []
            while block.isValid() and len(lines) < 3 and small(block):
                lines.append(block)
                block = block.next()
            if not 0 < len(lines) < 3:
                continue
            above = QTextBlockFormat()
            above.setTopMargin(20)
            above.setBottomMargin(6)
            above.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            QTextCursor(picture).mergeBlockFormat(above)
            for line in lines:
                credit = len(lines) == 2 and not QTextCursor(line).currentTable() and line == lines[0] and len(line.text()) < 60
                look = QTextBlockFormat()
                look.setTopMargin(0)
                look.setBottomMargin(self.AFTER_CAPTION if line == lines[-1] else 4)
                look.setTextIndent(0)
                look.setAlignment(Qt.AlignmentFlag.AlignLeft if credit or len(line.text()) > 150 else Qt.AlignmentFlag.AlignHCenter)
                cursor = QTextCursor(line)
                cursor.mergeBlockFormat(look)
                if not self.publisher:
                    cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
                    sans = QTextCharFormat()
                    sans.setFontFamilies([SANS[0]])
                    cursor.mergeCharFormat(sans)
                cursor.setPosition(line.position() + 1)  # behind the first letter, to have its font
                self.captions.append(cursor)
                if credit:
                    shape = picture.begin().fragment().charFormat().toImageFormat()
                    image = self.document().resource(QTextDocument.ResourceType.ImageResource.value, QUrl(shape.name()))
                    self.credits.append((cursor, shape.width() or (image.width() if isinstance(image, QImage) else 0), shape.maximumWidth()))

    def own_line(self, first, last):
        """Split the paragraph around the picture between the two positions."""
        document = self.document()
        block = document.findBlock(first)
        before, after = block.text()[:first - block.position()], block.text()[last - block.position():]
        plain, left = block.blockFormat(), Qt.AlignmentFlag.AlignLeft
        cursor = QTextCursor(document)
        if after.strip():
            cursor.setPosition(last)
            for _ in range(len(after) - len(after.lstrip())):  # spaces and line breaks
                cursor.deleteChar()
            caption = QTextBlockFormat(plain)
            if len(after) < 300:  # a caption, not the text of the book
                caption.setTopMargin(0)
                caption.setBottomMargin(self.AFTER_CAPTION)
                caption.setTextIndent(0)
                if plain.alignment() & Qt.AlignmentFlag.AlignJustify:
                    caption.setAlignment(left)
            cursor.insertBlock(caption)
            self.set_caption(cursor.block(), plain)
        cursor.setPosition(first)
        if before.strip():
            for _ in range(len(before) - len(before.rstrip())):
                cursor.deletePreviousChar()
            cursor.insertBlock(plain)
        line = QTextBlockFormat(plain)
        line.setTextIndent(0)
        if after.strip():
            line.setBottomMargin(6)
        if plain.alignment() & Qt.AlignmentFlag.AlignJustify:
            line.setAlignment(left)
        cursor.setBlockFormat(line)

    def set_caption(self, block, plain):
        """Small print at the start of the block is a caption; what follows it in the usual size is not."""
        parts, end = block.begin(), 0
        while not parts.atEnd():
            part = parts.fragment()
            if part.text().strip():
                if QFontInfo(part.charFormat().font()).pixelSize() >= self.size_:
                    break
                end = part.position() + len(part.text().rstrip())
            parts += 1
        if not end:
            return
        cursor = QTextCursor(self.document())
        cursor.setPosition(end)
        rest = block.text()[end - block.position():]
        for _ in range(len(rest) - len(rest.lstrip())):
            cursor.deleteChar()
        if rest.strip():
            cursor.insertBlock(plain)
        for number, character in enumerate(block.text()):
            if character == "\u2028":  # line breaks come in the usual size and would push the lines apart
                cursor.setPosition(block.position() + number)
                style = cursor.charFormat()
                cursor.movePosition(QTextCursor.MoveOperation.NextCharacter, QTextCursor.MoveMode.KeepAnchor)
                cursor.setCharFormat(style)
        cursor.setPosition(block.position())
        look = QTextBlockFormat()
        look.setTopMargin(0)
        look.setBottomMargin(self.AFTER_CAPTION)
        look.setTextIndent(0)
        if plain.alignment() & Qt.AlignmentFlag.AlignJustify:
            look.setAlignment(Qt.AlignmentFlag.AlignLeft)
        cursor.mergeBlockFormat(look)
        cursor.setPosition(block.position() + 1)  # behind the first letter, to have its font
        self.captions.append(cursor)


def without_colors(text, fonts=True):
    """Drop colours, and fonts too, set by the book; black text would vanish in the dark theme."""
    declared = r"""(?i)(?<![\w-])(?:background-|border-(?:(?:top|right|bottom|left)-)?)?color\s*:[^;"'<>]*;?|(?<![\w-])background\s*:[^;"'<>]*;?|\b(?:bg)?color\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)"""
    # A renamed property is ignored, which is safer than cutting out font names with quotes in them.
    fonts = fonts and r"(?i)\bfont-family(?=\s*:)|(?<=\s)face(?=\s*=)"
    text = re.sub(r"<[^<>]+>", lambda tag: re.sub(declared, "", tag[0]), text)
    return re.sub(r"<[^<>]+>", lambda tag: re.sub(fonts, "x-font", tag[0]), text) if fonts else text


def known_selector(selector):
    """A selector from a book, or None. One that Qt does not know would make it drop the rest of the sheet."""
    selector = re.sub(r"(?i)(?<![\w.#-])(?:html|body)(?![\w-])", ".x-body", selector.strip())
    selector = re.sub(r"\.x-body[\s>]+(?=\.x-body)", "", selector)
    return selector if re.fullmatch(r"[\w\s.,#>*-]+", selector) else None


def width_limit(declarations, em, column, box=False):
    """(share of the column, css) for the width that a book sets, or None. em and column are in pixels.
    Qt knows only max-width in a style sheet, so a mark in the number says that the book gave a width, which also
    enlarges a small picture: a thousandth of a percent, or an odd number of pixels. A box never enlarges."""
    found, exact = [], 0
    for most, number, unit in re.findall(r"(?i)(?:^|[;\s])(max-)?width\s*:\s*(\d*\.?\d+)(%|px|r?em|pt)", declarations):
        exact = exact or int(not most)
        if unit == "%":
            found.append((float(number) / 100, float(number), "%"))
        else:
            pixels = float(number) * {"px": 1, "pt": 4 / 3}.get(unit.lower(), em)
            found.append((pixels / column, pixels, "px"))
    if re.search(r"(?i)(?:^|[;\s])width\s*:\s*auto", declarations):
        found.append((1, 100, "%"))  # takes back a width from a more general rule
    elif not exact and min(found, default=(1,))[0] >= 1:
        return None  # max-width: 100% holds for every picture
    if not found:
        return None
    share, number, unit = min(found)
    exact = 0 if box else exact
    return share, f"{number:.2f}{exact}%" if unit == "%" else f"{round(number / 2) * 2 + exact}px"


def is_exact(limit):
    """Whether width_limit marked this QTextLength as a width."""
    percent = limit.type() == QTextLength.Type.PercentageLength
    return round(limit.rawValue() * 1000) % 10 == 1 if percent else round(limit.rawValue()) % 2 == 1


class FontDelegate(QStyledItemDelegate):
    """Fonts shown in their own shape, but in the size of the other menus; Qt makes them half as big again."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.row():  # the first one is not a font
            option.font.setFamily(index.data())

    def sizeHint(self, option, index):
        # Separators too: with rows of two heights the last one is often cut, and the list hops to show it under the mouse.
        # The width does not matter, the list is as wide as its box. Qt would load every font to find it, for seconds.
        return QSize(0, 26)

    def paint(self, painter, option, index):
        if index.data(Qt.ItemDataRole.AccessibleDescriptionRole) == "separator":
            middle = option.rect.center().y()
            painter.fillRect(option.rect.left() + 4, middle, option.rect.width() - 8, 1,
                             QColor(self.parent().window().look["border"]))
        else:
            super().paint(painter, option, index)


class Strip(QWidget):
    """The progress strip from the covers, filling up."""
    def __init__(self, start, palette):
        super().__init__()
        self.palette_ = palette
        self.setFixedHeight(4)
        self.part = 1.0
        if animations_enabled():
            self.part = start
            self.motion = QVariantAnimation(self, startValue=float(start), endValue=1.0, duration=900)
            self.motion.setEasingCurve(QEasingCurve.Type.OutQuart)
            self.motion.valueChanged.connect(self.move_to)
            QTimer.singleShot(250, self, self.motion.start)

    def move_to(self, part):
        self.part = part
        self.update()

    def paintEvent(self, event):
        draw_progress(QPainter(self), self.rect(), {"progress": self.part}, QColor(self.palette_["border"]), self.palette_["accent"])


class Title(QLabel):
    """One line that gets shorter with the window."""
    def paintEvent(self, event):
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        QPainter(self).drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, text)


class FontList(QComboBox):
    """Our fonts, and those of the system from the moment somebody wants to choose: to find them takes a second."""
    full = False

    def __init__(self, **options):
        super().__init__(**options)
        self.setItemDelegate(FontDelegate(self))
        self.addItem(tr("Písmo vydavatele"), PUBLISHER)
        self.insertSeparator(1)
        for family in (*SERIF, *SANS):
            self.addItem(family, family)
        self.insertSeparator(self.count())
        self.ours = self.count()

    def choose(self, family):
        with QSignalBlocker(self):
            if self.findData(family) < 0 and not self.full:
                self.addItem(family, family)
            self.setCurrentIndex(self.findData(family))

    def fill(self):
        if self.full:
            return
        self.full, chosen = True, self.currentData()
        with QSignalBlocker(self):
            while self.count() > self.ours:
                self.removeItem(self.ours)
            for family in QFontDatabase.families(QFontDatabase.WritingSystem.Latin):
                if family not in (*SERIF, *SANS) and not family.startswith("@") and QFontDatabase.isSmoothlyScalable(family):
                    self.addItem(family, family)
        self.choose(chosen)

    def showPopup(self):
        self.fill()
        super().showPopup()

    def focusInEvent(self, event):
        self.fill()  # the arrow keys change the font without opening the list
        super().focusInEvent(event)


class Reader(QDialog):
    SIZE, SMALLEST, LARGEST = 18, 12, 40  # text height in pixels
    WIDTHS = range(48, 101, 4)  # letters in a line
    MOST = 500  # found places in the list
    look = colors  # the colours of this window

    def __init__(self, parent, title, book, settings, file_id=None, place=None, entry=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle(title)
        self.resize(860, 900)
        load_fonts()
        self.book, self.settings, self.file_id = book, settings, file_id
        self.entry = dict(entry) if entry else None  # the book in the catalog
        self.end = None  # the closing page, once the book is finished
        self.reading = reading = QFrame(objectName="reading")  # its shortcuts sleep while the closing page is shown
        self.loaded = {}  # font file in the book: (number, family)
        self.place = place  # where to continue; cleared once the page is there
        self.page = Page(accessibleName=title)
        self.page.book = book
        self.page.zoomed.connect(self.zoom)
        self.page.leafed.connect(self.step)
        self.page.moved.connect(self.show_position)
        self.page.setOpenLinks(False)
        self.page.setFrameShape(QTextBrowser.Shape.NoFrame)
        self.page.document().setDocumentMargin(48)
        self.page.anchorClicked.connect(self.follow)
        self.back = icon_button("left", tr("Předchozí část"), "flat")
        self.forward = icon_button("right", tr("Další část"), "flat")
        for button, keys, step in ((self.back, "Ctrl+Left", -1), (self.forward, "Ctrl+Right", 1)):
            button.setParent(self.page)
            button.clicked.connect(lambda _=False, step=step: self.step(step))
            QShortcut(QKeySequence(keys), reading, lambda step=step: self.go(self.page.chapter + step))
        self.page.arrows = self.back, self.forward
        for keys, step in (("Left", -1), ("Right", 1)):  # only in the text: sliders and the contents need these keys
            QShortcut(QKeySequence(keys), self.page, lambda step=step: self.step(step),
                      context=Qt.ShortcutContext.WidgetShortcut)
        for keys, step in (("Ctrl+-", -1), ("Ctrl++", 1), ("Ctrl+=", 1)):
            QShortcut(QKeySequence(keys), reading, lambda step=step: self.zoom(step))
        QShortcut(QKeySequence("Ctrl+0"), reading, lambda: self.change_text(reader_size=self.SIZE))
        self.entries, self.sizes = book.contents(), book.sizes()
        self.build_contents()
        self.show_contents = icon_button("list", tr("Obsah"), "flat", checkable=True)
        self.show_contents.toggled.connect(self.open_contents)
        self.show_contents.setVisible(len(self.entries) > 1)
        self.build_finder()
        self.show_finder = icon_button("search", tr("Hledat v knize"), "flat", checkable=True)
        self.show_finder.toggled.connect(self.open_finder)
        QShortcut(QKeySequence("Ctrl+F"), reading, self.start_search)
        for keys, step in (("F3", 1), ("Shift+F3", -1)):
            QShortcut(QKeySequence(keys), reading, lambda step=step: self.next_hit(step))
        self.show_panel = QPushButton("Aa", objectName="flat", checkable=True, autoDefault=False,
                                      accessibleName=tr("Nastavení čtení"), toolTip=tr("Nastavení čtení"))
        self.show_panel.setStyleSheet("font-size: 15px; font-weight: 600; min-height: 20px;")
        self.show_panel.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.show_panel.toggled.connect(self.open_panel)
        name = Title(title)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        left = QHBoxLayout()
        left.addWidget(self.show_contents)
        left.addWidget(self.show_panel)
        left.addWidget(self.show_finder)
        left.addStretch()
        self.top = top = QGridLayout()
        top.setContentsMargins(8, 8, 8, 8)
        top.addLayout(left, 0, 0)
        top.addWidget(name, 0, 1)
        top.setColumnStretch(1, 1)
        for column in (0, 2):  # as much on the right as on the left, so that the title is in the middle
            top.setColumnMinimumWidth(column, 132)
        self.position = label(muted=True)
        self.position.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.done_reading = QPushButton(tr("Dočteno"), objectName="primary", autoDefault=False)
        self.done_reading.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.done_reading.clicked.connect(self.finish)
        bottom = QGridLayout()
        bottom.setContentsMargins(16, 4, 16, 8)
        bottom.setRowMinimumHeight(0, 30)  # the same with and without the button
        bottom.addWidget(self.position, 0, 0, 1, 3)
        bottom.addWidget(self.done_reading, 0, 2)
        bottom.setColumnStretch(0, 1)
        self.split = split = QSplitter()
        for part in (self.side, self.search, self.page):
            split.addWidget(part)
        split.setStretchFactor(2, 1)
        split.setSizes([280, 280, 580])
        layout = QVBoxLayout(reading)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(top)
        layout.addWidget(split, 1)
        layout.addLayout(bottom)
        self.build_panel()
        self.pages = QStackedLayout(self)
        self.pages.addWidget(reading)
        self.recolor(load=False)
        self.show_text()
        self.go(place[0] if place and place[0] < len(book.chapters) else 0)
        self.place = place
        self.saver = QTimer(self, singleShot=True, interval=2000)  # a power cut must not cost the reader the place
        self.saver.timeout.connect(self.remember)
        self.page.verticalScrollBar().valueChanged.connect(lambda: self.saver.start())
        self.finished.connect(self.leave)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self, self.continue_reading)  # the text has its final width only now

    def continue_reading(self):
        if self.place:
            self.page.scroll_to(min(self.place[1], self.page.document().characterCount() - 1))
            self.place = None
        elif self.page.paged:
            self.page.scroll_to(self.page.mark)

    def finish(self):
        if self.save(status="read"):
            self.show_panel.setChecked(False)
            self.show_end()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.show_panel.isChecked():
            self.show_panel.setChecked(False)  # Escape leaves the panel first, then the book
        elif event.key() == Qt.Key.Key_Escape and self.side.isAncestorOf(self.focusWidget()):
            self.show_contents.setChecked(False)
        elif event.key() == Qt.Key.Key_Escape and self.show_finder.isChecked():
            self.show_finder.setChecked(False)
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place_panel()

    def save(self, **values):
        try:
            self.settings.update(self.entry["id"], **values)
        except Exception as error:
            message(self, tr("Změnu se nepodařilo uložit"), explain(error), icon=QMessageBox.Icon.Warning)
            return False
        return True

    def show_end(self):
        self.end = QFrame(objectName="end")
        cover, picture = QLabel(), cover_pixmap(self.entry, QSize(200, 300))
        strip = Strip(self.entry["progress"] or 0, self.look)  # from where this sitting began
        if picture:
            cover.setPixmap(picture)
            strip.setFixedWidth(picture.width())
        strip.setVisible(bool(picture))
        title, author = Heading(self.entry["title"]), label(self.entry["author"] or tr("Neznámý autor"), muted=True)
        note = label(tr("Označeno jako přečtené. Přečtených knih v katalogu: {}").format(self.settings.count_read()), muted=True)
        self.stars, stars = star_buttons(self.rate), QHBoxLayout()
        show_stars(self.stars, self.entry["rating"], self.look)
        stars.setSpacing(0)
        back, close = QPushButton(tr("Ještě nedočteno"), autoDefault=False), QPushButton(tr("Zavřít knihu"), objectName="primary")
        back.clicked.connect(self.reopen)
        close.clicked.connect(self.accept)
        close.setDefault(True)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for row, widgets in ((stars, self.stars), (buttons, (back, close))):
            row.addStretch()
            for widget in widgets:
                row.addWidget(widget)
            row.addStretch()
        column = QVBoxLayout(self.end)
        column.setContentsMargins(24, 24, 24, 24)
        column.setSpacing(0)
        column.addStretch()
        for item, space in ((cover, 0), (strip, 24), (title, 2), (author, 20), (label(tr("Jak se vám líbila?")), 2),
                            (stars, 20), (note, 16), (buttons, 0)):
            if isinstance(item, QHBoxLayout):
                column.addLayout(item)
            elif item in (cover, strip):
                column.addWidget(item, 0, Qt.AlignmentFlag.AlignHCenter)
            else:
                item.setAlignment(Qt.AlignmentFlag.AlignCenter)
                column.addWidget(item)
            column.addSpacing(space)
        column.addStretch()
        self.pages.addWidget(self.end)
        self.pages.setCurrentWidget(self.end)
        close.setFocus()

    def rate(self, number):
        rating = 0 if number == self.entry["rating"] else number
        if self.save(rating=rating):
            self.entry["rating"] = rating
            show_stars(self.stars, rating, self.look)

    def reopen(self):
        if self.save(status="reading"):
            self.pages.removeWidget(self.end)
            self.end.deleteLater()
            self.end = None
            self.page.setFocus()

    def remember(self):
        if self.end:
            self.settings.set_place(self.file_id, 0, 0)  # a finished book starts from the beginning next time
        elif self.file_id and not self.place:
            position = self.page.top()
            self.settings.set_place(self.file_id, self.page.chapter, position, self.progress(position))

    def progress(self, position):
        """How much of the book is above the top line, by the size of its parts."""
        chapter, bar = self.page.chapter, self.page.verticalScrollBar()
        if chapter == len(self.sizes) - 1 and bar.value() == bar.maximum():
            return 1.0
        part = position / max(1, self.page.document().characterCount())
        return (sum(self.sizes[:chapter]) + self.sizes[chapter] * part) / max(1, sum(self.sizes))

    def leave(self):
        self.saver.stop()
        self.seeker.stop()
        self.slow.stop()
        self.delay.stop()
        self.page.later.stop()
        QApplication.instance().removeEventFilter(self)
        try:
            self.remember()
        finally:
            self.book.close()
            # Books carry cut down fonts under common names; the next book must not get this one's.
            for number, _ in self.loaded.values():
                if number >= 0:
                    QFontDatabase.removeApplicationFont(number)

    def build_contents(self):
        """The book, a filter and the chapters, those of a part under it."""
        self.side = QFrame(objectName="contents")
        heading, self.close_contents = label(tr("Obsah")), icon_button("close", tr("Zavřít obsah"), "flat")
        heading.setObjectName("group")
        self.close_contents.clicked.connect(lambda: self.show_contents.setChecked(False))
        top = QHBoxLayout()
        top.addWidget(heading, 1)
        top.addWidget(self.close_contents)
        column = QVBoxLayout(self.side)
        column.setContentsMargins(12, 8, 8, 8)
        column.setSpacing(10)
        column.addLayout(top)
        if self.entry:
            row, names = QHBoxLayout(), QVBoxLayout()
            row.setSpacing(12)
            names.setSpacing(2)
            if picture := cover_pixmap(self.entry, QSize(44, 66)):
                cover = QLabel()
                cover.setPixmap(picture)
                row.addWidget(cover)
            title = label(self.entry["title"])
            title.setObjectName("strong")
            names.addStretch()
            names.addWidget(title)
            names.addWidget(label(self.entry["author"] or tr("Neznámý autor"), muted=True))
            names.addStretch()
            row.addLayout(names, 1)
            column.addLayout(row)
        self.wanted = QLineEdit(placeholderText=tr("Hledat v obsahu…"), accessibleName=tr("Hledat v obsahu"), clearButtonEnabled=True)
        self.wanted.textChanged.connect(self.filter_contents)
        column.addWidget(self.wanted)
        self.contents = QTreeWidget(objectName="contents", accessibleName=tr("Obsah"), headerHidden=True, indentation=16)
        self.contents.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items, above = [], []  # above: the open parts, each with its level
        for number, (name, _, _, level) in enumerate(self.entries):
            while above and above[-1][0] >= level:
                above.pop()
            item = QTreeWidgetItem(above[-1][1] if above else self.contents, [name])
            item.setToolTip(0, html.escape(name))  # long names are cut
            item.setData(0, Qt.ItemDataRole.UserRole, number)
            self.items.append(item)
            above.append((level, item))
        self.contents.setRootIsDecorated(any(item.childCount() for item in self.items))
        self.contents.expandAll()
        self.contents.itemActivated.connect(self.open_entry)
        self.contents.itemClicked.connect(self.open_entry)
        column.addWidget(self.contents, 1)
        self.side.hide()

    def open_contents(self, on):
        def show():
            self.side.setVisible(on)
            self.split.refresh()  # the text gets its new width now, not in the next event
        self.keep_line(show)
        if on:
            self.show_panel.setChecked(False)
            self.show_finder.setChecked(False)
            self.contents.setFocus()
            self.contents.scrollToItem(self.contents.currentItem())
        else:
            self.wanted.clear()
            self.page.setFocus()

    def filter_contents(self, text):
        """A part stays when something in it is found, and everything in a part that is found itself."""
        words = folded(text).split()

        def look(item, inside=False):
            found = inside or all(word in folded(item.text(0)) for word in words)
            below = [look(item.child(i), found) for i in range(item.childCount())]
            item.setHidden(not (found or any(below)))
            return found or any(below)
        for i in range(self.contents.topLevelItemCount()):
            look(self.contents.topLevelItem(i))
        if words:
            self.contents.expandAll()

    def open_entry(self, item):
        self.go(*self.entries[item.data(0, Qt.ItemDataRole.UserRole)][1:3])

    def build_finder(self):
        """A field and what was found in the text of the book, under the names of the chapters."""
        self.search, self.texts = QFrame(objectName="contents"), {}  # the plain text of the parts, kept for the next search
        self.hits, self.hit, self.pattern, self.simple = [], None, None, None
        heading, self.close_finder = label(tr("Hledat v knize")), icon_button("close", tr("Zavřít hledání"), "flat")
        heading.setObjectName("group")
        self.close_finder.clicked.connect(lambda: self.show_finder.setChecked(False))
        self.sought = QLineEdit(placeholderText=tr("Slovo nebo část věty…"), accessibleName=tr("Hledat v knize"), clearButtonEnabled=True)
        self.sought.returnPressed.connect(
            lambda: self.next_hit(-1 if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier else 1))
        self.count = label(muted=True)
        self.found = QTextBrowser(objectName="found", openLinks=False, accessibleName=tr("Nalezená místa"))
        self.found.setFrameShape(QTextBrowser.Shape.NoFrame)
        self.found.document().setDocumentMargin(0)
        self.found.anchorClicked.connect(self.open_hit)
        self.delay = QTimer(self, singleShot=True, interval=300)  # the user is still writing
        self.delay.timeout.connect(self.seek)
        self.sought.textChanged.connect(lambda: self.delay.start())
        self.seeker = QTimer(self, interval=0)
        self.seeker.timeout.connect(self.seek_on)
        top, row, column = QHBoxLayout(), QHBoxLayout(), QVBoxLayout(self.search)
        top.addWidget(heading, 1)
        top.addWidget(self.close_finder)
        row.addWidget(self.count, 1)
        for name, text, step in (("up", tr("Předchozí výskyt"), -1), ("down", tr("Další výskyt"), 1)):
            button = icon_button(name, text, "flat")
            button.clicked.connect(lambda _=False, step=step: self.next_hit(step))
            row.addWidget(button)
        column.setContentsMargins(12, 8, 8, 8)
        column.setSpacing(10)
        column.addLayout(top)
        column.addWidget(self.sought)
        column.addLayout(row)
        column.addWidget(self.found, 1)
        self.search.hide()

    def start_search(self):
        self.show_finder.setChecked(True)
        self.sought.setFocus()
        self.sought.selectAll()

    def open_finder(self, on):
        def show():
            self.search.setVisible(on)
            self.split.refresh()
        self.keep_line(show)
        if on:
            self.show_panel.setChecked(False)
            self.show_contents.setChecked(False)
            self.sought.setFocus()
        else:
            self.page.setFocus()
        self.mark_hits()

    def seek(self):
        """Start a search. It goes on part by part between other events, so that the window never stops."""
        self.delay.stop()
        wanted = self.sought.text().strip()
        self.hits, self.hit, self.pattern, self.seen = [], None, finder(wanted) if len(wanted) > 1 else None, 0
        self.start = self.reading_place()  # from here to the end of the book, then from its beginning
        self.shown = time.monotonic()
        self.seeker.start() if self.pattern else self.seeker.stop()
        self.list_hits()
        self.mark_hits()

    def seek_on(self):
        first_chapter, skipped = self.start
        chapter = (first_chapter + self.seen) % len(self.book.chapters)
        if chapter not in self.texts:
            try:
                text = catalog.plain_text(catalog.BLOCK.sub("\n", self.book.html(chapter, True))) or ""  # words of two blocks stay apart
            except Exception:  # a damaged part must not hide what is in the others
                text = ""
            self.texts[chapter] = text, flat(text)
        text, simple = self.texts[chapter]
        numbered = enumerate(self.pattern.finditer(simple))
        if self.seen == 0:
            numbered = itertools.islice(numbered, skipped, None)
        elif self.seen == len(self.book.chapters):  # the first section again, for what was above
            numbered = itertools.islice(numbered, skipped)
        found = []
        for number, match in itertools.islice(numbered, self.MOST - len(self.hits)):
            first, last = match.span()
            found.append((chapter, number, text[max(0, first - 60):first], text[first:last], text[last:last + 90]))
        at = bisect.bisect_left(self.hits, found[0]) if found else 0  # the list keeps the order of the book
        self.hits[at:at] = found
        if self.hit is not None and at <= self.hit:
            self.hit += len(found)
        self.seen += 1
        if self.seen > len(self.book.chapters) or len(self.hits) == self.MOST:
            self.seeker.stop()
        if not self.seeker.isActive() or time.monotonic() - self.shown > 0.3:
            self.list_hits()
            self.shown = time.monotonic()

    def list_hits(self):
        def cut(text, start):
            """Whole words from the end or the start of the text around a hit."""
            text = re.sub(r"\s+", " ", text)
            parts = text.partition(" ") if start else text.rpartition(" ")
            whole = parts[2] if start else parts[0]
            return html.escape(whole if len(text) > 50 and whole else text)
        lines, before = [], None
        for number, (chapter, match, left, words, right) in enumerate(self.hits):
            if chapter != before:
                before = chapter
                name = next((e[0] for e in self.entries if e[1] == chapter), None) or next(
                    (e[0] for e in reversed(self.entries) if e[1] < chapter), tr("Část {}").format(chapter + 1))
                lines.append(f'<p style="margin: 10px 0 4px 0; color: {self.look["muted"]}"><b>{html.escape(name)}</b></p>')
            paper = f'; background-color: {self.look["selected"]}' if number == self.hit else ""
            lines.append(f'<p style="margin: 0 0 8px 0{paper}"><a name="h{number}"></a><a href="{chapter}-{match}" style="color: {self.look["text"]}; '
                         f'text-decoration: none">{cut(left, True)}<b>{html.escape(words)}</b>{cut(right, False)}</a></p>')
        bar, count = self.found.verticalScrollBar(), len(self.hits)
        place = bar.value()
        self.found.setHtml("".join(lines))
        bar.setValue(place)
        self.count.setText(
            "" if not self.pattern else tr("Hledám…") if self.seeker.isActive() and not count
            else tr("{} z {}").format(self.hit + 1, count) if self.hit is not None
            else tr("Nejbližších {} výskytů").format(count) if count == self.MOST
            else tr("Výskytů: {}").format(count) if count else tr("Nic nenalezeno"))

    def next_hit(self, step):
        if self.delay.isActive():
            self.seek()
        elif not self.show_finder.isChecked():
            self.start_search()
        while self.seeker.isActive() and not self.hits:
            self.seek_on()
        if self.hits:
            here = self.hit
            if here is None:
                place = self.reading_place()
                here = next((i for i, hit in enumerate(self.hits) if hit[:2] >= place), 0) - (step > 0)
            self.show_hit((here + step) % len(self.hits))
            self.found.scrollToAnchor(f"h{self.hit}")

    def reading_place(self):
        """(section, number of the first match in it that is not above the shown text)"""
        top, (_, places, wide) = self.page.top(), self.matches()
        return self.page.chapter, bisect.bisect_left(places, top, key=lambda place: place[0] + bisect.bisect_left(wide, place[0]))

    def matches(self):
        """What was found in the shown section: (its flat text, [(start, end)], places of letters that take two in Qt)"""
        if self.simple is None:
            text = self.page.document().toRawText()
            self.simple = flat(text), [i for i, c in enumerate(text) if ord(c) > 0xFFFF]
        simple, wide = self.simple
        return simple, [match.span() for match in self.pattern.finditer(simple)] if self.pattern else [], wide

    def open_hit(self, url):
        """The link names the place in the book; its number in the list changes while the search goes on."""
        place = tuple(map(int, url.toString().split("-")))
        self.show_hit(next(i for i, hit in enumerate(self.hits) if hit[:2] == place))

    def show_hit(self, number):
        focus = self.focusWidget()
        self.hit = number
        chapter = self.hits[number][0]
        if chapter != self.page.chapter:
            self.go(chapter)
        self.list_hits()
        if (position := self.mark_hits()) is not None:
            self.page.scroll_to(position, self.page.height() // 3)
        if focus:
            focus.setFocus()

    def mark_hits(self):
        """Colour what was found in the shown part. Returns the position of the current hit."""
        marks, current = [], None
        if self.pattern and self.show_finder.isChecked():
            simple, places, wide = self.matches()
            chosen = None
            if places and self.hit is not None and self.hits[self.hit][0] == self.page.chapter:
                _, number, left, _, right = self.hits[self.hit]
                squeeze = lambda part: re.sub(r"[\s\ufffc\ufdd0\ufdd1]", "", flat(part))
                left, right = squeeze(left)[-20:], squeeze(right)[:20]
                # The page can lack hidden parts or have more; the words around tell which one it is.
                near = sorted(range(len(places)), key=lambda i: abs(i - number))[:200]
                chosen = min(near, key=lambda i: (
                    squeeze(simple[max(0, places[i][0] - 60):places[i][0]])[-20:] != left, squeeze(simple[places[i][1]:places[i][1] + 60])[:20] != right,
                    abs(i - number)))
            start = max(0, (self.reading_place()[1] if chosen is None else chosen) - 1000)  # more marks would be slow
            for i, (first, last) in enumerate(places[start:start + 2000], start):
                mark = QTextEdit.ExtraSelection()
                mark.cursor = QTextCursor(self.page.document())
                mark.cursor.setPosition(first + bisect.bisect_left(wide, first))
                mark.cursor.setPosition(last + bisect.bisect_left(wide, last), QTextCursor.MoveMode.KeepAnchor)
                mark.format.setBackground(QColor(self.look["accent" if i == chosen else "selected"]))
                if i == chosen:
                    mark.format.setForeground(QColor(self.look["page"]))
                    current = mark.cursor.selectionStart()
                marks.append(mark)
        self.page.setExtraSelections(marks)
        return current

    def zoom(self, steps):
        self.change_text(reader_size=min(max(self.page.size_ + 2 * steps, self.SMALLEST), self.LARGEST))

    def build_panel(self):
        """How the text looks. Lies over the page, so that opening it does not move the text."""
        self.page.ensurePolished()
        self.theme_font = self.page.font().family()
        sheet = QWidget(objectName="sheet")
        column = QVBoxLayout(sheet)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(8)
        heading = label(tr("Nastavení čtení"))
        heading.setObjectName("group")
        column.addWidget(heading)

        column.addSpacing(8)
        column.addWidget(label(tr("Barva stránky"), muted=True))
        self.swatches, row = {}, QHBoxLayout()
        row.setSpacing(6)
        for key, (name, palette) in PAGES.items():
            button = self.swatches[key] = QToolButton(objectName="swatch", checkable=True, text=tr(name))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIcon(self.swatch(palette))
            button.setIconSize(QSize(26, 26))
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda _=False, key=key: self.change_text(reader_page=key))
            row.addWidget(button)
        column.addLayout(row)

        self.sliders, self.sliding = {}, {}
        self.slow = QTimer(self, singleShot=True, interval=150)  # a long section takes a while, so wait for the mouse to rest
        self.slow.timeout.connect(self.settle)
        self.smaller, self.larger = QPushButton("A"), QPushButton("A")
        for button, name, keys, size, step in ((self.smaller, tr("Zmenšit písmo"), "Ctrl+-", 12, -1),
                                               (self.larger, tr("Zvětšit písmo"), "Ctrl++", 18, 1)):
            button.setAccessibleName(name)
            button.setToolTip(f"{name} ({keys})")
            button.setStyleSheet(f"font-size: {size}px; padding: 0;")
            button.setFixedSize(34, 30)
            button.clicked.connect(lambda _=False, step=step: self.zoom(step))
        for key, name, values, before, after in (
                ("reader_size", tr("Velikost písma"), range(self.SMALLEST, self.LARGEST + 1, 2), self.smaller, self.larger),
                ("reader_spacing", tr("Řádkování"), Page.SPACINGS, None, None),
                ("reader_width", tr("Šířka textu"), self.WIDTHS, None, None)):
            slider = QSlider(Qt.Orientation.Horizontal, maximum=len(values) - 1, pageStep=1, accessibleName=name)
            slider.valueChanged.connect(lambda at, key=key: self.slide(key, at))
            slider.sliderReleased.connect(self.settle)
            shown = label()
            shown.setWordWrap(False)
            self.sliders[key] = slider, values, shown
            title, row = QHBoxLayout(), QHBoxLayout()
            title.addWidget(label(name, muted=True), 1)
            title.addWidget(shown)
            for widget in filter(None, (before, slider, after)):
                row.addWidget(widget, widget is slider)
            column.addSpacing(8)
            column.addLayout(title)
            column.addLayout(row)

        column.addSpacing(8)
        column.addWidget(label(tr("Písmo"), muted=True))
        self.kinds, row = [], QHBoxLayout()
        row.setSpacing(0)
        for name, (family, *_), style in ((tr("Patkové"), SERIF, "left"), (tr("Bezpatkové"), SANS, "right")):
            button = QPushButton(name, objectName=style, checkable=True, toolTip=family)
            button.setStyleSheet(f'QPushButton {{ font-family: "{family}"; font-size: 14px; min-height: 20px; }}')
            button.clicked.connect(lambda _=False, family=family: self.change_text(reader_font=family))
            self.kinds.append(button)
            row.addWidget(button, 1)
        column.addLayout(row)
        self.fonts = FontList(accessibleName=tr("Písmo"))
        self.fonts.setStyleSheet("QComboBox { combobox-popup: 0; }")  # a scrolling list, not all fonts at once
        self.fonts.setMaxVisibleItems(15)
        self.fonts.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.fonts.currentIndexChanged.connect(lambda: self.change_text(reader_font=self.fonts.currentData()))
        column.addWidget(self.fonts)

        column.addSpacing(8)
        column.addWidget(label(tr("Zarovnání"), muted=True))
        self.sides, row = {}, QHBoxLayout()
        row.setSpacing(0)
        for side, name, hint, style in ((None, tr("Podle knihy"), tr("Zarovnání, jaké má kniha"), "left"),
                                        ("left", tr("Vlevo"), tr("Na levý prapor"), "middle"),
                                        ("justify", tr("Do bloku"), tr("Oba okraje rovné"), "right")):
            button = self.sides[side] = QPushButton(name, objectName=style, checkable=True, toolTip=hint)
            button.clicked.connect(lambda _=False, side=side: self.change_text(reader_align=side))
            row.addWidget(button, 1)
        column.addLayout(row)

        column.addSpacing(8)
        column.addWidget(label(tr("Pohyb v knize"), muted=True))
        self.ways, row = {}, QHBoxLayout()
        row.setSpacing(0)
        for paged, name, style in ((False, tr("Posouvat"), "left"), (True, tr("Listovat stránky"), "right")):
            button = self.ways[paged] = QPushButton(name, objectName=style, checkable=True)
            button.clicked.connect(lambda _=False, paged=paged: self.change_text(reader_paged=paged))
            row.addWidget(button, 1)
        column.addLayout(row)

        column.addSpacing(8)
        self.normalize = QCheckBox(tr("Normalizovat"))
        self.normalize.clicked.connect(lambda on: self.change_text(reader_normalize=on))
        column.addWidget(self.normalize)
        note = label(tr("Stejný vzhled pro všechny knihy. Bez něj se čtečka řídí styly knihy."), muted=True)
        self.normalize.setAccessibleDescription(note.text())
        column.addWidget(note)

        column.addSpacing(12)
        reset, close = QPushButton(tr("Výchozí nastavení"), objectName="link"), QPushButton(tr("Hotovo"), objectName="primary")
        reset.clicked.connect(lambda: self.change_text(reader_page=None, reader_size=self.SIZE, reader_spacing=Page.SPACING,
                                                       reader_width=Page.LINE, reader_font=None, reader_align=None, reader_paged=False,
                                                       reader_normalize=True))
        close.clicked.connect(lambda: self.show_panel.setChecked(False))
        row = QHBoxLayout()
        row.addWidget(reset)
        row.addStretch()
        row.addWidget(close)
        column.addLayout(row)
        for button in sheet.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.panel = QScrollArea(self.reading, objectName="panel", widgetResizable=True)  # scrolls in a low window
        self.panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.panel.setWidget(sheet)
        self.panel.hide()

    @staticmethod
    def swatch(palette):
        """A bit of the page with its text."""
        picture = QPixmap(52, 52)
        picture.setDevicePixelRatio(2)
        picture.fill(Qt.GlobalColor.transparent)
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(palette["blank"]))
        painter.setBrush(QColor(palette["page"]))
        painter.drawRoundedRect(QRectF(0.5, 0.5, 25, 25), 5, 5)
        painter.setPen(QColor(palette["text"]))
        painter.setFont(QFont(SERIF[0], 10))
        painter.drawText(QRectF(0, 0, 26, 26), Qt.AlignmentFlag.AlignCenter, "a")
        painter.end()
        return QIcon(picture)

    def eventFilter(self, thing, event):
        """Only while the settings are open: a click anywhere else in the window closes them. They hold at once."""
        if (event.type() == QEvent.Type.MouseButtonPress and thing.isWidgetType() and thing.window() is self
                and self.show_panel.isChecked() and not any(  # the button closes them itself
                    part.rect().contains(part.mapFromGlobal(event.globalPosition().toPoint())) for part in (self.panel, self.show_panel))):
            self.show_panel.setChecked(False)
        return super().eventFilter(thing, event)

    def open_panel(self, on):
        self.panel.setVisible(on)
        if on:
            QApplication.instance().installEventFilter(self)
        else:
            QApplication.instance().removeEventFilter(self)
        if on:
            self.show_contents.setChecked(False)  # they would lie over each other
            self.show_finder.setChecked(False)
            self.place_panel()
            self.panel.raise_()
            next(b for b in self.swatches.values() if b.isChecked()).setFocus()
        else:
            self.page.setFocus()

    def place_panel(self):
        top = self.top.sizeHint().height()
        height = self.panel.widget().sizeHint().height() + 2 * self.panel.frameWidth() + 10
        self.panel.setGeometry(8, top, 330, min(height, self.reading.height() - top - 8))

    def recolor(self, load=True):
        """The colours of the application, unless the reader has its own."""
        own = PAGES.get(self.settings.get("reader_page"))
        self.look = dict(own[1] if own else colors)
        sheet = STYLE % {**self.look, "assets": ASSETS} if own else ""
        if sheet != self.styleSheet():
            self.setStyleSheet(sheet)
        for button, name in ((self.show_contents, "list"), (self.close_contents, "close"), (self.show_finder, "search"),
                             (self.close_finder, "close"), (self.back, "left"), (self.forward, "right")):
            button.setIcon(icon(name, palette=self.look))
        for key, button in self.swatches.items():
            button.setChecked(PAGES[key][1] is own[1] if own else PAGES[key][1]["page"] == colors["page"])
        self.list_hits()
        if load:
            self.keep_line(self.load)  # links have their colour in the text

    def keep_line(self, action):
        """Do something that moves the text and come back to the same line."""
        bar = self.page.verticalScrollBar()
        top = self.page.mark if self.page.paged else self.page.cursorForPosition(QPoint(0, 0)).position() if bar.value() else 0
        action()
        if top or self.page.paged and self.isVisible():
            self.page.scroll_to(top)

    def slide(self, key, at):
        slider, values, shown = self.sliders[key]
        self.sliding = {key: values[at]}
        shown.setText(decimal(values[at]))
        self.slow.start() if slider.isSliderDown() else self.settle()

    def settle(self):
        self.slow.stop()
        values, self.sliding = self.sliding, {}
        if values:
            self.change_text(**values)

    def change_text(self, **values):
        def change():
            for key, value in values.items():
                self.settings.set(key, value)
            if "reader_page" in values:
                self.recolor(load=False)
            reload = values.keys() & {"reader_paged", "reader_font", "reader_page", "reader_align", "reader_normalize", "reader_size"} or (
                "reader_width" in values and not self.settings.get("reader_normalize", True))  # sizes and margins are in pixels
            if reload and self.page.pages:  # else Qt would lay out the old text once more; a scroll bar that goes and comes costs more
                self.page.typeset("", True, False)
            self.show_text()
            self.load() if reload else self.page.space_lines()
        with waiting(self.sizes[self.page.chapter]):
            self.keep_line(change)

    def show_text(self):
        self.page.size_ = size = self.settings.get("reader_size", self.SIZE)
        font = self.settings.get("reader_font")  # none: the one from the theme
        family = f'font-family: "{font}";' if font and font != PUBLISHER and not re.search(r"['\"\\{};]", font) else ""
        self.page.setStyleSheet(f"QTextBrowser {{ font-size: {size}px; {family} }}")
        self.page.letters = self.settings.get("reader_width", Page.LINE)
        self.page.paged = paged = self.settings.get("reader_paged", False)
        self.page.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff if paged else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        for on, button in self.ways.items():
            button.setChecked(on == paged)
        for button, name in ((self.back, tr("Předchozí stránka") if paged else tr("Předchozí část")),
                             (self.forward, tr("Další stránka") if paged else tr("Další část"))):
            button.setToolTip(name)
            button.setAccessibleName(name)
        self.show_position()
        self.page.fit()
        spacing = self.settings.get("reader_spacing", Page.SPACING)
        self.page.spacing = spacing if spacing in Page.SPACINGS else Page.SPACING
        self.page.publisher = font == PUBLISHER
        self.page.alignment = self.settings.get("reader_align")
        for side, button in self.sides.items():
            button.setChecked(side == self.page.alignment)
        for value, (slider, values, shown) in zip((size, self.page.spacing, self.page.letters), self.sliders.values()):
            text = decimal(value)
            shown.setText(text)
            slider.setAccessibleDescription(text)
            with QSignalBlocker(slider):
                slider.setValue(min(range(len(values)), key=lambda at: abs(values[at] - value)))
        for families, button in zip((SERIF, SANS), self.kinds):
            button.setChecked((font or self.theme_font) in families)
        self.fonts.choose(font or self.theme_font)
        self.normalize.setChecked(self.settings.get("reader_normalize", True))
        self.smaller.setEnabled(size > self.SMALLEST)
        self.larger.setEnabled(size < self.LARGEST)

    def load(self):
        own, chapter = self.settings.get("reader_font") != PUBLISHER, self.page.chapter
        normalize = self.settings.get("reader_normalize", True)
        rules = f"a {{ color: {self.look['accent']}; }}\nimg {{ max-width: 100%; }}\nfigcaption {{ font-size: small; }}\n"
        indent, found = round(catalog.QUOTE * self.page.size_), []
        rules += (f"blockquote {{ margin: 12px {indent}px; }}\nli {{ margin-bottom: {0.35 * self.page.size_:.0f}px; }}\n"
                  f"dt {{ font-weight: bold; }}\ndd {{ margin-left: {indent}px; }}\n")
        for level in range(1, 7):
            above, below = self.page.heading_margins(level)
            rules += (f"h{level} {{ font-size: {catalog.TAG_SIZES[f'h{level}'] * self.page.size_:.0f}px; font-weight: bold; "
                      f"margin-top: {above}px; margin-bottom: {below}px; }}\n")
        try:
            text, found = self.book.html(chapter, normalize), self.book.rules(chapter)
            text = catalog.styled(text, found, self.page.size_, catalog.NORMAL if normalize else catalog.STYLES, self.page.column())
            if normalize or not found:  # else catalog.styled does it
                cells = ", ".join(["table", *(f"td h{level}" for level in range(1, 7))])
                rules += f"{cells} {{ font-size: {catalog.TAG_SIZES['table'] * self.page.size_:.0f}px; }}\n"
            if normalize:
                text = re.sub(r"""(?i)(<(?:p|div|blockquote|li|td)\b[^<>]*?)\salign\s*=\s*["']?justify\b["']?""", r"\1", text)
                text = catalog.epigraphs(text, self.page.size_)
                text = re.sub(r"(?i)<hr\b[^<>]*>", "<hr>", text)
            text = re.sub(r"(?i)<hr\b(?![^<>]*\swidth\s*=)", '<hr width="25%"', text)  # short, in the middle
            text = self.picture_sizes(text)
            for share in set(re.findall(r"""(?i)<img\b[^<>]*?\swidth\s*=\s*["']?(\d+\.?\d*%)""", text)):
                rules += f'img[width="{share}"] {{ max-width: {width_limit("width: " + share, self.page.size_, self.page.column())[1]}; }}\n'
            rules += self.picture_rules(found)
            for name in {n for names in re.findall(r"""(?i)\bclass\s*=\s*["']([^"'<>]*)""", text) for n in names.split()}:
                if catalog.CAPTION.search(name) and re.fullmatch(r"[\w-]+", name):
                    rules += f".{name} {{ font-size: small; }}\n"
            if not own:
                rules += self.publisher_rules(chapter)
        except Exception as error:
            text = "<p>" + html.escape(tr("Tuto část knihy nelze zobrazit: {}").format(explain(error))) + "</p>"
        self.page.look = self.look
        self.page.document().setDefaultStyleSheet(rules)
        self.page.typeset(without_colors(text, fonts=own), normalize, bool(found) and not normalize)
        self.simple = None
        self.mark_hits()

    def picture_sizes(self, text):
        """Widths written right in the pictures."""
        def limit(tag):
            style = re.search(r"""(?i)\bstyle\s*=\s*(?:"([^"]*)"|'([^']*)')""", tag[0])
            found = style and width_limit(style[1] or style[2] or "", self.page.size_, self.page.column())
            if "x-beside" in tag[0]:
                return tag[0]  # catalog.styled counted it
            return f"{tag[0][:style.end() - 1]}; max-width: {found[1]}{tag[0][style.end() - 1:]}" if found else tag[0]
        return re.sub(r"(?i)<img\b[^<>]*>", limit, text)

    def picture_rules(self, rules):
        """The widths that the book gives to pictures, or to the boxes around them, as a style sheet for Qt."""
        lines = []
        for selectors, declarations in rules:
            if re.search(r"(?i)font-weight\s*:\s*(?:bold|[6-9]00)", declarations):  # of captions
                lines += [(0, f"{selector} {{ font-weight: bold; }}") for selector in map(known_selector, selectors.split(","))
                          if selector and catalog.CAPTION.search(selector)]
            limit = width_limit(declarations, self.page.size_, self.page.column())
            for selector in map(known_selector, selectors.split(",")) if limit else ():
                last = re.split(r"[\s>]+", selector)[-1] if selector else ".x-body"
                if last.startswith(".x-body"):
                    continue
                tag = re.match(r"\w*", last)[0].lower()
                full = limit[0] >= 1
                if tag in ("", "img"):
                    lines.append((0 if full else 2, f"{selector} {{ max-width: {limit[1]}; }}"))
                if tag != "img" and not full:
                    most = width_limit(declarations, self.page.size_, self.page.column(), box=True)[1]
                    lines.append((1, f"{selector} img {{ max-width: {most}; }}"))
        # Of equal rules the last one wins: a small picture, then a small box, then a full width.
        return "\n".join(line for _, line in sorted(lines, key=lambda line: line[0])) + "\n"

    def publisher_rules(self, chapter):
        """The font rules of the book as a style sheet for Qt, with the fonts that come inside the book loaded."""
        faces, rules = self.book.font_rules(chapter)
        lines = []
        for selector, names in rules:
            family = next(filter(None, (self.book_font(name, faces) for name in names)), None)
            if family and (selector := known_selector(selector)):
                lines.append(f"{selector} {{ font-family: '{family}'; }}")
        return "\n".join(lines)

    def book_font(self, name, faces):
        for member in faces.get(name.lower(), ()):
            if member not in self.loaded:
                try:
                    number = QFontDatabase.addApplicationFontFromData(
                        catalog.named_font(self.book.font(member), name))
                except Exception:  # a broken font must not cost the reader the text
                    number = -1
                self.loaded[member] = number, (QFontDatabase.applicationFontFamilies(number) or [None])[0]
        found = next((self.loaded[m][1] for m in faces.get(name.lower(), ()) if self.loaded[m][1]), None)
        found = found or {"serif": SERIF[0], "sans-serif": SANS[0], "monospace": "Consolas"}.get(name.lower())
        found = found or (name if QFontDatabase.hasFamily(name) else None)
        return found if found and not re.search(r"['\"\\{};]", found) else None

    def step(self, step):
        """To the next page, or section when the text scrolls."""
        if not self.page.paged:
            self.go(self.page.chapter + step)
        elif not self.page.leaf(step):
            self.go(self.page.chapter + step, end=step < 0)

    def show_position(self):
        chapter, count, page = self.page.chapter, len(self.book.chapters), self.page
        text = tr("Část {} z {}").format(chapter + 1, count)
        if page.pages:
            text += " · " + tr("stránka {} z {}").format(page.index + 1, len(page.pages))
        self.position.setText(text)
        self.back.setEnabled(chapter > 0 or bool(page.pages) and page.index > 0)
        self.forward.setEnabled(chapter + 1 < count or bool(page.pages) and page.index + 1 < len(page.pages))

    def go(self, chapter, anchor="", end=False):
        if not 0 <= chapter < len(self.book.chapters):
            return
        self.place = None
        self.page.chapter = chapter
        with waiting(self.sizes[chapter]):
            self.load()
            self.page.mark = 0
            self.show_position()
            self.done_reading.setVisible(chapter + 1 == len(self.book.chapters) and bool(self.entry))
            if anchor:
                self.page.show_anchor(anchor)
            elif self.page.paged and self.isVisible():
                self.page.paginate()
                self.page.show_page(len(self.page.pages) - 1 if end else 0)
        current = [i for i, entry in enumerate(self.entries) if entry[1] <= chapter]
        if current:
            self.contents.setCurrentItem(self.items[next((i for i in current if self.entries[i][1:3] == (chapter, anchor)), current[-1])])
        if self.isVisible():  # not while opening: the saved place is still to be shown
            self.remember()
        self.page.setFocus()

    def follow(self, url):
        url = url.toString(QUrl.ComponentFormattingOption.FullyEncoded)
        try:
            note = catalog.note(self.book, self.page.chapter, url)
        except Exception:  # a damaged part of the book; going there says so
            note = None
        if note:
            self.show_note(*note)
        elif target := self.book.link(self.page.chapter, url):
            self.go(*target)

    def show_note(self, chapter, anchor, note):
        """A note in a bubble next to its number. A click elsewhere or Escape closes it."""
        bubble = QWidget(self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        bubble.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)  # for the round corners
        bubble.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        text = QTextBrowser(openLinks=False, accessibleName=tr("Text poznámky"))
        text.setFrameShape(QTextBrowser.Shape.NoFrame)
        size = max(13, round(0.9 * self.page.size_))
        note_font = self.page.font().family()
        family = f"font-family: '{note_font}'; " if note_font and not re.search(r"['\"\\{};]", note_font) else ""
        text.setStyleSheet(f"QTextBrowser {{ {family}font-size: {size}px; }}")
        text.document().setDocumentMargin(0)
        text.document().setDefaultStyleSheet("p { margin: 0 0 6px 0; }")
        text.setHtml(note)
        whole = QPushButton(tr("Přejít na poznámku"), objectName="flat", autoDefault=False)
        whole.clicked.connect(lambda: (bubble.close(), self.go(chapter, anchor)))
        frame, around = QFrame(objectName="note"), QVBoxLayout(bubble)
        around.setContentsMargins(0, 0, 0, 0)
        around.addWidget(frame)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 8)
        layout.addWidget(text)
        layout.addWidget(whole, 0, Qt.AlignmentFlag.AlignRight)
        width = min(24 * size, self.page.width() - 32)
        text.document().setTextWidth(width - 34)
        text.setFixedHeight(min(math.ceil(text.document().size().height()) + 4, self.page.height() // 2))
        bubble.setFixedWidth(width)
        bubble.adjustSize()
        line, view = self.page.cursorRect(), self.page.viewport()
        corner = view.mapTo(self, line.bottomLeft()) - QPoint(width // 2, -6)
        if corner.y() + bubble.height() > self.height() - 8:
            corner.setY(max(8, view.mapTo(self, line.topLeft()).y() - bubble.height() - 6))
        corner.setX(max(8, min(corner.x(), self.width() - width - 8)))
        bubble.move(self.mapToGlobal(corner))
        bubble.show()
        text.setFocus()
        self.note = bubble


# ── Book detail ───────────────────────────────────────────────────────────

class Text(QPlainTextEdit):
    """As tall as its text, but at most the given number of lines. Clipped text hides the rest instead of scrolling."""
    fitted = Signal()

    def __init__(self, text, lines, clipped=False, least=1, **options):
        super().__init__(text, tabChangesFocus=True, **options)
        self.lines, self.clipped, self.least, self.fits = lines, clipped, least, True
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)

    def fit(self, *_):
        lines = max(1, math.ceil(self.document().size().height()))  # counted in lines, not in pixels
        self.fits = lines <= self.lines
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if self.fits or self.clipped
                                        else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        around = self.height() - self.viewport().height() + 2 * math.ceil(self.document().documentMargin())
        self.setFixedHeight(min(max(lines, self.least), self.lines) * self.fontMetrics().lineSpacing() + around)
        self.fitted.emit()

    def wheelEvent(self, event):
        if self.fits or self.clipped:
            event.ignore()
        else:
            super().wheelEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()


class Detail(QDialog):
    SHORT, LONG = 5, 12  # lines of the description

    def __init__(self, window, book):
        super().__init__(window)
        self.window_, self.catalog, self.book = window, window.catalog, book
        self.setWindowTitle(book["title"])
        self.resize(860, 500)
        present = [f for f in book["files"] if not f["missing"]]

        cover = QLabel()
        cover.setFixedWidth(260)
        cover.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        if pixmap := cover_pixmap(book, QSize(260, 380)):
            cover.setPixmap(pixmap)
        else:
            cover.setText(tr("Bez obálky"))
            cover.setObjectName("blank")
            cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cover.setFixedHeight(360)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(cover)
        places = self.catalog.places(book["id"])
        if present:
            first = file_to_open(book, places)
            self.opener = QToolButton(objectName="primary")
            self.opener.setText(open_name(first, first["id"] in places))
            self.opener.setFixedWidth(260)
            self.opener.clicked.connect(lambda: self.open(first))
            if len(present) > 1:
                self.opener.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
                self.opener.setStyleSheet("QToolButton { padding-right: 26px; }")
                self.opener.setMenu(self.file_menu(present, lambda f: open_name(f, f["id"] in places), self.open))
            left.addWidget(self.opener)
        left.addStretch()

        self.heading, self.byline = Heading(book["title"]), label(book["author"] or tr("Neznámý autor"))
        self.byline.setObjectName("author")
        self.title, self.author = QLineEdit(book["title"]), QLineEdit(book["author"] or "")
        self.title.setPlaceholderText(tr("Prázdné = název ze souboru"))
        self.author.setPlaceholderText(tr("Prázdné = autor ze souboru"))
        self.status = QComboBox(accessibleName=tr("Stav"))
        for key, name in STATUS_NAMES.items():
            self.status.addItem(tr(name), key)
        self.status.setCurrentIndex(catalog.STATUSES.index(book["status"]))
        self.rating = book["rating"]
        self.stars = star_buttons(self.rate)
        row = QHBoxLayout()
        row.addWidget(self.status)
        row.addSpacing(12)
        row.setSpacing(0)
        for button in self.stars:
            row.addWidget(button)
        row.addStretch()
        show_stars(self.stars, self.rating)

        info = [book["series"] and book["series"] + (f" #{book['series_index']:g}" if book["series_index"] is not None else ""),
                book["publisher"], str(book["year"] or ""), book["language"], book["category"].replace(os.sep, " / ")]
        self.notes = Text(book["notes"], 6, least=2)
        self.notes.setPlaceholderText(tr("Poznámky"))
        self.notes.setAccessibleName(tr("Poznámky"))
        self.timer = QTimer(self, singleShot=True, interval=500)
        self.timer.timeout.connect(self.save)
        self.notes.textChanged.connect(self.timer.start)
        self.title.editingFinished.connect(self.save)
        self.author.editingFinished.connect(self.save)
        self.status.currentIndexChanged.connect(self.save)

        self.fields = QWidget()
        form = QFormLayout(self.fields)
        form.setContentsMargins(0, 0, 0, 6)
        form.addRow(tr("Název"), self.title)
        form.addRow(tr("Autor"), self.author)
        self.fields.hide()
        edit = icon_button("pencil", tr("Upravit název a autora"), checkable=True)
        edit.toggled.connect(self.edit_names)
        names = QVBoxLayout()
        names.setSpacing(0)  # title lines, author and the line below are all 14 pixels apart
        for widget in (self.heading, self.byline, self.fields):
            names.addWidget(widget)
        top_line = QHBoxLayout()
        top_line.setSpacing(12)
        top_line.addLayout(names, 1)
        top_line.addWidget(edit, 0, Qt.AlignmentFlag.AlignTop)
        # The book itself, then what the reader thinks of it, then the files.
        right = QVBoxLayout()
        right.setSpacing(0)
        right.addLayout(top_line)
        right.addSpacing(5)
        right.addWidget(label(" · ".join(filter(None, info)), muted=True))
        right.addSpacing(14)
        right.addLayout(row)
        right.addSpacing(16)
        if book["description"]:
            self.description = Text(book["description"], self.SHORT, clipped=True, objectName="prose", readOnly=True)
            self.description.setAccessibleName(tr("Popis"))
            self.description.document().setDocumentMargin(0)
            self.more = QPushButton(tr("Celý popis"), objectName="link", checkable=True, autoDefault=False)
            self.more.toggled.connect(self.show_description)
            self.description.fitted.connect(self.offer_more)
            right.addWidget(self.description)
            right.addWidget(self.more, 0, Qt.AlignmentFlag.AlignLeft)
            right.addSpacing(16)
        right.addWidget(self.notes)
        right.addSpacing(16)
        table = QGridLayout()
        table.setHorizontalSpacing(16)
        table.setVerticalSpacing(6)
        table.setColumnStretch(2, 1)
        for number, file in enumerate(book["files"]):
            note = " " + tr("(soubor chybí)") if file["missing"] else " " + tr("(nepodařilo se přečíst)") if file["error"] else ""
            cells = [label(file["format"].upper()), label(size_text(file["size"]), muted=True),
                     label(os.path.basename(file["path"]) + note, muted=True)]
            for column, cell in enumerate(cells):
                cell.setWordWrap(column == 2)
                table.addWidget(cell, number, column, Qt.AlignmentFlag.AlignTop if column == 2 else
                                Qt.AlignmentFlag.AlignTop | (Qt.AlignmentFlag.AlignRight if column else Qt.AlignmentFlag.AlignLeft))
            if file["error"]:
                cells[2].setToolTip(html.escape(explain(file["error"])))
        right.addLayout(table)
        right.addStretch()

        actions = QHBoxLayout()
        actions.setSpacing(8)
        if present:
            self.add_action(actions, tr("Ukázat ve složce"), lambda: show_in_folder(present[0]["path"]))
            self.add_action(actions, tr("Obnovit údaje ze souboru"), self.rescan)
        # Removing sits with the file actions, the whole row away from Close.
        if not present:
            self.add_action(actions, tr("Odebrat z katalogu"), self.forget)
        else:
            remove = icon_button("trash", tr("Smazat…"), "danger", "danger")
            if len(present) == 1:
                remove.clicked.connect(lambda: self.delete(present))
            else:
                menu = self.file_menu(present, lambda f: tr("Smazat jen {}…").format(f["format"].upper()), lambda f: self.delete([f]))
                menu.addSeparator()
                menu.addAction(tr("Smazat všechny formáty…")).triggered.connect(lambda: self.delete(present))
                remove.setMenu(menu)
            actions.addWidget(remove)
        actions.addStretch()
        self.add_action(actions, tr("Zavřít"), self.accept)

        top = QHBoxLayout()
        top.addLayout(left)
        top.setSpacing(24)
        top.addLayout(right, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(EDGE, EDGE, EDGE, EDGE)
        layout.setSpacing(EDGE)
        layout.addLayout(top, 1)
        layout.addLayout(actions)
        # Tab goes the way the eye does, not the way the widgets were created.
        order = [edit, self.title, self.author, self.status, *self.stars,
                 *([self.description, self.more] if book["description"] else []), self.notes]
        for before, after in zip(order, order[1:]):
            self.setTabOrder(before, after)
        self.finished.connect(self.save)

    def add_action(self, layout, text, action):
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(lambda: action())
        layout.addWidget(button)

    def file_menu(self, files, name, action):
        menu = QMenu(self)
        for file in files:
            menu.addAction(name(file)).triggered.connect(lambda _=False, f=file: action(f))
        return menu

    def offer_more(self):
        self.more.setVisible(self.more.isChecked() or not self.description.fits)

    def show_description(self, on):
        self.more.setText(tr("Zkrátit popis") if on else tr("Celý popis"))
        if on:
            self.short_height = self.height()
        else:
            QTimer.singleShot(0, self, lambda: self.resize(self.width(), self.short_height))
        self.description.lines, self.description.clipped = (self.LONG, False) if on else (self.SHORT, True)
        self.description.verticalScrollBar().setValue(0)
        self.description.fit()

    def edit_names(self, on):
        # Hide before showing: both at once would make the dialog grow.
        for widget in (self.heading, self.byline) if on else (self.fields,):
            widget.hide()
        for widget in (self.fields,) if on else (self.heading, self.byline):
            widget.show()
        if on:
            self.title.setFocus()

    def rate(self, number):
        self.rating = 0 if number == self.rating else number
        show_stars(self.stars, self.rating)
        self.save()

    def save(self, *_):
        """Write only what changed; called on every edit and once more when the dialog closes."""
        self.timer.stop()
        now = {"title": self.title.text().strip(), "author": self.author.text().strip(), "rating": self.rating,
               "status": self.status.currentData(), "notes": self.notes.toPlainText()}
        changed = {k: v for k, v in now.items() if v != (self.book[k] or type(v)())}
        if not changed or self.book.get("gone"):
            return
        try:
            self.catalog.update(self.book["id"], **changed)
            self.book.update(changed)
            if changed.keys() & {"title", "author"}:  # an emptied field goes back to the name from the file
                fresh = next(b for b in self.catalog.books() if b["id"] == self.book["id"])
                self.book.update(title=fresh["title"], author=fresh["author"])
                self.title.setText(fresh["title"])
                self.author.setText(fresh["author"] or "")
                self.heading.setText(fresh["title"])
                self.byline.setText(fresh["author"] or tr("Neznámý autor"))
                self.setWindowTitle(fresh["title"])
        except Exception as error:
            self.window_.failed(tr("Změnu se nepodařilo uložit"), error)

    def open(self, file):
        self.save()
        # Another program can take seconds to appear, so say at once that the click has worked.
        text = self.opener.text()
        self.opener.setText(tr("Otevírám…"))
        self.opener.setEnabled(False)
        self.opener.repaint()
        self.window_.open_file(self.book, file, self)
        QTimer.singleShot(2500, self.opener, lambda: (self.opener.setText(text), self.opener.setEnabled(True)))

    def rescan(self):
        self.accept()
        self.window_.scan(force={f["id"] for f in self.book["files"]})

    def forget(self):
        yes = QMessageBox.StandardButton.Yes
        if message(self, tr("Odebrat z katalogu"), tr("Soubory knihy chybí. Odebrat ji i s hodnocením a poznámkou?"),
                   yes | QMessageBox.StandardButton.No, QMessageBox.Icon.Question) == yes:
            self.catalog.forget_files([f["id"] for f in self.book["files"]])
            self.book["gone"] = True
            self.accept()

    def delete(self, files):
        self.save()
        names = "\n".join(os.path.basename(f["path"]) for f in files)
        last = len(files) == len(self.book["files"])
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        forever = on_network(files[0]["path"])
        question = (tr("Knihovna je na síťovém disku a ten nemá Koš. Smazat soubory trvale? Nejde to vrátit.") if forever
                    else tr("Přesunout do Koše?"))
        if message(self, tr("Smazat trvale") if forever else tr("Přesunout do Koše"), f"{question}\n\n{names}"
                   + ("\n\n" + tr("Kniha zmizí z katalogu i s hodnocením a poznámkou.") if last else ""),
                   yes | no, QMessageBox.Icon.Warning if forever else QMessageBox.Icon.Question, no) != yes:
            return
        gone, problem = [], None
        for file in files:
            try:
                if not move_to_trash(file["path"]):
                    if not forever:
                        raise PermissionError(file["path"])
                    os.remove(file["path"])
                gone.append(file["id"])
            except OSError as error:
                problem = error
        self.catalog.forget_files(gone)
        if problem:
            message(self, tr("Soubor se nepodařilo smazat"), explain(problem), icon=QMessageBox.Icon.Warning)
        self.book["gone"] = last and len(gone) == len(files)
        self.accept()


def file_to_open(book, places):
    """The present file that was read last, or the best one; present files come first."""
    last = next(iter(places), None)
    return next((f for f in book["files"] if f["id"] == last and not f["missing"]), book["files"][0])


def open_name(file, started=False):
    if file["format"] in catalog.IN_APP:
        return (tr("Pokračovat v {}") if started else tr("Číst {}")).format(file["format"].upper())
    return tr("Otevřít {}").format(file["format"].upper())


def on_network(path):
    drive = os.path.splitdrive(os.path.abspath(path))[0]
    return drive.startswith("\\\\") or ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4  # DRIVE_REMOTE


def move_to_trash(path):
    result = QFile.moveToTrash(path)
    return result[0] if isinstance(result, tuple) else bool(result)


def show_in_folder(path):
    # explorer.exe has its own quoting rules; Windows file names cannot contain a quote.
    subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')


# ── Settings ──────────────────────────────────────────────────────────────

class Settings(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle(tr("Nastavení"))
        self.resize(620, 0)
        self.catalog, self.window_ = window.catalog, window
        self.colors = {}
        self.form = form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(10)

        self.group(tr("Knihovna"))
        self.library = QLineEdit(self.catalog.get("library") or "", readOnly=True, accessibleName=tr("Složka s knihami"))
        self.library.setPlaceholderText(tr("Zatím nevybraná"))
        form.addRow(tr("Složka s knihami"), self.row(self.library, self.button(tr("Vybrat…"), self.pick_library)))
        self.excluded = QPlainTextEdit("\n".join(self.catalog.get("excluded", [])), tabChangesFocus=True)
        self.excluded.setAccessibleName(tr("Vynechané složky"))
        self.excluded.setFixedHeight(68)
        form.addRow(tr("Vynechané složky"), self.explained(self.excluded, tr("Jeden název složky na řádek.")))
        self.levels = QSpinBox(minimum=0, maximum=9, specialValueText=tr("Automaticky"), value=self.catalog.get("levels", 0))
        self.levels.setFixedWidth(180)
        self.levels.setAccessibleName(tr("Úrovně kategorií"))
        form.addRow(tr("Úrovně kategorií"), self.explained(
            self.levels, tr("Automaticky: složka s jedinou knihou se neukáže jako kategorie.\n"
                         "Číslo: kolik úrovní složek pod knihovnou jsou kategorie.")))

        self.group(tr("Vzhled"))
        self.theme = QComboBox()
        self.theme.setFixedWidth(180)
        for value, name in (("system", tr("Podle Windows")), ("light", tr("Světlé")), ("dark", tr("Tmavé")),
                            *((f.name, f.stem) for f in theme_files(window.folder))):
            self.theme.addItem(name, value)
        self.theme.setCurrentIndex(max(0, self.theme.findData(self.catalog.get("theme", "system"))))
        self.theme.currentIndexChanged.connect(self.preview_theme)
        form.addRow(tr("Barvy aplikace"), self.theme)
        self.language = QComboBox(accessibleName=tr("Jazyk"))
        self.language.setFixedWidth(180)
        for value, name in (("system", tr("Podle Windows")), *languages().items()):
            self.language.addItem(name, value)
        self.language.setCurrentIndex(max(0, self.language.findData(self.catalog.get("language", "system"))))
        form.addRow(tr("Jazyk"), self.explained(self.language, tr("Změna se projeví po příštím spuštění.")))
        self.picture = QLineEdit(self.catalog.get("picture") or "", readOnly=True, accessibleName=tr("Obrázek za obálkami"))
        self.picture.setPlaceholderText(tr("Žádný"))
        pick, remove = self.button(tr("Vybrat…"), self.pick_picture), self.button(tr("Odebrat"), self.picture.clear)
        remove.setEnabled(bool(self.picture.text()))
        self.picture.textChanged.connect(lambda text: remove.setEnabled(bool(text)))
        self.picture.textChanged.connect(self.preview)
        form.addRow(tr("Obrázek za obálkami"), self.row(self.picture, pick, remove))
        for key, text, default in (("background", tr("Barva za obálkami"), colors["grid"]), ("text", tr("Barva textu karet"), colors["text"])):
            value = self.catalog.get(key)
            check, button = QCheckBox(tr("Vlastní")), QPushButton()
            check.setChecked(bool(value))
            check.setAccessibleName(tr("{}: vlastní").format(text))
            button.setAccessibleName(tr("{}: vybrat").format(text))
            button.setFixedWidth(104)
            self.colors[key] = [check, button, value, default]
            self.paint_button(key)
            button.clicked.connect(lambda _=False, k=key: self.pick_color(k))
            check.clicked.connect(lambda on, k=key: self.switch_color(k, on))
            line = self.row(check, button)
            line.addStretch()
            form.addRow(text, line)

        buttons = QDialogButtonBox()
        buttons.addButton(tr("Uložit"), QDialogButtonBox.ButtonRole.AcceptRole).setObjectName("primary")
        buttons.addButton(tr("Zrušit"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(EDGE, EDGE, EDGE, EDGE)
        layout.setSpacing(24)
        layout.addLayout(form)
        layout.addStretch()
        layout.addWidget(buttons)

    def group(self, name):
        heading = label(name)
        heading.setObjectName("group")
        heading.setContentsMargins(0, 18 if self.form.rowCount() else 0, 0, 2)
        self.form.addRow(heading)

    @staticmethod
    def explained(field, text):
        """The note belongs to its field, so it sits closer to it than the next field does."""
        layout = QVBoxLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.addWidget(field)
        layout.addWidget(label(text, muted=True))
        return layout

    @staticmethod
    def button(text, action):
        button = QPushButton(text)
        button.clicked.connect(lambda: action())
        return button

    @staticmethod
    def row(*widgets):
        layout = QHBoxLayout()
        layout.setSpacing(8)
        for widget in widgets:
            layout.addWidget(widget)
        return layout

    def pick_library(self):
        if folder := QFileDialog.getExistingDirectory(self, tr("Složka s knihami"), self.library.text()):
            self.library.setText(os.path.normpath(folder))

    def pick_picture(self):
        name, _ = QFileDialog.getOpenFileName(self, tr("Obrázek za obálkami"), self.picture.text(),
                                              tr("Obrázky") + " (*.jpg *.jpeg *.png *.webp *.bmp)")
        if name:
            self.picture.setText(os.path.normpath(name))

    def paint_button(self, key):
        _, button, _, default = self.colors[key]
        color = self.chosen(key) or default
        button.setText(color)
        swatch = QPixmap(16, 16)
        swatch.fill(QColor(color))
        button.setIcon(QIcon(swatch))

    def pick_color(self, key):
        check, _, own, default = self.colors[key]
        color = QColorDialog.getColor(QColor(own or default), self, tr("Barva"))
        if color.isValid():
            self.colors[key][2] = color.name()
            check.setChecked(True)
        elif not own:
            check.setChecked(False)
        self.paint_button(key)
        self.preview()

    def switch_color(self, key, on):
        if on and not self.colors[key][2]:
            self.pick_color(key)  # ticking alone would change nothing
        else:
            self.paint_button(key)
            self.preview()

    def chosen(self, key):
        check, _, own, _ = self.colors[key]
        return own if check.isChecked() else None

    def preview(self):
        self.window_.grid.customize(self.picture.text(), self.chosen("background"), self.chosen("text"))

    def preview_theme(self):
        self.window_.customize(self.theme.currentData())
        for key, name in (("background", "grid"), ("text", "text")):
            self.colors[key][3] = colors[name]
            self.paint_button(key)
        self.preview()

    def reject(self):
        self.window_.customize()  # take the preview back
        super().reject()

    def save(self):
        self.catalog.set("library", self.library.text() or None)
        self.catalog.set("excluded", [s.strip() for s in self.excluded.toPlainText().splitlines() if s.strip()])
        self.catalog.set("picture", self.picture.text() or None)
        self.catalog.set("levels", self.levels.value())
        self.catalog.set("theme", self.theme.currentData())
        self.catalog.set("language", self.language.currentData())
        for key in self.colors:
            self.catalog.set(key, self.chosen(key))
        self.accept()


# ── Main window ───────────────────────────────────────────────────────────

class Scan(QThread):
    progress = Signal(int, int)
    done = Signal(object, object)  # result, error

    def __init__(self, folder, force):
        super().__init__()
        self.folder, self.force = folder, force

    def run(self):
        try:
            data = catalog.Catalog(self.folder)
            try:
                result = data.scan(self.progress.emit, self.isInterruptionRequested, self.force)
            finally:
                data.close()
            self.done.emit(result, None)
        except Exception as error:
            self.done.emit(None, error)


class Window(QMainWindow):
    def __init__(self, folder, warning=None):
        super().__init__()
        self.folder = folder
        self.catalog = catalog.Catalog(folder)
        set_language(self.catalog.get("language", "system"))
        self.setWindowTitle("Book Catalog")
        self.setWindowIcon(QIcon(str(HERE / "assets" / "icon.png")))
        self.resize(1400, 900)
        self.setMinimumSize(900, 600)
        self.books, self.thread_, self.again, self.retries, self.readers = [], None, False, 0, set()
        self.forced = set()  # files to read again although they have not changed
        self.replaced = set()  # files that have changed and may still be open in a reader
        self.collator = QCollator(QLocale())
        self.collator.setNumericMode(True)
        self.collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.changing_theme, self.folder_items, self.closed = False, {}, False
        self.model = Books()
        load_fonts()
        self.build()
        self.watcher = QFileSystemWatcher(self)
        self.to_watch = []
        self.settle = QTimer(self, singleShot=True)
        self.watcher.directoryChanged.connect(lambda _: self.settle.start(SETTLE_MS))
        self.settle.timeout.connect(self.scan)
        self.late = QTimer(self, singleShot=True, interval=SETTLE_MS)  # changes that wait for a dialog to close
        self.late.timeout.connect(self.show_changes)
        self.customize()
        self.restore_view()
        QApplication.styleHints().colorSchemeChanged.connect(self.system_theme_changed)
        self.reload()
        if warning:
            QTimer.singleShot(0, lambda: message(self, tr("Katalog"), warning, icon=QMessageBox.Icon.Warning))
        if self.catalog.get("library"):
            self.settle.start(0)

    def build(self):
        self.search = QLineEdit(placeholderText=tr("Hledat název, autora, sérii…"), clearButtonEnabled=True)
        self.search.setAccessibleName(tr("Hledat"))
        self.search.setToolTip(tr("Hledat (Ctrl+F)"))
        self.search.textChanged.connect(self.filter)
        QShortcut(QKeySequence.StandardKey.Find, self, self.search.setFocus)
        self.status = QComboBox(accessibleName=tr("Stav"))
        self.status.addItem(tr("Všechny stavy"), None)
        for key, name in STATUS_NAMES.items():
            self.status.addItem(tr(name), key)
        self.status.currentIndexChanged.connect(self.filter)
        self.sort = QPushButton(objectName="menu", toolTip=tr("Řazení knih"))
        self.sort_menu = QMenu(self.sort)
        self.sort_menu.aboutToShow.connect(self.fill_sort_menu)
        self.sort.setMenu(self.sort_menu)
        self.sort_key, self.descending = "title", False
        self.as_grid = icon_button("grid", tr("Zobrazit obálky"), "left", checkable=True)
        self.as_list = icon_button("list", tr("Zobrazit seznam"), "right", checkable=True)
        self.as_grid.setChecked(True)
        views = QButtonGroup(self)
        switch = QHBoxLayout()
        switch.setSpacing(0)
        for button in (self.as_grid, self.as_list):
            views.addButton(button)
            switch.addWidget(button)
        self.as_list.toggled.connect(lambda: self.filter())
        self.more = more = icon_button("menu", tr("Nabídka"))
        menu = RightMenu(more)
        self.rescan = menu.addAction(tr("Načíst knihovnu"))
        self.rescan.setShortcut(QKeySequence("F5"))
        self.rescan.triggered.connect(lambda: self.scan())
        self.addAction(self.rescan)  # the shortcut must work with the menu closed
        menu.addSeparator()
        menu.addAction(tr("Export do CSV (Excel)…")).triggered.connect(lambda: self.export("csv"))
        menu.addAction(tr("Export do JSON…")).triggered.connect(lambda: self.export("json"))
        menu.addSeparator()
        menu.addAction(tr("Klávesové zkratky")).triggered.connect(self.show_shortcuts)
        settings = menu.addAction(tr("Nastavení…"))
        settings.setShortcut(QKeySequence("Ctrl+,"))
        settings.triggered.connect(self.settings)
        self.addAction(settings)
        more.setMenu(menu)
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(8)
        self.search.setMaximumWidth(560)
        # Left: which books. Right: how they are shown, then the application itself.
        bar.addWidget(self.search, 100)
        bar.addWidget(self.status)
        bar.addStretch(1)
        bar.addWidget(self.sort)
        bar.addLayout(switch)
        bar.addSpacing(12)
        bar.addWidget(more)
        self.setTabOrder(self.as_list, more)

        self.folders, self.formats = QTreeWidget(accessibleName=tr("Kategorie")), QListWidget(accessibleName=tr("Formáty"))
        self.folders.setHeaderHidden(True)
        self.folders.setIndentation(14)
        side = QWidget()
        column = QVBoxLayout(side)
        column.setContentsMargins(8, 4, 8, 8)
        for title, box, stretch in ((tr("Kategorie"), self.folders, 1), (tr("Formáty"), self.formats, 0)):
            heading = label(title)
            heading.setObjectName("section")
            column.addWidget(heading)
            column.addWidget(box, stretch)
            box.setItemDelegate(CountDelegate(box))
            box.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            box.currentItemChanged.connect(self.filter)

        self.grid = Grid()
        self.grid.setModel(self.model)
        self.grid.clicked.connect(self.clicked)
        self.table = Table()
        self.table.setItemDelegate(RowDelegate(self.table))
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(Table.ROW)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.verticalScrollBar().setSingleStep(Table.ROW // 3)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSortIndicatorShown(True)
        self.table.horizontalHeader().sectionClicked.connect(self.sort_by_column)
        for column_index, width in ((1, 180), (2, 60), (3, 130), (4, 120), (5, 170), (6, 85), (7, 105)):
            self.table.setColumnWidth(column_index, width)
        self.table.clicked.connect(self.clicked)
        for view in (self.grid, self.table):
            view.setAccessibleName(tr("Knihy"))
            view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(lambda at, v=view: self.show_menu(v, at))
            view.selectionModel().selectionChanged.connect(self.show_count)
            QShortcut(QKeySequence("Ctrl+Return"), view, lambda v=view: self.read(v.currentIndex()),
                      context=Qt.ShortcutContext.WidgetShortcut)
            for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                QShortcut(QKeySequence(key), view, lambda v=view: self.detail(v.currentIndex()),
                          context=Qt.ShortcutContext.WidgetShortcut)

        self.empty = label("", muted=True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.choose = QPushButton(tr("Vybrat složku s knihami…"), objectName="primary")
        self.choose.clicked.connect(self.choose_library)
        self.clear = QPushButton(tr("Zrušit filtry"), objectName="primary")
        self.clear.clicked.connect(self.clear_filters)
        blank = QWidget()
        middle = QVBoxLayout(blank)
        middle.addStretch()
        middle.addWidget(self.empty)
        middle.addWidget(self.choose, 0, Qt.AlignmentFlag.AlignCenter)
        middle.addWidget(self.clear, 0, Qt.AlignmentFlag.AlignCenter)
        middle.addStretch()
        self.pages = QStackedWidget()
        for page in (blank, self.grid, self.table):
            self.pages.addWidget(page)

        self.splitter = splitter = QSplitter()
        splitter.addWidget(side)
        splitter.addWidget(self.pages)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([220, 1180])
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(bar)
        layout.addWidget(splitter, 1)
        self.setCentralWidget(body)
        self.count = label()
        self.count.setWordWrap(False)
        self.problems = QPushButton()
        self.problems.clicked.connect(self.show_problems)
        self.bar = QProgressBar(maximumWidth=260)
        self.bar.hide()
        for widget in (self.bar, self.problems, self.count):
            self.statusBar().addPermanentWidget(widget)

    # ── Showing ──
    def failed(self, what, error):
        message(self, tr("Chyba"), f"{what}.\n\n{explain(error)}", icon=QMessageBox.Icon.Warning)

    def restore_view(self):
        view = self.catalog.get("view", {})
        self.as_list.setChecked(view.get("list", False))
        self.set_sort(view.get("sort") if view.get("sort") in SORTS else "title", view.get("descending", False))
        if "geometry" in view:
            self.restoreGeometry(bytes.fromhex(view["geometry"]))  # Qt moves it back when the screen is gone
            self.splitter.setSizes(view["splitter"])

    def customize(self, theme=None):
        """theme: one that is only being tried out in the settings."""
        self.theme = theme or self.catalog.get("theme", "system")
        apply_theme(self.theme, self.folder)
        for reader in self.readers:
            reader.recolor()
        for button, name in ((self.as_grid, "grid"), (self.as_list, "list"), (self.more, "menu")):
            button.setIcon(icon(name))
        self.grid.customize(self.catalog.get("picture"), self.catalog.get("background"), self.catalog.get("text"))

    def system_theme_changed(self):
        if self.theme == "system" and not self.changing_theme:
            self.changing_theme = True  # applying the theme sends the same signal again
            self.customize(self.theme)
            self.changing_theme = False

    def reload(self):
        views = [(view, view.currentIndex().row(), {i.row() for i in view.selectedIndexes()}, view.verticalScrollBar().value())
                 for view in (self.grid, self.table)]
        old = self.model.rows
        self.books = self.catalog.books()
        for book in self.books:
            book["search"] = folded(" ".join(filter(None, (book["title"], book["author"], book["series"]))))
            book["title_key"] = self.collator.sortKey(book["title"])
            book["author_key"] = self.collator.sortKey(catalog.author_sort(book["author"]))
        self.show_folders()
        self.show_formats()
        errors = sum(bool(f["error"]) and not f["missing"] for b in self.books for f in b["files"])
        self.problems.setText(tr("Nečitelné soubory: {}").format(errors))
        self.problems.setVisible(errors > 0)
        self.filter()
        rows, ids = {b["id"]: i for i, b in enumerate(self.model.rows)}, {b["id"] for b in self.books}
        for view, row, selected, scroll in views:
            chosen = {rows[old[i]["id"]] for i in selected if old[i]["id"] in rows}
            # A deleted book leaves the selection on its neighbour.
            if row >= 0:
                row = rows.get(old[row]["id"], -1 if old[row]["id"] in ids else min(row, len(rows) - 1))
                view.setCurrentIndex(self.model.index(row, 0))
            for i in chosen:
                view.selectionModel().select(self.model.index(i, 0), QItemSelectionModel.SelectionFlag.Select
                                             | QItemSelectionModel.SelectionFlag.Rows)
            view.verticalScrollBar().setValue(scroll)

    @staticmethod
    def count_categories(books):
        """Number of books in every category, subfolders included. None stands for all books."""
        counts = {None: len(books)}
        for book in books:
            path = book["category"]
            counts[path] = counts.get(path, 0) + 1
            while path := os.path.dirname(path):
                counts[path] = counts.get(path, 0) + 1
        return counts

    def show_folders(self):
        """Tree of categories. Each item holds its folder path; None stands for all books."""
        tree, role = self.folders, Qt.ItemDataRole.UserRole
        chosen = tree.currentItem().data(0, role) if tree.currentItem() else None
        items = {}
        opened = {path for path, item in self.folder_items.items() if item.isExpanded()}
        paths = {path for path, _ in self.count_categories(self.books).items() if path}
        loose = any(not b["category"] for b in self.books)
        tree.blockSignals(True)
        self.folder_items = {}  # before clear(), which deletes the items
        tree.clear()
        order = lambda path: [self.collator.sortKey(part) for part in path.split(os.sep)]
        for path in [None, *sorted(paths, key=order), *([""] if loose else [])]:
            name = {None: tr("Všechny knihy"), "": tr("Bez kategorie")}.get(path) or os.path.basename(path)
            item = items[path] = QTreeWidgetItem([name])
            item.setData(0, role, path)
            item.setData(0, role + 1, name)
            parent = items.get(os.path.dirname(path)) if path and os.path.dirname(path) else None
            parent.addChild(item) if parent else tree.addTopLevelItem(item)
        for path in opened & items.keys():
            items[path].setExpanded(True)
        tree.setCurrentItem(items.get(chosen, items[None]))
        self.folder_items = items
        tree.blockSignals(False)

    def show_formats(self):
        box, role = self.formats, Qt.ItemDataRole.UserRole
        chosen = box.currentItem().data(role) if box.currentItem() else None
        formats = [f for b in self.books for f in b["formats"]]
        box.blockSignals(True)
        box.clear()
        for value in [None, *(f for f in catalog.ORDER if f in formats)]:
            item = QListWidgetItem(value.upper() if value else tr("Všechny formáty"))
            item.setData(role, value)
            box.addItem(item)
            if value is None or value == chosen:
                box.setCurrentItem(item)
        box.setFixedHeight(box.sizeHintForRow(0) * box.count() + 2 * box.frameWidth())  # the categories get the rest
        box.blockSignals(False)

    def filter(self, *_):
        words = folded(self.search.text()).split()
        folder = self.folders.currentItem().data(0, Qt.ItemDataRole.UserRole) if self.folders.currentItem() else None
        fmt = self.formats.currentItem().data(Qt.ItemDataRole.UserRole) if self.formats.currentItem() else None
        status, sort = self.status.currentData(), self.sort_key
        found = [b for b in self.books if (status is None or b["status"] == status) and all(w in b["search"] for w in words)]
        in_folder = [b for b in found if folder is None or b["category"] == folder
                     or folder and b["category"].startswith(folder + os.sep)]
        in_format = [b for b in found if fmt is None or fmt in b["formats"]]
        rows = [b for b in in_folder if fmt is None or fmt in b["formats"]]
        # Each list counts what choosing its item would show, so it leaves its own choice out.
        counts = self.count_categories(in_format)
        for path, item in self.folder_items.items():
            item.setText(0, f"{item.data(0, Qt.ItemDataRole.UserRole + 1)}  ({counts.get(path, 0)})")
        for item in map(self.formats.item, range(self.formats.count())):
            value = item.data(Qt.ItemDataRole.UserRole)
            number = len(in_folder) if value is None else sum(value in b["formats"] for b in in_folder)
            item.setText((value.upper() if value else tr("Všechny formáty")) + f"  ({number})")
        rows.sort(key=lambda b: b["title_key"])
        if sort != "title":
            key = {"author": "author_key"}.get(sort, sort)
            # Books without the value always go last.
            known = [b for b in rows if b[sort]]
            known.sort(key=lambda b: b[key], reverse=self.descending)
            rows = known + [b for b in rows if not b[sort]]
        elif self.descending:
            rows.reverse()
        self.model.show(rows)
        self.show_count()
        library = self.catalog.get("library")
        nothing = {"reading": tr("Teď nemáte nic rozečteného."), "unread": tr("Nezbývá žádná nepřečtená kniha."),
                   "read": tr("Zatím tu není žádná přečtená kniha.")}.get(status)
        if any(b["status"] == status for b in self.books):
            nothing = None  # another filter hides them
        self.empty.setText((nothing or tr("Žádná kniha neodpovídá filtru.")) if self.books else
                           tr("V této složce zatím nejsou žádné knihy.") if library else tr("Vyberte složku, ve které máte knihy."))
        self.choose.setVisible(not self.books)
        self.clear.setVisible(bool(self.books))
        self.pages.setCurrentIndex(0 if not rows else 2 if self.as_list.isChecked() else 1)

    def show_count(self, *_):
        shown, chosen = len(self.model.rows), len(self.selected(self.view()))
        self.count.setText((tr("Knih: {}").format(shown) if shown == len(self.books) else
                            tr("Knih: {} z {}").format(shown, len(self.books)))
                           + (" · " + tr("Vybráno: {}").format(chosen) if chosen > 1 else ""))

    def clear_filters(self):
        self.search.clear()
        self.status.setCurrentIndex(0)
        self.folders.setCurrentItem(self.folder_items[None])
        self.formats.setCurrentRow(0)
        self.search.setFocus()

    def view(self):
        return self.table if self.as_list.isChecked() else self.grid

    def selected(self, view):
        return [self.model.rows[row] for row in sorted({i.row() for i in view.selectedIndexes()})]

    def sort_by_column(self, column):
        key = COLUMNS[column][1]
        if key is None:
            return
        self.set_sort(key, not self.descending if key == self.sort_key else None)

    def set_sort(self, key, descending=None):
        """Without a direction, use the one people usually want: newest, best or biggest first."""
        self.sort_key, self.descending = key, SORTS[key][3] if descending is None else descending
        text = f"{tr(SORTS[key][0])}: {tr(SORTS[key][1 + self.descending])}"
        self.sort.setText(text)
        self.sort.setAccessibleName(tr("Řazení, {}").format(text))
        column = next((i for i, c in enumerate(COLUMNS) if c[1] == key), -1)
        self.table.horizontalHeader().setSortIndicator(
            column, Qt.SortOrder.DescendingOrder if self.descending else Qt.SortOrder.AscendingOrder)
        self.filter()

    def fill_sort_menu(self):
        self.sort_menu.clear()
        choices = [[(tr(name), key == self.sort_key, key, None) for key, (name, *_) in SORTS.items()],
                   [(text[:1].upper() + text[1:], down == self.descending, self.sort_key, down)
                    for down in (False, True) for text in [tr(SORTS[self.sort_key][1 + down])]]]
        for section in choices:
            group = QActionGroup(self.sort_menu)
            for name, chosen, key, down in section:
                action = self.sort_menu.addAction(name)
                action.setCheckable(True)
                action.setChecked(chosen)
                group.addAction(action)
                action.triggered.connect(lambda _=False, k=key, d=down: self.set_sort(k, d))
            self.sort_menu.addSeparator()

    # ── Actions ──
    def clicked(self, index):
        # Ctrl and Shift only select.
        if not QApplication.keyboardModifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
            self.detail(index)

    def read(self, index):
        if index.isValid():
            book = self.model.rows[index.row()]
            self.open_file(book, file_to_open(book, self.catalog.places(book["id"])), self)
            self.reload()

    def show_menu(self, view, at):
        books = self.selected(view)
        if not books:
            return
        menu, ids = QMenu(self), [b["id"] for b in books]
        if len(books) == 1:
            book = books[0]  # not its row: a scan may refresh the list while the menu is open
            places = self.catalog.places(book["id"])
            for file in book["files"]:
                if not file["missing"]:
                    menu.addAction(open_name(file, file["id"] in places)).triggered.connect(
                        lambda _=False, f=file: (self.open_file(book, f, self), self.reload()))
            menu.addAction(tr("Podrobnosti")).triggered.connect(lambda: self.show_detail(book))
            if not book["missing"]:
                menu.addAction(tr("Ukázat ve složce")).triggered.connect(lambda: show_in_folder(book["files"][0]["path"]))
            menu.addSeparator()
        states = menu.addMenu(tr("Stav") if len(books) == 1 else tr("Stav pro {} knih").format(len(books)))
        for key, name in STATUS_NAMES.items():
            states.addAction(tr(name)).triggered.connect(lambda _=False, k=key: self.change(ids, status=k))
        ratings = menu.addMenu(tr("Hodnocení") if len(books) == 1 else tr("Hodnocení pro {} knih").format(len(books)))
        for number in range(5, -1, -1):
            ratings.addAction(stars(number) + "  " + tr("{} z 5").format(number) if number else tr("Bez hodnocení")).triggered.connect(
                lambda _=False, n=number: self.change(ids, rating=n))
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(view.viewport().mapToGlobal(at))

    def change(self, ids, **values):
        try:
            self.catalog.update(*ids, **values)
        except Exception as error:
            self.failed(tr("Změnu se nepodařilo uložit"), error)
        else:
            self.statusBar().showMessage(tr("Změněno knih: {}").format(len(ids)), 5000)
        self.reload()

    def show_shortcuts(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Klávesové zkratky"))
        grid = QGridLayout(dialog)
        grid.setSpacing(0)
        grid.setContentsMargins(EDGE, 4, EDGE, EDGE)
        for row, line in enumerate(tr(SHORTCUTS).splitlines()):
            keys, _, what = line.partition("\t")
            for column, text in enumerate((keys, what) if what else (keys,)):
                cell = label(text)
                cell.setObjectName("cell" if what else "head")
                cell.setWordWrap(False)
                grid.addWidget(cell, row, column, 1, 1 if what else 2)
        run(dialog)

    def choose_library(self):
        if folder := QFileDialog.getExistingDirectory(self, tr("Složka s knihami"), self.catalog.get("library") or ""):
            self.catalog.set("library", os.path.normpath(folder))
            self.reload()
            self.scan()

    def detail(self, index):
        if index.isValid():
            self.show_detail(self.model.rows[index.row()])

    def show_detail(self, book):
        run(Detail(self, book))
        self.reload()

    def open_file(self, book, file, parent, replaced=False):
        path = file["path"]
        opened = next((reader for reader in self.readers if reader.file_id == file["id"]), None)
        if opened and not replaced:  # two windows would overwrite each other's place
            if opened.end:
                opened.close()  # it shows the closing page; read the book again
            else:
                if isinstance(parent, QDialog):
                    parent.accept()
                opened.setWindowState(opened.windowState() & ~Qt.WindowState.WindowMinimized)
                opened.raise_()
                opened.activateWindow()
                return
        if not os.path.isfile(path):
            message(parent, tr("Soubor chybí"), path, icon=QMessageBox.Icon.Warning)
            return
        if file["format"] in catalog.IN_APP:
            reader = None
            try:
                content = catalog.open_book(path, file["format"])
                where = "here" if replaced else self.where_to_open(book, file, content, parent)
                if where == "here":
                    reader = Reader(None, book["title"], content, self.catalog,
                                    file["id"], self.catalog.places(book["id"]).get(file["id"]), book)
                else:
                    content.close()
                    if not where:
                        return
            except catalog.Protected:
                message(parent, tr("Chráněná kniha"), tr("Kniha je chráněná proti kopírování (DRM). Otevřete ji v aplikaci, kde jste ji koupili."))
                return
            except Exception as error:
                yes = QMessageBox.StandardButton.Yes
                if message(parent, tr("Knihu nelze zobrazit"), explain(error) + "\n\n" + tr("Otevřít ji ve výchozím programu?"),
                           yes | QMessageBox.StandardButton.No, QMessageBox.Icon.Warning) != yes:
                    return
            if reader:
                if book["status"] == "unread":
                    self.catalog.update(book["id"], status="reading")
                self.readers.add(reader)
                reader.finished.connect(lambda: self.reader_closed(reader))
                if isinstance(parent, QDialog):
                    parent.accept()  # a modal detail would block the reader
                show_painted(reader)
                return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            message(parent, tr("Nelze otevřít"), tr("Windows nemá program pro soubory {}.").format(file["format"].upper()),
                    icon=QMessageBox.Icon.Warning)

    def where_to_open(self, book, file, content, parent):
        """Ask about a book the reader cannot show properly, until the user chooses to read it here."""
        known, this = self.catalog.get("read_here", []), [file["id"], file["size"]]  # a replaced file is asked about again
        try:
            found = content.unsupported() if this not in known else []
        except Exception:  # odd details in the file must not keep a readable book closed
            found = []
        where = ask_where(parent, book["title"], found) if found else "here"
        if found and where == "here":
            self.catalog.set("read_here", [*known, this])
        return where

    def show_changes(self):
        if QApplication.activeModalWidget():
            self.late.start()  # do not replace the list under an open dialog
        else:
            self.reload()
            self.refresh_readers()

    def refresh_readers(self):
        """Open the new version of a book whose file was replaced while it was being read, in the same place."""
        for old in [r for r in self.readers if r.file_id in self.replaced and not r.end]:
            book, file = next(((b, f) for b in self.books for f in b["files"] if f["id"] == old.file_id), (None, None))
            if not file:
                continue
            try:
                catalog.open_book(file["path"], file["format"]).close()
            except Exception:  # half copied or broken; what is on screen is still better
                continue
            old.remember()
            others = set(self.readers)
            self.open_file(book, file, self, replaced=True)
            for new in self.readers - others:
                new.restoreGeometry(old.saveGeometry())
                old.close()
        self.replaced.clear()

    def reader_closed(self, reader):
        self.readers.discard(reader)
        reader.deleteLater()
        if not QApplication.activeModalWidget():  # closing a dialog reloads the list anyway
            self.reload()

    def settings(self):
        library = lambda: [self.catalog.get(key) or None for key in ("library", "excluded", "levels")]
        before = library()
        # The look is already on screen, the preview has put it there.
        if run(Settings(self)) and library() != before:
            self.reload()
            self.scan()

    def export(self, kind):
        name, _ = QFileDialog.getSaveFileName(self, tr("Export"), f"book-catalog.{kind}", f"{kind.upper()} (*.{kind})")
        if name:
            try:
                (self.catalog.export_csv if kind == "csv" else self.catalog.export_json)(name)
                self.statusBar().showMessage(tr("Uloženo: {}").format(name), 5000)
            except OSError as error:
                self.failed(tr("Export se nepodařil"), error)

    def show_problems(self):
        lines = [f"{f['path']}\n{explain(f['error'])}\n" for b in self.books for f in b["files"] if f["error"] and not f["missing"]]
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Nečitelné soubory"))
        dialog.resize(760, 420)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(EDGE, EDGE, EDGE, EDGE)
        layout.addWidget(QPlainTextEdit("\n".join(lines), readOnly=True))
        run(dialog)

    # ── Scanning ──
    def scan(self, force=()):
        self.forced |= set(force)
        if self.thread_:
            self.again = True
            return
        if not self.catalog.get("library"):
            self.choose_library()
            return
        self.rescan.setEnabled(False)
        self.thread_ = Scan(self.folder, self.forced)
        self.forced = set()
        self.thread_.progress.connect(self.show_progress)
        self.thread_.done.connect(self.scanned)
        self.thread_.start(QThread.Priority.LowPriority)

    def show_progress(self, done, total):
        self.bar.show()
        self.bar.setMaximum(total)
        self.bar.setValue(done)

    def scanned(self, result, error):
        if self.closed:  # the result was already on its way
            return
        self.thread_.wait()
        self.thread_ = None
        self.bar.hide()
        self.rescan.setEnabled(True)
        if self.again:  # asked for meanwhile; also after an error, another library may have been chosen
            self.again = False
            self.settle.start(SETTLE_MS)
        if isinstance(error, catalog.LibraryUnavailable):
            self.statusBar().showMessage(tr("Složka s knihami není dostupná: {}. Katalog zůstává beze změny.").format(error))
            return
        if error:
            self.failed(tr("Načtení knihovny se nepodařilo"), error)
            return
        watched, folders = set(self.watcher.directories()), set(result["folders"])
        if gone := watched - folders:
            self.watcher.removePaths(list(gone))
        self.to_watch = list(folders - watched)
        self.watch_more()
        parts = [f"{name}: {result[key]}" for key, name in (("added", tr("nové")), ("updated", tr("změněné")), ("missing", tr("chybějící")))
                 if result[key]]
        if result["busy"]:
            parts.append(tr("zatím nedostupné: {}").format(len(result["busy"])))
        if result["unreadable"]:
            parts.append(tr("nepřístupné složky: {}").format(len(result["unreadable"])))
        self.statusBar().showMessage(tr("Načteno.") + " " + ", ".join(parts), 8000)
        if result["added"] or result["updated"] or result["missing"] or self.moved_since_load():
            self.replaced |= result["changed"]
            self.show_changes()
        self.retries = self.retries + 1 if result["busy"] else 0
        if 0 < self.retries <= 5:
            self.settle.start(SETTLE_MS)

    def watch_more(self):
        """A few folders at a time: on a network disk all of them at once would freeze the window for a second."""
        if self.to_watch:
            self.watcher.addPaths(self.to_watch[:10])
            del self.to_watch[:10]
            QTimer.singleShot(5, self, self.watch_more)

    def moved_since_load(self):
        state = lambda books: ({f["path"]: f["missing"] for b in books for f in b["files"]},
                               {b["id"]: b["cover_key"] for b in books})
        return state(self.books) != state(self.catalog.books())

    def closeEvent(self, event):
        if self.closed:  # a second click on the cross while the first one was waiting for the scan
            return
        self.closed = True
        for reader in list(self.readers):
            reader.close()
        self.catalog.set("view", {"list": self.as_list.isChecked(), "sort": self.sort_key,
                                  "descending": self.descending, "splitter": self.splitter.sizes(),
                                  "geometry": bytes(self.saveGeometry().data()).hex()})
        self.to_watch.clear()
        self.watcher.directoryChanged.disconnect()
        QApplication.styleHints().colorSchemeChanged.disconnect(self.system_theme_changed)
        self.settle.stop()
        self.late.stop()
        if self.thread_:
            self.thread_.done.disconnect()  # nobody is left to show the result
            self.thread_.requestInterruption()
            self.thread_.wait()
        self.catalog.close()
        event.accept()


def report_errors(folder):
    """The application runs without a console, so an unexpected error would leave no trace."""
    seen = set()

    def report(*error):
        text = "".join(traceback.format_exception(*error))
        if text in seen:  # painting can fail many times a second
            return
        seen.add(text)
        try:
            with open(folder / "errors.log", "a", encoding="utf-8") as log:
                log.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
        except OSError:
            pass
        QTimer.singleShot(0, lambda: message(None, "Book Catalog", tr("Neočekávaná chyba. Podrobnosti jsou v souboru {}.").format(
            folder / "errors.log") + f"\n\n{error[0].__name__}: {error[1]}", icon=QMessageBox.Icon.Warning))
    sys.excepthook = report


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    apply_theme("system")
    set_language("system")  # until the catalog with the setting is open
    QPixmapCache.setCacheLimit(200 * 1024)  # about 1,200 covers
    folder = catalog.data_folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        report_errors(folder)
        lock = QLockFile(str(folder / "app.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            message(None, "Book Catalog", tr("Aplikace už běží."))
            return 0
        window = Window(folder, catalog.prepare(folder))
    except Exception as error:
        message(None, "Book Catalog", tr("Aplikaci se nepodařilo spustit.") + f"\n\n{error}", icon=QMessageBox.Icon.Critical)
        return 1
    show_painted(window)
    return app.exec()
