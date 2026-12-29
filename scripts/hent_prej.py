"""Henter madtilbud fra Prej (data fra prej.dk, kun ikke-kommerciel brug).

Nøglen læses fra miljøvariablen PREJ_NOEGLE eller den lokale fil .prej-noegle.
Den må aldrig skrives i koden, i site/ eller i data.

Kvoten er 200 kald om ugen og nulstilles natten til mandag (UTC). Derfor:
- En kæde hentes først igen, når de fleste af dens gemte tilbud er udløbet, og højst én gang om dagen.
- De kæder, vi ikke har andre kilder til, kommer først. Resten må ikke bruge de kald, de første får brug for inden mandag.
- Er nattens data ikke klar hos Prej, stopper hentningen efter det første svar.
"""
import http.client, json, math, os, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time as klokken, timedelta, timezone

from filer import ROD, gem_fil, laes_fil

BASE = "https://api.prej.app/v1/"
KVOTE = 200
NATTENS_DATA = klokken(4, 25)  # UTC. Så er Prej senest færdig med at regne nattens priser ud.
MAKS_KALD = 130  # pr. kørsel, hvis noget skulle gå galt

# En portion er en hel kæde eller én madkategori i en kæde. Føtex og Bilka har så mange andre varer, at det er billigst at hente maden for sig.
# Tallet er antal tilbud i nytårsugen 2026 og bruges kun som skøn, til portionen er hentet første gang.
KUN_PREJ = {"netto": 214, "365discount": 290, "superbrugsen": 421, "kvickly": 420, "nemlig": 480, "brugsen": 190, "lovbjerg": 85}
RESTEN = {"meny": 560, "spar": 410, "minkobmand": 230, "letkob": 160,
          "bilkatogo/koed-og-fisk": 38, "fotex/koed-og-fisk": 31, "bilkatogo/frugt-og-groent": 19, "fotex/frugt-og-groent": 8,
          "bilkatogo/mejeri-og-koel": 137, "fotex/mejeri-og-koel": 80, "bilkatogo/broed-og-kager": 71, "fotex/broed-og-kager": 14,
          "bilkatogo/kolonial": 193, "fotex/kolonial": 114, "bilkatogo/frost": 158, "fotex/frost": 123, "bilkatogo/slik-og-snacks": 101,
          "fotex/slik-og-snacks": 126, "bilkatogo/drikkevarer": 364, "fotex/drikkevarer": 578, "bilka/kolonial": 54, "bilka/drikkevarer": 553}
ALLE = {**KUN_PREJ, **RESTEN}
FELTER = ["product_id", "name", "brand", "price", "normal_price", "unit", "quantity", "quantity_label", "multi_buy", "offer_starts", "offer_ends"]


class IngenViderestilling(urllib.request.HTTPRedirectHandler):
    """Ellers kunne nøglen blive sendt med til et andet domæne."""
    def redirect_request(self, *a):
        return None


AABNER = urllib.request.build_opener(IngenViderestilling)


def noegle():
    fil = ROD / ".prej-noegle"
    n = os.environ.get("PREJ_NOEGLE", "").strip() or (fil.read_text().strip() if fil.exists() else "")
    if not n:
        raise SystemExit("Prej-nøglen mangler. Læg den i secret PREJ_NOEGLE på GitHub eller i filen .prej-noegle på din pc.")
    return n


def uge():
    return "{}-{}".format(*datetime.now(timezone.utc).isocalendar()[:2])


class Prej:
    """Slår op hos Prej og holder regnskab med kvoten."""

    def __init__(self, kvote):
        self.noegle, self.brugt = noegle(), 0
        self.tilbage = kvote["tilbage"] if kvote.get("uge") == uge() else KVOTE

    def hent(self, sti):
        req = urllib.request.Request(BASE + sti, headers={"Authorization": "Bearer " + self.noegle, "User-Agent": "ugens-kurv/1.0"})
        for forsoeg in range(3):
            if self.brugt >= MAKS_KALD:
                raise SystemExit(f"Stoppet efter {self.brugt} kald til Prej.")
            self.brugt += 1
            try:
                with AABNER.open(req, timeout=60) as r:
                    svar = json.load(r)
                    self.tilbage = int(r.headers.get("X-RateLimit-Remaining-Week") or self.tilbage - 1)
                    return svar
            except urllib.error.HTTPError as e:
                vent = int(e.headers.get("Retry-After") or 5)
                # Vent kun på grænsen pr. minut og på korte fejl hos Prej. Er ugens kvote brugt, eller er nøglen afvist, stopper vi.
                if forsoeg == 2 or vent > 65 or e.code not in (429, 500, 502, 503, 504):
                    if e.code == 429:
                        self.tilbage = 0
                    raise SystemExit(f"Prej svarede {e.code}: {e.read().decode('utf-8', 'replace')[:300].replace(self.noegle, '[nøgle]')}")
                time.sleep(vent)
            except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, json.JSONDecodeError) as e:
                if forsoeg == 2:
                    raise SystemExit(f"Ingen brugbar forbindelse til Prej: {type(e).__name__}")
                time.sleep(5)


def sider(antal):
    """Et kald giver højst 100 tilbud."""
    return max(1, math.ceil(antal / 100))


def dage(fra, dag):
    return (date.fromisoformat(dag) - date.fromisoformat(fra)).days


def skal_hentes(p, dag):
    if not p["proevet"]:
        return True
    siden = dage(p["proevet"], dag)
    if p["tynd"]:  # Sidste svar var mistænkeligt lille, så vi prøver igen efter en dag, og så efter to.
        return siden >= p["tynd"]
    return siden >= 7 or siden >= 1 and sum(v["offer_ends"] >= dag for v in p["varer"]) < 0.5 * len(p["varer"])


def pris(navn, p):
    """Kald, det plejer at koste at hente portionen."""
    return sider(p["normal"] or ALLE[navn])


def plads(navn, portioner, tilbage):
    """Kald, der må bruges på portionen. Et par stykker holdes altid tilbage til opslag af kategorier."""
    if navn in KUN_PREJ:
        return tilbage - 2
    # Resten må ikke tage de kald, som de vigtigste kæder får brug for, før kvoten nulstilles på mandag.
    i_dag = datetime.now(timezone.utc).date()
    soendag, reserve = (i_dag + timedelta(days=6 - i_dag.weekday())).isoformat(), 0
    for vigtig in KUN_PREJ:
        p = portioner[vigtig]
        slut = sorted(v["offer_ends"] for v in p["varer"])
        if not slut or p["tynd"] or slut[len(slut) // 2] < soendag:
            reserve += pris(vigtig, p)
    return tilbage - reserve - 8


def main():
    t, dag = laes_fil("prej.json") or {"portioner": {}, "kategorier": {}, "kvote": {}}, date.today().isoformat()
    portioner = t["portioner"]
    for navn in ALLE:
        portioner.setdefault(navn, {"proevet": "", "venter": "", "pr": "", "normal": 0, "tynd": 0, "varer": []})
    kaede = lambda navn: navn.split("/")[0]
    skal = [navn for navn in ALLE if skal_hentes(portioner[navn], dag)]
    ukendte = lambda: sorted({v["product_id"] for p in portioner.values() for v in p["varer"] if v["offer_ends"] >= dag and str(v["product_id"]) not in t["kategorier"]})
    if not skal and not ukendte():
        print("Prej: de gemte tilbud gælder stadig. Ingen kald brugt.")
        return
    if datetime.now(timezone.utc).time() < NATTENS_DATA:
        raise SystemExit("Prej regner nattens priser ud indtil kl. 04.25 UTC. Prøver igen næste gang.")
    api, hentet = Prej(t["kvote"]), []
    raad = lambda navn: pris(navn, portioner[navn]) <= plads(navn, portioner, api.tilbage)
    udskudt = [navn for navn in skal if not raad(navn)]
    skal = [navn for navn in skal if navn not in udskudt]

    def noter_kvote():
        t["kvote"] = {"uge": uge(), "tilbage": api.tilbage}
        gem_fil("prej.json", t)

    try:
        if len({kaede(navn) for navn in skal}) >= 3:
            # Mellem to aviser er der ikke noget nyt at hente. Ét kald viser det for alle kæder. BilkaToGo følger Bilkas avis.
            uger = {k["slug"]: k["leaflet"] for k in api.hent("chains")["chains"]}
            uger["bilkatogo"] = uger.get("bilka")
            for navn in skal[:]:
                p, avisuge = portioner[navn], uger.get(kaede(navn))
                if avisuge and not avisuge["current"]:
                    p["venter"] = p["venter"] or dag
                    if dage(p["venter"], dag) < 5:
                        skal.remove(navn)
        for navn in skal:
            p, (slug, _, kategori) = portioner[navn], navn.partition("/")
            if not raad(navn):
                udskudt.append(navn)
                continue
            sti = f"offers?chain={slug}&grocery=1&limit=100" + (f"&category={kategori}" if kategori else "") + "&page="
            svar = api.hent(sti + "1")
            if svar["as_of"] != dag:
                raise SystemExit(f"Prej er ikke færdig med nattens data (de er fra {svar['as_of']}). Prøver igen næste gang.")
            if sider(svar["total"]) - 1 > plads(navn, portioner, api.tilbage):  # flere sider end ventet
                p["normal"] = svar["total"]
                udskudt.append(navn)
                continue
            with ThreadPoolExecutor(3) as pulje:
                resten = list(pulje.map(lambda s: api.hent(sti + str(s))["offers"], range(2, sider(svar["total"]) + 1)))
            nye = {v["product_id"]: {f: v[f] for f in FELTER} for v in sum(resten, svar["offers"]) if v["offer_ends"]}
            if kategori:
                t["kategorier"].update({str(i): kategori for i in nye})
            gyldige = [v for v in p["varer"] if v["offer_ends"] >= dag]
            tynd = p["tynd"] + 1 if svar["total"] < max(1, 0.4 * p["normal"]) else 0
            # Efter tre små svar i træk er det nok kædens nye niveau.
            p.update(proevet=dag, venter="", pr=svar["as_of"], tynd=tynd % 3, normal=p["normal"] if tynd % 3 else svar["total"],
                     varer=gyldige if tynd and len(gyldige) > len(nye) else list(nye.values()))
            hentet.append(f"{navn} {svar['total']}")
            noter_kvote()
        while (nr := ukendte()[:500]) and api.tilbage > 0:
            fundet = {str(x["id"]): x["category_slug"] or "" for x in api.hent("products/batch?ids=" + ",".join(map(str, nr)))["products"]}
            t["kategorier"].update({str(i): fundet.get(str(i), "") for i in nr})
            noter_kvote()
    finally:
        # Opslagene er brugt, uanset hvordan det gik, så regnskabet og det hentede gemmes altid. Kun de nyeste kategorier beholdes.
        brugte = {str(v["product_id"]) for p in portioner.values() for v in p["varer"]}
        t["kategorier"] = {i: k for n, (i, k) in enumerate(t["kategorier"].items()) if i in brugte or n >= len(t["kategorier"]) - 20000}
        noter_kvote()
    print("Prej:", ", ".join(hentet) or "intet nyt", f"- {api.brugt} kald brugt, {api.tilbage} tilbage til mandag" + (". Venter på kvote: " + ", ".join(udskudt) if udskudt else ""))


if __name__ == "__main__":
    main()
