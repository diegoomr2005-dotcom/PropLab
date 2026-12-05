"""Cuotas de tenis de PropLine (solo cuando el usuario lo pide: 1 petición = todos los partidos).

py cuotas.py            -> baja ATP/WTA de las próximas 36 h y guarda datos/cuotas/AAAA-MM-DD_HHMM.csv
py cuotas.py --challenger   (también Challenger)
Filas: partido, gira, torneo, inicio, casa, mercado, jugador (juegos de un jugador), lado, linea, cuota (decimal).
Mercados: h2h (ganador), totals (juegos totales), spreads (hándicap de juegos), player_games_won, total_sets.
PropLine devuelve las cuotas en formato americano aunque se pidan decimales: se convierten aquí.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

AQUI = Path(__file__).parent
CARPETA = AQUI / "datos" / "cuotas"
URL = "https://api.prop-line.com/v1/sports/tennis/odds"
MERCADOS = "h2h,totals,spreads,player_games_won,total_sets"
CASAS = "pinnacle,draftkings,fanduel,betmgm,unibet,bet365,betrivers"
GIRAS = {"ATP", "WTA"}


def clave():
    for l in (AQUI / ".env").read_text(encoding="utf-8").splitlines():
        if l.startswith("PROPLINE_API_KEY="):
            return l.split("=", 1)[1].strip()
    raise RuntimeError("Falta PROPLINE_API_KEY en tenis/.env")


def decimal(precio):
    p = float(precio)
    if 1.0 < p < 50 and not p.is_integer():  # ya decimal
        return round(p, 3)
    return round(1 + p / 100, 3) if p > 0 else round(1 + 100 / -p, 3)


def descargar(giras=GIRAS, horas=36):
    r = requests.get(URL, timeout=120, headers={"X-API-Key": clave()},
                     params={"markets": MERCADOS, "oddsFormat": "decimal", "bookmakers": CASAS})
    if r.status_code in (401, 403):
        raise RuntimeError("PropLine no acepta la clave")
    r.raise_for_status()
    quedan = r.headers.get("x-daily-remaining", "?")
    apuntar_quedan(quedan)
    ahora = datetime.now(timezone.utc)
    filas = []
    for e in r.json():
        if e.get("tour") not in giras or e.get("live") or not e.get("bookmakers"):
            continue
        ini = datetime.fromisoformat(str(e["commence_time"]).replace("Z", "+00:00"))
        if not (ahora < ini <= ahora + timedelta(hours=horas)):
            continue
        if "doubles" in (e.get("tournament") or "").lower() or "/" in e["home_team"]:
            continue
        for b in e["bookmakers"]:
            for m in b.get("markets", []):
                for o in m.get("outcomes", []):
                    if o.get("price") is None:
                        continue
                    nombre = o["name"]
                    lado = {"Over": "Más", "Under": "Menos"}.get(nombre, nombre)
                    filas.append({
                        "partido": e["id"], "gira": e["tour"], "torneo": e.get("tournament"),
                        "inicio": ini.strftime("%Y-%m-%d %H:%M"), "local": e["home_team"], "visitante": e["away_team"],
                        "casa": b["key"], "mercado": m["key"], "jugador": o.get("description") or "",
                        "lado": lado, "linea": o.get("point"), "cuota": decimal(o["price"]),
                    })
    d = pd.DataFrame(filas)
    CARPETA.mkdir(parents=True, exist_ok=True)
    f = CARPETA / f"{ahora.strftime('%Y-%m-%d_%H%M')}.csv"
    if len(d):
        d.to_csv(f, index=False, encoding="utf-8")
    return d, f, quedan


CONTADORES = [AQUI / "datos" / "propline.json", AQUI.parent / "nba" / "datos" / "props" / "propline.json"]


def apuntar_quedan(quedan):
    """La clave de PropLine es la misma que la de la NBA: se apunta lo que queda en los dos contadores."""
    try:
        q = int(quedan)
    except (TypeError, ValueError):
        return
    d = json.dumps({"quedan": q, "dia_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d")})
    for f in CONTADORES:
        if f.parent.exists():
            f.write_text(d, encoding="utf-8")


def quedan_hoy():
    """Lo que queda hoy de PropLine: el menor de los dos contadores (tenis y NBA) apuntados hoy."""
    hoy, vistos = datetime.now(timezone.utc).strftime("%Y-%m-%d"), [1000]
    for f in CONTADORES:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("dia_utc") == hoy:
                vistos.append(int(d["quedan"]))
        except Exception:
            pass
    return min(vistos)


def ultima():
    fs = sorted(CARPETA.glob("*.csv"))
    return (pd.read_csv(fs[-1]), fs[-1]) if fs else (pd.DataFrame(), None)


if __name__ == "__main__":
    giras = GIRAS | ({"Challenger"} if "--challenger" in sys.argv else set())
    d, f, quedan = descargar(giras)
    if d.empty:
        print(f"Sin partidos de {', '.join(sorted(giras))} en las próximas 36 h (peticiones PropLine que quedan hoy: {quedan})")
    else:
        print(f"{d.partido.nunique()} partidos, {len(d)} cuotas -> {f.name} (quedan {quedan} peticiones hoy)")
        print(d.groupby(["gira", "mercado"]).size())
