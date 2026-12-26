"""Colours, style sheet, icons and fonts."""
import ctypes
import functools
import pathlib

from PySide6.QtCore import QSize, QT_TR_NOOP, QTimer, Qt
from PySide6.QtGui import QFontDatabase, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton

HERE = pathlib.Path(__file__).parent
SERIF, SANS = ("Literata", "Vollkorn", "Georgia"), ("Source Sans 3", "Segoe UI")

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
