# Plán: typografie čtečky podle specifikace EPUB

**Doporučení: přestat zahazovat styly knihy.** Převést z nich bezpečnou část do podoby, které rozumí Qt, a pod ni dát vlastní dobře nastavený výchozí vzhled. Dnes čtečka bere z knihy jen šířky obrázků, tučné popisky a na přání písma.

Stav k 23. 12. 2026. Podklady: EPUB 3.3 a EPUB Reading Systems 3.3 (W3C), seznam HTML a CSS podporovaných v Qt 6, rozbor 64 EPUBů z knihovny a zkušební kniha se všemi běžnými prvky.

## Co říká specifikace

- Čtečka **má** použít styly knihy tak, jak jsou napsané, a **nemá** je přebíjet. Přebít je **smí** na přání uživatele.
- Pod styly knihy **má** být výchozí vzhled odpovídající doporučení HTML.
- Čtečka s obrazovkou **musí** podporovat CSS, písma vložená v knize a vzorce MathML.

Poslední bod s Qt celý nesplníme: jeho textové okno umí jen část CSS a MathML vůbec. Plný soulad by znamenal prohlížečový engine, a ten jsme odmítli. Cílem je proto **správný vzhled běžných knih**, ne certifikovaná čtečka.

## Co knihy opravdu používají

64 EPUBů: 59 ve verzi 2, 4 ve verzi 3, 1 neuvádí verzi. Číslo je počet knih, ve kterých se prvek nebo vlastnost vyskytuje.

| Prvek | Knih | Dnes ve čtečce | Umí to Qt |
|---|---|---|---|
| Zarovnání na střed / vpravo | 60 / 26 | **zahodí se** | ano |
| Odsazení prvního řádku | 59 | **zahodí se** | ano, jen v bodech |
| Velikost písma ze stylů | 63 | **zahodí se** | ano, jen v bodech |
| Kurzíva a tučné ze stylů | 61 | **zahodí se** (značky `<em>`, `<strong>` fungují) | ano |
| Okraje odstavců | 62 | nahrazené naší mezerou | ano, jen v bodech |
| Seznamy | 24 | dobré, římské číslice a písmena ze stylů se ztratí | ano |
| Verzálky / kapitálky | 19 / 7 | **zahodí se** | ano |
| Obtékání (float) | 17 | obrázek na vlastním řádku | jen obrázky a tabulky |
| Rámečky | 19 | **zahodí se** | jen tabulky a buňky |
| Tabulky | 11 | sloupce nalepené na sebe, bez linek | ano |
| Prostrkání písmen | 15 | **zahodí se** | ano |
| Citace | 9 | odsazené jen zleva | ano |
| Oddělovací čára | 8 | přes celou šířku | ano |
| Horní index | 7 | dobré | ano |
| Kód a předformátovaný text | 5 | dobré, písmo je trochu světlé a malé | ano |
| Skryté části (`display: none`) | 4 | **zobrazí se** | ne, musíme je vyříznout |
| Obrázky s popiskem (`figure`) | 2 | hotové | – |
| Seznam pojmů | 2 | použitelné | ano |
| Poznámky označené v EPUB 3 | 1 | obyčejný odkaz | musíme doplnit |
| Pevné rozvržení, psaní zprava, MathML | 0 | nepodporované | ne |

## Jak to bude fungovat

Tři vrstvy, vyšší má přednost:

1. **Nastavení čtenáře:** velikost, písmo, řádkování, šířka a barvy. Platí vždy.
2. **Styly knihy:** jen vybrané vlastnosti, převedené pro Qt.
3. **Náš výchozí vzhled:** pro všechno, co kniha neurčí.

**Normalizovat** vypne vrstvu 2 kromě velikosti obrázků. Do nastavení vzhledu přibude **Zarovnání**: podle knihy, na levý prapor, do bloku.

Technicky jde o rozšíření toho, co už máme pro obrázky a písma (`css_rules()`, `known_selector()`, `Reader.picture_rules()`):

- Seznam povolených vlastností. Co na něm není, se zahodí.
- Přepočet `em`, `rem` a `%` na body podle zvolené velikosti písma. Při její změně se kapitola převede znovu.
- Barvy a pozadí se dál zahazují kvůli tmavému režimu.
- Meze proti rozbitým knihám: písmo 70–250 % základu, okraje nejvýš 4 em, žádné záporné hodnoty.

## Cílový vzhled prvků

Hodnoty platí, když kniha neurčí jinak. 1 em je zvolená velikost písma.

| Prvek | Vzhled |
|---|---|
| **Odstavec** | Bez Normalizovat přesně podle knihy: odsazení i mezery. Když kniha neurčí nic, nebo při Normalizovat, platí dnešní mezera bez odsazení. |
| **Nadpisy** | Velikosti 1,8 / 1,5 / 1,25 / 1,1 em. Nad nadpisem dvakrát větší mezera než pod ním. Řádkování 1,3 jako dnes. Dlouhý nadpis se nezarovnává do bloku. |
| **Citace** | Odsazení 1,5 em z obou stran, mezera nad i pod, stejná velikost písma. Podpis vpravo hned pod textem; s Normalizovat se pozná podle pomlčky. Motto má nad sebou 1,5 em pod nadpisem (jinak 0,8 em) a pod sebou 0,8 em. |
| **Motto, věnování, verše** | Zarovnání a kurzíva z knihy. U veršů zůstanou zalomení a pokračování řádku se odsadí. |
| **Seznamy** | Odsazení 1,5 em, mezi položkami čtvrt řádku. Typ číslování z knihy. |
| **Seznam pojmů** | Pojem tučně, vysvětlení odsazené 1,5 em. |
| **Tabulky** | Písmo 0,9 em, linka pod záhlavím a tenké linky mezi řádky, okraj buňky 0,3 × 0,6 em, čísla podle knihy. Široká tabulka nesmí rozšířit sloupec textu. |
| **Rámeček** | Převede se na tabulku s jednou buňkou: tenká linka a vnitřní okraj 0,8 em. |
| **Obrázky a popisky** | Hotové. |
| **Obtékaný obrázek** | Zůstane u okraje, text vedle něj, jen když na text zbude řádek asi 40 písmen (19násobek velikosti písma). O málo širší obrázek se zmenší, jinak na střed. |
| **Oddělovací čára** | Krátká na střed, asi čtvrtina šířky, mezera nad i pod. |
| **Kód** | Neproporcionální písmo 0,9 em, dlouhé řádky se zalomí. |
| **Horní a dolní index** | Nesmí roztáhnout řádek. |
| **Odkaz na poznámku** | Menší číslo v barvě odkazu, po kliknutí poznámka v bublině a tlačítko pro přechod na ni. |
| **Iniciála** | Zvětšené první písmeno na řádku. Zapuštěnou přes více řádků Qt neumí. |

## Kroky

Každý krok je samostatný commit s testy a porovnáním snímků před a po.

1. **Zkušební kniha a snímky (hotovo).** EPUB se všemi prvky z tabulky jako součást testů. K tomu skript, který vykreslí stejné strany z několika skutečných knih, aby bylo vidět, co se kde změnilo.
2. **Převod stylů knihy (hotovo).** Zarovnání, kurzíva a tučné, velikost písma, verzálky, kapitálky, prostrkání, typ číslování a vyříznutí skrytých částí. Volba Zarovnání v nastavení. Největší přínos, týká se skoro všech knih.
3. **Odstavce a nadpisy (hotovo).** Odsazení nebo mezera, první odstavec, mezery kolem nadpisů, okraje z knihy.
4. **Citace, verše, seznamy a čára (hotovo).**
5. **Tabulky a rámečky (hotovo).** Rámečky jen bez Normalizovat; tabulky v obou režimech, šířky sloupců podle obsahu.
6. **Obtékané obrázky (hotovo).** Jen bez Normalizovat; i celý blok s popiskem.
7. **Poznámky v bublině (hotovo).** Podle značek EPUB 3, jinak podle toho, že poznámka začíná číslem odkazu (nebo je v číslovaném seznamu a číslo je v horním indexu). Platí i pro MOBI.
8. **MOBI (hotovo).** Stejný výchozí vzhled, bez Normalizovat odsazení a mezery z atributů `width` a `height`. Styly tam nejsou, formátování je přímo ve značkách.

Po kroku 3 bude dobré čtečku pár dní používat a teprve pak rozhodnout o zbytku.

## Co vynechat

- **Pevné rozvržení, MathML, psaní zprava, zvuk a skripty:** v knihovně je nemá žádná kniha, jen v jedné jsou video a skript. Kdyby taková kniha přibyla, čtečka na to má upozornit a nabídnout otevření v jiném programu. U pevného rozvržení, MathML a psaní zprava to od 26. 12. 2026 dělá, před otevřením knihy se zeptá.
- **Dělení slov:** Qt ho neumí a chtělo by to další balíček se slovníky. Měkká rozdělovací znaménka v knize fungují.
- **Vdovy, sirotci a zlomy stran:** mají smysl až se stránkovaným zobrazením.
- **Selektory jako `:first-child` a `::first-letter`:** Qt je nezná a používá je málo knih.

## Rizika

- **Rozbité styly.** Některé knihy mají celý text malý nebo nesmyslné okraje. Proto meze výše, a jako záchrana Normalizovat.
- **Rychlost.** Kapitola se dnes otevře do půl sekundy. Každý krok to změří a zhoršení o víc než 20 % se musí vyřešit.
- **Místo čtení.** Změna výšky textu ho může jednorázově posunout.

## Rozhodnuto (23. 12. 2026)

1. **Zarovnání do bloku.** Bez Normalizovat platí, co si řekne kniha. V nastavení půjde zvolit levý prapor nebo blok. Volba se týká běžného textu, střed a pravá strana zůstávají podle knihy.
2. **Odstavce.** Bez Normalizovat se řídí knihou. Má-li odsazený první řádek a žádné mezery, čtečka to respektuje.
