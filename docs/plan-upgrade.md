# Plán upgradu: Book Catalog v Pythonu (verze 3)

**Doporučení: přepsat aplikaci do Pythonu s nativním oknem Qt (PySide6).**
Bez npm, Electronu, prohlížeče i Edge. Nic se nekompiluje, spouští se zástupcem na ploše. Verze 1 plánu doporučovala Electron 45; změnily to tvoje obavy z npm a nové měření.

## Proč Python + Qt

„Ověřeno" = změřeno na tomto PC (Win10) na prototypu s 1 000 umělými knihami.

### Cizí balíčky
- **Python + Qt: 3** (`pyside6-essentials`, `shiboken6`, `pypdfium2`), od dvou vydavatelů.
- Electron 45: 290 včetně nástrojů pro sestavení, z toho 7 běží přímo v aplikaci.
- Rust (Tauri 2): řádově stovky, horní odhad asi 600.
- Zbytek (ZIP, XML, databáze, CSV) umí standardní knihovna Pythonu. Sledování složek a Koš umí Qt.

### Výkon (stejná metoda měření)
- Paměť: **65 MB**, vylepšený prototyp Electronu 45 asi 230 MB.
- Start do zobrazení knih: **0,7–0,8 s**, prototyp Electronu asi 1,1 s.
- První sken 1 001 knih: 1,2 s. Skutečné knihy jsou větší, tam to bude déle.
- Uložení do 5 ms, hledání do 20 ms.

### Bezpečnost
- Čtečka Qt nespustila skript z knihy a nestáhla vzdálený obrázek. (ověřeno)
- Popis i název se vypíší jako text. Cesta „podvržená kniha → cizí web → mazání souborů" tím zaniká.

## Supply chain: poctivě
- Python sám o sobě bezpečnější není. V roce 2026 byly napadené npm, PyPI (LiteLLM, Telnyx) i crates.io (arrayref). Rozhoduje počet závislostí a způsob instalace.
- Rust má navíc nevýhodu: Cargo při sestavení spouští skripty balíčků a neumí to vypnout. Právě tak útočil arrayref.
- Opatření:
  - Přesné verze a kontrolní součty všech balíčků v `uv.lock`.
  - Jen hotové balíčky (wheel), takže se při instalaci nespouští cizí kód.
  - Nebrat verze mladší než 14 dní. Škodlivá vydání se většinou odhalí dřív.
  - Aktualizovat jen ručně a vědomě. Aplikace sama nic nestahuje.
- Zbytkové riziko: Qt a PDFium jsou hotové binárky, kterým je nutné věřit, a aplikace běží s tvými právy.

## Zamítnuté varianty
- **Edge jako okno aplikace:** 1 balíček, ale start 2,5 s a přes 10 procesů. A nechceš ho.
- **pywebview:** uvnitř také engine Edge, víc balíčků, start přes 3 s. Jeden z nich se navíc instaluje ze zdrojáků z roku 2014.
- **Rust/Tauri:** také engine Edge, stovky balíčků, nutná kompilace.
- **Electron 45:** použitelný, dává smysl jen kvůli PR do původního repozitáře.

## Co se změní
- Vzhled bude nativní, podobný dnešnímu, ale ne totožný. Rozhraní (asi 2 700 řádků HTML, CSS a JS) se píše znovu.
- Čtečka EPUB zvládne text, nadpisy, obrázky a jednoduché tabulky, ne složitou sazbu.
- Aplikace bude hlavně pro Windows.

## Formáty
- **Katalog (název, autor, obálka):** EPUB, PDF, MOBI, AZW, AZW3. DOCX bez obálky. KFX jen podle názvu souboru.
- **Čtení v aplikaci:** EPUB hned, MOBI a starší AZW v kroku 14. PDF, AZW3, KFX a DOCX se otevřou ve výchozím programu.
- Typ souborů MOBI/AZW se pozná podle obsahu, ne podle přípony.
- Knihy s DRM budou v katalogu, jejich text aplikace nezobrazí. Ochrana se neobchází.

## Jedna kniha, více formátů
- Kniha se zobrazí jednou, se štítky všech formátů. Hodnocení, stav a poznámka patří knize, ne souboru.
- **Sloučí se** soubory ve stejné složce, které mají stejný název souboru bez přípony, nebo stejný název i autora v metadatech.
- **Nesloučí se** dva soubory stejného formátu (mohou to být různá vydání), soubory z různých složek a nejasné případy. Radši dvě karty než dvě různé knihy v jedné.
- Hlavní tlačítko otevře první dostupný formát v pořadí **EPUB, MOBI, PDF**, pak AZW3, AZW, KFX, DOCX. Vedle bude nabídka ostatních.
- Metadata a obálka se berou ve stejném pořadí, chybějící údaje se doplní z dalších formátů.
- Smazání se zeptá, který formát smazat, nebo zda všechny. Kniha se označí jako chybějící, až když chybí všechny její soubory.

## Postup

### 1. Základ
1. Větev `python`. Původní kód zůstane, dokud nová verze neumí totéž.
2. `pyproject.toml` a `uv.lock` s pravidly výše. `graphify-out/` do `.gitignore`.
3. Dva soubory: `catalog.py` (data, sken, čtení formátů) a `app.py` (okno). K nim `test_catalog.py` přes vestavěný `unittest`.

### 2. Data a sken
4. SQLite v `%APPDATA%\BookCatalog` se dvěma tabulkami: knihy a jejich soubory. Obálky jako zmenšené soubory vedle. Při startu záloha databáze.
5. Metadata a obálky podle části Formáty, slučování podle části Jedna kniha, více formátů. Více autorů, prefix `opf:`, limit velikosti rozbalených dat.
6. PDF číst v odděleném procesu s časovým limitem, aby vadný soubor neshodil aplikaci.
7. Chybějící knihu jen označit, nikdy nemazat. Nedostupný disk = nic neměnit.
8. Přejmenovaný soubor spárovat podle velikosti a času změny; při nejednoznačnosti nepárovat.
9. Vyloučené složky porovnávat jen uvnitř knihovny. Nečitelné soubory vypsat, ne tiše přeskočit.

### 3. Okno
10. Mřížka a seznam, hledání, řazení, filtry podle složky, formátu a stavu. Filtr formátu ukáže knihu, která daný formát má.
11. Detail: hodnocení, stav, poznámka uložená hned, úprava názvu a autora, otevřít s výběrem formátu, ukázat ve složce, smazat do Koše.
12. Sken na pozadí s průběhem, sledování složek, export CSV a JSON.
13. Čtečka EPUB, která načítá obrázky jen z dané knihy, nikdy z disku ani ze sítě.

### 4. Čtení MOBI
14. Čtečka MOBI a starších AZW bez DRM: text a obrázky ve stejném okně jako EPUB. Do té doby se otevírají ve výchozím programu.

### 5. Dokončení
15. Zástupce na ploše (přes `pythonw`, bez černého okna), nové README, zachovat licenci MIT a původního autora.
16. Po tvém odsouhlasení odstranit starý kód a `package-lock.json`.

## Hotovo, když
- Testy pokryjí každou níže uvedenou chybu i pravidla slučování (sloučit, nesloučit, smazat jeden formát) a projdou.
- Projde ruční kontrola na Win10 s tvou skutečnou knihovnou (nejdřív na kopii několika knih).
- 1 000 knih: paměť pod 150 MB, start pod 1,5 s.

## Chyby původní aplikace, které se nesmí zopakovat
Ověřeno na izolované kopii, pokud není uvedeno jinak.
- Odpojený disk při startu smaže celý katalog. Přejmenování smaže poznámku a hodnocení.
- Poznámka se ztratí při rychlém přepnutí knihy. Poškozený katalog se přepíše prázdným.
- Odkaz v popisu knihy zpřístupní cizímu webu mazání libovolných souborů.
- Prázdná čtečka u `opf:`, jen první autor, chybějící písmo, `pdf-parse` padá v Electronu 45.
- Mazání mimo Koš, vyloučené složky porovnané s celou cestou. (jen z kódu)
- Obálky v jednom JSON: přes 1,2 GB paměti a zásek asi 0,3 s při každém uložení.

## Licence
- Pro vlastní potřebu tě žádná z licencí neomezuje. Povinnosti AGPL i LGPL vznikají až šířením.
- Nová verze AGPL knihovnu mupdf vůbec nepoužije. PySide6 je LGPL, `pypdfium2` má licence BSD a Apache.
- PR do původního repozitáře: mupdf tam už je, takže soulad licencí řeší jeho autor. Tvůj příspěvek by obvykle spadal pod MIT.
- PR a přepis se nevylučují. Autorovi lze poslat jen malé opravy ztráty dat a bezpečnosti. Bezpečnostní chybu je lepší nahlásit nejdřív soukromě.

## Záměrně vynecháno
Čtení AZW3 a KFX v aplikaci, ruční slučování a rozdělování knih, instalátor a `.exe`, automatické aktualizace, macOS a Linux, převod starého katalogu (na tomto PC žádný není).

## Neověřeno
Skutečné knihy, hlavně MOBI, AZW, AZW3 a KFX (chybí mi vzorky), složitě formátované EPUBy, velmi velká PDF, displeje s vysokým DPI.

## Rozhodnuto (22. 12. 2026)
1. Python + Qt, větev `python`.
2. Vlastní obrázek na pozadí a barvy karet zůstávají. Obrázek se vybírá z disku, ne z internetové adresy, aby aplikace nic nestahovala.

## Další kroky (zapsáno 23. 12. 2026)
1. **Typografie a styly zobrazených e-booků:** projít, jak čtečka zobrazuje skutečné knihy, a vyladit to.
2. **Layout a typografie aplikace:** projít okno i dialogy.
   - Známá chyba: když má název v detailu knihy dva řádky, je mezera mezi nimi větší než mezera mezi názvem a autorem nebo dalšími metadaty. Má to být naopak.
3. Při spuštění aplikace je okno bílé, pokud máme tmavý režim tak to vypálí sítnice. Start aplikace to okno musí být tmavé.
4. Připravit jazykové mutace aplikace a možnost překladů.
5. Přebarvíme ikonu aplikace abychom se odlišili od verze Electron
6. Provést audit pomocí skillu ponytail
7. Sepsat dokumentaci aplikace v angličtině.