"""Superficie de los torneos Challenger y WTA 125 (no están en tennis-data.co.uk).

Fuente: los calendarios de Wikipedia («AAAA ATP Challenger Tour», «AAAA WTA 125 tournaments»), que dicen la ciudad y
la superficie de cada torneo («[[Temuco]], Chile <br/> Hard – Challenger 100»). Gratis, sin clave.
py superficies.py   -> guarda datos/superficies_extra.json (ciudad sin tildes -> Hard/Clay/Grass)
lab.mapa_superficies() la junta con la del histórico ATP/WTA (si una ciudad está en las dos, manda el histórico).
"""
import json
import re
import time
from collections import Counter, defaultdict
from datetime import date

import requests

from historico import AQUI

EXTRA = AQUI / "datos" / "superficies_extra.json"
API = "https://en.wikipedia.org/w/api.php"
PATRON = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\],?\s*([^<\n]{0,40}?)\s*<br\s*/?>\s*(Hard|Clay|Grass|Carpet)", re.I)


def wikitexto(pagina):
    """Wikitexto de la página; se guarda una copia en datos/wiki/ y se usa si Wikipedia no contesta."""
    copia = AQUI / "datos" / "wiki" / f"{pagina}.txt"
    if copia.exists() and time.time() - copia.stat().st_mtime < 7 * 86400:
        return copia.read_text(encoding="utf-8")
    time.sleep(1.5)  # Wikipedia corta si se le pide muy deprisa
    r = requests.get(API, timeout=60, headers={"User-Agent": "prop-lab-tenis/1.0"},
                     params={"action": "parse", "page": pagina, "prop": "wikitext", "format": "json",
                             "formatversion": 2, "redirects": 1})
    if r.status_code != 200:
        print(f"  {pagina}: Wikipedia respondió {r.status_code}")
        return copia.read_text(encoding="utf-8") if copia.exists() else ""
    w = r.json().get("parse", {}).get("wikitext", "")
    if w:
        copia.parent.mkdir(parents=True, exist_ok=True)
        copia.write_text(w, encoding="utf-8")
    return w


def bajar():
    from lab import sin_tildes
    votos = defaultdict(Counter)
    hoy = date.today().year
    paginas = [f"{a} {t}" for a in range(hoy - 1, hoy + 2)
               for t in ("ATP Challenger Tour", "WTA 125 tournaments")]
    leidas = []
    for p in paginas:
        w = wikitexto(p)
        if not w:
            continue
        leidas.append(p)
        for enlace, texto, _, sup in PATRON.findall(w):
            sup = "Hard" if sup.lower() in ("hard", "carpet") else sup.capitalize()
            for n in {enlace, texto}:
                n = sin_tildes(re.sub(r"\(.*?\)", "", n or "")).strip()
                if 2 < len(n) < 30 and not n[0].isdigit():
                    votos[n][sup] += 1
    m = {c: v.most_common(1)[0][0] for c, v in votos.items()}
    EXTRA.write_text(json.dumps(m, indent=0, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return m, leidas


if __name__ == "__main__":
    m, leidas = bajar()
    print(f"{len(m)} ciudades con superficie de {len(leidas)} calendarios: {', '.join(leidas)}")
    print(Counter(m.values()))
