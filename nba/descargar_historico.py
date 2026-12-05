"""Descarga los partidos jugador a jugador de temporadas anteriores (para el historial contra cada rival).

Uso:  py nba/descargar_historico.py            (2024-25 y 2025-26)
      py nba/descargar_historico.py 2023-24    (otras)
Solo hace falta una vez: esas temporadas ya no cambian. No gasta consultas de cuotas.
"""
import sys
import time
from pathlib import Path

from nba_api.stats.endpoints import leaguegamelog

AQUI = Path(__file__).parent
temporadas = sys.argv[1:] or ["2024-25", "2025-26"]
for t in temporadas:
    carpeta = AQUI / "datos" / t
    carpeta.mkdir(parents=True, exist_ok=True)
    for intento in range(3):
        try:
            df = leaguegamelog.LeagueGameLog(season=t, player_or_team_abbreviation="P", timeout=60).get_data_frames()[0]
            df.to_csv(carpeta / "partidos_jugadores.csv", index=False, encoding="utf-8-sig")
            print(f"{t}: {len(df)} filas")
            break
        except Exception as e:
            print(f"{t}: fallo ({e}), reintento")
            time.sleep(5)
    time.sleep(1)
