"""Henter teksten i de tilbudsaviser, der ligger som læsbar tekst (iPaper). Kræver ingen nøgle."""
import json, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

from avistekst import periode
from filer import advar, gem_fil, laes_fil

# Enten avisens faste adresse, eller en side hos kæden og mønstret for linket til ugens avis.
AVISER = {
    "Spar": ("https://ugensavis.spar.dk/", None),
    "Meny": ("https://ugensavis.meny.dk/", None),
    "Let-Køb": ("https://ugensavis.xn--letkb-yua.dk/", None),
    "Min Købmand": ("https://ugensavis.xn--minkbmand-o8a.dk/", None),
    "Føtex": ("https://www.foetex.dk/foetex-avis/", r"https://avis\.foetex\.dk/[a-z-]*avis/uge-\d+/"),
    "Bilka": ("https://www.bilka.dk/bilkaavisen/", r"https://avis\.bilka\.dk/bilka/aviser/bilka-\d+/uge-\d+-food/"),
}


def hent(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def laes_avis(url):
    s = hent(url)
    i = s.index('"pageTexts":') + len('"pageTexts":')
    sider = [t.replace("\u00ad", "") for t in json.JSONDecoder().raw_decode(s[i:])[0]]
    fra, til = periode(sider, date.today())
    return {"url": url, "fra": fra.isoformat(), "til": til.isoformat(), "sider": sider}


def aviser(navn):
    """Kædens aviser lige nu. Skifter avisen snart, kan der ligge to. En enkelt avis må gerne mangle, for de andre skal stadig med."""
    url, moenster = AVISER[navn]
    try:
        adresser = list(dict.fromkeys(re.findall(moenster, hent(url))))[:3] if moenster else [url]
    except Exception as e:
        advar(f"{url} svarer ikke ({type(e).__name__}: {e})")
        return navn, []
    fundet = []
    for a in adresser:
        try:
            fundet.append(laes_avis(a))
        except Exception as e:
            advar(f"{navn}-avisen {a} kunne ikke læses ({type(e).__name__}: {e})")
    if not adresser:
        advar(f"Fandt intet link til {navn}-avisen på {url}")
    return navn, fundet


def main():
    i_dag, ud = date.today().isoformat(), {}
    gemt = (laes_fil("aviser.json") or {"aviser": {}})["aviser"]
    with ThreadPoolExecutor(3) as pulje:
        nye = dict(pulje.map(aviser, AVISER))
    if not any(nye.values()):
        raise SystemExit("Ingen aviser kunne hentes. Beholder de gemte.")
    for navn in AVISER:
        # Den gamle avis beholdes, til den udløber, også når den nye er lagt ud.
        ens = {a["fra"]: a for a in gemt.get(navn, []) + nye[navn] if a["til"] >= i_dag}
        ud[navn] = [ens[f] for f in sorted(ens)]
        print(f"{navn}: " + (", ".join(f"{len(a['sider'])} sider, {a['fra']} til {a['til']}" for a in ud[navn]) or "ingen aktuel avis"))
    gem_fil("aviser.json", {"hentet": datetime.now(timezone.utc).isoformat(), "aviser": ud})


if __name__ == "__main__":
    main()
