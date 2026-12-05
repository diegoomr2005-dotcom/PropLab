"""Descarga las cuotas de jugadores (props) de los partidos NBA de las próximas horas.

Uso:
    py nba/descargar_props.py                 (puntos, rebotes y asistencias; partidos de las próximas 24 h)
    py nba/descargar_props.py --horas 12
    py nba/descargar_props.py --mercados player_points,player_threes

FUENTES (en este orden, --fuente auto):
  1. PropLine (PROPLINE_API_KEY en nba/.env): 1 petición con todos los partidos, 1.000 gratis al día (01:00 en España).
  2. The Odds API si le quedan consultas para lo pedido (1 por partido y estadística; 500 al mes, se recarga el día 1).
  3. dino.markets (DINO_API_KEY): 1 petición con todos los partidos, 1.000 gratis al mes.
Con --fuente oddsapi|propline|dino se fuerza una.

Guarda nba/datos/props/props_actuales.csv (y lo añade a props_historial.csv).
"""
import argparse
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

AQUI = Path(__file__).parent
CARPETA = AQUI / "datos" / "props"
BASE = "https://api.the-odds-api.com/v4/sports/basketball_nba"
# hasta 10 casas = cuesta como una región; Pinnacle y FanDuel sirven de referencia
CASAS = "pinnacle,fanduel,draftkings,betmgm,betrivers,betonlineag,bovada,mybookieag,betfair_ex_eu,williamhill_us"
NOMBRES = {"player_points": "PTS", "player_rebounds": "REB", "player_assists": "AST",
           "player_threes": "FG3M", "player_points_rebounds_assists": "PRA",
           "player_points_assists": "PTS+AST", "player_points_rebounds": "PTS+REB",
           "player_rebounds_assists": "REB+AST", "player_steals": "STL", "player_blocks": "BLK"}


def leer_clave(nombre="ODDS_API_KEY", obligatoria=True):
    env = AQUI / ".env"
    for linea in (env.read_text(encoding="utf-8").splitlines() if env.exists() else []):
        if linea.startswith(nombre + "="):
            v = linea.split("=", 1)[1].strip()
            if v:
                return v
    if obligatoria:
        raise SystemExit("Falta la clave en nba/.env")
    return None


# ---------------------------------------------------------------- PropLine (gratis: 1.000 peticiones al día)
PROPLINE = "https://api.prop-line.com/v1/sports/basketball_nba"
TITULOS = {"pinnacle": "Pinnacle", "fanduel": "FanDuel", "draftkings": "DraftKings"}  # como los espera props_lab
CASAS_PROPLINE = "pinnacle,fanduel,draftkings,fanatics,betrivers"  # las mismas que pide el móvil
# solo casas de apuestas normales (fuera apps de fantasy y mercados de predicción, que no dan cuotas normales)
CASAS_OK = {"pinnacle", "fanduel", "draftkings", "betmgm", "betrivers", "bovada", "fanatics", "hardrock", "unibet",
            "thescorebet", "betonlineag", "mybookieag", "williamhill_us", "caesars", "espnbet", "lowvig", "betus"}


def apuntar_propline(quedan):
    """Peticiones de PropLine que quedan hoy (se recargan a medianoche UTC), para enseñarlas en la web."""
    import json
    try:
        (CARPETA / "propline.json").write_text(json.dumps({"quedan": int(quedan), "dia_utc": datetime.now(
            timezone.utc).strftime("%Y-%m-%d")}), encoding="utf-8")
    except (TypeError, ValueError):
        pass


def unificar_nombres(filas):
    """Cada casa escribe el nombre a su manera (con o sin tilde, «Jr.»…): se deja una sola forma por jugador."""
    from props_lab import norm
    forma = {}
    for f in filas:
        f["jugador"] = forma.setdefault(norm(f["jugador"]), f["jugador"])
    return filas


def solo_linea_principal(filas):
    """Las casas dan también líneas alternativas: de cada casa, jugador y estadística se queda la línea con Más y
    Menos más igualados (la principal, la misma que daba The Odds API)."""
    from collections import defaultdict
    grupos = defaultdict(lambda: defaultdict(dict))
    for f in filas:
        grupos[(f["evento_id"], f["casa"], f["jugador"], f["mercado"])][f["linea"]][f["lado"]] = f
    salida = []
    for lineas in grupos.values():
        pares = {l: d for l, d in lineas.items() if "Mas" in d and "Menos" in d}
        if not pares:
            continue
        l = min(pares, key=lambda x: abs(pares[x]["Mas"]["cuota"] - pares[x]["Menos"]["cuota"]))
        salida += [pares[l]["Mas"], pares[l]["Menos"]]
    return salida


def decimal(precio):
    """PropLine puede dar cuotas americanas (-120, +150): se pasan a decimales."""
    p = float(precio)
    if abs(p) >= 100:
        return round(1 + p / 100, 4) if p > 0 else round(1 + 100 / abs(p), 4)
    return p


def descargar_propline(clave, mercados, ahora, hasta):
    """Una sola petición con todos los partidos. Devuelve (filas, partidos, peticiones que quedan)."""
    # mismas 5 casas que el móvil (así salen las mismas propuestas en los dos y la respuesta pesa mucho menos)
    r = requests.get(f"{PROPLINE}/odds", timeout=120, headers={"X-API-Key": clave},
                     params={"markets": mercados, "oddsFormat": "decimal", "bookmakers": CASAS_PROPLINE})
    if r.status_code in (401, 403):
        raise RuntimeError("PropLine no acepta la clave")
    r.raise_for_status()
    quedan = r.headers.get("x-daily-remaining") or next((v for k, v in r.headers.items() if "remaining" in k.lower()), "?")
    marca = ahora.strftime("%Y-%m-%d %H:%M:%S")
    filas, partidos = [], 0
    for e in r.json():
        inicio = datetime.fromisoformat(str(e["commence_time"]).replace("Z", "+00:00"))
        if not (ahora < inicio <= hasta):
            continue
        n0 = len(filas)
        for b in e.get("bookmakers", []):
            if str(b.get("key", "")).lower() not in CASAS_OK:
                continue
            casa = TITULOS.get(str(b.get("key", "")).lower(), b.get("title") or b.get("key", ""))
            for m in b.get("markets", []):
                for o in m.get("outcomes", []):
                    if o.get("point") is None or not o.get("description") or o.get("name") not in ("Over", "Under"):
                        continue
                    filas.append({"descargado_utc": marca, "evento_id": e["id"], "inicio_utc": e["commence_time"],
                                  "local": e["home_team"], "visitante": e["away_team"], "casa": casa,
                                  "mercado": NOMBRES.get(m["key"], m["key"]), "jugador": o["description"],
                                  "lado": "Mas" if o["name"] == "Over" else "Menos",
                                  "linea": o["point"], "cuota": decimal(o["price"])})
        if len(filas) > n0:
            filas[n0:] = solo_linea_principal(unificar_nombres(filas[n0:]))
            partidos += 1
            print(f"  {e['away_team']} @ {e['home_team']}: {len(filas) - n0} cuotas")
    return filas, partidos, quedan


# ---------------------------------------------------------------- ganador del partido (PropLine, 1 petición)
GANADOR_ACT = AQUI / "datos" / "cuotas" / "cuotas_actuales.csv"
GANADOR_HIST = AQUI / "datos" / "cuotas" / "cuotas_historial.csv"
CAMPOS_GANADOR = ["descargado_utc", "inicio_utc", "local", "visitante", "casa", "mercado", "opcion", "linea", "cuota"]


def bajar_ganadores(ahora=None):
    """Cuotas de ganador (moneyline) de todos los partidos con PropLine: 1 petición. Se baja junto con las de
    jugadores (cuando el usuario pulsa) para la pestaña 🏆 Ganadores y para medir cuánto acierta el favorito
    (aciertos.py). Escribe datos/cuotas/cuotas_actuales.csv y añade a cuotas_historial.csv. Devuelve nº de partidos."""
    clave = leer_clave("PROPLINE_API_KEY", obligatoria=False)
    if not clave:
        return 0
    ahora = ahora or datetime.now(timezone.utc)
    r = requests.get(f"{PROPLINE}/odds", timeout=60, headers={"X-API-Key": clave},
                     params={"markets": "h2h", "oddsFormat": "decimal", "bookmakers": CASAS_PROPLINE})
    r.raise_for_status()
    apuntar_propline(r.headers.get("x-daily-remaining"))
    marca = ahora.strftime("%Y-%m-%d %H:%M:%S")
    filas = []
    for e in r.json():
        if datetime.fromisoformat(str(e["commence_time"]).replace("Z", "+00:00")) <= ahora:
            continue  # ya empezado: cuotas en directo, no valen
        for b in e.get("bookmakers", []):
            casa = TITULOS.get(str(b.get("key", "")).lower(), b.get("title") or b.get("key", ""))
            for m in b.get("markets", []):
                if m.get("key") != "h2h":
                    continue
                for o in m.get("outcomes", []):
                    if o.get("price") is None:
                        continue
                    filas.append({"descargado_utc": marca, "inicio_utc": e["commence_time"], "local": e["home_team"],
                                  "visitante": e["away_team"], "casa": casa, "mercado": "ganador",
                                  "opcion": o["name"], "linea": "", "cuota": decimal(o["price"])})
    if not filas:
        return 0
    GANADOR_ACT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(filas, columns=CAMPOS_GANADOR).to_csv(GANADOR_ACT, index=False, encoding="utf-8-sig")
    nuevo = not GANADOR_HIST.exists()
    with open(GANADOR_HIST, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS_GANADOR)
        if nuevo:
            w.writeheader()
        w.writerows(filas)
    return len({(x["local"], x["visitante"]) for x in filas})


# ---------------------------------------------------------------- dino.markets (gratis: 1.000 peticiones al mes)
def descargar_dino(clave, mercados, ahora, hasta):
    """Una sola petición con hasta 100 partidos. Devuelve (filas, partidos, peticiones que quedan)."""
    r = requests.get("https://api.dino.markets/v2/odds", timeout=60, headers={"Authorization": f"Bearer {clave}"},
                     params={"league": "nba", "markets": mercados, "limit": 100})
    if r.status_code in (401, 403):
        raise RuntimeError("dino.markets no acepta la clave")
    r.raise_for_status()
    quedan = next((v for k, v in r.headers.items() if "remaining" in k.lower()), "?")
    marca = ahora.strftime("%Y-%m-%d %H:%M:%S")
    filas, partidos = [], 0
    for e in r.json().get("events", []):
        inicio_txt = str(e.get("start_time"))
        inicio = datetime.fromisoformat(inicio_txt.replace("Z", "+00:00"))
        if not (ahora < inicio <= hasta):
            continue
        local, visit = e["home"]["name"], e["away"]["name"]
        n0 = len(filas)
        for b in e.get("books", []):
            casa = TITULOS.get(str(b.get("key", "")).lower(), b.get("name") or b.get("key", ""))
            for m in b.get("markets", []):
                if m.get("period", "game") != "game" or not (m.get("player") or {}).get("name"):
                    continue
                for o in m.get("outcomes", []):
                    punto = o.get("point", m.get("line"))
                    if punto is None or o.get("name") not in ("Over", "Under"):
                        continue
                    filas.append({"descargado_utc": marca, "evento_id": str(e["id"]), "inicio_utc": inicio_txt,
                                  "local": local, "visitante": visit, "casa": casa,
                                  "mercado": NOMBRES.get(m["key"], m["key"]), "jugador": m["player"]["name"],
                                  "lado": "Mas" if o["name"] == "Over" else "Menos",
                                  "linea": float(punto), "cuota": decimal(o["price"])})
        if len(filas) > n0:
            filas[n0:] = solo_linea_principal(unificar_nombres(filas[n0:]))
            partidos += 1
            print(f"  {visit} @ {local}: {len(filas) - n0} cuotas")
    return filas, partidos, quedan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horas", type=float, default=24)
    ap.add_argument("--mercados", default="player_points,player_rebounds,player_assists")
    ap.add_argument("--eventos", default="", help="ids de partido separados por comas (vacío = todos)")
    ap.add_argument("--fuente", default="auto", choices=["auto", "oddsapi", "propline", "dino"])
    a = ap.parse_args()
    ahora = datetime.now(timezone.utc)
    hasta = ahora + timedelta(hours=a.horas)
    marca = ahora.strftime("%Y-%m-%d %H:%M:%S")

    # partidos (gratis) y consultas que le quedan a The Odds API
    clave = leer_clave()
    r_ev = requests.get(f"{BASE}/events", params={"apiKey": clave}, timeout=30)  # no gasta
    quedan_odds = int(float(r_ev.headers.get("x-requests-remaining", 0) or 0))
    eventos = [e for e in r_ev.json()
               if ahora < datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) <= hasta]
    if a.eventos:
        elegidos = set(a.eventos.split(","))
        eventos = [e for e in eventos if e["id"] in elegidos]
    if not eventos:
        print("No hay partidos en ese intervalo: no se descarga nada.")
        return
    n_merc = len(a.mercados.split(","))
    coste = len(eventos) * n_merc
    print(f"{len(eventos)} partidos · {n_merc} estadísticas · The Odds API: costaría {coste}, quedan {quedan_odds}")

    # orden: PropLine (1.000/día) -> The Odds API si le quedan consultas para esto -> dino.markets (1.000/mes)
    if a.fuente == "auto":
        orden = ["propline"] + (["oddsapi"] if quedan_odds >= coste else []) + ["dino"]
    else:
        orden = [a.fuente]
    equipos = {(e["home_team"], e["away_team"]) for e in eventos}
    for fuente in orden:
        if fuente == "oddsapi":
            break  # sigue abajo con The Odds API
        k = leer_clave({"propline": "PROPLINE_API_KEY", "dino": "DINO_API_KEY"}[fuente], obligatoria=False)
        if not k:
            print(f"{fuente}: sin clave, se salta")
            continue
        try:
            f = descargar_propline if fuente == "propline" else descargar_dino
            filas, partidos, quedan = f(k, a.mercados, ahora, hasta)
            filas = [x for x in filas if (x["local"], x["visitante"]) in equipos] or filas
            if not filas:
                raise RuntimeError("no trajo cuotas de jugadores")
            guardar(filas, ahora, marca, quedan_odds)
            if fuente == "propline":
                apuntar_propline(quedan)
            nombre = {"propline": "PropLine", "dino": "dino.markets"}[fuente]
            print(f"{len(filas)} cuotas de jugadores guardadas con {nombre} (1 petición; le quedan {quedan}). "
                  f"The Odds API no se ha tocado ({quedan_odds}).")
            return
        except Exception as e:
            print(f"{fuente} falló: {e}")
    else:
        if quedan_odds < coste:
            raise SystemExit(f"No hay fuente disponible: The Odds API solo tiene {quedan_odds} y harían falta {coste}. "
                             "Pon la clave de PropLine o de dino.markets, o elige menos partidos/estadísticas.")

    filas, quedan = [], "?"
    for e in eventos:
        r = requests.get(f"{BASE}/events/{e['id']}/odds", timeout=30, params={
            "apiKey": clave, "bookmakers": CASAS, "markets": a.mercados, "oddsFormat": "decimal"})
        quedan = r.headers.get("x-requests-remaining", quedan)
        if not r.ok:
            print(f"  {e['away_team']} @ {e['home_team']}: error {r.status_code}")
            continue
        n0 = len(filas)
        for b in r.json().get("bookmakers", []):
            for m in b["markets"]:
                for o in m["outcomes"]:
                    if "point" not in o:
                        continue
                    filas.append({"descargado_utc": marca, "evento_id": e["id"], "inicio_utc": e["commence_time"],
                                  "local": e["home_team"], "visitante": e["away_team"], "casa": b["title"],
                                  "mercado": NOMBRES.get(m["key"], m["key"]), "jugador": o.get("description", ""),
                                  "lado": "Mas" if o["name"] == "Over" else "Menos",
                                  "linea": o["point"], "cuota": o["price"]})
        print(f"  {e['away_team']} @ {e['home_team']}: {len(filas) - n0} cuotas")
    guardar(filas, ahora, marca, quedan)
    print(f"{len(filas)} cuotas de jugadores guardadas. Consultas que te quedan: {quedan}")


def guardar(filas, ahora, marca, quedan):
    CARPETA.mkdir(parents=True, exist_ok=True)
    campos = ["descargado_utc", "evento_id", "inicio_utc", "local", "visitante", "casa",
              "mercado", "jugador", "lado", "linea", "cuota"]
    # props_actuales = lo nuevo + lo que ya había de partidos sin empezar y mercados no descargados ahora
    nuevo_df = pd.DataFrame(filas, columns=campos)
    act = CARPETA / "props_actuales.csv"
    if act.exists():
        viejo = pd.read_csv(act, encoding="utf-8-sig", dtype={"evento_id": str})
        nuevo_df["evento_id"] = nuevo_df["evento_id"].astype(str)
        viejo = viejo[pd.to_datetime(viejo["inicio_utc"], utc=True) > pd.Timestamp(ahora)]
        from props_lab import clave_partido
        cp = lambda d: [clave_partido(l, v, i) for l, v, i in zip(d["local"], d["visitante"], d["inicio_utc"])]
        ya = set(zip(cp(nuevo_df), nuevo_df["mercado"]))
        viejo = viejo[[(e, m) not in ya for e, m in zip(cp(viejo), viejo["mercado"])]]
        nuevo_df = pd.concat([viejo, nuevo_df], ignore_index=True)
    nuevo_df.to_csv(act, index=False, encoding="utf-8-sig")
    hist = CARPETA / "props_historial.csv"
    nuevo = not hist.exists()
    with open(hist, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        if nuevo:
            w.writeheader()
        w.writerows(filas)
    (CARPETA / "estado.txt").write_text(f"{marca}\n{quedan}\n", encoding="utf-8")

    # guardar las propuestas de esta descarga para el seguimiento de aciertos
    if filas:
        import seguimiento
        seguimiento.guardar(seguimiento.analizar_descarga(pd.DataFrame(filas)), marca)


if __name__ == "__main__":
    import sys
    if "--solo-ganador" in sys.argv:
        print(f"Ganador: {bajar_ganadores()} partidos")
    else:
        try:
            main()
        finally:
            try:  # el ganador de cada partido (1 petición de PropLine), para 🏆 Ganadores y los aciertos
                print(f"Ganador de {bajar_ganadores()} partidos guardado (PropLine, 1 petición)")
            except Exception as e:
                print(f"No se pudo bajar el ganador: {e}")
