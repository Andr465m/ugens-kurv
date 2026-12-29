"""Henter hele REMA 1000's sortiment (pris, normalpris, kilopris, datoer) som JSON.

Kilden er det API, REMA's egen webshop bruger. Det er ikke officielt dokumenteret,
så det kan ændre sig uden varsel. Vi henter højst fire sider ad gangen.
"""
import json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from filer import gem_fil

BASE = "https://api.digital.rema1000.dk/api/v3/"
MADAFDELINGER = {10, 20, 160, 30, 40, 70, 50, 60, 80, 90, 130}


def hent(sti):
    req = urllib.request.Request(BASE + sti, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    for forsoeg in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except OSError:
            if forsoeg == 2:
                raise
            time.sleep(3)


def vare(v, afd):
    return {
        "id": v["id"], "navn": v["name"], "info": v["underline"] or "",
        "afd": afd["id"], "afdnavn": afd["name"], "alder": v["age_limit"],
        "maerker": [m["name"] for m in v["labels"]],
        "alle_butikker": v["is_available_in_all_stores"], "priser": v["prices"],
    }


def main():
    afdelinger = [a for a in hent("departments")["data"] if a["id"] in MADAFDELINGER]

    def side(opgave):
        afd, nr = opgave
        svar = hent(f"departments/{afd['id']}/products?per_page=100&page={nr}")
        return svar["meta"]["pagination"]["last_page"], [vare(v, afd) for v in svar["data"]]

    # Højst fire samtidige kald, så vi ikke belaster REMA's server.
    with ThreadPoolExecutor(4) as pulje:
        foerste = list(pulje.map(side, [(a, 1) for a in afdelinger]))
        resten = [(a, n) for a, (sidste, _) in zip(afdelinger, foerste) for n in range(2, sidste + 1)]
        varer = [v for _, vv in foerste + list(pulje.map(side, resten)) for v in vv]
    if len(varer) < 1000:
        raise SystemExit(f"Kun {len(varer)} varer - noget er galt, gemmer ikke.")
    gem_fil("rema.json", {"hentet": datetime.now(timezone.utc).isoformat(), "varer": varer})
    print("REMA 1000:", len(varer), "varer")


if __name__ == "__main__":
    main()
