"""Finder tilbud i avisernes tekst.

Et tilbud tages kun med, når mængde gange trykt kilo-, liter- eller stykpris giver en pris, der også står
på samme side. Så er mængde og pris bundet sammen, og resten springes over i stedet for at blive gættet.
Tilbud, der kun gælder nogle af avisens dage, springes også over.
"""
import re
from datetime import date

TAL = r"\d{1,3}(?:\.\d{3})+,\d\d|\d+[.,]\d\d?(?!\d)|\d+"
ENHEDSPRIS = re.compile(rf"(?P<maks>max\.?\s*)?(?:(?P<a>kg|liter|stk\.)\s?-?pris|pr\.\s*(?P<b>kg|liter|stk\.))\s*:?\s*(?P<maks2>max\.?\s*|op(?: til)?\s*)?(?P<fler>v/\s?\w+\.?(?:\s\w+\.?)?\s)?(?P<tal>{TAL})(?:,-|\.-)?", re.I)
MAENGDE = re.compile(r"(?<![\d,.x½])(?:(?P<x>\d+)\s?x\s?)?(?P<fra>\d+(?:[.,]\d+)?)(?:\s?[-–/]\s?(?P<til>\d+(?:[.,]\d+)?))?\s?(?P<e>kg|g|ml|cl|dl|liter|l|stk)\b\.?", re.I)
PRIS = re.compile(r"(?<![\d.,/])(\d{1,4})\s?[.,]\s?-(?!\d)|(?<![\d.,/-])(\d{1,4}) (00|25|50|75|90|95)(?![\d.,%]|\s?(?:g|kg|ml|cl|stk|x|%)\b)", re.I)
PORTION = re.compile(r"pr\.?\s*(½\s*kg|100\s*g)\b\.?\s*(\d+)?", re.I)
FAKTOR = {"kg": ("g", 1000), "g": ("g", 1), "ml": ("ml", 1), "cl": ("ml", 10), "dl": ("ml", 100), "liter": ("ml", 1000), "l": ("ml", 1000), "stk": ("stk", 1)}
ENHED = {"kg": ("g", 1000), "liter": ("ml", 1000), "stk.": ("stk", 1)}
# Alt det, der kan stå mellem to varer. Navnet begynder efter det sidste af dem.
SKEL = re.compile(r"""\+\s*pant|pris\s+ugens\s+øvrige\s+dage(?:\s+op\s+til)?(?:\s+\d+,\d\d)?|skarp\s+pris|frit\s+valg|stor\s+(?:pakke|pose|bakke)|begrænset\s+(?:parti|antal)\.?|plus\s*pris|afhentnings-?\s?pris\.?|ekskl\.\s+embl\.|
    pr\.?\s+(?:pakke|pk\.|stk\.?|flaske|pose|bakke|dåse|ramme|kasse|æske|box|net|glas|bæger|bdt\.?|spand|kuvert|½\s*kg|100\s*g)|til\s+denne\s+pris|
    max\.?\s+\d+\s+\w+\.?(?:\s+pr\.\s+kunde(?:\s+pr\.\s+dag)?\.?)?|side\s+\d+|gælder\s+kun\s+(?:med\s+føtex\s+plus\s+appen|m\w+\s+bilka\s+plus\s+ap\w*)|
    herefter\s+er\s+prisen[^.]*\.|(?:max\.?\s*)?(?:kg|liter|stk\.)\s?-?pris\s*[\d.,]+|findes\s+på\s+frost\.|sælges\s+kun\s+i\s+hele\s+rammer\.?|ikke\s+egnet\s+til\s+børn|\b\d{6,}\b|
    nyhed|runde\s+priser|åbent\s+hele(?:\s+nytåret)?|hver\s+søndag|\S+\.dk\S*|(?:bedre\s+)?dyrevel(?:færd)?|fæ\s*rd|medlemsapp|i\s+bakke|vivino|\b\d\s+flasker|hverdagens\s+favoritter""", re.I | re.X)
UGEDAG = r"(?:man|tirs|ons|tors|fre|lør|søn)dag"
# Tegn på, at prisen kun gælder nogle af avisens dage, fx "hver søndag", "pris ugens øvrige dage" eller "sælges fra lørdag d. 19/12".
NOGLE_DAGE = re.compile(rf"øvrige dage|resten af (?:avisens|ugen)|(?<!hver)dagspris|(?:hver|gælder(?: kun)?) {UGEDAG}|weekendfavorit|sælges (?:først |kun )?(?:fra|d\.|den)|{UGEDAG} (?:\d{{6,}} )?(?:d\. ?|den )\d", re.I)
MAANEDER = "januar februar marts april maj juni juli august september oktober november december".split()
DAG = rf"(?:{UGEDAG}\s+)?(?:den\s+|d\.\s*)?(\d{{1,2}})\s*[./]\s*({'|'.join(MAANEDER)}|\d{{1,2}})\b\.?,?(?:\s*20\d\d\b\.?)?"
SPAND = re.compile(rf"{DAG}\s*(?:til\s+og\s+med|til\s+og|t\.?\s?o\.?\s?m\.?|til|[-–])\s*{DAG}", re.I)
GAELDER = re.compile(rf"gælder\s+(?:fra\s+)?(?:og\s+med\s+)?{SPAND.pattern}", re.I)
# Åbningstider: "Lukket d. 25/12", "Torsdag d. 31/12: Kl. 7-15" og "hver fredag kl. 15-19".
AABENT = re.compile(rf"(?:lukket|åbent)\s+{DAG}|(?:{DAG}|(?:hver\s+)?{UGEDAG})\s*:?\s*kl\.?\s*\d+(?:[.:]\d+)?(?:\s*-\s*\d+(?:[.:]\d+)?)?", re.I)
FRA_DAG = re.compile(rf"\bfra\s+{DAG}", re.I)
# "Alle varer på siden sælges fra d. 29/12, på nær hummer, som først sælges fra d. 30/12"
HELE_SIDEN = re.compile(r"alle varer(?:- ?| )?(?:ne )?(?:på siden )?sælges(?P<fra>\s+(?:først\s+)?fra)?", re.I)
# Bilkas pris med app står i sin egen blok ved siden af den almindelige tilbudspris. Mærkatets bogstaver er tit blandet sammen i teksten.
PLUSPRIS = re.compile(r"plus\s*pris\b.{0,110}?(?:peend(?: bilka plus ap\w*)?|bilka plus appen)", re.I)
SALAT = re.compile(r"(?<!\S)(?=\S*[A-ZÆØÅ]{4})[A-ZÆØÅ0-9][A-ZÆØÅ0-9.,?!]{9,}(?!\S)")
APP = re.compile(r"gælder\s+kun\s+m\w+\s+(føtex|bilka)\s+plus", re.I)
LAND = r"(?:Frankrig|Italien|Spanien|Tyskland|Portugal|USA|Chile|Argentina|Australien|New Zealand|Sydafrika|Ungarn|Østrig|Udenlandske?|Dansk/udenlandsk)"
BINDEORD = set("eller og med af i fra på til uden el de la le di del des du den der det en et a à m m. ca for som & + i. pr".split())
IKKE_START = {"Med", "Uden", "Udenlandsk", "Udenlandske", "Optøet", "Frost", "Str", "Str."}
INDLEDNING = re.compile(r"^(?:afhentn?ing fra d\. \d+/\d+|klar til årets sidste aften|udsøgte udskæringer|middag på rekordtid|hverdagsvalg|hverdagens \S+(?: \S+)?(?= kalkun)|gælder(?= [A-ZÆØÅ]))\s+", re.I)
IKKE_NAVN = re.compile(r"(?:frost ?marked|udenlandske?|danmark|med streng|uden streng|frost|optøet|(?:%s)(?:\s*\.?\s*(?:rødvin|hvidvin|rosé|brut|mousserende|asti)(?: eller \w+)?)?)" % LAND, re.I)
SNAK = re.compile(r"er en lækker|sammensætning|kommer fra|nøje udvalg|vivino|stjerner|\bpts\b|åbningstid|\buge \d|find din|selvstændige|opskrift|læs mere|gælder|bestil|priserne|passer til|husk blot|art of the|køb dine|mød vores|personer|kunde|kræver|scan|download|hverdagspriser", re.I)


def dato(dag, maaned, naer):
    """Avisen skriver sjældent årstal, så vi vælger det, der ligger tættest på datoen `naer`."""
    m, bud = int(maaned) if maaned.isdigit() else MAANEDER.index(maaned.lower()) + 1, []
    for aar in (naer.year - 1, naer.year, naer.year + 1):
        try:
            bud.append(date(aar, m, int(dag)))
        except ValueError:                                              # fx 29. februar
            pass
    return min(bud, key=lambda d: abs((d - naer).days), default=None)


def spaend(m, naer):
    """Første og sidste dag i et match af SPAND."""
    fra = dato(m[1], m[2], naer)
    return fra, fra and dato(m[3], m[4], fra)


def periode(sider, i_dag):
    """Avisens første og sidste dag. Forsiden kan også nævne kortere perioder for enkelte varer, så den længste gælder."""
    for side in sider:
        fund = [s for s in (spaend(m, i_dag) for m in GAELDER.finditer(re.sub(r"\s+", " ", side))) if all(s) and 3 <= (s[1] - s[0]).days <= 20]
        if fund:
            return max(fund, key=lambda s: s[1] - s[0])
    raise ValueError("fandt ikke avisens datoer")


def tal(s):
    return float(s.replace(".", "").replace(",", ".") if "," in s else s)


def token(m):
    return float(m[1]) if m[1] else int(m[2]) + int(m[3]) / 100


def sidste(t):
    """Deler teksten efter det sidste skel: (det før, selve varen)."""
    snit = max([s.end() for r in (SKEL, PRIS) for s in r.finditer(t)], default=0)
    return t[:snit], t[snit:]


def dinglende(foer, navn, pris):
    """Prisen kan stå midt i navnet, fx "Castello 18,- flødeost". Så hører teksten foran med."""
    samme = False
    while True:
        slut = [s for r in (SKEL, PRIS) for s in r.finditer(foer) if not re.search(r"\w", foer[s.end():])]
        if not slut:
            break
        s = max(slut, key=lambda s: s.end())
        samme |= s.re is PRIS and abs(token(s) - pris) < 0.005
        foer = foer[:s.start()]
    rest = sidste(foer)[1].strip()
    afsluttet = rest.endswith(".") and re.search(r"\w{4}", navn)
    if rest and not afsluttet and not MAENGDE.search(rest) and len(rest) < 60 and (samme or re.search(r"(?:\beller|,|&)$", rest)):
        return rest + " " + navn.strip()
    return navn


def rens(t):
    t = re.sub(r"(\w)- (?!eller|og\b)(?=[a-zæøå])", r"\1", t)            # orddeling ved linjeskift
    return re.sub(r"\s+", " ", t).strip(" .,:;*•–-←/")


def rens_navn(t, versaler, maerker):
    t = re.sub(r"^\W*spiritusmarked\s+(?=\S)", "", t, flags=re.I)
    t = rens(re.sub(r"\b(okse|grise|kalve|fiske|kold|trækeller|slik)eller\b", r"\1- eller", rens(t)))
    if versaler:  # Meny skriver varenavne med store bogstaver og resten med små
        raekker = [r[0] for r in re.finditer(r"(?:(?<!\S)(?=\S*[A-ZÆØÅ])[^\sa-zæøåéüä]+(?:\s+|$)|(?<!\S)[&+\d][^\sa-zæøå]*\s+)+", t)]
        stor = max(raekker, key=lambda r: len(re.findall(r"[A-ZÆØÅ]", r)), default="")
        if len(re.findall(r"[A-ZÆØÅ]", stor)) >= 5:
            t = rens(re.sub(r"^[\d\s]+", "", stor)).capitalize()
    t = re.split(r"\.?\s*(?:Flere|Udvalgte) varianter|\s+(?:%s)\b" % LAND, t, flags=re.I)[0]
    t = re.sub(r"^(?:[\d.,\-–+/ ]*\d\s*(?:x\s*\d+\s*)?(?:kg|g|ml|cl|stk)?\b\.?\s+)+(?=\D)", "", t, flags=re.I)
    t = re.sub(r"^(?:(?:PAKKER|PR|STK|FLASKER|POSER|G|NET)\b\.?\s+)+", "", t)
    # Hele sætninger foran navnet hører til noget andet på siden.
    dele = re.split(r"(?<=[A-Za-zæøå]{4})\.\s+(?=[A-ZÆØÅ])", t)
    t = INDLEDNING.sub("", next((d for d in reversed(dele) if len(d) >= 4), t))
    # Løbende tekst foran navnet: skær ved sidste skift fra småt til stort begyndelsesbogstav.
    ord_ = t.split()
    for i in range(len(ord_) - 1, 4, -1):
        foer, f = [o for o in ord_[:i] if re.search(r"[A-Za-zÆØÅæøå]", o)], ord_[i - 1].strip(".,:")
        smaa = sum(1 for o in foer if o[:1].islower())
        if ord_[i][:1].isupper() and ord_[i].strip(".,") not in IKKE_START and (f.isalpha() and f.islower() or re.fullmatch(r"\d+/\d+", f)) \
                and f not in BINDEORD and not ord_[i - 1].endswith(",") and smaa >= 4 and smaa >= 0.55 * len(foer):
            t = " ".join(ord_[i:])
            break
    # Overskrift klistret foran et kendt mærke, fx "Sødt og salt Kims Nødder".
    lille = t.lower()
    if not any(lille.startswith(m + " ") for m in maerker):
        steder = [i for m in maerker if (i := lille.find(" " + m + " ")) > 0]
        foran = lille[:min(steder)] if steder else ""
        if len(foran.split()) > 1 and not re.search(r",|/|\beller\b", foran) and foran.split()[-1] not in BINDEORD | {"alkoholfri", "økologisk", "økologiske", "dansk", "danske", "fersk", "ferske", "grøn", "&"}:
            t = t[len(foran) + 1:]
    t = re.sub(r"^(?:med|fra)\s+(?=\S+\s)", "", t, flags=re.I)
    t = re.sub(r"\b(okse|kalve|grise) (mørbrad|cuvette|culotte|klump|filet)", r"\1\2", t, flags=re.I)
    t = rens(re.sub(r"\s+\d{1,2}(?:\s*stk\.?)?$", "", rens(t)))
    if versaler or re.match(r"[a-zæøå]+-", t):
        t = t[:1].upper() + t[1:]
    if len(t) > 85:
        t = t[:80].rsplit("," if "," in t[25:80] else " ", 1)[0] + " m.fl."
    return t


def pyn(t):
    t = re.sub(r"ekskl\.\s+embl\.?", "+ pant", t, flags=re.I)
    t = re.sub(r"\b(?:fl|ds)\.\s*|gælder kun lukkede forpakninger\.?|findes på frost\.?|begrænset (?:parti|antal)\.?|sælges kun i hele rammer\.?|afhentningspris\.?", "", t, flags=re.I)
    return re.sub(r"\s+([,.])", r"\1", rens(t))


def navn_ok(n):
    brokker = sum(1 for o in n.split() if len(o) <= 2 and o.isalpha() and o.lower() not in BINDEORD)
    return len(re.findall(r"[A-Za-zÆØÅæøåé]", n)) >= 4 and (n[:1].isupper() or n[:1].isdigit()) and brokker < 4 and not SNAK.search(n) \
        and not IKKE_NAVN.fullmatch(n) and n.split()[-1].lower() not in {"eller", "og", "med", "i", "af", "fra", "til", "for", "den", "en", "er"}


def laes(sider, fra, til, versaler=False, maerker=()):
    """Tilbuddene i en avis, der gælder fra `fra` til `til`, og de steder, der blev sprunget over."""
    def hele_perioden(m):
        a, b = spaend(m, fra)
        return "" if a and b and a <= fra and b >= til else m[0]

    def fra_start(m):
        a = dato(m[1], m[2], fra)
        return "" if a and a <= fra else m[0]

    ud, forkastet = [], []
    for nr, raa in enumerate(sider, 1):
        side = re.sub(r"\b1/2\s*kg", "½ kg", re.sub(r"\s+", " ", raa), flags=re.I).replace("m ørbrad", "mørbrad")
        side = PLUSPRIS.sub(" ", FRA_DAG.sub(fra_start, AABENT.sub("", SPAND.sub(hele_perioden, side))))
        side, start = side if versaler else SALAT.sub(" ", side), fra
        if m := HELE_SIDEN.search(side):
            # Den seneste af datoerne passer på alt på siden, også undtagelserne.
            datoer = list(re.finditer(DAG, side[m.end():m.end() + 140], re.I))
            start = max((d for x in datoer if (d := dato(x[1], x[2], fra))), default=None)
            if not m["fra"] or not start or start > til:
                continue
            side = side[:m.start()] + side[m.end() + datoer[-1].end():]
        side = re.sub(r"\b(?:normalpris|spar)\s+\d+\s?(?:[.,]\s?-|[ ,]\d\d\b)", "", side, flags=re.I)
        tokens = {token(m) for m in PRIS.finditer(side)}
        # "Pr. stk. 49 95" er varens pris. Kun "Pr. stk. 7,33" er en stykpris.
        ankre, forrige = [m for m in ENHEDSPRIS.finditer(side) if (m["b"] or "").lower() != "stk." or re.fullmatch(r"\d+,\d\d", m["tal"])], 0
        for n, m in enumerate(ankre):
            foer, forrige = side[forrige:m.start()], m.end()
            efter = side[m.end():ankre[n + 1].start() if n + 1 < len(ankre) else m.end() + 160]
            enhed, faktor = ENHED[(m["a"] or m["b"]).lower()]
            ep = tal(m["tal"])
            if m["fler"] or not ep:
                continue
            if NOGLE_DAGE.search(foer) or NOGLE_DAGE.search(efter[:60]):
                forkastet.append((nr, "DAGE: " + foer[-70:], m[0]))
                continue
            fint = lambda n: rens_navn(n, versaler, maerker)

            def passer(x):
                """Prisen for mængden x, hvis den findes på siden. Den trykte enhedspris er afrundet."""
                e, f = FAKTOR[x["e"].lower()]
                if e != enhed:
                    return None
                q = float(x["fra"].replace(",", ".")) * f * int(x["x"] or 1)
                p = next((p for p in tokens if abs(p - q / faktor * ep) <= max(0.011, 0.006 * q / faktor + 0.004)), None)
                stoerst = float(x["til"].replace(",", ".")) * f * int(x["x"] or 1) if x["til"] else q
                return (p, q, stoerst) if p and stoerst >= q else None

            fund = None
            for x in reversed(list(MAENGDE.finditer(foer))):
                r = passer(x)
                if not r:
                    continue
                mellem = PRIS.search(foer, x.end())
                if mellem and (mellem.start() - x.end() > 25 or abs(token(mellem) - r[0]) > 0.005):
                    break
                if not mellem and re.match(r"\W*\d+(?:[.,]\d+)?\s?(?:g|kg|cl|ml|liter)\b", foer[x.end():]):
                    break                                               # to varer flettet sammen
                pre, navn = sidste(foer[:x.start()])
                foran, bagved = dinglende(pre, navn, r[0]), sidste(foer[x.end():])[1]
                # NAVN 500 g. Kg pris 99,90 eller 500 G 49 95 NAVN Kg pris 99,90
                for navn, tekst in [(bagved, ""), (foran, "")] if mellem else [(foran, foer[x.end():]), (bagved, "")]:
                    if navn_ok(fint(navn)):
                        fund = (*r, navn, tekst, x)
                        break
                break
            if not fund:                                                # NAVN Kg pris 99,90. 500 G 49 95
                for x in [*MAENGDE.finditer(efter[:34]), *MAENGDE.finditer(side)]:
                    r = passer(x)
                    p = r and PRIS.search(x.string, x.end(), x.end() + 20)
                    if p and abs(token(p) - r[0]) < 0.005:
                        fund = (*r, sidste(foer)[1], "", x)
                        break
            if not fund and enhed == "g":                               # NAVN Kg pris 199,90. Pr. ½ kg 99 95
                for p in [*PORTION.finditer(efter[:60]), *reversed(list(PORTION.finditer(foer)))]:
                    q = 100 if p[1].startswith("100") else 500
                    pris = round(ep * q / 1000, 2)
                    if any(abs(t - pris) < 0.011 for t in tokens) or p[2] == str(int(pris)):
                        pre, navn = sidste(foer)
                        fund = (pris, q, None, dinglende(pre, navn, pris), "", "½ kg" if q == 500 else "100 g")
                        break
            if not fund:
                forkastet.append((nr, foer[-70:], m[0]))
                continue
            pris, mindst, stoerst, navn, tekst, maerkat = fund
            navn = fint(navn)
            if not isinstance(maerkat, str):                            # "4 stk. 800 g" og "2 STK./500 G"
                antal = re.search(r"(\d+)\s*stk\.?\s*/?\s*$", maerkat.string[:maerkat.start()], re.I) if enhed != "stk" else None
                maerkat = (f"{antal[1]} stk., " if antal else "") + rens(maerkat[0]).lower()
            if not navn_ok(navn):
                forkastet.append((nr, "NAVN: " + navn, m[0]))
                continue
            if re.fullmatch(r"(?:gris|okse|kalv|kylling)", navn, re.I) and "% fedt" in tekst:
                navn = f"Hakket {navn.lower()}ekød".replace("okseek", "oksek").replace("kyllinge", "kylling")
            maks = re.search(r"max\.?\s+(\d+)\s+\w+\.?\s+pr\.\s+kunde", efter, re.I)
            app = APP.search(efter[:70])
            ud.append({"side": nr, "fra": max(fra, start).isoformat(), "navn": navn, "tekst": pyn(tekst), "maerkat": maerkat, "pris": pris, "enhedspris": ep, "enhed": enhed, "maengde": mindst, "stoerst": stoerst or mindst,
                       "interval": stoerst is not None and stoerst != mindst, "loes": stoerst is None, "maks": int(maks[1]) if maks else None,
                       "app": app[1].capitalize() + " Plus" if app else None, "frost": bool(re.search(r"\bfrost\b", tekst + efter[:25], re.I))})
    return ud, forkastet
