"""Henter nye priser og bygger siden. GitHub og din egen pc bruger samme kommando.

    python scripts/opdater.py          henter det, der ikke er hentet i dag, og bygger site/data.json
    python scripts/opdater.py --tjek   fejler, hvis en kilde har været nede i tre dage
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import byg_data, hent_aviser, hent_lidl, hent_prej, hent_rema
from filer import advar, gem_fil, laes_fil

KILDER = {"REMA 1000": hent_rema, "Lidl": hent_lidl, "Tilbudsaviserne": hent_aviser, "Prej": hent_prej}


def opdater():
    status, i_dag = laes_fil("status.json") or {}, date.today().isoformat()

    def hent(navn):
        foer = status.get(navn, {})
        if foer.get("ok") == i_dag:
            print(f"{navn} er allerede hentet i dag.")
            return
        try:
            KILDER[navn].main()
            status[navn] = {"ok": i_dag}
        except (Exception, SystemExit) as e:
            # Siden kan godt bygges uden den nyeste hentning. De gemte tilbud bruges, til de udløber.
            fejl = (str(e) if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}")[:400]
            status[navn] = {"ok": foer.get("ok"), "nede_siden": foer.get("nede_siden", i_dag), "fejl": fejl}
            advar(f"{navn} blev ikke opdateret. {fejl}")

    with ThreadPoolExecutor(len(KILDER)) as pulje:
        list(pulje.map(hent, KILDER))
    gem_fil("status.json", status)
    byg_data.main()


def tjek():
    graense = (date.today() - timedelta(days=3)).isoformat()
    nede = [f"{navn} har ikke kunnet hentes siden {s['nede_siden']}: {s['fejl']}"
            for navn, s in (laes_fil("status.json") or {}).items() if s.get("nede_siden", "9999") <= graense]
    if nede:
        sys.exit("\n".join(nede))


if __name__ == "__main__":
    tjek() if "--tjek" in sys.argv else opdater()
