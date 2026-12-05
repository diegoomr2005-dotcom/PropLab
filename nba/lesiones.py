"""Parte de lesiones de la NBA (lista pública de ESPN, gratis y sin cuenta).

lesiones() -> {nombre_normalizado: {"estado": "fuera" | "muy dudoso" | "dudoso" | "probable", "texto": str, "fecha": str}}
Se guarda en datos/lesiones.json y se vuelve a descargar como mucho cada 30 minutos.
"""
import json
import sys
import time
from pathlib import Path

import requests

AQUI = Path(__file__).parent
ARCHIVO = AQUI / "datos" / "lesiones.json"
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"


def _estado(status, comentario):
    c = (comentario or "").lower()
    if status in ("Out", "Suspension") or " is out " in c or "will not play" in c or "ruled out" in c:
        return "fuera"
    if "doubtful" in c:
        return "muy dudoso"
    if "questionable" in c or status == "Day-To-Day":
        return "dudoso" if "probable" not in c else "probable"
    if "probable" in c:
        return "probable"
    return "dudoso"


def descargar():
    sys.path.insert(0, str(AQUI))
    from props_lab import norm
    d = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=20).json()
    salida = {}
    for eq in d.get("injuries", []):
        for i in eq.get("injuries", []):
            nombre = i.get("athlete", {}).get("displayName", "")
            if not nombre:
                continue
            salida[norm(nombre)] = {"estado": _estado(i.get("status"), i.get("shortComment")),
                                    "texto": i.get("shortComment", ""), "fecha": i.get("date", "")}
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps({"descargado": time.time(), "jugadores": salida}, ensure_ascii=False),
                       encoding="utf-8")
    return salida


def lesiones(max_minutos=30):
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        if time.time() - datos["descargado"] < max_minutos * 60:
            return datos["jugadores"]
    except Exception:
        pass
    try:
        return descargar()
    except Exception:
        try:
            return json.loads(ARCHIVO.read_text(encoding="utf-8"))["jugadores"]
        except Exception:
            return {}


if __name__ == "__main__":
    l = descargar()
    print(f"{len(l)} jugadores en el parte · fuera: {sum(v['estado'] == 'fuera' for v in l.values())}")
