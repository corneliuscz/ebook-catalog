# Book Catalog: development

How the app is built and how to change it. For what it does, see the [user guide](user-guide.md).

## Set up

```
uv sync --frozen
.venv\Scripts\python book-catalog.pyw
.venv\Scripts\python -m unittest
```

The tests open no windows and use only temporary folders. The app itself always works with the real catalog in `%APPDATA%\BookCatalog`; to try changes on other data, set `APPDATA` to another folder first.

Requirements: Windows 10 or 11 and Python 3.14, which uv downloads.

## Files

| Path | Purpose |
|---|---|
| `book-catalog.pyw` | Starts the app. Kept tiny because the helper process loads it too. |
| `app.py` | Everything on screen |
| `catalog.py` | Database, scanning, book formats, export. No windows. |
| `test_catalog.py` | All tests |
| `samples.py` | A book with every element the reader lays out, and hidden pictures of the reader before and after a change |
| `lang/` | Translations: `.ts` is the source, `.qm` the compiled file |
| `assets/`, `fonts/` | Icons and the bundled fonts |
| `setup.cmd` | Installs the libraries and creates the shortcut |

The only libraries are PySide6 Essentials (the window) and pypdfium2 (title and first page of a PDF).

## How it works

### Start

`main()` takes a lock so that the app runs once, then calls `catalog.prepare()`. That checks the database and either backs it up or restores the backup. `Window` then shows what the catalog already knows and starts a scan.

### Scanning

`Scan` is a thread with its own `Catalog` object. `Catalog.scan()`:

1. Lists the library. When the folder is not available, it stops and changes nothing.
2. Marks files that are gone as missing. It never deletes a book.
3. Gives a moved or renamed file its old record back when size, time and extension match exactly one missing file.
4. Reads new and changed files, best format first, and joins formats of one book.

PDFs and covers are decoded in a separate process (`Helper`). A broken file can crash or hang only that process, which is stopped after 30 seconds. Do not decode pictures in the scanning thread: together with painting it can hang the app.

A folder watcher starts another scan three seconds after the last change. A scan requested during another one is remembered and runs afterwards.

### Database

`books.db` is SQLite. The full definition with comments is `SCHEMA` in `catalog.py`.

| Table | Holds |
|---|---|
| `books` | one row per book: details, rating, status, notes |
| `files` | one row per file, with the details read from it |
| `places` | where reading stopped, per file |
| `folder_covers` | `cover.jpg` and similar found next to books |
| `settings` | values as JSON |

`title_locked` and `author_locked` protect the user's corrections from the next scan. `Catalog` creates missing tables at start; a new column in an existing table needs its own `alter table`, as `places.progress` has.

### Reading

`open_book()` returns an `Epub` or `Mobi` object. The reader needs these methods from it: `chapters`, `contents()`, `html()`, `sizes()`, `resource()`, `link()`, `font_rules()`, `rules()`. `Epub` also has `font()`.

In `app.py`, `Reader` is the window: panels, settings, moving through the book. `Page` is the text: it lays out headings, pictures, captions and line spacing. The book's own styles are worked out in `catalog.styled()`, which writes them into the elements in a form that Qt knows; anything not in `STYLES` is dropped. Widths of pictures go through `Reader.picture_rules()`, fonts through `Reader.publisher_rules()`. **Normalize** leaves the styles out, except hidden parts and widths of pictures. The rest is done partly in `catalog.py` (text sizes, blank page notes) and partly in `Page.find_headings()`.

## Rules worth keeping

- **Books are untrusted.** Limit the unpacked size (`zip_read`), decode pictures only with `read_picture`, show text from books only through `label()` or escaped. The reader never loads anything from disk or the network.
- **No regular expression may slow down with the square of the text.** Use `[^<>]` instead of `[^>]` in tags; `test_endless_tags_do_not_freeze` checks this.
- **User data comes first.** A scan must never lose ratings or notes. The `DataSafety` tests cover this.
- **Dialogs are shown with `run()`,** which frees them after closing.
- **Settings are read with `Catalog.get()`** and a default, so an older catalog keeps working.

## Translations

The texts in the code are Czech. Wrap each one in `tr()`. For a constant, mark it with `QT_TR_NOOP()` and call `tr()` where it is shown. Do not put `tr()` inside an f-string, the tool may not find it; write `tr("Knih: {}").format(count)`.

After changing a text, or to add a language (for example `de` instead of `en`):

```
.venv\Scripts\pyside6-lupdate app.py catalog.py -ts lang/en.ts -source-language cs -target-language en -locations none -no-obsolete
.venv\Scripts\pyside6-linguist lang/en.ts
.venv\Scripts\pyside6-lrelease lang/en.ts -qm lang/en.qm
```

The first command collects the texts, the second opens the editor, the third compiles the file. Translate “Čeština” as the language's own name, such as “Deutsch”. Keep every `{}`. A new language appears in the settings by itself. The tests fail when a translation is missing or not compiled.

## Dependencies

Versions are locked in `uv.lock` with checksums. Only ready-made packages (wheels) older than 14 days are installed, so no foreign build scripts run. To update one, change its version in `pyproject.toml`, then run `uv lock`, `uv sync` and the tests.

## Checking changes on screen

The tests use Qt's `offscreen` platform, whose fonts differ from the real ones. To check the look without windows popping up, use the normal platform, set `WA_DontShowOnScreen` on each window and call `grab()`.

## License

The code is MIT, see [LICENSE](../LICENSE). It is a rewrite of [ebook-catalog](https://github.com/shanteshpatil/ebook-catalog) by shanteshpatil. The bundled fonts have the SIL Open Font License, see [fonts](../fonts).
