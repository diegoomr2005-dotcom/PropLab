"""Histórico de partidos ATP/WTA (tennis-data.co.uk) y tabla precalculada del modelo.

py historico.py bajar   -> baja/actualiza los Excel del año en curso y el anterior a datos/historico/
py historico.py tabla   -> (re)hace datos/tabla_modelo.npz (lenta, ~2-3 min, solo hace falta una vez)
"""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import requests

AQUI = Path(__file__).parent
HIST = AQUI / "datos" / "historico"
TABLA = AQUI / "datos" / "tabla_modelo.npz"
BASE_URL = "https://www.tennis-data.co.uk/hrjk-85HytOjkhth76j_ygh4jf7"  # sacada de alldata.php (2026-12-04)

NIVELES = np.round(np.arange(0.48, 0.745, 0.005), 4)
DIFS = np.round(np.arange(-0.22, 0.2201, 0.005), 4)


def bajar(anios=None):
    HIST.mkdir(parents=True, exist_ok=True)
    anios = anios or [date.today().year - 1, date.today().year]
    for y in anios:
        for gira, sub in (("atp", f"{y}"), ("wta", f"{y}w")):
            r = requests.get(f"{BASE_URL}/{sub}/{y}.xlsx", timeout=60)
            if r.status_code == 200 and r.content[:2] == b"PK":
                (HIST / f"{gira}{y}.xlsx").write_bytes(r.content)
                print(gira, y, "ok", len(r.content) // 1024, "KB")
            else:
                print(gira, y, "no disponible", r.status_code)


def cargar():
    """Partidos terminados (sin retiradas ni w.o.) con cuota media sin margen y juegos por set."""
    filas = []
    for f in sorted(HIST.glob("*.xlsx")):
        d = pd.read_excel(f)
        d["gira"] = "ATP" if f.name.startswith("atp") else "WTA"
        d = d.rename(columns={"WTA": "torneo_n", "ATP": "torneo_n"})
        filas.append(d)
    d = pd.concat(filas, ignore_index=True)
    d = d[d["Comment"].eq("Completed") & d["AvgW"].notna() & d["AvgL"].notna()].copy()
    d["Date"] = pd.to_datetime(d["Date"])
    w = d[[f"W{i}" for i in range(1, 6)]].apply(pd.to_numeric, errors="coerce")
    l = d[[f"L{i}" for i in range(1, 6)]].apply(pd.to_numeric, errors="coerce")
    d["juegos_w"] = w.sum(axis=1)
    d["juegos_l"] = l.sum(axis=1)
    d["sets"] = w.notna().sum(axis=1)
    d["total"] = d["juegos_w"] + d["juegos_l"]
    d["mejor_de"] = pd.to_numeric(d["Best of"], errors="coerce").fillna(3).astype(int)
    iw, il = 1 / d["AvgW"], 1 / d["AvgL"]
    d["p_w"] = iw / (iw + il)  # prob. de mercado (sin margen) del que ganó
    d["superficie"] = d["Surface"].replace({"Carpet": "Hard"})
    d["pista"] = np.where(d["Court"].eq("Indoor"), "cubierta", "aire")
    return d.sort_values(["Date"]).reset_index(drop=True)


def hacer_tabla():
    """Para cada nivel (media de pa y pb) y diferencia d=(pa-pb)/2: prob. de ganar A, juegos totales medios y sets."""
    import modelo
    forma = (2, len(NIVELES), len(DIFS))
    pg, mt, ms = np.zeros(forma), np.zeros(forma), np.zeros(forma)
    for k, bo in enumerate((3, 5)):
        for i, n in enumerate(NIVELES):
            for j, df in enumerate(DIFS):
                r = modelo.resumen(modelo.partido(n + df, n - df, bo))
                pg[k, i, j] = r["gana_a"]
                mt[k, i, j] = r["media_total"]
                ms[k, i, j] = sum(s * p for s, p in r["sets"].items())
            print(f"bo{bo} nivel {n:.3f}", end="\r")
    np.savez(TABLA, niveles=NIVELES, difs=DIFS, p_gana=pg, media_total=mt, media_sets=ms)
    print("\nTabla guardada", TABLA)


class Tabla:
    def __init__(self):
        z = np.load(TABLA)
        self.niv, self.dif = z["niveles"], z["difs"]
        self.pg, self.mt, self.ms = z["p_gana"], z["media_total"], z["media_sets"]

    def dif_para(self, k, i, p):
        return float(np.interp(p, self.pg[k, i], self.dif))

    def media(self, p, nivel, bo):
        """Juegos totales y sets esperados con prob. de mercado p y un nivel dado (interpolando)."""
        k = 0 if bo == 3 else 1
        x = float(np.clip(nivel, self.niv[0], self.niv[-1]))
        i = int(np.clip(np.searchsorted(self.niv, x) - 1, 0, len(self.niv) - 2))
        t = (x - self.niv[i]) / (self.niv[i + 1] - self.niv[i])
        res = []
        for ii in (i, i + 1):
            d = self.dif_para(k, ii, p)
            res.append((np.interp(d, self.dif, self.mt[k, ii]), np.interp(d, self.dif, self.ms[k, ii])))
        return (1 - t) * res[0][0] + t * res[1][0], (1 - t) * res[0][1] + t * res[1][1]

    def nivel_implicito(self, p, juegos_por_set, bo):
        """Nivel que haría que los juegos por set esperados fueran los observados."""
        gps = []
        for n in self.niv:
            mt, ms = self.media(p, n, bo)
            gps.append(mt / ms)
        return float(np.interp(juegos_por_set, gps, self.niv))


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    if orden == "bajar":
        bajar()
    elif orden == "tabla":
        hacer_tabla()
    else:
        print(__doc__)
