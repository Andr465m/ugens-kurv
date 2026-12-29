"""Fælles for alle scripts: hvor de hentede priser ligger, og hvordan de læses og gemmes."""
import json, os, pathlib

ROD = pathlib.Path(__file__).parent.parent
HENTET = ROD / "data/hentet"


def laes_fil(navn):
    fil = HENTET / navn
    return json.loads(fil.read_text(encoding="utf-8")) if fil.exists() else None


def gem_fil(navn, data):
    """Skifter filen ud på én gang, så en afbrudt kørsel ikke efterlader en halv fil."""
    HENTET.mkdir(parents=True, exist_ok=True)
    ny = HENTET / (navn + ".ny")
    ny.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    ny.replace(HENTET / navn)


def advar(tekst):
    """GitHub viser advarsler øverst på kørslens side."""
    print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "ADVARSEL: ") + " ".join(tekst.split()))
