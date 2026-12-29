"""Samler kilderne til site/data.json og kontrollerer dem undervejs.

Kører kontroller, der stopper bygningen ved fejl, så siden ikke viser forkerte priser.
"""
import collections, csv, html, json, os, re, sys
from datetime import date, datetime, timedelta, timezone

from avistekst import laes
from filer import ROD, advar, laes_fil
from regler import IKKE_MAD, KATEGORIER, Gaet, alkohol, ret_kategori, stammer

ENHED = {"kg": ("g", 1000), "ltr": ("ml", 1000), "stk": ("stk", 1)}
KATEGORI = {"Kød": "Kød, fisk & fjerkræ", "Fjerkræ": "Kød, fisk & fjerkræ", "Fisk": "Kød, fisk & fjerkræ", "Pålæg": "Køl",
            "Ost": "Ost m.v.", "Brød": "Brød & Bavinchi", "Færdigmad": "Nemt & hurtigt", "Dessert": "Slik", "Snacks": "Slik",
            "Drikke": "Drikkevarer", "Frugt og grønt": "Frugt & grønt"}
I_DAG = date.today().isoformat()
# Nettos avis for nytårsugen er læst i hånden. Når den er udløbet, bruges Nettos tilbud fra Prej.
NETTO_FRA, NETTO_TIL = "2026-12-27", "2026-12-31"


def slutdato(iso):
    # REMA's system skriver 1. januar, men avisen gælder til og med 31. december.
    return iso[:4] + "-01-01" == iso and f"{int(iso[:4]) - 1}-12-31" or iso


STORT = {"REMA", "DOCG", "DOC", "DOP", "IGT", "IGP", "MSC", "ASC", "IPA", "UHT", "BBQ", "XL", "L", "M/L", "S/M", "L/XL"}
SMAAT = {"økologisk", "økologiske", "øko", "smag", "med", "og", "uden", "pk", "pak", "stk", "gr", "m", "u", "er", "min", "til", "i", "på", "af", "fra", "str"}


def paen(info, smaa):
    """REMA skriver alt med stort. "1.5 KG. / DANMARK KL.2" bliver til "1,5 kg, Danmark kl. 2". `smaa` er ord, som Prej skriver med lille."""
    m = re.match(r"([\d.,]+)\s*(GR|KG|CL|ML|LTR|STK)\.?(?:\s*/\s*(.*))?$", info)
    if not m:
        return info
    ud = m[1].replace(".", ",") + " " + {"GR": "g", "LTR": "l", "STK": "stk."}.get(m[2], m[2].lower())
    ord_ = lambda o: o[0] if o[0] in STORT else o[0].lower() if o[0].lower() in SMAAT | smaa else o[0].capitalize()
    rest = re.sub(r"\s+", " ", re.sub(r"LAND/KL\.?:? ?SE VAREN\.?", "", m[3] or "")).strip(" ,/")
    rest = re.sub(r"\bKl\.?\s*(?=\d)", "kl. ", re.sub(r"\b(?:[SML]/X?[SML]|[^\W\d_]+(?:'[^\W\d_]+)?)\b", ord_, rest))
    return ud + (", " + rest[0].upper() + rest[1:] if rest else "")


def uoplyst(v):
    """REMA har glemt aldersgrænsen på sekspakken med 1664, men ikke på den enkelte dåse."""
    return 16 if v["navn"].startswith("1664") and not re.search(r"0[.,]0|alkoholfri", f"{v['navn']} {v['info']}", re.I) else None


def rema(kilde):
    ud = []
    for v in kilde["varer"]:
        priser = []
        for p in v["priser"]:
            enh, faktor = ENHED.get(p["compare_unit"], ("stk", 1))
            if not p["price"] or not p["compare_unit_price"]:
                continue
            tilbud = p["is_advertised"] or p["is_campaign"]
            til = p["ending_at"][:10]
            priser.append({"pris": p["price"], "enhedspris": p["compare_unit_price"], "fra": p["starting_at"][:10],
                           "til": slutdato(til) if tilbud else til, "tilbud": tilbud, "avis": p["is_advertised"],
                           "maks": p["max_quantity"], "over_maks": p["price_over_max_quantity"], "pant": p["deposit"]})
            maengde = round(p["price"] / p["compare_unit_price"] * faktor, 1)
        if priser:
            ud.append({"id": f"r{v['id']}", "butik": "REMA 1000", "navn": v["navn"].capitalize(), "info": v["info"],
                       "kat": v["afdnavn"], "afd": v["afd"], "raa": v["navn"], "enhed": enh, "maengde": maengde,
                       "priser": priser, "alder": v["alder"] or uoplyst(v), "alle_butikker": v["alle_butikker"]})
    return ud


def netto(sti):
    ud, afvigelser = [], []
    if I_DAG > NETTO_TIL or not sti.exists():
        return ud, afvigelser
    with open(sti, encoding="utf-8") as f:
        for nr, r in enumerate(csv.DictReader(f, delimiter=";")):
            pris, mindst, stoerst = float(r["pris"]), float(r["min"]), float(r["maks"])
            faktor = 1 if r["enhed"] == "stk" else 1000
            beregnet = round(pris / mindst * faktor, 2)
            trykt = float(r["trykt"]) if r["trykt"] else None
            usikker = trykt is not None and abs(beregnet - trykt) > 0.02
            if usikker:
                afvigelser.append(f"side {r['side']}: {r['navn']} - beregnet {beregnet}, trykt {trykt}")
            fra = "2026-12-30" if "Sælges fra 30/12" in r["note"] else NETTO_FRA
            tekst = f"{mindst:g}" + (f"-{stoerst:g}" if stoerst != mindst else "") + f" {r['enhed']}"
            ud.append({"id": f"n{nr}", "butik": "Netto", "navn": r["navn"], "info": tekst, "kat": KATEGORI.get(r["kategori"], r["kategori"]),
                       "enhed": r["enhed"], "maengde": mindst, "stoerst": stoerst, "interval": stoerst != mindst, "side": int(r["side"]),
                       "note": r["note"], "app": float(r["app"]) if r["app"] else None, "usikker": usikker,
                       "priser": [{"pris": pris, "enhedspris": beregnet, "fra": fra, "til": NETTO_TIL, "tilbud": True, "avis": True}]})
    return ud, afvigelser


LIDL_KAT = [("Frosne", "Frost"), ("Frugt og grønt", "Frugt & grønt"), ("Kød & fjerkræ", "Kød, fisk & fjerkræ"), ("Fisk og skaldyr", "Kød, fisk & fjerkræ"),
            ("æg/Ost", "Ost m.v."), ("Ost, mejeri", "Mejeri"), ("Bageri", "Brød & Bavinchi"), ("Slik & snacks", "Slik"), ("Færdigretter", "Nemt & hurtigt"),
            ("Drikkevarer", "Drikkevarer"), ("Kaffe", "Drikkevarer"), ("Vin, øl", "Drikkevarer")]
UKENDT_SLUT = "2099-12-31"
# Ord, der står som mærke hos Prej, men også er almindelige ord i varenavne.
IKKE_MAERKE = set("øvrige rosé dansk danske original økologisk økologiske sauvignon chardonnay riesling pinot tawny barolo prosecco moscato cava".split())


def lidl(kilde):
    ud, set_ = [], set()
    for v in kilde["varer"]:
        g = v["gruppe"]
        mad = "/Mad og mad" in g and "Blomster" not in g and "Kæledyr" not in g
        alkohol = "/Vin, øl" in g
        # Varer uden startdato er fast sortiment og ikke tilbud.
        if not v["fra"] or not (mad or alkohol):
            continue
        p, kun_plus = (v["pris"], False) if v["pris"].get("price") else (v["plus"] or {}, True)
        if not p.get("price"):
            continue
        # Lidl angiver midnat dansk tid. Tre timers margen giver den rigtige dag både sommer og vinter.
        dag = lambda ts, t: (datetime.fromtimestamp(ts, timezone.utc) + timedelta(hours=t)).date().isoformat()
        grund = (p.get("basePrice") or {}).get("text") or ""
        pakke = (p.get("packaging") or {}).get("text") or ""
        m = re.search(r"Pr\.\s*(kg|l|liter|stk)\b\.?\s*(maks\.?)?\s*([\d.]*\d,\d\d)", grund, re.I)
        enhed = {"kg": "g", "l": "ml", "liter": "ml", "stk": "stk"}[m[1].lower()] if m else "stk" if pakke.lower().startswith("stk") else None
        enhedspris = float(m[3].replace(".", "").replace(",", ".")) if m else p["price"] if enhed else None
        noegle = (v["navn"], p["price"], pakke, v["fra"])
        if noegle in set_:
            continue
        set_.add(noegle)
        plus_pris = (v["plus"] or {}).get("price")
        ud.append({"id": f"l{v['id']}", "butik": "Lidl", "navn": v["navn"].lstrip("- "), "info": pakke, "enhed": enhed, "interval": bool(m and m[2]),
                   "kat": next((b for a, b in LIDL_KAT if a in g), "Kolonial"),
                   "alder": 18 if v["alder"] or alkohol and not re.search(r"alkoholfri|ikke-alkoholisk", g + v["navn"], re.I) else None, "foer": p.get("oldPrice") or None,
                   "note": "Kun med Lidl Plus" if kun_plus else "", "plus": plus_pris if not kun_plus else None,
                   "priser": [{"pris": p["price"], "enhedspris": enhedspris, "fra": dag(v["fra"], 3),
                               "til": dag(v["til"], -3) if v["til"] else UKENDT_SLUT, "tilbud": True, "avis": True}]})
    return ud


PREJ_BUTIK = {"365discount": "365discount", "bilka": "Bilka", "bilkatogo": "Bilka", "brugsen": "Brugsen", "fotex": "Føtex", "kvickly": "Kvickly",
              "letkob": "Let-Køb", "lovbjerg": "Løvbjerg", "meny": "Meny", "minkobmand": "Min Købmand", "nemlig": "Nemlig", "netto": "Netto",
              "spar": "Spar", "superbrugsen": "SuperBrugsen"}
KAPSLER = re.compile(r"kaps[le]|\bpuder\b|\bpads?\b|dolce gusto|senseo|tassimo|nespresso", re.I)
MULIGT_HALVT_KILO = "Kan være pris pr. ½ kg. Tjek avisen."


def loesvaegt(v):
    """Kød, der tit sælges efter vægt."""
    return v["kategori"] == "koed-og-fisk" or bool(re.search(r"mørbrad|culotte|filet|\bsteg\b", v["name"], re.I))


def maengde_ok(v):
    """Prej gætter nogle mængder ud fra navnet. Dem, der ikke kan passe, vises uden kilopris."""
    q, pris = v["quantity"], v["price"] / 100
    if not q or v["unit"] not in ("g", "ml", "stk") or v["unit"] == "g" and KAPSLER.search(v["name"]):
        return False
    if v["unit"] == "stk":
        # Ferskt kød fra aviserne står som "1 stk", selv om prisen tit er pr. ½ kg.
        return not loesvaegt(v)
    lav, hoej, kr = (3, 5000, 5) if v["unit"] == "g" else (20, 12000, 4)
    if v["kategori"] == "frost" and v["unit"] == "ml":
        lav = 60
    return lav <= q <= hoej and pris / q * 1000 >= kr


def prej(kilde):
    """Tilbud fra Prej. Kun de felter, siden viser, kommer med."""
    ud, set_ = [], set()
    kategori = kilde["kategorier"]
    alle = [(navn.split("/")[0], p["pr"], v) for navn, p in kilde["portioner"].items() for v in p["varer"]]
    for kaede, pr, v in sorted(alle, key=lambda x: x[0] == "bilkatogo"):
        v = {**v, "kategori": kategori.get(str(v["product_id"]))}
        if v["kategori"] not in KATEGORIER:  # ikke mad, eller kategorien er ikke slået op endnu
            continue
        butik, pris, navn = PREJ_BUTIK[kaede], v["price"] / 100, re.sub(r"^(\w+) \1\b", r"\1", html.unescape(v["name"])).strip(" .,-")
        noegler = {(butik, v["product_id"], pris), (butik, navn.lower(), pris, v["quantity"])}
        if noegler & set_ or IKKE_MAD.search(navn):
            continue
        set_ |= noegler
        maerke = html.unescape(v["brand"] or "")
        maerke = "" if maerke.lower() in navn.lower() or not re.search(r"[A-Za-zÆØÅ]{2}", maerke) or maerke == "Øvrige" else maerke
        ok = maengde_ok(v)
        kat, note = ret_kategori(navn, KATEGORIER[v["kategori"]], v["unit"], v["quantity"]), []
        if kaede == "bilkatogo":
            note.append("Pris fra BilkaToGo")
        if v["multi_buy"]:
            note.append(f"{v['multi_buy']['price_each'] / 100:.2f} kr. pr. stk. ved køb af {v['multi_buy']['quantity']}".replace(".", ",", 1))
        if not ok and loesvaegt(v):
            note.append(MULIGT_HALVT_KILO)
        ud.append({"id": f"p{len(ud)}", "butik": butik, "navn": navn, "info": ", ".join(x for x in (v["quantity_label"] if ok else "Mængde ikke oplyst", maerke) if x),
                   "kat": kat, "enhed": v["unit"] if ok else None, "maengde": v["quantity"], "alder": 18 if alkohol(navn, kat, maerke) else None, "note": ". ".join(note),
                   # En førpris på over fire gange tilbuddet er som regel prisen for en hel kasse.
                   "foer": v["normal_price"] / 100 if v["normal_price"] and v["price"] < v["normal_price"] <= 4 * v["price"] else None,
                   "priser": [{"pris": pris, "enhedspris": round(pris / v["quantity"] * (1 if v["unit"] == "stk" else 1000), 2) if ok else None,
                               "fra": v["offer_starts"] or pr, "til": v["offer_ends"], "tilbud": True}]})
    return ud


def ikke_mad(tilbud):
    """Er tilbuddet ikke mad? Parfume og creme kendes også på literprisen, og på en side med mest den slags er resten det også."""
    fund = {id(o): bool(IKKE_MAD.search(o["navn"] + " " + o["tekst"])) or o["enhed"] == "ml" and o["enhedspris"] > 2500 for o in tilbud}
    paa_siden = collections.defaultdict(list)
    for o in tilbud:
        paa_siden[o["side"]].append(fund[id(o)])
    return [o for o in tilbud if fund[id(o)] or len(s := paa_siden[o["side"]]) > 3 and sum(s) > 0.6 * len(s)]


def aviser(kilde, gaet, maerker):
    """Tilbud læst direkte i avisernes tekst. `kilde` er hver butiks aviser, den ældste først."""
    ud, set_ = [], set()
    for butik, a in ((b, a) for b, liste in kilde.items() for a in liste):
        # Nogle kæder lægger den nye avis på den gamles adresse. Så kan den gamle ikke linkes mere.
        nyest = [x["fra"] for x in kilde[butik] if x["url"] == a["url"]][-1] == a["fra"]
        laest = laes(a["sider"], date.fromisoformat(a["fra"]), date.fromisoformat(a["til"]), versaler=butik == "Meny", maerker=maerker)[0]
        fra_ = {id(o) for o in ikke_mad(laest)}
        for o in laest:
            noegle = (butik, a["fra"], o["pris"], o["enhedspris"], tuple(sorted(stammer(o["navn"]))[:3]))
            if id(o) in fra_ or noegle in set_:
                continue
            set_.add(noegle)
            alt = o["navn"] + " " + o["tekst"]
            kat = "Frost" if o["frost"] else "Drikkevarer" if o["enhed"] == "ml" and re.search(r"\bcl\b|vin\b|pant", o["maerkat"] + o["tekst"]) \
                else gaet(alt, () if o["enhed"] == "ml" or re.search(r"kaffe|\bte\b|caf[eé] noir|gevalia", alt, re.I) else {"Drikkevarer"})
            tekst = o["tekst"] if len(o["tekst"]) <= 70 else o["tekst"][:67].rsplit(" ", 1)[0] + " …"
            ud.append({"id": f"a{len(ud)}", "butik": butik, "navn": o["navn"], "info": ("Pr. " if o["loes"] else "") + o["maerkat"] + (". " + tekst if tekst else ""),
                       "kat": kat, "enhed": o["enhed"], "interval": o["interval"], "maengde": o["maengde"], "stoerst": o["stoerst"], "side": o["side"],
                       "link": f"{a['url']}?page={o['side']}" if nyest else None, "note": f"Kun med {o['app']}" if o["app"] else "",
                       "alder": 18 if alkohol(o["navn"], kat, o["tekst"]) else None,
                       "priser": [{"pris": o["pris"], "enhedspris": o["enhedspris"], "fra": o["fra"], "til": a["til"], "tilbud": True, "maks": o["maks"]}]})
    return ud


# Ord, der ikke siger, hvilken vare det er.
FYLD = stammer("""eller flere varianter dansk danske økologisk økologiske udenlandske med uden fersk ferske hele stor store frost pakke mix original premium fra
    marked skiver skåret røget kogt optøet panerede hvid sort rød grøn italiensk fransk franske alkoholfri sukkerfri classic""")


def samme(a, v, maerker):
    """Er avisens tilbud `a` det samme som varen `v` fra samme butik? Prisen skal være ens, dagene og mængden passe og navnene have varen til fælles."""
    pa, pv = a["priser"][0], v["priser"][0]
    if abs(pa["pris"] - pv["pris"]) > 0.05 or pa["fra"] > pv["til"] or pv["fra"] > pa["til"]:
        return False
    if v["enhed"] and v["enhed"] == a["enhed"]:
        q = pv["pris"] / pv["enhedspris"] * (1 if v["enhed"] == "stk" else 1000)
        if not 0.95 * a["maengde"] <= q <= 1.05 * a["stoerst"]:
            return False
    na, nv = a["navn"].lower(), v["navn"].lower() + " " + v["info"].lower()
    sa, sv = stammer(na) - FYLD, stammer(v["navn"]) - FYLD
    faelles = {o for o in sa if len(o) > 3 and o in nv} | {o for o in sv if len(o) > 3 and o in na + " " + a["info"].lower()}
    kun_maerke = {o for m in maerker for o in stammer(m)}
    if faelles - kun_maerke:
        return True
    # Kun mærket er fælles. Det er nok, når avisen dækker flere varer ("Haribo", "KiMs chips eller snacks").
    return bool(faelles) and (a["interval"] or not sa - kun_maerke or bool(re.search(r"\beller\b|,|flere|m\.fl", na + a["info"])))


def flet(liste, avis, maerker):
    """Deler avisens tilbud i dem, listen mangler, og dem, den har. Kendte varer uden mængde får avisens, når navnet er det samme."""
    pr_butik, nye, udfyldt = collections.defaultdict(list), [], 0
    for v in liste:
        pr_butik[v["butik"]].append(v)
    for a in avis:
        ens = [v for v in pr_butik[a["butik"]] if samme(a, v, maerker)]
        if not ens:
            nye.append(a)
        for v in ens:
            ord_ = stammer(v["navn"]) - FYLD
            if not v["enhed"] and not a["interval"] and ord_ and sum(o in a["navn"].lower() for o in ord_) > 0.5 * len(ord_):
                v.update(enhed=a["enhed"], info=a["info"], note=v["note"].replace(MULIGT_HALVT_KILO, "").strip(". "))
                v["priser"][0]["enhedspris"] = a["priser"][0]["enhedspris"]
                udfyldt += 1
    return nye, udfyldt


def noeglevagt():
    """Prej-nøglen må aldrig blive offentlig. Bygningen stopper, hvis den ligger andre steder end i sin egen fil."""
    fil = ROD / ".prej-noegle"
    noegle = (fil.read_text(encoding="utf-8").strip() if fil.exists() else os.environ.get("PREJ_NOEGLE", "")).encode()
    fund = [str(f.relative_to(ROD)) for f in ROD.rglob("*") if f.is_file() and f != fil
            and ((noegle and noegle in (t := f.read_bytes())) or re.search(rb"prej_[a-z]+_[A-Za-z0-9]{12}", f.read_bytes()))]
    if fund:
        sys.exit("STOP: Prej-nøglen ligger i " + ", ".join(fund) + ". Fjern den, før noget lægges ud.")


# Kød og fisk, der er tilberedt eller blandet med andet, kan ikke erstatte den rå vare i en opskrift.
TILBEREDT = re.compile(r"røget|gravad|paner|indbagt|marine|krydr|pålæg|skiver|salat|suppe|sauce|færdig|crispy|nugget|pulled|chili|bbq|sprød|farserede|\bhot\b", re.I)
KOELEDISK = {"Kød & fisk", "Mejeri & køl", "Frost"}  # Kilderne er ikke enige om, hvor kød og pålæg hører til.


def kobl(ingredienser, rv, nv, npv):
    """De varer, madplanen kan vælge imellem til hver ingrediens: REMA's, Nettos fra avisen `nv` og Nettos fra Prej `npv`."""
    ud = {}
    for noegle, i in ingredienser.items():
        kand, kat = [], {v["kat"] for v in rv if v["afd"] in i["afd"]}
        kat |= KOELEDISK if kat & KOELEDISK else set()
        for v in rv:
            if v["afd"] not in i["afd"] or v["enhed"] != i["enhed"] or not re.search(i["find"], v["raa"]):
                continue
            if ("ikke" in i and re.search(i["ikke"], v["raa"])) or ("info" in i and not re.search(i["info"], v["info"])) \
                    or ("ikkeinfo" in i and re.search(i["ikkeinfo"], v["info"])) \
                    or ("VEJ SELV" in v["info"] + v["raa"] and not i.get("vejselv")):
                continue
            kand.append(v)
        billigst = min((p["enhedspris"] for v in kand for p in v["priser"]), default=0)
        ud[noegle] = {"navn": i["navn"], "enhed": i["enhed"], "varer": [{"id": v["id"], "maengde": v["maengde"]} for v in kand]}
        for v in nv:
            if "netto" in i and re.search(i["netto"], v["navn"]) and v["enhed"] == i["enhed"]:
                ud[noegle]["varer"].append({"id": v["id"], "maengde": i.get("netto_maengde", v["maengde"])})
        for v in npv:
            if "prej" in i and re.search(i["prej"], v["navn"], re.I) and not ("ikkeprej" in i and re.search(i["ikkeprej"], v["navn"], re.I)) \
                    and v["enhed"] == i["enhed"] and v["kat"] in kat and not (30 in i["afd"] and TILBEREDT.search(v["navn"])):
                # Er kiloprisen langt under REMA's billigste, er mængden nok oplyst forkert.
                if v["priser"][0]["enhedspris"] >= 0.4 * billigst:
                    ud[noegle]["varer"].append({"id": v["id"], "maengde": v["maengde"]})
                else:
                    advar(f"Bruges ikke i madplanen: {v['navn']} til {v['priser'][0]['enhedspris']:g} pr. enhed ({i['navn']} koster {billigst:g} i REMA)")
    return ud


def soegeord():
    """Ordbogen til søgningen. En skrivefejl i den må ikke standse priserne."""
    try:
        return json.loads((ROD / "data/soegeord.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        advar(f"data/soegeord.json kan ikke læses, så søgningen kender ingen emner: {e}")
        return {}


def main():
    noeglevagt()
    kilde = laes_fil("rema.json")
    if not kilde:
        sys.exit("REMA's priser mangler, og uden dem er der ingen madplan. Kør scripts/opdater.py.")
    lidl_kilde = laes_fil("lidl.json") or {"varer": []}
    prej_kilde = laes_fil("prej.json") or {"portioner": {}, "kategorier": {}}
    avis_kilde = {b: [a for a in liste if a["til"] >= I_DAG] for b, liste in (laes_fil("aviser.json") or {"aviser": {}})["aviser"].items()}
    rv, (nv, afvigelser), lv, prej_alle = rema(kilde), netto(ROD / "data/netto-avis.csv"), lidl(lidl_kilde), prej(prej_kilde)
    for v in rv + nv + lv:
        v["kat"] = ret_kategori(v["navn"], KATEGORIER.get(v["kat"], v["kat"]))
    pv = [v for v in prej_alle if v["priser"][0]["til"] >= I_DAG]
    ingredienser = kobl(json.loads((ROD / "data/ingredienser.json").read_text(encoding="utf-8")), rv, nv, [] if nv else [v for v in pv if v["butik"] == "Netto"])
    opskrifter = json.loads((ROD / "data/opskrifter.json").read_text(encoding="utf-8"))
    fejl = [f"{o['id']}: ukendt ingrediens {k}" for o in opskrifter for k in o["ing"] if k not in ingredienser]
    # REMA skifter af og til navn på en vare. Så springer madplanen opskrifterne med den over, til mønsteret i ingredienser.json er rettet.
    mangler = [k for k, i in ingredienser.items() if not i["varer"]]
    if mangler:
        advar(f"Ingen vare til {', '.join(mangler)}. Opskrifter med dem bruges ikke.")
    if len(mangler) > len(ingredienser) / 3:
        fejl.append("REMA's varer ligner ikke sig selv, så siden bygges ikke.")
    for a in afvigelser:
        print("Avisens kilopris stemmer ikke:", a)
    if fejl:
        sys.exit("FEJL:\n" + "\n".join(fejl))
    # De kendte varer, også de udløbne, lærer programmet, hvilken kategori og hvilke mærker avisernes varer har.
    kendte = [(v["navn"] + " " + v["info"], v["kat"]) for v in rv + nv + lv + prej_alle]
    smaa = {o for v in prej_alle for o in v["navn"].split() if o.islower()}
    taet = collections.Counter(o.lower() for p in prej_kilde["portioner"].values() for v in p["varer"] for o in (v["brand"] or "", v["name"].split()[0]))
    maerker = {m for m, n in taet.items() if n >= 3 and len(m) >= 4 and m not in smaa and not set(m.split()) & IKKE_MAERKE}
    av = aviser(avis_kilde, Gaet(kendte), maerker)
    nye, udfyldt = flet(pv, av + nv, maerker)
    # Den aflæste Netto-avis bruges af madplanen. I listen skjules de varer, Prej allerede har.
    synlige = {v["id"] for v in nye}
    for v in nv:
        v["skjul"] = v["id"] not in synlige
    nye = [v for v in nye if v["butik"] != "Netto"]
    brugt = {c["id"] for i in ingredienser.values() for c in i["varer"]}
    varer = [v for v in rv + nv + lv + pv + nye if v["id"] in brugt or any(p["tilbud"] and p["til"] >= I_DAG for p in v["priser"])]
    for v in varer:
        if v["butik"] == "REMA 1000":
            v["info"] = paen(v["info"], smaa)
        for felt in ("raa", "afd", "alle_butikker", "maengde", "stoerst"):
            v.pop(felt, None)
    let = lambda d: {k: x for k, x in d.items() if x not in (None, "", False) or k == "info"}
    varer = [let({**v, "priser": [let(p) for p in v["priser"]]}) for v in varer]
    prejdage = sorted({p["pr"] for p in prej_kilde["portioner"].values() if any(v["offer_ends"] >= I_DAG for v in p["varer"])})
    data = {"hentet": kilde["hentet"], "prej": [prejdage[0], prejdage[-1]] if prejdage else None, "butikker": sorted({"REMA 1000", "Lidl", *PREJ_BUTIK.values()}),
            "aviser": {**({"Netto": "https://netto.dk/netto-avisen/"} if nv else {}), **{b: liste[-1]["url"] for b, liste in avis_kilde.items() if liste}},
            "varer": varer, "ingredienser": ingredienser, "opskrifter": opskrifter, "soegeord": soegeord()}
    (ROD / "site/data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    noeglevagt()
    print(f"Fra Prej {len(pv)}, fra aviserne {len(av)} hvoraf {len(nye)} nye, mængde udfyldt på {udfyldt}")
    print("Tilbud pr. butik:", dict(sorted(collections.Counter(v["butik"] for v in varer if not v.get("skjul") and any(p.get("tilbud") for p in v["priser"])).items())))
    print(f"{len(varer)} varer, {len(ingredienser)} ingredienser, {len(opskrifter)} opskrifter")
    if "--vis" in sys.argv:
        navne = {v["id"]: v for v in varer}
        for k, i in ingredienser.items():
            print(k, "|", "; ".join(f"{navne[c['id']]['navn']} [{navne[c['id']]['info'][:22]}] {navne[c['id']]['priser'][0]['pris']}/{c['maengde']:g}" for c in i["varer"]))


if __name__ == "__main__":
    main()
