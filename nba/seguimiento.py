"""Seguimiento del Prop Lab: guarda las propuestas de cada descarga y comprueba si se cumplieron.

- guardar(df_analizado, marca): añade las propuestas a datos/props/propuestas.csv.
- reconstruir(): vuelve a calcular las propuestas de todas las descargas de props_historial.csv
  (útil la primera vez o si cambia la regla de valoración).
- evaluar(pj): devuelve una propuesta por (partido, jugador, mercado) —la última guardada antes del
  partido— con el valor real y el resultado: acierto / fallo / nula / no jugó / pendiente.

Uso suelto:  py nba/seguimiento.py reconstruir
"""
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
DATOS = AQUI / "datos"
ARCHIVO = DATOS / "props" / "propuestas.csv"
COLS = ["guardado_utc", "evento_id", "inicio_utc", "fecha_us", "jugador", "player_id", "equipo", "rival",
        "es_local", "mercado", "lado", "linea", "cuota", "casa", "casa_ref", "justa", "aciertos10", "n10",
        "rango_rival", "ritmo", "proy", "margen", "n_chk", "nota",
        "chk_valor", "chk_rival", "chk_ritmo", "chk_proy", "chk_margen", "chk_h2h", "chk_sede", "chk_b2b",
        "aviso", "mov_texto", "mov_favor", "chk_hist", "puntos", "m30", "p_pin", "proy_min", "bajas", "pts_baja"]


def _leer(nombre, carpeta):
    ruta = DATOS / carpeta / f"{nombre}.csv"
    return pd.read_csv(ruta, encoding="utf-8-sig") if ruta.exists() else pd.DataFrame()


def guardar(df, marca):
    if df.empty:
        return
    d = df.copy()
    d["guardado_utc"] = marca
    d = d[[c for c in COLS if c in d.columns]]
    nuevo = not ARCHIVO.exists()
    if not nuevo:
        cab = list(pd.read_csv(ARCHIVO, encoding="utf-8-sig", nrows=0).columns)
        if cab != list(d.columns):  # han cambiado las columnas: se reescribe entero para no descuadrarlo
            viejo = pd.read_csv(ARCHIVO, encoding="utf-8-sig")
            todo = pd.concat([viejo, d], ignore_index=True)
            todo[[c for c in COLS if c in todo.columns]].to_csv(ARCHIVO, index=False, encoding="utf-8-sig")
            return
    d.to_csv(ARCHIVO, mode="a", header=nuevo, index=False, encoding="utf-8-sig")


def analizar_descarga(props):
    """Analiza un conjunto de cuotas de jugadores con las estadísticas guardadas."""
    sys.path.insert(0, str(AQUI))
    import props_lab
    t = "2026-27"
    return props_lab.analizar(props, _leer("jugadores_por_partido", t), _leer("partidos_jugadores", t),
                              _leer("partidos_equipos", t), _leer("equipos_avanzadas", t),
                              _leer("equipos_rivales", t), _leer("jugadores_indice", t),
                              props_lab.historico(DATOS))


def reconstruir():
    hist = _leer("props_historial", "props")
    if ARCHIVO.exists():
        ARCHIVO.unlink()
    for marca, g in hist.groupby("descargado_utc"):
        # solo partidos que no habían empezado en el momento de la descarga
        g = g[pd.to_datetime(g["inicio_utc"], utc=True) > pd.Timestamp(marca, tz="UTC")]
        guardar(analizar_descarga(g), marca)
        print(f"  {marca}: {g['evento_id'].nunique()} partidos")


def evaluar(pj):
    if not ARCHIVO.exists() or pj.empty:
        return pd.DataFrame()
    p = pd.read_csv(ARCHIVO, encoding="utf-8-sig")
    # la misma propuesta de varias descargas (o de varias fuentes, con distinto código de partido) cuenta una vez
    p = p.sort_values("guardado_utc").drop_duplicates(["fecha_us", "jugador", "mercado"], keep="last")
    sys.path.insert(0, str(AQUI))
    from props_lab import COMPONENTES

    jugado = pj.set_index(["PLAYER_ID", "GAME_DATE"])
    ultimo_dia = pj["GAME_DATE"].max()
    reales, res = [], []
    for _, r in p.iterrows():
        k = (r["player_id"], r["fecha_us"])
        if k in jugado.index:
            fila = jugado.loc[k]
            fila = fila.iloc[0] if isinstance(fila, pd.DataFrame) else fila
            v = float(sum(fila[c] for c in COMPONENTES[r["mercado"]]))
            reales.append(v)
            if v == r["linea"]:
                res.append("nula")
            elif (v > r["linea"]) == (r["lado"] == "Mas"):
                res.append("acierto")
            else:
                res.append("fallo")
        else:
            reales.append(None)
            res.append("no jugó" if r["fecha_us"] <= ultimo_dia else "pendiente")
    p["real"] = reales
    p["resultado"] = res
    # ganancia si se hubiera apostado 1 € a la mejor cuota
    p["ganancia"] = p.apply(lambda r: r["cuota"] - 1 if r["resultado"] == "acierto"
                            else -1.0 if r["resultado"] == "fallo" else 0.0, axis=1)
    return p


ETIQUETAS = ["chk_valor", "chk_rival", "chk_ritmo", "chk_proy", "chk_margen", "chk_h2h", "chk_sede", "chk_b2b",
             "chk_hist", "m30"]
REGLA = DATOS / "props" / "regla.json"
MIN_DIAS, MIN_PROPUESTAS, MIN_GRUPO = 10, 300, 80
# Aprendizaje por combinación (estadística × Más/Menos): se usa desde GRUPO_MIN propuestas, y el porcentaje se
# "encoge" hacia la media general como si hubiera PRIOR propuestas normales más (así unas pocas noches raras no mandan).
GRUPO_MIN, PRIOR, UMBRAL = 100, 60, 0.03
DIARIO = DATOS / "props" / "aprendizaje.csv"


def calcular_regla(ev=None, guardar_archivo=True):
    """Ajusta la regla de «Muy buena» y «Buena» con lo que dicen los resultados.

    Una etiqueta «cuenta» si, con al menos 80 propuestas con ✓ y 80 sin ✓, las que la llevan aciertan
    2 puntos más o mejor. Muy buena = 8+ de 10 y el 80 % de las etiquetas que cuentan; Buena = 7+ de 10 y el 60 %.
    Solo se activa con 10 días y 300 propuestas comprobadas; antes se queda la regla por defecto.
    """
    import json
    import math
    from datetime import date
    if ev is None:
        ev = evaluar(_leer("partidos_jugadores", "2026-27"))
    c = ev[ev["resultado"].isin(["acierto", "fallo"])] if not ev.empty else ev
    info = {"activa": False, "dias": int(c["fecha_us"].nunique()) if not c.empty else 0,
            "propuestas": int(len(c)), "calculada": date.today().isoformat(), "detalle": []}
    if c.empty:
        return info
    utiles = []
    for e in ETIQUETAS:
        if e not in c.columns:
            continue
        v = c[e].map(lambda x: str(x).lower() == "true")
        si, no = c[v], c[~v]
        if len(si) < MIN_GRUPO or len(no) < MIN_GRUPO:
            info["detalle"].append({"etiqueta": e, "estado": "pocos datos"})
            continue
        dif = (si["resultado"] == "acierto").mean() - (no["resultado"] == "acierto").mean()
        info["detalle"].append({"etiqueta": e, "dif": round(dif * 100, 1),
                                "estado": "cuenta" if dif >= 0.02 else "no ayuda"})
        if dif >= 0.02:
            utiles.append(e)
    info["etiquetas"] = utiles
    # combinaciones estadística × lado: cuánto aciertan respecto a la media (con encogimiento)
    ok = c["resultado"] == "acierto"
    glob = float(ok.mean())
    info["global"] = round(glob, 4)
    grupos = {}
    for (m, l), g in c.groupby(["mercado", "lado"]):
        n, k = len(g), int((g["resultado"] == "acierto").sum())
        est = (k + PRIOR * glob) / (n + PRIOR)
        grupos[f"{m}|{l}"] = {"n": n, "acierto": round(k / n, 4), "estimado": round(est, 4),
                              "ajuste": round(est - glob, 4),
                              "efecto": ("baja nota" if n >= GRUPO_MIN and est - glob <= -UMBRAL else
                                         "suma etiqueta" if n >= GRUPO_MIN and est - glob >= UMBRAL else "nada")}
    info["grupos"] = grupos
    info["grupo_min"], info["umbral"] = GRUPO_MIN, UMBRAL
    info["min_muy"] = max(1, math.ceil(0.8 * len(utiles)))
    info["min_buena"] = max(1, math.ceil(0.6 * len(utiles)))
    info["pistas"] = calcular_pistas(c)
    try:
        info["vigilar"] = medir_linea_facil(c)
    except Exception as e:  # una idea a vigilar nunca debe romper la regla
        info["vigilar"] = {"error": str(e)}
    info["activa"] = (info["dias"] >= MIN_DIAS and info["propuestas"] >= MIN_PROPUESTAS and len(utiles) >= 2)
    if guardar_archivo:
        REGLA.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        _apuntar_diario(c, info)
    return info


# PISTAS EN ESPERA (2026-12-04, pedido de Usuario: «todo lo que nos pueda servir guárdalo y cuando tengas datos
# suficientes aplícalo»). Cada mañana se mira si ya hay datos; una pista se activa sola (y se desactiva si deja de
# cumplirse) cuando, con al menos PISTA_NOCHES noches y PISTA_MIN Buenas+ afectadas, la nota con la pista acierta
# 2+ puntos más que sin ella en total y no peor en 2 de cada 3 noches.
PISTAS = {
    "pin_fav": "+1 punto si Pinnacle da al lado elegido un 55 % o más (se queda corta con sus favoritos)",
    "min_contra": "−1 punto si la proyección por minutos esperados va en contra",
    "cinco_diez": "Muy buena con 5/10 o menos baja a Buena",
    "baja_comp": "si falta un compañero importante (≥26 min, jugó el partido anterior): Menos −1; Más +1 si lo que"
                 " falta suma 15+ puntos",
}
PISTA_NOCHES, PISTA_MIN = 10, 150


def _puntos_v2(c):
    b = lambda col: c[col].map(lambda x: str(x).lower() == "true").astype(int) if col in c else 0
    m30 = (pd.to_numeric(c["margen"]) >= 0.3 * pd.to_numeric(c["linea"]).clip(lower=1)).astype(int)
    return 2 * b("chk_valor") + 2 * m30 + b("chk_margen") + b("chk_sede") + b("chk_proy") - b("chk_b2b")


def calcular_pistas(c):
    """Para cada pista: cuánto cambiaría el acierto de las Buenas y Muy buenas si se aplicara."""
    c = c.copy()
    c["ok"] = (c["resultado"] == "acierto").astype(int)
    c["pts"] = _puntos_v2(c)
    linea, cuota = pd.to_numeric(c["linea"]), pd.to_numeric(c["cuota"])
    p_pin = 1 / pd.to_numeric(c["justa"], errors="coerce")  # la justa ya se guarda desde el principio
    pm = pd.to_numeric(c["proy_min"], errors="coerce") if "proy_min" in c else pd.Series(float("nan"), index=c.index)
    mas = c["lado"] == "Mas"
    nota = lambda p: p.map(lambda x: "MUY BUENA" if x >= 5 else "BUENA" if x >= 4 else "NORMAL")
    a10 = pd.to_numeric(c["aciertos10"])
    # bajas de compañeros medidas con los partidos ya jugados (quién no jugó esa noche)
    import props_lab
    pj = _leer("partidos_jugadores", "2026-27")
    cache = {}
    def pb(r):
        k = (r.equipo, r.fecha_us)
        if k not in cache:
            cache[k] = props_lab.bajas_equipo(pj, r.equipo, r.fecha_us, None)
        bs = [b for b in cache[k] if str(b[0]) != str(r.player_id)]
        return sum(b[2] for b in bs) if bs else -1.0
    pbaja = pd.Series([pb(r) for r in c.itertuples()], index=c.index)  # −1 = sin bajas
    hay_baja = pbaja >= 0
    variantes = {
        "pin_fav": (p_pin.notna(), c["pts"] + (p_pin >= 0.55).astype(int), None),
        "min_contra": (pm.notna(), c["pts"] - (pm.notna() & ((mas & (pm <= linea)) | (~mas & (pm >= linea)))).astype(int), None),
        "cinco_diez": (pd.Series(True, index=c.index), c["pts"], a10 <= 5),
        "baja_comp": (pd.Series(True, index=c.index),
                      c["pts"] - (hay_baja & ~mas).astype(int) + (hay_baja & mas & (pbaja >= 15)).astype(int), None),
    }
    res = {}
    for k, (hay, pts_con, baja) in variantes.items():
        d = c[hay]
        n0 = nota(d["pts"])
        n1 = nota(pts_con[hay])
        if baja is not None:
            n1 = n1.where(~((n1 == "MUY BUENA") & baja[hay]), "BUENA")
        sin, con = d[n0 != "NORMAL"], d[n1 != "NORMAL"]
        noches = sorted(d["fecha_us"].unique())
        mejor = 0
        for n in noches:
            a = sin[sin["fecha_us"] == n]["ok"]; b = con[con["fecha_us"] == n]["ok"]
            if len(b) and (not len(a) or b.mean() >= a.mean() - 1e-9):
                mejor += 1
        dif = (con["ok"].mean() - sin["ok"].mean()) if len(con) and len(sin) else 0.0
        afectadas = int((n0 != n1).sum())
        activa = (len(noches) >= PISTA_NOCHES and len(con) >= PISTA_MIN and dif >= 0.02
                  and mejor >= 2 / 3 * len(noches))
        res[k] = {"que": PISTAS[k], "noches": len(noches), "buenas_sin": int(len(sin)), "buenas_con": int(len(con)),
                  "acierto_sin": round(float(sin["ok"].mean()), 4) if len(sin) else None,
                  "acierto_con": round(float(con["ok"].mean()), 4) if len(con) else None,
                  "dif": round(float(dif) * 100, 1), "noches_mejor": mejor, "cambian": afectadas,
                  "estado": "activa" if activa else "en espera"}
    return res


# IDEAS A VIGILAR que no son un punto más de la nota y, si se confirman, necesitan programarse aparte (2026-12-04).
# «linea_facil»: otra casa pone una línea 1+ más fácil que Pinnacle para el lado que Pinnacle ya ve favorito
# (≥50 % en su línea). 6 noches: 67 %, rinde +18 % (42). Lista para aplicar con ≥10 noches, ≥150 casos,
# rinde ≥+5 % y positiva en 2 de cada 3 noches: entonces hay que añadir esa propuesta (casa y línea) al Prop Lab.
VIGILAR_NOCHES, VIGILAR_MIN = 10, 150


def medir_linea_facil(c):
    from props_lab import COMPONENTES
    h = _leer("props_historial", "props")
    pj = _leer("partidos_jugadores", "2026-27")
    if h.empty or pj.empty:
        return {}
    h = h[pd.to_datetime(h["inicio_utc"], utc=True) > pd.to_datetime(h["descargado_utc"], utc=True)]
    h = h[h["descargado_utc"] == h.groupby("evento_id")["descargado_utc"].transform("max")]
    w = h.pivot_table(index=["evento_id", "inicio_utc", "casa", "mercado", "jugador", "linea"], columns="lado",
                      values="cuota", aggfunc="max")
    if not {"Mas", "Menos"} <= set(w.columns):
        return {}
    w = w.dropna().reset_index()
    w["des"] = (1 / w["Mas"] - 1 / w["Menos"]).abs()
    w = w.sort_values("des").drop_duplicates(["evento_id", "casa", "mercado", "jugador"])  # línea principal
    pin = w[w["casa"] == "Pinnacle"].set_index(["evento_id", "mercado", "jugador"])[["linea", "Mas", "Menos"]]
    w = w[w["casa"] != "Pinnacle"].join(pin.add_prefix("pin_"), on=["evento_id", "mercado", "jugador"]).dropna()
    ids = c.drop_duplicates("jugador").set_index("jugador")["player_id"]
    pj = pj[pd.to_numeric(pj["MIN"], errors="coerce") > 0].set_index(["PLAYER_ID", "GAME_DATE"])
    w["fecha_us"] = (pd.to_datetime(w["inicio_utc"], utc=True) - pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d")
    w["pid"] = w["jugador"].map(ids)
    w = w.dropna(subset=["pid"])

    def real(r):
        k = (int(r.pid), r.fecha_us)
        if k not in pj.index:
            return None
        f = pj.loc[k]
        f = f.iloc[0] if isinstance(f, pd.DataFrame) else f
        return float(sum(f[x] for x in COMPONENTES[r.mercado]))
    w["real"] = [real(r) for r in w.itertuples()]
    w = w.dropna(subset=["real"])
    filas = []
    for lado in ("Mas", "Menos"):
        x = w.copy()
        vent = (x["pin_linea"] - x["linea"]) if lado == "Mas" else (x["linea"] - x["pin_linea"])
        pm, pn = 1 / x["pin_Mas"], 1 / x["pin_Menos"]
        p = (pm if lado == "Mas" else pn) / (pm + pn)
        x = x[(vent > 0.1) & (p >= 0.5) & (x["real"] != x["linea"])]
        ok = (x["real"] > x["linea"]) == (lado == "Mas")
        x = x.assign(gan=ok.map({True: 0.0, False: -1.0}) + ok * (x[lado] - 1))
        filas.append(x)
    x = pd.concat(filas)
    if x.empty:
        return {}
    por_noche = x.groupby("fecha_us")["gan"].mean()
    rinde = float(x["gan"].mean())
    lista = (len(por_noche) >= VIGILAR_NOCHES and len(x) >= VIGILAR_MIN and rinde >= 0.05
             and (por_noche > 0).sum() >= 2 / 3 * len(por_noche))
    return {"linea_facil": {
        "que": "otra casa pone una línea 1+ más fácil que Pinnacle para el lado que Pinnacle ve favorito",
        "noches": int(len(por_noche)), "casos": int(len(x)), "acierto": round(float((x["gan"] > -1).mean()), 4),
        "rinde": round(rinde * 100, 1), "noches_positivas": int((por_noche > 0).sum()),
        "estado": "lista para aplicar" if lista else "en espera"}}


def _apuntar_diario(c, info):
    """Una fila por día en datos/props/aprendizaje.csv: cómo van las propuestas y qué ha aprendido."""
    from datetime import date
    hoy = date.today().isoformat()
    ac = lambda d: round(float((d["resultado"] == "acierto").mean()), 4) if len(d) else None
    g = info.get("grupos", {})
    fila = {"fecha": hoy, "dias": info["dias"], "propuestas": info["propuestas"], "acierto": ac(c),
            "acierto_muy": ac(c[c["nota"] == "MUY BUENA"]), "acierto_buena": ac(c[c["nota"] == "BUENA"]),
            "n_muy": int((c["nota"] == "MUY BUENA").sum()), "n_buena": int((c["nota"] == "BUENA").sum()),
            "regla_activa": info["activa"], "etiquetas": " ".join(info.get("etiquetas", [])),
            "suben": " ".join(k for k, v in g.items() if v["efecto"] == "suma etiqueta"),
            "bajan": " ".join(k for k, v in g.items() if v["efecto"] == "baja nota"),
            "pistas": " ".join(f"{k}:{v['dif']:+.1f}{'*' if v['estado'] == 'activa' else ''}"
                               for k, v in info.get("pistas", {}).items())
                      + "".join(f" {k}:{v['rinde']:+.1f}%/{v['casos']}" for k, v in info.get("vigilar", {}).items()
                                if isinstance(v, dict) and "rinde" in v)}
    d = pd.read_csv(DIARIO, encoding="utf-8-sig") if DIARIO.exists() else pd.DataFrame()
    if not d.empty:
        d = d[d["fecha"] != hoy]
    pd.concat([d, pd.DataFrame([fila])], ignore_index=True).to_csv(DIARIO, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "regla":
        r = calcular_regla()
        print("Regla automática", "ACTIVA" if r["activa"] else "todavía no (faltan datos)",
              f"· {r['dias']} días, {r['propuestas']} propuestas · cuentan: {r.get('etiquetas')}")
        for k, v in r.get("grupos", {}).items():
            print(f"  {k}: {v['n']} propuestas, acierto {v['acierto']:.1%} -> {v['efecto']}")
        for k, v in r.get("pistas", {}).items():
            print(f"  pista {k}: {v['estado']} · {v['noches']} noches · Buenas+ {v['acierto_sin']} -> {v['acierto_con']}"
                  f" ({v['dif']:+.1f}) · mejor en {v['noches_mejor']} noches · cambia {v['cambian']}")
        for k, v in r.get("vigilar", {}).items():
            print(f"  vigilar {k}: {v}" if not isinstance(v, dict) or "estado" not in v else
                  f"  vigilar {k}: {v['estado']} · {v['noches']} noches · {v['casos']} casos · acierto {v['acierto']:.1%}"
                  f" · rinde {v['rinde']:+.1f} % · positiva {v['noches_positivas']} noches")
    if len(sys.argv) > 1 and sys.argv[1] == "reconstruir":
        reconstruir()
        print("Propuestas guardadas en", ARCHIVO)
