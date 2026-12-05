"""Prueba con el pasado (sin mirar el futuro): ¿cuántos juegos habrá en el partido?

Para cada partido, en orden de fecha:
  nivel base = media de los niveles implícitos de su gira × superficie hasta el día anterior
  tendencia de cada jugador = media encogida (hacia 0) de (nivel implícito - base) en sus partidos anteriores
  nivel previsto = base + beta·(tend A + tend B)  -> juegos totales esperados (con la cuota del ganador)
Se eligen K y beta con 2025 y se comprueban en 2026 (fuera de muestra).
py probar_modelo.py
"""
from collections import defaultdict

import numpy as np
import pandas as pd

from historico import Tabla, cargar, AQUI

SALIDA = AQUI / "datos" / "prueba_partidos.csv"


def preparar():
    tab = Tabla()
    d = cargar()
    d["niv_imp"] = [tab.nivel_implicito(p, t / s, bo) for p, t, s, bo in zip(d.p_w, d.total, d.sets, d.mejor_de)]
    return tab, d


def recorrer(tab, d, K=8, K_sup=15):
    """Devuelve, por partido, base y tendencias (solo con datos anteriores a su día)."""
    base_s, base_n = defaultdict(float), defaultdict(int)
    jug = defaultdict(lambda: [0.0, 0])        # jugador -> suma residuos, n
    jug_sup = defaultdict(lambda: [0.0, 0])    # (jugador, superficie)
    out = []
    for dia, g in d.groupby("Date", sort=True):
        filas = []
        for r in g.itertuples():
            cl = (r.gira, r.superficie)
            base = base_s[cl] / base_n[cl] if base_n[cl] >= 30 else np.nan
            t = []
            for nombre in (r.Winner, r.Loser):
                s, n = jug[(r.gira, nombre)]
                ss, ns = jug_sup[(r.gira, nombre, r.superficie)]
                general = s / (n + K)
                # la superficie corrige a la general con su propio encogimiento
                t.append(general + (ss - ns * general) / (ns + K_sup))
            filas.append((r.Index, base, t[0], t[1], jug[(r.gira, r.Winner)][1], jug[(r.gira, r.Loser)][1]))
        out.extend(filas)
        # actualizar con los resultados del día (después de predecir)
        for r in g.itertuples():
            cl = (r.gira, r.superficie)
            base = base_s[cl] / base_n[cl] if base_n[cl] else r.niv_imp
            res = r.niv_imp - base
            for nombre in (r.Winner, r.Loser):
                jug[(r.gira, nombre)][0] += res
                jug[(r.gira, nombre)][1] += 1
                jug_sup[(r.gira, nombre, r.superficie)][0] += res
                jug_sup[(r.gira, nombre, r.superficie)][1] += 1
            base_s[cl] += r.niv_imp
            base_n[cl] += 1
    o = pd.DataFrame(out, columns=["i", "base", "tA", "tB", "nA", "nB"]).set_index("i")
    return d.join(o)


def prever(tab, d, beta):
    niv = d.base + beta * (d.tA + d.tB)
    return np.array([tab.media(p, n, bo)[0] for p, n, bo in zip(d.p_w, niv, d.mejor_de)])


def medir(d, pred, pred0):
    err = np.abs(d.total - pred).mean()
    err0 = np.abs(d.total - pred0).mean()
    # «línea» = la del modelo base redondeada a x.5; ¿acierta el lado que marca la tendencia de los jugadores?
    linea = np.floor(pred0) + 0.5
    lado = np.sign(pred - linea)
    gap = np.abs(pred - pred0)
    res = {}
    for umbral in (0.0, 0.5, 1.0, 1.5):
        m = gap >= umbral
        acierto = ((d.total - linea)[m] * lado[m] > 0).mean()
        res[f">={umbral}"] = (round(100 * acierto, 1), int(m.sum()))
    return round(err, 3), round(err0, 3), res


if __name__ == "__main__":
    tab, d = preparar()
    print(f"{len(d)} partidos terminados; nivel implícito medio por gira y superficie:")
    print(d.groupby(["gira", "superficie"]).niv_imp.agg(["mean", "count"]).round(3))
    entreno = d.Date.dt.year == 2025
    prueba = d.Date.dt.year == 2026
    mejor = None
    for K in (4, 8, 15, 30):
        e = recorrer(tab, d, K=K, K_sup=2 * K)
        for beta in (0.0, 0.25, 0.5, 0.75, 1.0):
            m = entreno & e.base.notna()
            err = np.abs(e.total[m] - prever(tab, e[m], beta)).mean()
            print(f"2025  K={K:2d} beta={beta:.2f}  error medio {err:.3f} juegos")
            if mejor is None or err < mejor[0]:
                mejor = (err, K, beta)
    _, K, beta = mejor
    print(f"\nElegido con 2025: K={K}, beta={beta}")
    e = recorrer(tab, d, K=K, K_sup=2 * K)
    m = prueba & e.base.notna()
    t = e[m].copy()
    t["pred"] = prever(tab, t, beta)
    t["pred_base"] = prever(tab, t, 0.0)
    err, err0, lados = medir(t, t.pred.values, t.pred_base.values)
    print(f"2026 (fuera de muestra, {len(t)} partidos): error medio {err} juegos con jugadores vs {err0} solo base")
    print("Lado que marcan los jugadores frente a la línea base (acierto %, partidos) según diferencia:", lados)
    for gira in ("ATP", "WTA"):
        g = t[t.gira == gira]
        print(gira, medir(g, g.pred.values, g.pred_base.values))
    t.to_csv(SALIDA, index=False)
