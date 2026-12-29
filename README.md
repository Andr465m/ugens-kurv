# Ugens kurv

En hjemmeside med madtilbud fra 15 danske butikker, en madplan ud fra ugens priser og en indkøbsliste. Den ligger gratis på GitHub Pages og henter selv nye priser hver dag.

Siden er et ikke-kommercielt hobbyprojekt og er ikke tilknyttet kæderne.

## Læg siden på GitHub

1. Log ind på [github.com](https://github.com), og opret et tomt, offentligt repository, fx `ugens-kurv`. Lad være med at tilføje README eller andre filer.
2. Læg filerne derop med `git push`. GitHub bygger siden med det samme, men lægger den ikke ud endnu.
3. Lav en ny Prej-nøgle under "Min konto" på [prej.dk/konto](https://prej.dk/konto).
4. I repositoriet: **Settings → Secrets and variables → Actions → New repository secret**. Navnet er `PREJ_NOEGLE`, og værdien er nøglen.
5. **Settings → Pages → Source: GitHub Actions**.
6. **Actions → Opdater siden → Run workflow**. Efter et par minutter ligger siden på `https://<brugernavn>.github.io/<repository>/`.

Nøglen må kun ligge i GitHubs secret og i filen `.prej-noegle` på din egen pc, som git springer over. Byggeriet stopper, hvis nøglen dukker op i en anden fil.

## Sådan holder den sig opdateret

GitHub kører `scripts/opdater.py` to gange om dagen, cirka kl. 6 og 12 (en time senere om sommeren). Den anden kørsel henter kun det, der ikke lykkedes om morgenen.

| Kilde | Hentes | Nøgle |
| --- | --- | --- |
| REMA 1000's webshop og lidl.dk | Hver dag | Nej |
| Tilbudsaviser fra Spar, Meny, Let-Køb, Min Købmand, Føtex og Bilka | Hver dag | Nej |
| [Prej](https://prej.dk) | Når en butiks tilbud er udløbet | Ja |

Prej giver 200 kald om ugen, og kvoten nulstilles natten til mandag. En almindelig uge bruger cirka 60-90. Derfor hentes en butik først igen, når dens gemte tilbud er udløbet. Er kvoten knap, kommer de butikker først, som kun findes hos Prej: Netto, 365discount, SuperBrugsen, Kvickly, Nemlig, Brugsen og Løvbjerg. Resten venter til mandag.

- Er en kilde nede, bruger siden de gemte tilbud, til de udløber. Efter tre dage fejler kørslen, så GitHub sender en mail. Årsagen står nederst i kørslens log under **Actions**.
- Kvoten er fælles. Når GitHub henter priserne, så lad være med at hente dem på din egen pc.
- GitHub sætter planlagte kørsler på pause, hvis der ikke er sket noget i repositoriet i 60 dage. Du får en mail først og kan slå dem til igen under **Actions**.

## Kør den på din egen pc

Du skal kun bruge Python 3.12 eller nyere.

```powershell
python scripts/opdater.py
```

```powershell
python -m http.server 8123 --directory site
```

Siden ligger så på http://localhost:8123. Har du kun ændret i opskrifter eller kode, kan `python scripts/byg_data.py` bygge siden igen uden at hente noget.

## Ret noget selv

- `data/opskrifter.json`: opskrifterne. Mængderne er pr. person.
- `data/ingredienser.json`: hvilke varer hver ingrediens må købes som. Skriver kørslen "Ingen vare til …", har REMA nok skiftet navn på varen, og så er det `find`, der skal rettes.
- `data/soegeord.json`: søgningens ordbog, ét emne pr. linje. `ord` er det, man kan skrive, `varer` er det, der findes, og `ogsaa` er det, der vises under "Minder om det, du søger". `laks` finder ordet med bøjninger, `laks*` begynder med det, `*laks` ender på det, og `-` foran udelader varen.
- `site/logoer/`: kædernes logoer. REMA 1000, Netto, Føtex, Lidl, Spar og Løvbjerg er fra Wikimedia Commons, resten fra kædernes egne sider. De er kædernes varemærker og bruges kun til at vise, hvor en vare er fra. Slettes en linje i `LOGO` øverst i `site/app.js`, vises butikkens navn i stedet.
- `site/style.css`: farverne står i de første linjer, både til lyst og mørkt.
- `data/netto-avis.csv`: Nettos avis for nytårsugen 2026, læst i hånden. Den bruges ikke efter 31. december og kan slettes.

## Priserne

De hentede priser ligger ikke i repositoriet, kun i GitHubs cache og på den færdige side. Data fra Prej må bruges ikke-kommercielt med tydelig henvisning, og den står nederst på siden.

Tilbud i aviserne tages kun med, når mængde og kilopris passer med prisen. Tilbud, der kun gælder enkelte dage, springes over.
