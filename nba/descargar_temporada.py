"""Descarga todas las estadísticas de la temporada NBA y las guarda en CSV.

Uso:
    py nba/descargar_temporada.py            (temporada 2026-27)
    py nba/descargar_temporada.py 2025-26    (otra temporada)

Deja los archivos en nba/datos/<temporada>/. Cada vez que se ejecuta
sobrescribe los CSV con los datos de ese día, así que se puede lanzar a diario.
"""
import sys
import time
from datetime import date
from pathlib import Path

from nba_api.stats.endpoints import (
    leaguedashplayerstats,
    leaguedashteamstats,
    leaguegamelog,
    playerindex,
)

TEMPORADA = sys.argv[1] if len(sys.argv) > 1 else "2026-27"
CARPETA = Path(__file__).parent / "datos" / TEMPORADA
CARPETA.mkdir(parents=True, exist_ok=True)


def guardar(nombre, pedir):
    """Pide un endpoint (con 3 intentos) y guarda su primera tabla en CSV."""
    for intento in range(3):
        try:
            df = pedir().get_data_frames()[0]
            ruta = CARPETA / f"{nombre}.csv"
            df.to_csv(ruta, index=False, encoding="utf-8-sig")
            print(f"  {nombre}: {len(df)} filas")
            time.sleep(1)  # pausa para que la NBA no bloquee
            return
        except Exception as e:
            print(f"  {nombre}: fallo ({e}), reintento {intento + 1}/3")
            time.sleep(5)
    print(f"  {nombre}: NO SE PUDO DESCARGAR")


T = dict(season=TEMPORADA, timeout=60)
print(f"Temporada {TEMPORADA} - {date.today()}")

# Jugadores: totales, por partido y avanzadas
guardar("jugadores_totales", lambda: leaguedashplayerstats.LeagueDashPlayerStats(per_mode_detailed="Totals", **T))
guardar("jugadores_por_partido", lambda: leaguedashplayerstats.LeagueDashPlayerStats(per_mode_detailed="PerGame", **T))

# Equipos: totales, por partido y avanzadas
guardar("equipos_avanzadas", lambda: leaguedashteamstats.LeagueDashTeamStats(measure_type_detailed_defense="Advanced", per_mode_detailed="PerGame", **T))
guardar("jugadores_indice", lambda: playerindex.PlayerIndex(season=TEMPORADA, timeout=60))
guardar("equipos_rivales", lambda: leaguedashteamstats.LeagueDashTeamStats(measure_type_detailed_defense="Opponent", per_mode_detailed="PerGame", **T))


# Partido a partido: cada jugador y cada equipo en cada partido jugado
guardar("partidos_jugadores", lambda: leaguegamelog.LeagueGameLog(player_or_team_abbreviation="P", **T))
guardar("partidos_equipos", lambda: leaguegamelog.LeagueGameLog(player_or_team_abbreviation="T", **T))

print(f"Listo: {CARPETA}")
