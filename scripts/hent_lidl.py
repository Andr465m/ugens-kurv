"""Henter Lidls aktuelle varer og tilbud fra søgningen på lidl.dk.

Ikke officielt dokumenteret, så det kan ændre sig uden varsel.
"""
import json, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from filer import gem_fil

URL = "https://www.lidl.dk/q/api/search?assortment=DK&locale=da_DK&version=v2.0.0&fetchsize=60&offset={}"


def side(offset):
    req = urllib.request.Request(URL.format(offset), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main():
    foerste = side(0)
    with ThreadPoolExecutor(3) as pulje:
        sider = [foerste, *pulje.map(side, range(60, foerste["numFound"], 60))]
    varer = {}
    for x in (x for s in sider for x in s["items"] if x.get("type") == "product"):
        d = x["gridbox"]["data"]
        plus = (d.get("lidlPlus") or [None])[0]
        varer[x["code"]] = {
            "id": x["code"], "navn": d["fullTitle"], "gruppe": d["keyfacts"].get("wonCategoryPrimary") or "",
            "alder": d.get("ageRestriction"), "fra": d.get("storeStartDate"), "til": d.get("storeEndDate"),
            "pris": d["price"], "plus": plus and plus["price"],
        }
    if len(varer) < 50:
        raise SystemExit(f"Kun {len(varer)} varer fra Lidl - noget er galt, gemmer ikke.")
    gem_fil("lidl.json", {"hentet": datetime.now(timezone.utc).isoformat(), "varer": list(varer.values())})
    print("Lidl:", len(varer), "varer af", foerste["numFound"])


if __name__ == "__main__":
    main()
