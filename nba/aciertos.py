"""Aciertos: cuánto acierta cada cosa, en una sola hoja para la web y el móvil.

- NBA: propuestas del Prop Lab comprobadas (seguimiento.evaluar), por nota.
- NBA ganador: el favorito de las casas (cuotas «ganador» sin margen, la última descarga antes del partido)
  contra el resultado real (partidos_equipos.csv).
- Tenis: líneas del Lab comprobadas (tenis/datos/seguimiento.csv), por nota.
- Tenis ganador: el favorito de Pinnacle (o la media de casas) de cada descarga de tenis/datos/cuotas contra
  tenis/datos/resultados.csv (quién ganó según ESPN; si no, el que hizo más juegos).

Escribe datos/props/aciertos.json, que va al móvil con la sincronización (nube y wifi).
Uso suelto:  py nba/aciertos.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
DATOS = AQUI / "datos"
TENIS = AQUI.parent / "tenis" / "datos"
SALIDA = DATOS / "props" / "aciertos.json"
TRAMOS = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.01)]
NOTAS = {"MUY BUENA": "Muy buena", "BUENA": "Buena", "NORMAL": "Normal",
         "Muy buena": "Muy buena", "Buena": "Buena", "Normal": "Normal"}


def _por_nota(df, nota_col="nota"):
    """df con columnas nota, resultado (acierto/fallo) y cuota → lista por nota."""
    out = []
    for nota in ("Muy buena", "Buena", "Normal"):
        g = df[df[nota_col].map(NOTAS).eq(nota)]
        if not len(g):
            continue
        a = int(g.resultado.eq("acierto").sum())
        gan = float((g.cuota.where(g.resultado.eq("acierto"), 0) - 1).where(g.resultado.eq("acierto"), -1).sum())
        out.append({"nota": nota, "n": len(g), "aciertos": a, "pct": round(a / len(g), 4),
                    "necesario": round(float(1 / g.cuota.mean()), 4), "ganancia": round(gan, 2),
                    "dias": int(g.dia.nunique())})
    return out


def _resumen(g, clave, col_ok):
    """Lista {clave, n, aciertos, pct} agrupando g por la columna clave (col_ok = columna booleana de acierto)."""
    out = []
    for k, x in g.groupby(clave):
        out.append({clave: str(k), "n": len(x), "aciertos": int(x[col_ok].sum()), "pct": round(float(x[col_ok].mean()), 4)})
    return out


def _detalle_lineas(c, col_mercado=None):
    """Por día (Buenas+ y todas) y, si hay, por mercado: para los gráficos de la web."""
    c = c.assign(ok=c.resultado.eq("acierto"), buena=c.nota.map(NOTAS).isin(["Buena", "Muy buena"]))
    dias = []
    for d, x in c.groupby("dia"):
        b = x[x.buena]
        dias.append({"dia": str(d), "n": len(x), "pct": round(float(x.ok.mean()), 4), "n_buenas": len(b),
                     "pct_buenas": round(float(b.ok.mean()), 4) if len(b) else None})
    out = {"por_dia": dias}
    if col_mercado:
        out["por_mercado"] = sorted(_resumen(c.drop(columns=["mercado"], errors="ignore").rename(columns={col_mercado: "mercado"}) if col_mercado != "mercado" else c, "mercado", "ok"),
                                    key=lambda x: -x["n"])
    return out


def _ganadores(f):
    """f con columnas fecha, favorito, rival, p (prob. del favorito), gana (bool), grupo → resumen."""
    if not len(f):
        return {"n": 0}
    f = f.sort_values("fecha")
    tramos = []
    for lo, hi in TRAMOS:
        g = f[(f.p >= lo) & (f.p < hi)]
        if len(g):
            tramos.append({"tramo": f"{int(lo * 100)}–{min(int(hi * 100), 100)} %", "n": len(g),
                           "aciertos": int(g.gana.sum()), "pct": round(float(g.gana.mean()), 4),
                           "esperado": round(float(g.p.mean()), 4)})
    grupos = []
    for k, g in f.groupby("grupo"):
        grupos.append({"grupo": k, "n": len(g), "aciertos": int(g.gana.sum()), "pct": round(float(g.gana.mean()), 4),
                       "esperado": round(float(g.p.mean()), 4)})
    dias = []
    for k, g in f.groupby(f.fecha.str[:10]):
        dias.append({"dia": k, "n": len(g), "aciertos": int(g.gana.sum()), "pct": round(float(g.gana.mean()), 4),
                     "esperado": round(float(g.p.mean()), 4)})
    comps = []
    if "comp" in f.columns:
        for k, g in f.groupby("comp"):
            comps.append({"comp": k, "gira": g.grupo.iloc[0], "n": len(g), "aciertos": int(g.gana.sum()),
                          "pct": round(float(g.gana.mean()), 4), "esperado": round(float(g.p.mean()), 4)})
    sorpresas = f[~f.gana].sort_values("p", ascending=False).head(5)
    fila = lambda r: {"fecha": r.fecha, "favorito": r.favorito, "rival": r.rival, "p": round(float(r.p), 3),
                      "gana": bool(r.gana), "grupo": r.grupo, "comp": getattr(r, "comp", "")}
    ult = f.tail(20).iloc[::-1]
    # racha actual del favorito (seguidos ganando o perdiendo, del más reciente hacia atrás)
    racha, ultimo = 0, None
    for g in f.gana.iloc[::-1]:
        if ultimo is None or g == ultimo:
            racha, ultimo = racha + 1, g
        else:
            break
    return {"n": len(f), "aciertos": int(f.gana.sum()), "pct": round(float(f.gana.mean()), 4),
            "esperado": round(float(f.p.mean()), 4), "dias": int(f.fecha.str[:10].nunique()),
            "racha": racha, "racha_gana": bool(ultimo),
            "tramos": tramos, "grupos": sorted(grupos, key=lambda x: -x["n"]), "por_dia": dias,
            "competiciones": sorted(comps, key=lambda x: -x["n"]),
            "sorpresas": [fila(r) for r in sorpresas.itertuples()],
            "ultimos": [fila(r) for r in ult.itertuples()],
            "todos": [fila(r) for r in f.iloc[::-1].itertuples()]}  # solo para la web: no se guarda en el json


# ---------------------------------------------------------------- NBA
def nba_props():
    import importlib.util
    sys.path.insert(0, str(AQUI))
    spec = importlib.util.spec_from_file_location("seguimiento_nba", AQUI / "seguimiento.py")
    seguimiento = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seguimiento)
    ruta = DATOS / "2026-27" / "partidos_jugadores.csv"
    pj = pd.read_csv(ruta, encoding="utf-8-sig") if ruta.exists() else pd.DataFrame()
    ev = seguimiento.evaluar(pj)
    if ev.empty:
        return {"lineas": [], "pendientes": 0}
    c = ev[ev.resultado.isin(["acierto", "fallo"])].assign(dia=lambda d: d.fecha_us)
    return {"lineas": _por_nota(c), "pendientes": int(ev.resultado.eq("pendiente").sum()),
            **_detalle_lineas(c, "mercado")}


def _equipo(nombre):
    return str(nombre).split()[-1].lower()


def nba_ganador():
    hist = DATOS / "cuotas" / "cuotas_historial.csv"
    res = DATOS / "2026-27" / "partidos_equipos.csv"
    if not hist.exists() or not res.exists():
        return {"n": 0}
    c = pd.read_csv(hist, encoding="utf-8-sig")
    c = c[c.mercado.eq("ganador")]
    c = c[pd.to_datetime(c.descargado_utc, utc=True) < pd.to_datetime(c.inicio_utc, utc=True)]
    # la última descarga antes de empezar, y de ella la probabilidad sin margen de cada casa (media de casas)
    ult = c.groupby(["inicio_utc", "local", "visitante"]).descargado_utc.transform("max")
    c = c[c.descargado_utc.eq(ult)]
    filas = []
    for (ini, loc, vis), g in c.groupby(["inicio_utc", "local", "visitante"]):
        ps = []
        for _, gc in g.groupby("casa"):
            ql = gc[gc.opcion.eq(loc)].cuota.mean()
            qv = gc[gc.opcion.eq(vis)].cuota.mean()
            if ql > 1 and qv > 1:
                ps.append((1 / ql) / (1 / ql + 1 / qv))
        if ps:
            fecha = pd.Timestamp(ini).tz_convert("America/New_York").strftime("%Y-%m-%d")
            filas.append({"fecha": fecha, "local": loc, "visitante": vis, "p_local": sum(ps) / len(ps)})
    if not filas:
        return {"n": 0}
    f = pd.DataFrame(filas)
    r = pd.read_csv(res, encoding="utf-8-sig")
    gana = {(d, _equipo(n)): wl == "W" for d, n, wl in zip(r.GAME_DATE, r.TEAM_NAME, r.WL) if wl in ("W", "L")}
    out = []
    for x in f.itertuples():
        fav, riv, p = (x.local, x.visitante, x.p_local) if x.p_local >= 0.5 else (x.visitante, x.local, 1 - x.p_local)
        g = gana.get((x.fecha, _equipo(fav)))
        if g is None:
            continue
        out.append({"fecha": x.fecha, "favorito": fav, "rival": riv, "p": p, "gana": g,
                    "grupo": "En casa" if fav == x.local else "Fuera"})
    return _ganadores(pd.DataFrame(out))


# ---------------------------------------------------------------- tenis
def tenis_props():
    f = TENIS / "seguimiento.csv"
    if not f.exists():
        return {"lineas": [], "pendientes": 0}
    s = pd.read_csv(f, encoding="utf-8")
    s["resultado"] = s.resultado.map({"gana": "acierto", "pierde": "fallo", "nula": "nula"})
    c = s[s.resultado.isin(["acierto", "fallo"])].rename(columns={"mejor_cuota": "cuota"})
    c = c.assign(dia=c.inicio.str[:10])
    c = c.assign(mercado_es=c.mercado.map({"totals": "Juegos totales", "spreads": "Hándicap de juegos",
                                            "player_games_won": "Juegos del jugador",
                                            "total_sets": "Número de sets"}).fillna(c.mercado))
    return {"lineas": _por_nota(c), "pendientes": int(s.resultado.isna().sum()), **_detalle_lineas(c, "mercado_es")}


def tenis_ganador():
    carpeta, res = TENIS / "cuotas", TENIS / "resultados.csv"
    if not carpeta.exists() or not res.exists():
        return {"n": 0}
    sys.path.insert(0, str(TENIS.parent))
    from lab import clave_partido, sin_margen, sin_tildes, competicion, mapa_superficies
    mapa = mapa_superficies()
    ap = lambda n: sin_tildes(n).replace("-", " ").split()[-1]
    favs = {}
    for f in sorted(carpeta.glob("*.csv")):  # de más vieja a más nueva: se queda la última antes de empezar
        marca = datetime.strptime(f.stem, "%Y-%m-%d_%H%M").strftime("%Y-%m-%d %H:%M")
        c = pd.read_csv(f, encoding="utf-8")
        c = c[c.mercado.eq("h2h") & (c.inicio > marca)]
        if not len(c):
            continue
        c = c.assign(clave=[clave_partido(a, b, i) for a, b, i in zip(c.local, c.visitante, c.inicio)])
        for k, g in c.groupby("clave"):
            x = g.iloc[0]
            pin = g[g.casa.eq("pinnacle")]
            fu = pin if len(pin) >= 2 else g
            ql, qv = fu[fu.lado.eq(x.local)].cuota.mean(), fu[fu.lado.eq(x.visitante)].cuota.mean()
            if ql > 1 and qv > 1:
                favs[k] = (x.local, x.visitante, sin_margen(ql, qv), x.gira, x.inicio,
                           competicion(x.torneo, x.gira, mapa))
    r = pd.read_csv(res, encoding="utf-8")
    if "ganador" not in r.columns:
        r["ganador"] = None
    r = r.set_index("clave")
    out = []
    for k, (loc, vis, p_loc, gira, ini, comp) in favs.items():
        if k not in r.index:
            continue
        x = r.loc[k]
        if x.estado != "final":
            continue  # retirada o walkover: no cuenta
        # el resultado puede tener local y visitante al revés: se compara por apellido
        loc_res = x.local
        if isinstance(x.ganador, str):
            gano_loc_res = x.ganador == "local"
        elif x.juegos_local != x.juegos_visitante:
            gano_loc_res = x.juegos_local > x.juegos_visitante
        else:
            continue
        gano_loc = gano_loc_res if ap(loc_res) == ap(loc) else not gano_loc_res
        fav, riv, p = (loc, vis, p_loc) if p_loc >= 0.5 else (vis, loc, 1 - p_loc)
        out.append({"fecha": ini, "favorito": fav, "rival": riv, "p": p,
                    "gana": gano_loc if p_loc >= 0.5 else not gano_loc, "grupo": gira, "comp": comp})
    return _ganadores(pd.DataFrame(out))


def calcular(guardar=True):
    d = {"actualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
         "nba": nba_props(), "nba_ganador": nba_ganador(), "tenis": tenis_props(), "tenis_ganador": tenis_ganador()}
    if guardar:  # al móvil va sin la lista completa de partidos (pesa y no la usa)
        ligero = {k: ({kk: vv for kk, vv in v.items() if kk != "todos"} if isinstance(v, dict) else v)
                  for k, v in d.items()}
        SALIDA.write_text(json.dumps(ligero, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def leer():
    try:
        return json.loads(SALIDA.read_text(encoding="utf-8"))
    except Exception:
        return {}


if __name__ == "__main__":
    d = calcular()
    for k in ("nba", "tenis"):
        print(k, [(x["nota"], x["n"], x["pct"]) for x in d[k]["lineas"]])
    for k in ("nba_ganador", "tenis_ganador"):
        g = d[k]
        print(k, g.get("n"), g.get("pct"), g.get("esperado"), g.get("tramos"))
