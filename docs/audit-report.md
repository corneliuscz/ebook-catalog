# Analýza a oponentura přepisu Book Catalog (Python + PySide6)

**Datum:** 24. 12. 2026  
**Revize:** `d12bb14` (větev `main`)  
**Stav testů:** `116/116 OK` (`.venv\Scripts\python -m unittest test_catalog.py`, 125,9 s)  
**Rozsah:** `catalog.py` (1 781 řádků), `app.py` (3 695 řádků), `samples.py` (177 řádků), `test_catalog.py` (2 090 řádků), `book-catalog.pyw`, `setup.cmd`, `pyproject.toml`, dokumentace (`README.md`, `docs/`) a necommitnuté plány (`plan-upgrade.md`, `plan-typografie.md`).

> Tento dokument slouží jako **pracovní zadání** pro Claude Code nebo jiného kódovacího agenta. Nálezy jsou seřazeny podle priority a každý obsahuje přesné místo v kódu, dopad, ověření a navrhovanou opravu včetně testu.

---

## Celkové hodnocení

Přepis z Electronu do Pythonu 3.14 + PySide6 Essentials + `pypdfium2` je **ve velmi dobrém stavu**:

- **Minimální závislosti a čistý supply chain:** `pyproject.toml` zamyká pouze 2 přímé balíčky (`pypdfium2==5.15.2`, `pyside6-essentials==6.12.1`) s `no-build = true` a `exclude-newer = "14 days"`.
- **Dobrá bezpečnostní hygiena:** čtečka zakazuje SVG (`PICTURES`), omezuje velikost rozbalovaných souborů v ZIPu (`zip_read`), odděluje dekódování PDF/obálek do pomocného procesu (`Helper`), escapuje uživatelské/knižní texty (`label()`, `html.escape`) a nepoužívá žádné síťové načítání ani skripty.
- **Výkon a UX:** inteligentní řešení omezení Qt textového enginu (`documentSize()` před úpravami, jeden edit block, cache pro `Element`, stránkování řezem mezi řádky, inkrementální hledání na `QTimer(0)`).
- **Vysoká kvalita kódu a dokumentace:** promyšlená architektura v `catalog.py` (bez GUI) vs. `app.py`, solidní anglická i česká dokumentace a důkladné testy.

Níže jsou **skutečné chyby, hraniční případy a nedodělky**, které se vyplatí opravit před dalším rozvojem.

---

## 1. Ověřené chyby a rizikové hraniční případy

### [P1] `catalog.py:678` — `styled()` přeskočí inline styly psané velkými písmeny (`STYLE=`)
- **Kód:** `if not index and "style" not in text: return text`
- **Ověření:** `catalog.styled('<p STYLE="text-align: center">Hello</p>', [], 18)` vrátí řetězec beze změny.
- **Dopad:** U knih bez CSS pravidel (nebo bez odpovídajících selektorů) s atributem `STYLE=` čtečka úplně zahodí zarovnání, okraje, `display: none` i velikosti písma.
- **Oprava:** Změnit podmínku na `"style" not in text.lower()`.
- **Test:** Přidat do `test_catalog.py` test pro `<p STYLE="text-align: center">` bez externích CSS pravidel.

### [P1] `catalog.py:433` — `is_box()` mylně považuje průhledné `rgba(0, 0, 0, 0)` a `hsla(..., 0)` za rámeček
- **Kód:** regex pro bílé/průhledné pozadí kontroluje `transparent|none|white|inherit|initial|unset|url|#fff\b|#ffffff|\(\s*255\s*,\s*255\s*,\s*255|^0`, ale **nekontroluje alfa kanál `0`**.
- **Ověření:**
  - `catalog.is_box({"background-color": "rgba(0, 0, 0, 0)"})` → `True`
  - `catalog.is_box({"background-color": "hsla(0, 0%, 0%, 0)"})` → `True`
- **Dopad:** Prvek s průhledným pozadím se mylně zabalí do `<table border="1" ...>` s rámečkem a vnitřním odsazením (`BOX * size`).
- **Oprava:** Doplnit kontrolu nulové alfy pro `rgba(...)`/`hsla(...)`, např. `,\s*0(?:\.0+)?\s*\)$` (nebo odpovídající regex pro alfa kanál).
- **Test:** Přidat unit test pokrývající `rgba(0, 0, 0, 0)`, `rgba(255, 255, 255, 0)` a `hsla(120, 50%, 50%, 0)`.

### [P2] `catalog.py:180` — `Epub.__init__` otevírá `META-INF/container.xml` case-sensitivně a při chybějícím `rootfile` padá na `StopIteration`
- **Kód:**
  ```python
  self.names = {n.lower(): n for n in self.zip.namelist()}
  container = ET.fromstring(zip_read(self.zip, "META-INF/container.xml", MB))
  self.opf = next(attr(e, "full-path") for e in container.iter() if local(e) == "rootfile")
  ```
- **Dopad:**
  - Ačkoli si třída hned o řádek výš staví mapu `self.names`, pro `container.xml` ji nepoužije (nevalidní EPUB s jinou velikostí písmen selže).
  - Pokud v `container.xml` chybí `rootfile`, vyhodí se `StopIteration` místo srozumitelné `ValueError`.
- **Oprava:**
  ```python
  container_name = self.names.get("meta-inf/container.xml")
  if not container_name:
      raise ValueError(QT_TR_NOOP("v knize chybí META-INF/container.xml"))
  ...
  self.opf = next((attr(e, "full-path") for e in container.iter() if local(e) == "rootfile"), None)
  if not self.opf:
      raise ValueError(QT_TR_NOOP("v knize chybí odkaz na obsah"))
  ```
  (Pozn.: zkontrolovat, zda nové texty potřebují překlad do `lang/en.ts` a překompilování `lang/en.qm`.)

### [P2] `catalog.py:1392` — `healthy()` může mylně označit dočasně zamčenou databázi jako poškozenou
- **Kód:**
  ```python
  def healthy(path):
      connection = sqlite3.connect(path)
      try:
          connection.execute("select 1 from books limit 1")
          return connection.execute("pragma quick_check").fetchone()[0] == "ok"
      except sqlite3.DatabaseError:
          return False
  ```
- **Dopad:** `sqlite3.OperationalError` (potomek `DatabaseError`) může nastat při dočasném zámku souboru jiným procesem (např. antivirus nebo synchronizační nástroj). `prepare()` pak databázi odsune jako `books.damaged-*.db` a obnoví starší `books.bak.db`.
- **Oprava:** V `healthy()` použít explicitní `timeout` (např. 5–10 s) a před vrácením `False` u `OperationalError` zkontrolovat, zda zpráva neobsahuje `"locked"` / `"busy"` (v tom případě chybu propustit do `main()`, který uživateli zobrazí chybu místo tichého odsunutí DB).

### [P2] `catalog.py:1754` — `export_csv()` padá, pokud v registrech chybí hodnota `sList`
- **Kód:**
  ```python
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
      separator = winreg.QueryValueEx(key, "sList")[0]
  ```
- **Dopad:** Na některých profilech Windows nebo v emulovaném prostředí může `sList` chybět a `export_csv()` selže na `FileNotFoundError` / `OSError`.
- **Oprava:** Obalit čtení registru `try ... except OSError: separator = ","`.

### [P2] `app.py:1773` — `Reader.leave()` nezastavuje všechny časovače a může nechat aktivní event filter
- **Kód:** `leave()` zastaví `self.saver`, `self.seeker`, `self.slow`, ale **nezastaví** `self.delay` (300ms debounce hledání) ani `self.page.later` (150ms resize/pagination časovač). Také neodstraní `QApplication.instance().installEventFilter(self)`, pokud bylo při zavření okna otevřené nastavení **Aa** (`self.show_panel.isChecked()`).
- **Dopad:** V okně mezi `finished` a `deleteLater()` se může ještě spustit časovač nebo event filter na zavíraném okně.
- **Oprava:** Do `leave()` přidat:
  ```python
  self.delay.stop()
  self.page.later.stop()
  QApplication.instance().removeEventFilter(self)
  ```

### [P2] `app.py:1932` — kliknutí na výsledek hledání během aktivního skenu může skočit na jiný nález
- **Kód:** `Reader.seek_on()` vkládá nálezy doprostřed `self.hits` (`self.hits[at:at] = found`), čímž posouvá indexy následujících položek, ale `list_hits()` překresluje odkazy `<a href="{number}">` až po 0,3 s nebo po konci hledání.
- **Dopad:** Klikne-li uživatel v okně 0,3 s na již zobrazený výsledek, `show_hit(int(url))` může otevřít jiný záznam.
- **Oprava:** Při vložení položek s `at < len(self.hits)` buď rovnou aktualizovat seznam, nebo místo číselného indexu v `href` používat stabilní identifikátor `(chapter, number)`.

### [P3] `catalog.py:1059` — `Mobi.resource()` používá `url.isdigit()` místo ASCII kontroly
- **Kód:** `number = int(url) if url.isdigit() else 0`
- **Ověření:** `"²".isdigit()` je `True`, ale `int("²")` vyhodí `ValueError`.
- **Dopad:** Malý — `Page.loadResource()` výjimku zachytí a vrátí `QImage()`, ale je to zbytečná výjimka.
- **Oprava:** `number = int(url) if url.isascii() and url.isdigit() else 0`.

### [P3] `app.py:1424` — `without_colors()` zanechává ulomené `border- `
- **Kód:** regex `\b(?:background-)?color\s*:[^;"'<>]*;?` se shoduje s `-color` uvnitř `border-color`.
- **Ověření:** `app.without_colors('<div style="border-color: red; color: black">x</div>')` → `'<div style="border- ">x</div>'`.
- **Dopad:** Funkčně neškodné (Qt a `styled()` `border-color` zahodí), ale čistě kosmetická chyba regexu.
- **Oprava:** Nahradit úvodní `\b` za `(?<![\w-])` (případně explicitně ošetřit `border-color`).

### [P3] `app.py:2457` (`Reader.show_note()`) a `app.py:2279` (`Reader.show_text()`) — defense-in-depth v QSS a odkazech
- V `show_note()` není na `QTextBrowser` nastaveno `text.setOpenLinks(False)` (dnes chráněno tím, že `catalog.note()` odstraňuje tagy `<a>` pomocí `NOTE_TAGS`).
- Název fontu z `self.settings.get("reader_font")` / `self.page.font().family()` se vkládá do QSS (`font-family: "..."` / `'...'`) bez filtrace speciálních znaků (na rozdíl od `book_font()`, která kontroluje `re.search(r"['\"\\{};]", found)`).

### [P3] `app.py:3517` — `Window.refresh_readers()` spoléhá na `except Exception` při chybějícím souboru
- Pokud soubor v mezičase zmizí z `self.books`, `(book, file)` je `(None, None)` a vyrazí `TypeError` na `file["path"]`, které zachytí obecný `except Exception: continue`.
- **Oprava:** Přidat explicitní `if not file: continue`.

---

## 2. Nedodělky a hraniční případy v logice

1. **Obtékání obrázků s HTML atributem `width=` (`catalog.py` — `Element.dress()`):**
   - `wanted = (distance(found.get("width", "")) or 0) * size` čte pouze CSS vlastnost `width`, nikoli HTML atribut `<img width="150" style="float: left">`. Pokud kniha určí šířku obrázku atributem místo CSS, obtékání se nepoužije.
2. **Úklid osirotělého souboru obálky složky (`catalog.py:1671` — `_folder_covers()`):**
   - Když `cover.jpg` zmizí (`path is None`), soubor `covers/folder-{id}.jpg` se smaže. Když ale existující `cover.jpg` při změně selže (nečitelný obrázek nebo velikost > `MAX_COVER`), v databázi se nastaví `usable = False`, ale starý soubor `folder-{id}.jpg` zůstává na disku.
3. **Nepřesný čítač `result["missing"]` po přesunu (`catalog.py:1618`):**
   - `result["missing"] = max(0, result["missing"] - self._follow_renames(new))` odečte i přesuny souborů, které byly označeny jako `missing` už v předchozím skenu, ne v tomto.
4. **Zastaralý komentář v `app.py` (`Reader.picture_sizes()`):**
   - Komentář `# shortcut: sizes in em follow the text size only when the chapter is loaded again, reload in change_text if it bothers` už neplatí — `change_text()` při změně `reader_size` reload kapitoly provádí.
5. **Untracked soubory v repozitáři:**
   - V kořeni repozitáře leží necommitnuté soubory `plan-typografie.md` a `plan-upgrade.md`. Rozhodnout, zda je přesunout do `docs/` a commitnout, nebo smazat.

---

## 3. Udržovatelnost a architektura

- **`app.py` (3 695 řádků)** soustředí vše v jednom souboru: konstanty, témata a QSS, modely, delegáty, čtečku (`Page`, `Reader`), dialog detailu (`Detail`), nastavení (`Settings`), vlákno skenu (`Scan`) a hlavní okno (`Window`).
  - *Doporučení:* Neprovádět refactor naslepo v jednom kroku; pokud se bude v projektu dále pokračovat s většími funkcemi, vyčlenit postupně např. `reader.py` (`Page`, `Reader`, `FontList`, `Strip`, `Title`), `dialogs.py` (`Detail`, `Settings`, `Text`), `theme.py` (palety, `STYLE`, `apply_theme`, `icon`).
- **`catalog.py` (1 781 řádků)** míchá SQLite/skenování, parsery formátů (EPUB, MOBI/HUFF, PDF, DOCX) a CSS/HTML styling engine (`styled`, `epigraphs`, `note`, `mobi_styles`).

---

## 4. Testovací mezery (navazuje na `plan-upgrade.md`)

1. **Nové regresní testy pro nálezy výše:**
   - `styled()` s `STYLE=` velkými písmeny bez externích CSS pravidel.
   - `is_box()` s `rgba(0, 0, 0, 0)` a `hsla(..., 0)`.
   - `without_colors()` s `border-color`.
   - `Mobi.resource()` s ne-ASCII číslicí (`"²"`).
   - `export_csv()` bez registry klíče `sList` (pomocí `unittest.mock`).
   - `Epub` s lowercase `meta-inf/container.xml` a s `container.xml` bez `rootfile`.
   - `Reader.leave()` — ověření zastavení `delay`, `page.later` a odstranění event filteru.
2. **Stále neověřené oblasti ze skutečné praxe** (uvedené i v `plan-upgrade.md`):
   - reálné knihy MOBI / AZW / AZW3 / KFX s různými kódováními a kompresí HUFF/CDIC,
   - velmi velká PDF (timeout/paměť v `Helper`),
   - displeje s vysokým DPI (škálování obálek, SVG ikon, čtečky a bubliny poznámek).

---

## 5. Doporučený postup pro dalšího kódovacího agenta

1. **Krok 1 — Rychlé opravy P1/P2/P3:** aplikovat opravy z části 1 (`catalog.py`: `styled`, `is_box`, `Epub.__init__`, `healthy`, `export_csv`, `Mobi.resource`; `app.py`: `Reader.leave`, `without_colors`, `refresh_readers`, `show_note`, `show_text`).
2. **Krok 2 — Opravit drobné nedodělky z části 2:** `folder-{id}.jpg` úklid, `if not file: continue`, HTML `width` u float obrázků (pokud je potřeba), odstranit zastaralý komentář u `picture_sizes()`.
3. **Krok 3 — Testy:** dopsat regresní testy z části 4 a spustit `.venv\Scripts\python -m unittest`.
4. **Krok 4 — Překlady:** pokud se přidají nebo upraví texty v `tr()` / `QT_TR_NOOP()`, aktualizovat `lang/en.ts` a překompilovat `lang/en.qm` podle `docs/development.md`.
5. **Krok 5 — Úklid repozitáře:** vyjasnit s uživatelem stav `plan-typografie.md` a `plan-upgrade.md` (commitnout / přesunout / smazat).
6. **Krok 6 — Volitelný refactor:** jen po odsouhlasení uživatelem rozdělit `app.py` (případně `catalog.py`) na menší moduly.
