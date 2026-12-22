"""Run with: .venv\\Scripts\\python -m unittest"""
import hashlib
import os
import pathlib
import sqlite3
import struct
import tempfile
import time
import unittest
from unittest import mock
import zipfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QBuffer, QEventLoop, QIODevice, QPoint, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QAccessible, QColor, QImage, QTextDocument, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QLabel, QToolButton, QWidget

import app
import catalog

qt = QApplication([])


def picture(kind="PNG", width=600, height=900):
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.darkGreen)
    out = QBuffer()
    out.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(out, kind)
    return bytes(out.data())


def make_epub(path, title="Kniha", authors=("Karel Čapek",), description="", body="<p>Ahoj</p>", prefix="", extra=()):
    p = prefix
    creators = "".join(f"<dc:creator>{a}</dc:creator>" for a in authors)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="O/b.opf"/></rootfiles></container>')
        z.writestr("O/b.opf", f"""<{p}package xmlns:dc="d" xmlns:opf="o"><{p}metadata><dc:title>{title}</dc:title>{creators}
            <dc:description>{description}</dc:description></{p}metadata><{p}manifest>
            <{p}item id="c" href="c%201.xhtml" media-type="application/xhtml+xml"/>
            <{p}item id="i" href="img/cover.png" media-type="image/png"/></{p}manifest>
            <{p}spine><{p}itemref idref="c"/></{p}spine></{p}package>""")
        z.writestr("O/c 1.xhtml", f"<html><head><title/></head><body>{body}</body></html>")
        z.writestr("O/img/cover.png", picture())
        for name, data in extra:
            z.writestr(name, data)


def make_pdf(path, title="PDF kniha", author="Autor"):
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
               "<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 300]>>", f"<</Title({title})/Author({author})>>"]
    data, offsets = "%PDF-1.4\n", []
    for number, content in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{number} 0 obj{content}endobj\n"
    start = len(data)
    data += "xref\n0 5\n0000000000 65535 f \n" + "".join(f"{o:010} 00000 n \n" for o in offsets)
    pathlib.Path(path).write_text(data + f"trailer<</Root 1 0 R/Info 4 0 R/Size 5>>\nstartxref\n{start}\n%%EOF")


def make_mobi(path, title="Kniha", author="Karel Čapek", version=6, encrypted=0, text=b"<html><body>Ahoj</body></html>",
              compression=1, extra_records=()):
    exth = b""
    items = [(100, author.encode()), (503, title.encode()), (201, struct.pack(">L", 0))]
    for kind, value in items:
        exth += struct.pack(">LL", kind, len(value) + 8) + value
    exth = b"EXTH" + struct.pack(">LL", len(exth) + 12, len(items)) + exth
    head = bytearray(16 + 232)
    struct.pack_into(">HHLHHH", head, 0, compression, 0, len(text), 1, 4096, encrypted)
    head[16:20] = b"MOBI"
    first_image = 2 + len(extra_records)
    for offset, value in ((20, 232), (28, 65001), (36, version), (108, first_image), (112, 2), (116, len(extra_records))):
        struct.pack_into(">L", head, offset, value)
    records = [bytes(head) + exth, text, *extra_records, picture("JPG")]
    position = 78 + 8 * len(records)
    table = b""
    for record in records:
        table += struct.pack(">LL", position, 0)
        position += len(record)
    pathlib.Path(path).write_bytes(b"x".ljust(60, b"\0") + b"BOOKMOBI" + bytes(8) + struct.pack(">H", len(records)) + table + b"".join(records))


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.lib, self.data = pathlib.Path(temp.name, "BookCatalog", "Knihy"), pathlib.Path(temp.name, "data")
        self.lib.mkdir(parents=True)
        catalog.prepare(self.data)
        self.cat = catalog.Catalog(self.data)
        self.addCleanup(lambda: self.cat.close())
        self.cat.set("library", str(self.lib))

    def scan(self):
        result = self.cat.scan()
        self.books = {b["title"]: b for b in self.cat.books()}
        return result

    def only(self):
        self.assertEqual(len(self.books), 1, list(self.books))
        return next(iter(self.books.values()))


class DataSafety(Base):
    def setUp(self):
        super().setUp()
        make_epub(self.lib / "a.epub")
        self.scan()
        self.cat.update(self.only()["id"], notes="důležité", rating=5, status="read")

    def assert_kept(self):
        book = self.only()
        self.assertEqual((book["notes"], book["rating"], book["status"]), ("důležité", 5, "read"))
        return book

    def test_unavailable_library_changes_nothing(self):
        self.lib.rename(self.lib.with_name("pryč"))
        with self.assertRaises(catalog.LibraryUnavailable):
            self.cat.scan()
        self.books = {b["title"]: b for b in self.cat.books()}
        self.assertFalse(self.assert_kept()["missing"])

    def test_missing_file_is_marked_and_comes_back(self):
        (self.lib / "a.epub").rename(self.lib.parent / "a.epub")
        self.assertEqual(self.scan()["missing"], 1)
        self.assertTrue(self.assert_kept()["missing"])
        (self.lib.parent / "a.epub").rename(self.lib / "a.epub")
        self.scan()
        self.assertFalse(self.assert_kept()["missing"])

    def test_rename_and_move_keep_notes(self):
        (self.lib / "b").mkdir()
        (self.lib / "a.epub").rename(self.lib / "b" / "jiné jméno.epub")
        self.assertEqual(self.scan()["missing"], 0)
        self.assertEqual(self.assert_kept()["folder"], "b")

    def test_ambiguous_rename_is_not_guessed(self):
        data, stat = (self.lib / "a.epub").read_bytes(), (self.lib / "a.epub").stat()
        (self.lib / "a.epub").unlink()
        for name in ("x.epub", "y.epub"):
            (self.lib / name).write_bytes(data)
            os.utime(self.lib / name, ns=(stat.st_mtime_ns, stat.st_mtime_ns))
        self.scan()
        books = self.cat.books()
        self.assertEqual(sorted((b["missing"], b["notes"]) for b in books), [(False, ""), (False, ""), (True, "důležité")])

    def test_changed_file_keeps_user_data(self):
        make_epub(self.lib / "a.epub", title="Nový název")
        self.scan()
        self.assertEqual(self.assert_kept()["title"], "Nový název")

    def test_edited_title_survives_rescan_and_can_be_reset(self):
        book = self.only()
        self.cat.update(book["id"], title="Můj název")
        make_epub(self.lib / "a.epub", title="Jiný")
        self.scan()
        self.assertEqual(self.only()["title"], "Můj název")
        self.cat.update(book["id"], title="")
        self.assertEqual(self.cat.books()[0]["title"], "Jiný")

    def test_damaged_database_is_restored_from_backup(self):
        self.cat.close()
        self.assertIsNone(catalog.prepare(self.data))
        (self.data / "books.db").write_bytes(b"rozbito" * 1000)
        self.assertIn("obnovený", catalog.prepare(self.data))
        self.assertEqual(len(list(self.data.glob("books.damaged-*"))), 1)
        self.cat = catalog.Catalog(self.data)
        self.scan()
        self.assert_kept()

    def test_old_journal_is_not_replayed_into_restored_database(self):
        self.cat.close()
        catalog.prepare(self.data)
        (self.data / "books.db").unlink()
        (self.data / "books.db-wal").write_bytes(b"stary zurnal")
        self.assertIn("chyběla", catalog.prepare(self.data))
        self.assertEqual(len(list(self.data.glob("books.leftover-*-wal"))), 1)
        self.cat = catalog.Catalog(self.data)
        self.scan()
        self.assert_kept()

    def test_changing_library_hides_but_keeps(self):
        other = self.lib.parent / "jinam"
        other.mkdir()
        self.cat.set("library", str(other))
        self.scan()
        self.assertEqual(self.books, {})
        self.cat.set("library", str(self.lib))
        self.scan()
        self.assertFalse(self.assert_kept()["missing"])


class OldCatalog(unittest.TestCase):
    def test_places_from_before_progress_are_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            db = sqlite3.connect(pathlib.Path(folder) / "books.db")
            db.executescript(catalog.SCHEMA.replace("progress real", "x real"))
            db.executescript("""alter table places drop column x; insert into books(id) values (1);
                insert into files(id, book_id, path, format, size, mtime, folder_key, name_key) values (1, 1, 'a', 'epub', 1, 1, '', '');
                insert into places values (1, 2, 3, 4);""")
            db.close()
            for _ in range(2):  # the second start must not add the column again
                cat = catalog.Catalog(folder)
                self.assertEqual(cat.places(1), {1: (2, 3)})
                cat.set_place(1, 2, 3, 0.4)
                cat.close()


class Scanning(Base):
    def test_excluded_folders_count_only_below_library(self):
        for name in ("Vynechat", ".skryté", "Ano"):
            (self.lib / name).mkdir()
            make_epub(self.lib / name / f"{name}.epub", title=name)
        self.cat.set("excluded", ["BookCatalog", "vynechat"])  # the library itself is inside a "BookCatalog" folder
        self.scan()
        self.assertEqual(list(self.books), ["Ano"])

    def test_cover_picture_in_the_folder(self):
        for name in ("jedna", "dvě"):
            (self.lib / name).mkdir()
            make_epub(self.lib / name / "a.epub", title=name)
        make_epub(self.lib / "dvě" / "b.epub", title="druhá v téže složce")
        self.scan()
        embedded = self.books["jedna"]["cover_key"]
        for name in ("jedna", "dvě"):
            (self.lib / name / "Cover.JPG").write_bytes(picture("JPG", 300, 450))
        self.scan()
        self.assertEqual(QImage(self.books["jedna"]["cover"]).width(), 300)
        self.assertNotIn("folder", self.books["dvě"]["cover_key"])  # whose would it be?
        (self.lib / "jedna" / "Cover.JPG").write_bytes(b"nic")
        self.scan()
        self.assertEqual(self.books["jedna"]["cover_key"], embedded)
        (self.lib / "jedna" / "Cover.JPG").write_bytes(picture("JPG", 200, 300))
        self.scan()
        self.assertEqual(QImage(self.books["jedna"]["cover"]).width(), 200)
        (self.lib / "jedna" / "Cover.JPG").unlink()
        self.scan()
        self.assertEqual(self.books["jedna"]["cover_key"], embedded)

    def test_scan_never_decodes_pictures_in_its_own_thread(self):
        make_epub(self.lib / "a.epub")
        (self.lib / "cover.jpg").write_bytes(picture("JPG", 300, 450))
        with mock.patch("catalog.QImageReader", side_effect=AssertionError("this hangs the app")):
            self.scan()
        self.assertEqual(QImage(self.books["Kniha"]["cover"]).width(), 300)

    def test_broken_files_are_reported(self):
        (self.lib / "vadná.epub").write_bytes(b"nic")
        (self.lib / "vadné.pdf").write_bytes(b"nic")
        (self.lib / "vadná.mobi").write_bytes(b"nic")
        (self.lib / "vadné.azw3").write_bytes(b"\0" * 60 + b"BOOKMOBI" + b"\xff" * 50)
        self.scan()
        files = [f for b in self.books.values() for f in b["files"]]
        self.assertEqual(len(files), 4)
        self.assertTrue(all(f["error"] for f in files), files)

    def test_second_scan_does_nothing(self):
        make_epub(self.lib / "a.epub")
        self.scan()
        result = self.scan()
        self.assertEqual((result["added"], result["updated"], result["missing"]), (0, 0, 0))


class Grouping(Base):
    def test_formats_of_one_book_show_once_with_epub_first(self):
        make_pdf(self.lib / "kniha.pdf")
        make_mobi(self.lib / "Kniha.mobi")
        make_epub(self.lib / "kniha.epub", authors=("Karel Čapek", "Josef Čapek"))
        make_mobi(self.lib / "jiné jméno.azw3", version=8, author="Karel Čapek, Josef Čapek")
        self.scan()
        book = self.only()
        self.assertEqual(book["formats"], ["epub", "mobi", "pdf", "azw3"])
        self.assertEqual((book["title"], book["author"]), ("Kniha", "Karel Čapek, Josef Čapek"))

    def test_different_books_stay_apart(self):
        (self.lib / "x").mkdir()
        make_epub(self.lib / "1.epub")
        make_epub(self.lib / "2.epub")              # same title, same format: maybe another edition
        make_mobi(self.lib / "3.mobi")              # fits both of them, so no guess
        make_pdf(self.lib / "x" / "1.pdf")          # other folder
        self.scan()
        self.assertEqual(len(self.cat.books()), 4)

    def test_removing_one_format_keeps_the_book(self):
        make_epub(self.lib / "k.epub")
        make_pdf(self.lib / "k.pdf")
        self.scan()
        book = self.only()
        self.cat.update(book["id"], notes="n")
        self.cat.forget_files([book["files"][0]["id"]])
        (self.lib / "k.epub").unlink()
        self.scan()
        self.assertEqual((self.only()["formats"], self.only()["notes"], self.only()["missing"]), (["pdf"], "n", False))
        self.cat.forget_files([self.only()["files"][0]["id"]])
        self.assertEqual(self.cat.books(), [])
        self.assertEqual(list(self.cat.covers.iterdir()), [])


class NotABook(Base):
    def test_web_page_named_mobi_is_explained(self):
        (self.lib / "x.mobi").write_text("<!DOCTYPE html>" + "x" * 500)
        self.scan()
        book, = self.cat.books()
        self.assertIn("není kniha MOBI", book["files"][0]["error"])


class Categories(Base):
    def test_book_folders_are_not_categories(self):
        for folder, title in (("Sci-fi/Válka", "Válka"), ("Sci-fi/Robot", "Robot"), ("Sci-fi/Série", "Díl 1"),
                              ("Sci-fi/Série", "Díl 2"), ("Poezie/Máj", "Máj"), ("", "Volná")):
            (self.lib / folder).mkdir(parents=True, exist_ok=True)
            make_epub(self.lib / folder / f"{title}.epub", title=title)
        self.scan()
        shown = lambda: {t: b["category"].replace(os.sep, "/") for t, b in self.books.items()}
        self.assertEqual(shown(), {"Válka": "Sci-fi", "Robot": "Sci-fi", "Díl 1": "Sci-fi/Série", "Díl 2": "Sci-fi/Série",
                                   "Máj": "Poezie", "Volná": ""})
        self.cat.set("levels", 1)
        self.scan()
        self.assertEqual(shown(), {"Válka": "Sci-fi", "Robot": "Sci-fi", "Díl 1": "Sci-fi", "Díl 2": "Sci-fi",
                                   "Máj": "Poezie", "Volná": ""})


class Formats(Base):
    def test_epub(self):
        make_epub(self.lib / "a.epub", authors=("A B", "C D"), prefix="opf:", description="&lt;b&gt;Popis&lt;/b&gt; &amp;amp; víc",
                  body='<script>x</script><a id="t"/>Text<svg><image xlink:href="img/cover.png"/></svg>')
        self.scan()
        book = self.only()
        self.assertEqual((book["author"], book["description"]), ("A B, C D", "Popis & víc"))
        cover = QImage(book["cover"])
        self.assertTrue(0 < cover.width() <= 330 and cover.height() <= 480)
        reader = catalog.open_book(book["files"][0]["path"], "epub")
        self.addCleanup(reader.close)
        self.assertNotIn("script", reader.html(0))
        self.assertIn('<img src="img/cover.png">', reader.html(0))
        self.assertEqual(reader.resource(0, "img/cover.png"), picture())
        self.assertIsNone(reader.resource(0, "../../../../Windows/win.ini"))
        self.assertEqual(reader.link(0, "c%201.xhtml#t"), (0, "t"))
        self.assertIsNone(reader.link(0, "https://example.com/"))

    def test_zip_bomb_and_drm_are_refused(self):
        make_epub(self.lib / "bomba.epub", body=" " * (9 << 20))
        bomb = catalog.open_book(self.lib / "bomba.epub", "epub")
        self.addCleanup(bomb.close)
        with self.assertRaisesRegex(ValueError, "příliš velký"):
            bomb.html(0)
        for name, method, blocked in (("drm", "http://www.w3.org/2001/04/xmlenc#aes128-cbc", True),
                                      ("font", "http://www.idpf.org/2008/embedding", False)):
            make_epub(self.lib / f"{name}.epub", extra=[("META-INF/encryption.xml", f'<e><EncryptionMethod Algorithm="{method}"/></e>')])
            if blocked:
                self.assertRaises(catalog.Protected, catalog.open_book, self.lib / f"{name}.epub", "epub")
            else:
                catalog.open_book(self.lib / f"{name}.epub", "epub").close()

    def test_kindle_kind_is_read_from_content(self):
        make_mobi(self.lib / "old.azw", title="Old")
        make_mobi(self.lib / "new.azw", title="New", version=8)
        (self.lib / "kfx.azw").write_bytes(b"CONT" + bytes(100))
        self.scan()
        self.assertEqual({t: b["formats"] for t, b in self.books.items()}, {"Old": ["azw"], "New": ["azw3"], "kfx": ["kfx"]})
        self.assertTrue(self.books["New"]["cover"])

    def test_mobi_text(self):
        text = '<html><body><a filepos=0000000000>Dál</a><mbp:pagebreak/><p>Čau</p><img recindex="00001"/></body></html>'.encode()
        target = text.index(b"<p>")
        text = text.replace(b"0000000000", b"%010d" % target)
        make_mobi(self.lib / "m.mobi", text=text)
        book = catalog.open_book(self.lib / "m.mobi", "mobi")
        self.addCleanup(book.close)
        self.assertEqual(len(book.chapters), 2)
        self.assertEqual(book.link(0, f"#fp{target}"), (1, f"fp{target}"))
        self.assertIn("Čau", book.html(1))
        self.assertEqual(book.resource(1, "00001"), picture("JPG"))
        self.assertIsNone(book.resource(1, "99999"))
        make_mobi(self.lib / "drm.mobi", encrypted=2)
        self.assertRaises(catalog.Protected, catalog.open_book, self.lib / "drm.mobi", "mobi")

    def test_huffman_text(self):
        # Two 8 bit codes: 0xFF -> phrase 0, 0xFE -> phrase 1. Phrase 1 is itself compressed.
        quick = b"".join(struct.pack(">L", 0xFF << 8 | 0x80 | 8) for _ in range(256))
        huff = b"HUFF" + struct.pack(">LLL", 24, 24, 24 + 1024) + bytes(8) + quick + bytes(256)
        cdic = b"CDIC" + struct.pack(">LLL", 16, 2, 8) + struct.pack(">HH", 4, 9) + b"\x80\x03abc" + b"\x00\x02\xff\xff"
        make_mobi(self.lib / "h.mobi", compression=17480, text=b"\xfe\xff", extra_records=(huff, cdic))
        book = catalog.open_book(self.lib / "h.mobi", "mobi")
        self.addCleanup(book.close)
        self.assertEqual(book.html(0), "abcabcabc")

    def test_pdf_and_docx(self):
        make_pdf(self.lib / "p.pdf")
        with zipfile.ZipFile(self.lib / "d.docx", "w") as z:
            z.writestr("docProps/core.xml", '<c xmlns:dc="d"><dc:title>Dokument</dc:title><dc:creator>Já</dc:creator></c>')
        self.scan()
        self.assertEqual({(b["title"], b["author"], bool(b["cover"])) for b in self.books.values()},
                         {("PDF kniha", "Autor", True), ("Dokument", "Já", False)})

    def test_csv_does_not_run_formulas(self):
        make_epub(self.lib / "a.epub", title="=1+1")
        self.scan()
        self.cat.export_csv(self.data / "x.csv")
        self.cat.export_json(self.data / "x.json")
        self.assertIn("'=1+1", (self.data / "x.csv").read_text("utf-8-sig"))


class Contents(Base):
    def test_epub_navigation_with_levels(self):
        item = lambda title, inner="": f'<li><a href="c%201.xhtml#{title}">{title}</a>{inner}</li>'
        nav = ('<html xmlns:epub="e"><body><nav epub:type="landmarks"><ol>' + item("špatně") + '</ol></nav><nav epub:type="toc"><ol>'
               + item("Úvod", "<ol>" + item("Podkapitola") + "</ol>") + item("Konec") + "</ol></nav></body></html>")
        ncx = ('<ncx><navMap><navPoint><navLabel><text>První</text></navLabel><content src="c%201.xhtml"/><navPoint><navLabel>'
               '<text>Druhá</text></navLabel><content src="c%201.xhtml#x"/></navPoint></navPoint></navMap></ncx>')
        for kind, data, expected in (
                ('properties="nav" media-type="application/xhtml+xml"', nav,
                 [("Úvod", 0, "Úvod", 0), ("Podkapitola", 0, "Podkapitola", 1), ("Konec", 0, "Konec", 0)]),
                ('media-type="application/x-dtbncx+xml"', ncx, [("První", 0, "", 0), ("Druhá", 0, "x", 1)]),
                ('media-type="application/x-dtbncx+xml"', "<rozbité", [("Část 1", 0, "", 0)])):
            path = self.lib / "a.epub"
            make_epub(path, extra=(("O/toc.xml", data),))
            with zipfile.ZipFile(path) as z:
                members = {n: z.read(n) for n in z.namelist()}
            members["O/b.opf"] = members["O/b.opf"].replace(b"</manifest>", f'<item id="t" href="toc.xml" {kind}/></manifest>'.encode())
            with zipfile.ZipFile(path, "w") as z:
                for name, content in members.items():
                    z.writestr(name, content)
            book = catalog.open_book(path, "epub")
            self.addCleanup(book.close)
            self.assertEqual(book.contents(), expected)
            book.close()

    def test_mobi_parts_are_named_by_their_first_line(self):
        make_mobi(self.lib / "a.mobi", text=b"<html><body><h1>Prvni</h1><p>x</p><mbp:pagebreak/><p>Druha</p></body></html>")
        book = catalog.open_book(self.lib / "a.mobi", "mobi")
        self.addCleanup(book.close)
        self.assertEqual([entry[:2] for entry in book.contents()], [("Prvni", 0), ("Druha", 1)])

    def test_author_order_and_nonsense_year(self):
        make_epub(self.lib / "a.epub", authors=("Čapek, Karel",))
        self.scan()
        book = self.only()
        self.assertEqual(book["author"], "Karel Čapek")
        self.assertEqual(catalog.natural_author("Karel Čapek, Josef Čapek"), "Karel Čapek, Josef Čapek")
        self.assertEqual(catalog.natural_author("SSH, the Secure Shell - The Guide"), "SSH, the Secure Shell - The Guide")
        with self.cat.db:
            self.cat.db.execute("update books set year = 101")
        self.assertIsNone(self.cat.books()[0]["year"])
        self.cat.update(book["id"], author="Čapek, Karel")  # what the user typed is never changed
        self.assertEqual(self.cat.books()[0]["author"], "Čapek, Karel")


class Windows(Base):
    def window(self):
        window = app.Window(self.data)
        self.addCleanup(window.close)
        window.show()
        self.wait(lambda: window.thread_ is None and window.books)
        return window

    def wait(self, ready, seconds=20):
        end = time.monotonic() + seconds
        while not ready():
            self.assertLess(time.monotonic(), end, "timed out")
            loop = QEventLoop()
            QTimer.singleShot(20, loop.quit)
            loop.exec()

    def test_note_typed_just_before_closing_is_saved(self):
        make_epub(self.lib / "a.epub", title="A <img src='x'>".replace("<", "&lt;"), description="&lt;a href='http://x'&gt;odkaz&lt;/a&gt;")
        make_pdf(self.lib / "a.pdf")
        window = self.window()
        detail = app.Detail(window, window.books[0])
        detail.notes.setPlainText("rychlá poznámka")
        detail.rate(4)
        detail.accept()
        window.reload()
        self.assertEqual((window.books[0]["notes"], window.books[0]["rating"]), ("rychlá poznámka", 4))
        for widget in detail.findChildren(QLabel):
            self.assertTrue(widget.pixmap() or widget.textFormat() == Qt.TextFormat.PlainText or widget.text() in
                            ("Název", "Autor", "Stav", "Hodnocení"), widget.text())

    def test_filter_ignores_accents_and_paints(self):
        make_epub(self.lib / "a.epub", title="Válka s mloky")
        make_epub(self.lib / "b.epub", title="Babička", authors=("Božena Němcová",))
        window = self.window()
        window.search.setText("capek VALKA")
        self.assertEqual([b["title"] for b in window.model.rows], ["Válka s mloky"])
        window.search.setText("")
        window.sort.setCurrentIndex(window.sort.findData("author"))
        self.assertEqual([b["title"] for b in window.model.rows], ["Válka s mloky", "Babička"])
        self.assertFalse(window.grab().isNull())
        window.as_list.setChecked(True)
        self.assertFalse(window.grab().isNull())

    def test_new_file_appears_by_itself(self):
        make_epub(self.lib / "a.epub")
        window = self.window()
        make_epub(self.lib / "b.epub", title="Nová")
        self.wait(lambda: len(window.books) == 2)

    def test_reader_never_loads_disk_or_network(self):
        make_epub(self.lib / "a.epub")
        reader = app.Reader(None, "t", catalog.open_book(self.lib / "a.epub", "epub"))
        self.addCleanup(lambda: reader.done(0))
        secret = self.lib / "tajné.png"
        secret.write_bytes(picture())
        kind = QTextDocument.ResourceType.ImageResource.value
        for url in (QUrl.fromLocalFile(str(secret)), QUrl("http://127.0.0.1:9/x.png"), QUrl("//server/share/x.png")):
            self.assertTrue(reader.page.loadResource(kind, url).isNull(), url)
        self.assertEqual(reader.page.loadResource(QTextDocument.ResourceType.StyleSheetResource.value, QUrl("c 1.xhtml")), b"")
        self.assertFalse(reader.page.loadResource(kind, QUrl("img/cover.png")).isNull())


if __name__ == "__main__":
    unittest.main()
