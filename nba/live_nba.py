"""Marcadores y estadísticas en directo de la NBA (gratis, no gasta consultas de cuotas).

en_directo() devuelve:
  fecha        -> día (EE. UU.) del marcador que da la NBA (cambia a mediodía de Nueva York)
  partidos     -> {tricode_equipo: {"estado": 1/2/3, "texto": "Q3 5:12" | "Final" | ..., "rival": "BOS",
                                    "marcador": "OKC 88 - 80 BKN"}}
  jugadores    -> {person_id: {"PTS", "REB", "AST", "FG3M", "STL", "BLK", "MIN", "equipo"}}
"""
import re

from nba_api.live.nba.endpoints import boxscore, scoreboard

STATS = {"PTS": "points", "REB": "reboundsTotal", "AST": "assists", "FG3M": "threePointersMade",
         "STL": "steals", "BLK": "blocks"}


def _minutos(txt):
    m = re.match(r"PT(\d+)M", str(txt or ""))
    return int(m.group(1)) if m else 0


def en_directo():
    sb = scoreboard.ScoreBoard(timeout=15).get_dict()["scoreboard"]
    partidos, jugadores = {}, {}
    for g in sb["games"]:
        h, a = g["homeTeam"], g["awayTeam"]
        marcador = f"{a['teamTricode']} {a['score']} - {h['score']} {h['teamTricode']}"
        for eq, riv in ((h["teamTricode"], a["teamTricode"]), (a["teamTricode"], h["teamTricode"])):
            partidos[eq] = {"estado": g["gameStatus"], "texto": g["gameStatusText"].strip(), "rival": riv,
                            "marcador": marcador, "inicio_utc": g["gameTimeUTC"]}
        if g["gameStatus"] >= 2:  # en juego o terminado: estadísticas de cada jugador
            try:
                b = boxscore.BoxScore(g["gameId"], timeout=15).get_dict()["game"]
            except Exception:
                continue
            for lado in ("homeTeam", "awayTeam"):
                for p in b[lado]["players"]:
                    s = p["statistics"]
                    d = {k: int(s.get(v, 0) or 0) for k, v in STATS.items()}
                    d["MIN"] = _minutos(s.get("minutes"))
                    d["equipo"] = b[lado]["teamTricode"]
                    jugadores[p["personId"]] = d
    return {"fecha": sb["gameDate"], "partidos": partidos, "jugadores": jugadores}
