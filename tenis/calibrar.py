"""Corrección del modelo de Markov (ajustada con 2025, comprobada con 2026).

El Markov puro da demasiados juegos (sobre todo WTA, a 5 sets y con favoritos claros: hay más palizas
de lo que dice un modelo de probabilidades fijas). Corrección por gira × mejor de:
  juegos = a + b·(media Markov)  -> la distribución del Markov se desplaza a esa media.
Luego se mira si las probabilidades de Más/Menos salen bien (líneas x.5 alrededor de lo esperado).
py calibrar.py   -> guarda datos/calibracion.json
"""
import json

import numpy as np
import pandas as pd

import modelo
from historico import AQUI, Tabla, cargar

CAL = AQUI / "datos" / "calibracion.json"


def nivel_base(d):
    """Nivel medio por gira × superficie (media de los niveles implícitos del año de entreno)."""
    return d.groupby(["gira", "superficie"]).niv_imp.mean().round(4).to_dict()


def leer():
    c = json.loads(CAL.read_text(encoding="utf-8"))
    c["base"] = {tuple(k.split("|")): v for k, v in c["base"].items()}
    return c


def dist_total(p_a, gira, superficie, bo, cal):
    """Distribución corregida de juegos totales {juegos: prob} y la de sets, para el jugador A con prob. p_a."""
    nivel = cal["base"][(gira, superficie)]
    pa, pb = modelo.ajustar(p_a, nivel, bo)
    r = modelo.resumen(modelo.partido(pa, pb, bo))
    a, b = cal["lineal"][f"{gira}|{bo}"]
    desplaza = a + (b - 1) * r["media_total"]
    return r, desplaza


def p_mas_corr(r, desplaza, linea, clave="total"):
    return sum(p for k, p in r[clave].items() if k + desplaza > linea)


if __name__ == "__main__":
    tab = Tabla()
    d = cargar()
    d["niv_imp"] = [tab.nivel_implicito(p, t / s, bo) for p, t, s, bo in zip(d.p_w, d.total, d.sets, d.mejor_de)]
    ent = d[d.Date.dt.year <= 2025].copy()
    pru = d[d.Date.dt.year == 2026].copy()
    base = nivel_base(ent)
    for t in (ent, pru):
        t["markov"] = [tab.media(p, base[(g, s)], bo)[0] for p, g, s, bo in zip(t.p_w, t.gira, t.superficie, t.mejor_de)]
    lineal = {}
    for (g, bo), x in ent.groupby(["gira", "mejor_de"]):
        b, a = np.polyfit(x.markov, x.total, 1)
        lineal[f"{g}|{bo}"] = [round(a, 3), round(b, 3)]
    cal = {"base": {f"{k[0]}|{k[1]}": v for k, v in base.items()}, "lineal": lineal,
           "entreno": "2024-2025", "fecha": pd.Timestamp.today().strftime("%Y-%m-%d")}
    CAL.write_text(json.dumps(cal, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Corrección:", lineal)
    cal = leer()
    pru["pred"] = [cal["lineal"][f"{g}|{bo}"][0] + cal["lineal"][f"{g}|{bo}"][1] * m
                   for g, bo, m in zip(pru.gira, pru.mejor_de, pru.markov)]
    pru["fav"] = np.maximum(pru.p_w, 1 - pru.p_w)
    pru["tramo"] = pd.cut(pru.fav, [0.5, 0.6, 0.7, 0.8, 0.9, 1])
    print("\n2026 (fuera de muestra) media real vs prevista:")
    print(pru.groupby(["gira", "mejor_de", "tramo"], observed=True)
          .agg(n=("total", "size"), real=("total", "mean"), prev=("pred", "mean")).round(2))
    print("Error medio:", round((pru.total - pru.pred).abs().mean(), 3), "| sin corregir:",
          round((pru.total - pru.markov).abs().mean(), 3))
    # probabilidades de Más con líneas típicas (la media prevista redondeada a x.5, y ±2 juegos)
    filas = []
    for r_ in pru.itertuples():
        r, desp = dist_total(r_.p_w, r_.gira, r_.superficie, r_.mejor_de, cal)
        for off in (-2, 0, 2):
            linea = np.floor(r_.pred) + 0.5 + off
            filas.append((r_.gira, p_mas_corr(r, desp, linea), float(r_.total > linea)))
    f = pd.DataFrame(filas, columns=["gira", "p", "paso"])
    f["tramo"] = pd.cut(f.p, [0, 0.3, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7, 1])
    print("\nProbabilidad de Más según el modelo vs lo que pasó (2026):")
    print(f.groupby(["gira", "tramo"], observed=True).agg(n=("p", "size"), dice=("p", "mean"), pasa=("paso", "mean")).round(3))
    print("Brier:", round(((f.p - f.paso) ** 2).mean(), 4), "| decir siempre 50 %:", round(((0.5 - f.paso) ** 2).mean(), 4))
