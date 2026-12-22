"""The window. All data work lives in catalog.py."""
import html
import os
import pathlib
import subprocess
import sys
import unicodedata

from PySide6.QtCore import (QAbstractTableModel, QCollator, QFile, QFileSystemWatcher, QLocale, QLockFile, QModelIndex,
                            QPoint, QRect, QSize, Qt, QThread, QTimer, QUrl, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QImage, QKeySequence, QPainter,
                           QPixmap, QPixmapCache, QShortcut, QTextDocument)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSplitter, QStackedWidget, QStyle, QStyledItemDelegate,
                               QTableView, QTextBrowser, QToolButton, QVBoxLayout, QWidget)

import catalog

HERE = pathlib.Path(__file__).parent
ACCENT = "#2c5f2e"
BADGES = {"epub": ("#dcfce7", "#166534"), "pdf": ("#fee2e2", "#991b1b"), "mobi": ("#dbeafe", "#1e40af"),
          "docx": ("#ede9fe", "#5b21b6")}
KINDLE_BADGE = ("#fef3c7", "#92400e")
STATUS_NAMES = {"unread": "Nepřečteno", "reading": "Rozečteno", "read": "Přečteno"}
SETTLE_MS = 3000  # wait for copying to finish before looking at a changed folder
SORTS = [("title", "Název"), ("author", "Autor"), ("year", "Rok"), ("rating", "Hodnocení"), ("size", "Velikost"),
         ("added", "Přidáno")]
COLUMNS = [("Název", "title"), ("Autor", "author"), ("Rok", "year"), ("Formáty", None), ("Stav", None),
           ("Složka", None), ("Velikost", "size"), ("Hodnocení", "rating")]

STYLE = f"""
* {{ font-family: 'Segoe UI'; font-size: 13px; }}
QMainWindow, QDialog {{ background: #ffffff; }}
QLineEdit, QPlainTextEdit, QComboBox {{ border: 1px solid #d9d9d9; border-radius: 6px; padding: 5px 8px; background: #fff; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}
QPushButton, QToolButton {{ border: 1px solid #d9d9d9; border-radius: 6px; padding: 5px 11px; background: #f6f6f4; }}
QPushButton:hover, QToolButton:hover {{ background: #e8f0e8; }}
QPushButton:focus, QToolButton:focus {{ border-color: {ACCENT}; }}
QPushButton:checked, QToolButton:checked, QPushButton#primary, QToolButton#primary {{ background: {ACCENT}; color: white; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QPushButton:disabled {{ color: #999; }}
QListWidget {{ border: none; background: #fdfcfa; outline: none; }}
QListWidget::item {{ padding: 6px 10px; border-radius: 4px; color: #222; }}
QListWidget::item:selected {{ background: #dfeadf; color: {ACCENT}; }}
QTableView {{ border: none; gridline-color: #eee; selection-background-color: #dfeadf; selection-color: #222; }}
QListView#grid {{ border: none; background: #e8e8e8; }}
"""


def folded(text):
    """Lower case without accents, so that 'capek' finds 'Čapek'."""
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").casefold()) if not unicodedata.combining(c))


def size_text(size):
    return f"{size / 1024:.0f} KB" if size < 1 << 20 else f"{size / (1 << 20):.1f} MB".replace(".", ",")


def stars(rating):
    return "★" * rating + "☆" * (5 - rating)


def label(text="", **style):
    """Labels guess rich text by default; text from books must never be treated as HTML."""
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    if style:
        widget.setStyleSheet(";".join(f"{k.replace('_', '-')}:{v}" for k, v in style.items()))
    return widget


def message(parent, title, text, buttons=QMessageBox.StandardButton.Ok, icon=QMessageBox.Icon.Information):
    box = QMessageBox(icon, title, text, buttons, parent)
    box.setTextFormat(Qt.TextFormat.PlainText)
    return box.exec()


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
            return COLUMNS[section][0]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        book = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return [book["title"] + (" (chybí)" if book["missing"] else ""), book["author"] or "", str(book["year"] or ""),
                    ", ".join(book["formats"]).upper(), STATUS_NAMES[book["status"]], book["folder"],
                    size_text(book["size"]), stars(book["rating"])][index.column()]
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f"{book['title']}, {book['author'] or 'neznámý autor'}, {', '.join(book['formats'])}"


def cover_pixmap(book, size):
    if not book["cover"]:
        return None
    key = f"{book['cover_key']}-{size.width()}"
    pixmap = QPixmap()
    if not QPixmapCache.find(key, pixmap):
        pixmap = QPixmap(book["cover"])
        if pixmap.isNull():
            return None
        pixmap = pixmap.scaled(size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        QPixmapCache.insert(key, pixmap)
    return pixmap


class CardDelegate(QStyledItemDelegate):
    CARD = QSize(190, 344)
    COVER = QSize(174, 236)
    text_color = None

    def sizeHint(self, option, index):
        return self.CARD

    def paint(self, painter, option, index):
        book = index.model().rows[index.row()]
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRect(option.rect.topLeft(), self.CARD).adjusted(8, 8, -8, -8)
        focused = option.state & QStyle.StateFlag.State_HasFocus
        hover = option.state & QStyle.StateFlag.State_MouseOver
        painter.setPen(QColor(ACCENT if focused or hover else "#d4d4d0"))
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(card, 10, 10)

        area = QRect(card.left() + 1, card.top() + 1, card.width() - 2, 226)
        painter.fillRect(area.adjusted(0, 8, 0, 0), QColor("#8a9a8a"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#8a9a8a"))
        painter.drawRoundedRect(area, 9, 9)
        if book["missing"]:
            painter.setOpacity(0.4)
        if pixmap := cover_pixmap(book, area.size()):
            target = QRect(QPoint(0, 0), pixmap.size())
            target.moveCenter(area.center())
            painter.drawPixmap(target, pixmap)
        else:
            painter.setPen(QColor("white"))
            painter.setFont(QFont("Georgia", 30, QFont.Weight.Bold))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, book["title"][:1].upper())
        painter.setOpacity(1)

        x = area.right() - 5
        for fmt in reversed(book["formats"]):
            x = self.badge(painter, x, area.top() + 6, fmt.upper(), *BADGES.get(fmt, KINDLE_BADGE)) - 4
        if book["missing"]:
            self.badge(painter, area.right() - 5, area.bottom() - 24, "SOUBOR CHYBÍ", "#991b1b", "#ffffff")
        elif book["status"] != "unread":
            self.badge(painter, area.right() - 5, area.bottom() - 24, STATUS_NAMES[book["status"]], ACCENT, "#ffffff")

        text = QRect(card.left() + 10, area.bottom() + 8, card.width() - 20, 36)
        color = QColor(self.text_color or "#1a1a1a")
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
                         metrics.elidedText(book["author"] or "Neznámý autor", Qt.TextElideMode.ElideRight, line.width()))
        line.translate(0, 19)
        painter.drawText(line, Qt.AlignmentFlag.AlignLeft, str(book["year"] or ""))
        painter.setPen(QColor("#b7791f"))
        painter.drawText(line, Qt.AlignmentFlag.AlignRight, stars(book["rating"]))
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
    def badge(painter, right, top, text, background, foreground):
        font = QFont("Segoe UI")
        font.setPixelSize(10)
        font.setBold(True)
        width = QFontMetrics(font).horizontalAdvance(text) + 12
        rect = QRect(right - width, top, width, 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(QColor(foreground))
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
        return rect.left()


class Grid(QListView):
    def __init__(self):
        super().__init__(objectName="grid")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setSpacing(6)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.cards = CardDelegate(self)
        self.setItemDelegate(self.cards)
        self.picture = QPixmap()
        self.scaled = QPixmap()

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
    book = None
    chapter = 0

    def loadResource(self, kind, url):
        if self.book and kind == QTextDocument.ResourceType.ImageResource.value:
            try:
                data = self.book.resource(self.chapter, url.toString(QUrl.ComponentFormattingOption.FullyEncoded))
            except Exception:
                data = None
            image = QImage.fromData(data) if data else QImage()
            width = max(200, self.viewport().width() - 2 * int(self.document().documentMargin()) - 20)
            return image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation) if image.width() > width else image
        return b""


class Reader(QDialog):
    def __init__(self, parent, title, book):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle(title)
        self.resize(860, 900)
        self.book = book
        self.page = Page()
        self.page.book = book
        self.page.setOpenLinks(False)
        self.page.setFrameShape(QTextBrowser.Shape.NoFrame)
        self.page.setStyleSheet("QTextBrowser { background: #faf9f7; color: #1a1a1a; font-family: Georgia; font-size: 18px; }")
        self.page.document().setDocumentMargin(48)
        self.page.document().setDefaultStyleSheet(f"a {{ color: {ACCENT}; }}")
        self.page.anchorClicked.connect(self.follow)
        self.back, self.forward = QPushButton("← Předchozí"), QPushButton("Další →")
        self.position = label()
        self.position.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.back.clicked.connect(lambda: self.go(self.page.chapter - 1))
        self.forward.clicked.connect(lambda: self.go(self.page.chapter + 1))
        for keys, step in (("Ctrl+Left", -1), ("Ctrl+Right", 1)):
            QShortcut(QKeySequence(keys), self, lambda step=step: self.go(self.page.chapter + step))
        bar = QHBoxLayout()
        bar.addWidget(self.back)
        bar.addWidget(self.position, 1)
        bar.addWidget(self.forward)
        layout = QVBoxLayout(self)
        layout.addWidget(self.page, 1)
        layout.addLayout(bar)
        self.go(0)
        self.finished.connect(lambda: book.close())

    def go(self, chapter, anchor=""):
        if not 0 <= chapter < len(self.book.chapters):
            return
        self.page.chapter = chapter
        try:
            text = self.book.html(chapter)
        except Exception as error:
            text = "<p>Tuto část knihy nelze zobrazit: " + html.escape(str(error)) + "</p>"
        self.page.setHtml(text)
        self.position.setText(f"{chapter + 1} / {len(self.book.chapters)}")
        self.back.setEnabled(chapter > 0)
        self.forward.setEnabled(chapter + 1 < len(self.book.chapters))
        if anchor:
            self.page.scrollToAnchor(anchor)
        self.page.setFocus()

    def follow(self, url):
        target = self.book.link(self.page.chapter, url.toString(QUrl.ComponentFormattingOption.FullyEncoded))
        if target:
            self.go(*target)


# ── Book detail ───────────────────────────────────────────────────────────

class Detail(QDialog):
    def __init__(self, window, book):
        super().__init__(window)
        self.window_, self.catalog, self.book = window, window.catalog, book
        self.setWindowTitle(book["title"])
        self.resize(820, 620)
        present = [f for f in book["files"] if not f["missing"]]

        cover = QLabel()
        cover.setFixedWidth(260)
        cover.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        if pixmap := cover_pixmap(book, QSize(260, 380)):
            cover.setPixmap(pixmap)
        else:
            cover.setText("Bez obálky")

        self.title, self.author = QLineEdit(book["title"]), QLineEdit(book["author"] or "")
        self.title.setPlaceholderText("Prázdné = název ze souboru")
        self.author.setPlaceholderText("Prázdné = autor ze souboru")
        self.status = QComboBox()
        for key, name in STATUS_NAMES.items():
            self.status.addItem(name, key)
        self.status.setCurrentIndex(catalog.STATUSES.index(book["status"]))
        self.rating = book["rating"]
        self.stars = [QToolButton() for _ in range(5)]
        row = QHBoxLayout()
        for number, button in enumerate(self.stars, 1):
            button.setAccessibleName(f"Hodnocení {number} z 5")
            button.setStyleSheet("QToolButton { border: none; background: transparent; font-size: 22px; padding: 0; color: #b7791f; }"
                                 "QToolButton:focus { background: #f3ead8; }")
            button.clicked.connect(lambda _=False, n=number: self.rate(n))
            row.addWidget(button)
        row.addStretch()
        self.show_stars()

        info = [book["series"] and book["series"] + (f" #{book['series_index']:g}" if book["series_index"] is not None else ""),
                book["publisher"], str(book["year"] or ""), book["language"], f"složka {book['folder']}"]
        self.notes = QPlainTextEdit(book["notes"])
        self.notes.setPlaceholderText("Poznámky")
        self.notes.setMaximumHeight(110)
        self.timer = QTimer(self, singleShot=True, interval=500)
        self.timer.timeout.connect(self.save)
        self.notes.textChanged.connect(self.timer.start)
        self.title.editingFinished.connect(self.save)
        self.author.editingFinished.connect(self.save)
        self.status.currentIndexChanged.connect(self.save)

        form = QFormLayout()
        form.addRow("Název", self.title)
        form.addRow("Autor", self.author)
        form.addRow("Stav", self.status)
        form.addRow("Hodnocení", row)
        right = QVBoxLayout()
        right.addLayout(form)
        right.addWidget(label(" · ".join(filter(None, info)), color="#666"))
        for file in book["files"]:
            note = " (soubor chybí)" if file["missing"] else f" (nepodařilo se přečíst: {file['error']})" if file["error"] else ""
            line = label(f"{file['format'].upper()} · {size_text(file['size'])} · {os.path.basename(file['path'])}{note}", color="#666")
            right.addWidget(line)
        right.addWidget(self.notes)
        description = QPlainTextEdit(book["description"] or "Bez popisu.")
        description.setReadOnly(True)
        right.addWidget(description, 1)

        actions = QHBoxLayout()
        if present:
            opener = QToolButton(objectName="primary")
            opener.setText(self.open_name(present[0]))
            opener.clicked.connect(lambda: self.open(present[0]))
            if len(present) > 1:
                opener.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
                opener.setStyleSheet("QToolButton { padding-right: 26px; } QToolButton::menu-button { width: 20px; }")
                opener.setMenu(self.file_menu(present, self.open_name, self.open))
            actions.addWidget(opener)
            self.add_action(actions, "Ukázat ve složce", lambda: show_in_folder(present[0]["path"]))
            self.add_action(actions, "Načíst znovu", self.rescan)
        actions.addStretch()
        if not present:
            self.add_action(actions, "Odebrat z katalogu", self.forget)
        elif len(present) == 1:
            self.add_action(actions, "Smazat…", lambda: self.delete(present))
        else:
            button = QPushButton("Smazat…")
            menu = self.file_menu(present, lambda f: f"Jen {f['format'].upper()}", lambda f: self.delete([f]))
            menu.addSeparator()
            menu.addAction("Všechny formáty").triggered.connect(lambda: self.delete(present))
            button.setMenu(menu)
            actions.addWidget(button)
        self.add_action(actions, "Zavřít", self.accept)

        top = QHBoxLayout()
        top.addWidget(cover)
        top.addSpacing(12)
        top.addLayout(right, 1)
        layout = QVBoxLayout(self)
        layout.addLayout(top, 1)
        layout.addLayout(actions)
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

    @staticmethod
    def open_name(file):
        return ("Číst " if file["format"] in ("epub", "mobi", "azw") else "Otevřít ") + file["format"].upper()

    def show_stars(self):
        for number, button in enumerate(self.stars, 1):
            button.setText("★" if number <= self.rating else "☆")

    def rate(self, number):
        self.rating = 0 if number == self.rating else number
        self.show_stars()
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
        except Exception as error:
            self.window_.failed("Změnu se nepodařilo uložit", error)

    def open(self, file):
        self.save()
        self.window_.open_file(self.book, file, self)

    def rescan(self):
        self.accept()
        self.window_.scan(force={f["id"] for f in self.book["files"]})

    def forget(self):
        yes = QMessageBox.StandardButton.Yes
        if message(self, "Odebrat z katalogu", "Soubory knihy chybí. Odebrat ji i s hodnocením a poznámkou?",
                   yes | QMessageBox.StandardButton.No, QMessageBox.Icon.Question) == yes:
            self.catalog.forget_files([f["id"] for f in self.book["files"]])
            self.book["gone"] = True
            self.accept()

    def delete(self, files):
        self.save()
        names = "\n".join(os.path.basename(f["path"]) for f in files)
        last = len(files) == len(self.book["files"])
        yes = QMessageBox.StandardButton.Yes
        if message(self, "Přesunout do Koše", f"Přesunout do Koše?\n\n{names}"
                   + ("\n\nKniha zmizí z katalogu i s hodnocením a poznámkou." if last else ""),
                   yes | QMessageBox.StandardButton.No, QMessageBox.Icon.Question) != yes:
            return
        gone = [f["id"] for f in files if move_to_trash(f["path"])]
        self.catalog.forget_files(gone)
        if len(gone) < len(files):
            message(self, "Koš", "Některé soubory se nepodařilo přesunout do Koše. Zůstaly na místě.",
                    icon=QMessageBox.Icon.Warning)
        self.book["gone"] = last and len(gone) == len(files)
        self.accept()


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
        self.setWindowTitle("Nastavení")
        self.resize(560, 420)
        self.catalog = window.catalog
        self.library = QLineEdit(self.catalog.get("library") or "", readOnly=True)
        self.picture = QLineEdit(self.catalog.get("picture") or "", readOnly=True)
        self.excluded = QPlainTextEdit("\n".join(self.catalog.get("excluded", [])))
        self.colors = {}
        form = QFormLayout(self)
        form.addRow("Složka s knihami", self.row(self.library, ("Vybrat…", self.pick_library)))
        form.addRow("Vynechané složky\n(jeden název na řádek)", self.excluded)
        form.addRow("Obrázek na pozadí", self.row(self.picture, ("Vybrat…", self.pick_picture), ("Zrušit", self.picture.clear)))
        for key, text, default in (("background", "Barva pozadí", "#e8e8e8"), ("text", "Barva textu karet", "#1a1a1a")):
            value = self.catalog.get(key)
            check, button = QCheckBox("Vlastní"), QPushButton()
            check.setChecked(bool(value))
            self.colors[key] = [check, button, value or default]
            self.paint_button(key)
            button.clicked.connect(lambda _=False, k=key: self.pick_color(k))
            form.addRow(text, self.row(check, button))
        buttons = QDialogButtonBox()
        buttons.addButton("Uložit", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Zrušit", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @staticmethod
    def row(*parts):
        layout = QHBoxLayout()
        for part in parts:
            if isinstance(part, tuple):
                button = QPushButton(part[0])
                button.clicked.connect(lambda _=False, action=part[1]: action())
                part = button
            layout.addWidget(part)
        return layout

    def pick_library(self):
        if folder := QFileDialog.getExistingDirectory(self, "Složka s knihami", self.library.text()):
            self.library.setText(os.path.normpath(folder))

    def pick_picture(self):
        name, _ = QFileDialog.getOpenFileName(self, "Obrázek na pozadí", self.picture.text(),
                                              "Obrázky (*.jpg *.jpeg *.png *.webp *.bmp)")
        if name:
            self.picture.setText(os.path.normpath(name))

    def paint_button(self, key):
        _, button, color = self.colors[key]
        button.setText(color)
        button.setStyleSheet(f"border-left: 26px solid {color};")

    def pick_color(self, key):
        color = QColorDialog.getColor(QColor(self.colors[key][2]), self, "Barva")
        if color.isValid():
            self.colors[key][2] = color.name()
            self.colors[key][0].setChecked(True)
            self.paint_button(key)

    def save(self):
        self.catalog.set("library", self.library.text() or None)
        self.catalog.set("excluded", [s.strip() for s in self.excluded.toPlainText().splitlines() if s.strip()])
        self.catalog.set("picture", self.picture.text() or None)
        for key, (check, _, color) in self.colors.items():
            self.catalog.set(key, color if check.isChecked() else None)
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
        self.setWindowTitle("Book Catalog")
        self.setWindowIcon(QIcon(str(HERE / "assets" / "icon.png")))
        self.resize(1400, 900)
        self.setMinimumSize(900, 600)
        self.books, self.thread_, self.again, self.retries, self.readers = [], None, False, 0, set()
        self.collator = QCollator(QLocale())
        self.collator.setNumericMode(True)
        self.collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.model = Books()
        self.build()
        self.watcher = QFileSystemWatcher(self)
        self.settle = QTimer(self, singleShot=True)
        self.watcher.directoryChanged.connect(lambda _: self.settle.start(SETTLE_MS))
        self.settle.timeout.connect(self.scan)
        self.customize()
        self.reload()
        if warning:
            QTimer.singleShot(0, lambda: message(self, "Katalog", warning, icon=QMessageBox.Icon.Warning))
        if self.catalog.get("library"):
            self.settle.start(0)

    def build(self):
        self.search = QLineEdit(placeholderText="Hledat název, autora, sérii…", clearButtonEnabled=True)
        self.search.textChanged.connect(self.filter)
        QShortcut(QKeySequence.StandardKey.Find, self, self.search.setFocus)
        self.status = QComboBox()
        self.status.addItem("Všechny stavy", None)
        for key, name in STATUS_NAMES.items():
            self.status.addItem(name, key)
        self.status.currentIndexChanged.connect(self.filter)
        self.sort = QComboBox()
        for key, name in SORTS:
            self.sort.addItem(f"Řadit: {name}", key)
        self.sort.currentIndexChanged.connect(self.filter)
        self.descending = QPushButton("↑", checkable=True)
        self.descending.setAccessibleName("Obrátit řazení")
        self.descending.toggled.connect(lambda on: (self.descending.setText("↓" if on else "↑"), self.filter()))
        self.as_list = QPushButton("Seznam", checkable=True)
        self.as_list.toggled.connect(lambda: self.filter())
        self.rescan = QPushButton("Načíst knihovnu")
        self.rescan.clicked.connect(lambda: self.scan())
        export = QPushButton("Export")
        menu = QMenu(export)
        menu.addAction("CSV (Excel)").triggered.connect(lambda: self.export("csv"))
        menu.addAction("JSON").triggered.connect(lambda: self.export("json"))
        export.setMenu(menu)
        settings = QPushButton("Nastavení")
        settings.clicked.connect(self.settings)
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 10, 12, 10)
        bar.addWidget(self.search, 1)
        for widget in (self.status, self.sort, self.descending, self.as_list, self.rescan, export, settings):
            bar.addWidget(widget)

        self.folders, self.formats = QListWidget(), QListWidget()
        side = QWidget()
        column = QVBoxLayout(side)
        column.setContentsMargins(8, 4, 8, 8)
        for title, box, stretch in (("SLOŽKY", self.folders, 3), ("FORMÁTY", self.formats, 2)):
            column.addWidget(label(title, color="#888", font_size="11px"))
            column.addWidget(box, stretch)
            box.currentRowChanged.connect(self.filter)

        self.grid = Grid()
        self.grid.setModel(self.model)
        self.grid.clicked.connect(self.detail)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().sectionClicked.connect(self.sort_by_column)
        for column_index, width in ((1, 220), (2, 60), (3, 130), (4, 100), (5, 160), (6, 80), (7, 100)):
            self.table.setColumnWidth(column_index, width)
        self.table.clicked.connect(self.detail)
        for view in (self.grid, self.table):
            for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                QShortcut(QKeySequence(key), view, lambda v=view: self.detail(v.currentIndex()),
                          context=Qt.ShortcutContext.WidgetShortcut)

        self.empty = label("", font_size="16px", color="#666")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.choose = QPushButton("Vybrat složku s knihami…", objectName="primary")
        self.choose.clicked.connect(self.settings)
        blank = QWidget()
        middle = QVBoxLayout(blank)
        middle.addStretch()
        middle.addWidget(self.empty)
        middle.addWidget(self.choose, 0, Qt.AlignmentFlag.AlignCenter)
        middle.addStretch()
        self.pages = QStackedWidget()
        for page in (blank, self.grid, self.table):
            self.pages.addWidget(page)

        splitter = QSplitter()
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
        message(self, "Chyba", f"{what}.\n\n{error}", icon=QMessageBox.Icon.Warning)

    def customize(self):
        self.grid.customize(self.catalog.get("picture"), self.catalog.get("background"), self.catalog.get("text"))

    def reload(self):
        self.books = self.catalog.books()
        for book in self.books:
            book["search"] = folded(" ".join(filter(None, (book["title"], book["author"], book["series"]))))
            book["title_key"] = self.collator.sortKey(book["title"])
            book["author_key"] = self.collator.sortKey(catalog.author_sort(book["author"]))
        self.sidebar(self.folders, "Všechny knihy", [[b["folder"]] for b in self.books], str)
        self.sidebar(self.formats, "Všechny formáty", [b["formats"] for b in self.books], str.upper)
        errors = sum(bool(f["error"]) and not f["missing"] for b in self.books for f in b["files"])
        self.problems.setText(f"Nečitelné soubory: {errors}")
        self.problems.setVisible(errors > 0)
        self.filter()

    def sidebar(self, box, everything, groups, name):
        chosen = box.currentItem().data(Qt.ItemDataRole.UserRole) if box.currentItem() else None
        counts = {}
        for group in groups:
            for value in group:
                counts[value] = counts.get(value, 0) + 1
        box.blockSignals(True)
        box.clear()
        for value, count in [(None, len(groups)), *sorted(counts.items(), key=lambda c: (-c[1], c[0].casefold()))]:
            item = QListWidgetItem(f"{everything if value is None else name(value)}  ({count})")
            item.setData(Qt.ItemDataRole.UserRole, value)
            box.addItem(item)
            if value == chosen:
                box.setCurrentItem(item)
        if box.currentRow() < 0:
            box.setCurrentRow(0)
        box.blockSignals(False)

    def filter(self, *_):
        words = folded(self.search.text()).split()
        folder, fmt = (box.currentItem().data(Qt.ItemDataRole.UserRole) if box.currentItem() else None
                       for box in (self.folders, self.formats))
        status, sort = self.status.currentData(), self.sort.currentData()
        rows = [b for b in self.books if (folder is None or b["folder"] == folder) and (fmt is None or fmt in b["formats"])
                and (status is None or b["status"] == status) and all(w in b["search"] for w in words)]
        rows.sort(key=lambda b: b["title_key"])
        if sort != "title":
            key = {"author": "author_key"}.get(sort, sort)
            # Books without the value always go last.
            known = [b for b in rows if b[sort]]
            known.sort(key=lambda b: b[key], reverse=self.descending.isChecked())
            rows = known + [b for b in rows if not b[sort]]
        elif self.descending.isChecked():
            rows.reverse()
        self.model.show(rows)
        self.count.setText(f"Knih: {len(rows)}" + (f" z {len(self.books)}" if len(rows) != len(self.books) else ""))
        library = self.catalog.get("library")
        self.empty.setText("Žádná kniha neodpovídá filtru." if self.books else
                           "V této složce zatím nejsou žádné knihy." if library else "Vyberte složku, ve které máte knihy.")
        self.choose.setVisible(not self.books)
        self.pages.setCurrentIndex(0 if not rows else 2 if self.as_list.isChecked() else 1)

    def sort_by_column(self, column):
        key = COLUMNS[column][1]
        if key is None:
            return
        index = self.sort.findData(key)
        if index == self.sort.currentIndex():
            self.descending.toggle()
        else:
            self.sort.setCurrentIndex(index)

    # ── Actions ──
    def detail(self, index):
        if index.isValid():
            Detail(self, self.model.rows[index.row()]).exec()
            self.reload()

    def open_file(self, book, file, parent):
        path = file["path"]
        if not os.path.isfile(path):
            message(parent, "Soubor chybí", path, icon=QMessageBox.Icon.Warning)
            return
        if file["format"] in ("epub", "mobi", "azw"):
            try:
                reader = Reader(None, book["title"], catalog.open_book(path, file["format"]))
            except catalog.Protected:
                message(parent, "Chráněná kniha", "Kniha je chráněná proti kopírování (DRM). Otevřete ji v aplikaci, kde jste ji koupili.")
                return
            except Exception as error:
                yes = QMessageBox.StandardButton.Yes
                if message(parent, "Knihu nelze zobrazit", f"{error}\n\nOtevřít ji ve výchozím programu?",
                           yes | QMessageBox.StandardButton.No, QMessageBox.Icon.Warning) != yes:
                    return
            else:
                self.readers.add(reader)
                reader.finished.connect(lambda: self.readers.discard(reader))
                if isinstance(parent, QDialog):
                    parent.accept()  # a modal detail would block the reader
                reader.show()
                return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            message(parent, "Nelze otevřít", f"Windows nemá program pro soubory {file['format'].upper()}.",
                    icon=QMessageBox.Icon.Warning)

    def settings(self):
        if Settings(self).exec():
            self.customize()
            self.reload()
            self.scan()

    def export(self, kind):
        name, _ = QFileDialog.getSaveFileName(self, "Export", f"book-catalog.{kind}", f"{kind.upper()} (*.{kind})")
        if name:
            try:
                (self.catalog.export_csv if kind == "csv" else self.catalog.export_json)(name)
                self.statusBar().showMessage(f"Uloženo: {name}", 5000)
            except OSError as error:
                self.failed("Export se nepodařil", error)

    def show_problems(self):
        lines = [f"{f['path']}\n    {f['error']}" for b in self.books for f in b["files"] if f["error"] and not f["missing"]]
        dialog = QDialog(self)
        dialog.setWindowTitle("Nečitelné soubory")
        dialog.resize(760, 420)
        text = QPlainTextEdit("\n".join(lines), readOnly=True)
        QVBoxLayout(dialog).addWidget(text)
        dialog.exec()

    # ── Scanning ──
    def scan(self, force=()):
        if self.thread_:
            self.again = True
            return
        if not self.catalog.get("library"):
            self.settings()
            return
        self.rescan.setEnabled(False)
        self.thread_ = Scan(self.folder, force)
        self.thread_.progress.connect(self.show_progress)
        self.thread_.done.connect(self.scanned)
        self.thread_.start(QThread.Priority.LowPriority)

    def show_progress(self, done, total):
        self.bar.show()
        self.bar.setMaximum(total)
        self.bar.setValue(done)

    def scanned(self, result, error):
        self.thread_.wait()
        self.thread_ = None
        self.bar.hide()
        self.rescan.setEnabled(True)
        if isinstance(error, catalog.LibraryUnavailable):
            self.statusBar().showMessage(f"Složka s knihami není dostupná: {error}. Katalog zůstává beze změny.")
            return
        if error:
            self.failed("Načtení knihovny se nepodařilo", error)
            return
        if watched := self.watcher.directories():
            self.watcher.removePaths(watched)
        self.watcher.addPaths(result["folders"])
        parts = [f"{name}: {result[key]}" for key, name in (("added", "nové"), ("updated", "změněné"), ("missing", "chybějící"))
                 if result[key]]
        if result["busy"]:
            parts.append(f"zatím nedostupné: {len(result['busy'])}")
        if result["unreadable"]:
            parts.append(f"nepřístupné složky: {len(result['unreadable'])}")
        self.statusBar().showMessage("Načteno. " + ", ".join(parts), 8000)
        if result["added"] or result["updated"] or result["missing"] or self.moved_since_load():
            if QApplication.activeModalWidget():
                self.settle.start(SETTLE_MS)  # do not replace the list under an open dialog, look again later
            else:
                self.reload()
        self.retries = self.retries + 1 if result["busy"] else 0
        if self.again or 0 < self.retries <= 5:
            self.again = False
            self.settle.start(SETTLE_MS)

    def moved_since_load(self):
        known = {f["path"]: f["missing"] for b in self.books for f in b["files"]}
        return known != {f["path"]: f["missing"] for b in self.catalog.books() for f in b["files"]}

    def closeEvent(self, event):
        for reader in list(self.readers):
            reader.close()
        self.watcher.directoryChanged.disconnect()
        self.settle.stop()
        if self.thread_:
            self.thread_.done.disconnect()  # nobody is left to show the result
            self.thread_.requestInterruption()
            self.thread_.wait()
        self.catalog.close()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyleSheet(STYLE)
    QPixmapCache.setCacheLimit(60 * 1024)
    folder = catalog.data_folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(folder / "app.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            message(None, "Book Catalog", "Aplikace už běží.")
            return 0
        window = Window(folder, catalog.prepare(folder))
    except Exception as error:
        message(None, "Book Catalog", f"Aplikaci se nepodařilo spustit.\n\n{error}", icon=QMessageBox.Icon.Critical)
        return 1
    window.show()
    return app.exec()
