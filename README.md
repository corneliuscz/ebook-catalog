# Book Catalog

Jednoduchý katalog e-knih pro Windows 10 a 11. Ukážete mu složku s knihami a on je zobrazí s obálkami, hodnocením, stavem čtení a poznámkami. Nic neposílá na internet a vaše soubory nemění.

Přepis [původní aplikace v Electronu](https://github.com/shanteshpatil/ebook-catalog) (autor shanteshpatil, licence MIT) do Pythonu a Qt.

## Instalace

1. Nainstalujte [uv](https://docs.astral.sh/uv/).
2. Spusťte `setup.cmd`. Nainstaluje tři balíčky do složky `.venv` a na plochu dá zástupce **Book Catalog**.

Složku aplikace pak nepřesouvejte, případně spusťte `setup.cmd` znovu.

## Formáty

| Formát | Název, autor, obálka | Otevření |
|---|---|---|
| EPUB | ano | v aplikaci |
| MOBI, starší AZW | ano | v aplikaci (bez DRM) |
| PDF, AZW3 | ano | ve výchozím programu |
| DOCX | bez obálky | ve výchozím programu |
| KFX | jen název souboru | ve výchozím programu |

Více formátů téže knihy ve stejné složce se ukáže jako jedna kniha. Spojí se soubory se stejným jménem, nebo se stejným názvem a autorem uvnitř. Otevírá se EPUB, pak MOBI, pak PDF; jiný formát vyberete šipkou u tlačítka.

## Data a záloha

Vše je v `%APPDATA%\BookCatalog`: `books.db` (katalog), `books.bak.db` (záloha z posledního spuštění) a `covers` (obálky). Pro vlastní zálohu stačí zkopírovat celou složku při zavřené aplikaci.

- Kniha, jejíž soubor zmizí, zůstane v katalogu jako chybějící i s poznámkou a hodnocením.
- Mazání z aplikace přesouvá soubory do Koše.

## Vývoj

```
.venv\Scripts\python -m unittest
```

Závislosti jsou zamčené v `uv.lock` včetně kontrolních součtů. Instalují se jen hotové balíčky (wheel) starší než 14 dní. Aktualizace je vždy ruční: změnit verzi v `pyproject.toml`, spustit `uv lock`, `uv sync` a testy.
