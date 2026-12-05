"""Seguimiento: cómo acabó cada línea guardada por el Lab (datos/propuestas/*.csv).

Resultados:
  - PropLine `sports/tennis/scores` (1 petición, últimos 3 días): juegos totales de cada jugador también en Challenger
    y WTA 125. Estados: final, retired, walkover (las retiradas y w.o. se apartan: cada casa las paga distinto).
  - ESPN (gratis, ATP y WTA): juegos de cada set -> número de sets. Sin ESPN, el mercado de sets queda sin resolver.
Se guardan en datos/resultados.csv (se acumulan) y las líneas evaluadas en datos/seguimiento.csv.
py seguimiento.py        -> baja resultados, evalúa y enseña el resumen
py seguimiento.py ver    -> solo el resumen
"""
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

import cuotas
from lab import clave_partido, sin_tildes
from historico import AQUI

PROP = AQUI / "datos" / "propuestas"
RES = AQUI / "datos" / "resultados.csv"
SEG = AQUI / "datos" / "seguimiento.csv"
REGLA = AQUI / "datos" / "regla.json"
DIARIO = AQUI / "datos" / "aprendizaje.csv"
# Aprendizaje (2026-12-04): conservador, como en la NBA. Un grupo solo cambia algo con datos suficientes.
PRIOR = 60          # encoge lo aprendido hacia «no cambiar nada» (n / (n + 60))
MIN_AJUSTE = 100    # líneas resueltas para corregir la probabilidad de un grupo
MIN_MEZCLA = 150    # líneas con Pinnacle para mezclar modelo y Pinnacle en un mercado
UMBRAL = 0.03       # la corrección tiene que ser de 3 puntos o más


def _apellido(n):
    return sin_tildes(n).replace("-", " ").split()[-1]


def resultados_propline(dias=3):
    r = requests.get("https://api.prop-line.com/v1/sports/tennis/scores", timeout=60,
                     headers={"X-API-Key": cuotas.clave()}, params={"daysFrom": dias})
    r.raise_for_status()
    cuotas.apuntar_quedan(r.headers.get("x-daily-remaining"))
    filas = []
    for e in r.json():
        if e.get("status") not in ("final", "retired", "walkover") or "/" in e["home_team"]:
            continue
        ini = str(e["commence_time"])[:16].replace("T", " ")
        filas.append({"clave": clave_partido(e["home_team"], e["away_team"], ini), "local": e["home_team"],
                      "visitante": e["away_team"], "inicio": ini, "estado": e["status"],
                      "juegos_local": e.get("home_score"), "juegos_visitante": e.get("away_score"),
                      "sets": np.nan, "fuente": "propline"})
    return pd.DataFrame(filas)


def resultados_espn(dias=3):
    filas = []
    for k in range(dias + 1):
        dia = (date.today() - timedelta(days=k)).strftime("%Y%m%d")
        for gira in ("atp", "wta"):
            try:
                j = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/tennis/{gira}/scoreboard",
                                 params={"dates": dia}, timeout=30).json()
            except Exception:
                continue
            for ev in j.get("events", []):
                for g in ev.get("groupings", []):
                    for c in g.get("competitions", []):
                        if not c.get("status", {}).get("type", {}).get("completed"):
                            continue
                        comp = c.get("competitors", [])
                        if len(comp) != 2 or "doubles" in str(c.get("type", {}).get("slug", "")):
                            continue
                        n = [x["athlete"]["displayName"] for x in comp]
                        ls = [[s.get("value", 0) for s in x.get("linescores", [])] for x in comp]
                        filas.append({"apellidos": tuple(sorted(_apellido(x) for x in n)),
                                      "dia": str(c.get("date", ""))[:10], "sets_espn": len(ls[0]),
                                      "nombres": n, "juegos": [sum(x) for x in ls],
                                      "ganador": next((_apellido(x["athlete"]["displayName"]) for x in comp
                                                       if x.get("winner")), None)})
    return filas


def actualizar():
    pl = resultados_propline()
    espn = resultados_espn()
    pl["ganador"] = None
    # sets de ESPN por apellidos (el día puede cambiar con la zona horaria: se acepta ±1)
    for i, r in pl.iterrows():
        ap = tuple(sorted((_apellido(r.local), _apellido(r.visitante))))
        for e in espn:
            if e["apellidos"] == ap and abs((pd.Timestamp(e["dia"]) - pd.Timestamp(r.inicio[:10])).days) <= 1:
                pl.at[i, "sets"] = e["sets_espn"]
                pl.at[i, "fuente"] = "propline+espn"
                if e["ganador"]:  # quién ganó (PropLine solo da los juegos)
                    pl.at[i, "ganador"] = "local" if e["ganador"] == _apellido(r.local) else "visitante"
    viejo = pd.read_csv(RES) if RES.exists() else pd.DataFrame()
    todo = pd.concat([viejo, pl], ignore_index=True).drop_duplicates("clave", keep="last")
    todo.to_csv(RES, index=False, encoding="utf-8")
    return todo


def resolver(p, r):
    """'gana', 'pierde', 'nula' (empate en línea entera) o None (sin resultado / retirada)."""
    if r is None or r.estado != "final":
        return None
    # orientar: el local del resultado puede ser el visitante de la propuesta
    if _apellido(r.local) == _apellido(p.local):
        jl, jv = r.juegos_local, r.juegos_visitante
    else:
        jl, jv = r.juegos_visitante, r.juegos_local
    if p.mercado == "totals":
        x, sentido = jl + jv, (1 if p.lado == "Más" else -1)
    elif p.mercado == "player_games_won":
        x = jl if _apellido(p.jugador) == _apellido(p.local) else jv
        sentido = 1 if p.lado == "Más" else -1
    elif p.mercado == "total_sets":
        if r.sets != r.sets:
            return None
        x, sentido = r.sets, (1 if p.lado == "Más" else -1)
    elif p.mercado == "spreads":
        mio, otro = (jl, jv) if _apellido(p.lado) == _apellido(p.local) else (jv, jl)
        x = mio - otro + p.linea
        return "gana" if x > 0 else "pierde" if x < 0 else "nula"
    else:
        return None
    if x == p.linea:
        return "nula"
    return "gana" if (x - p.linea) * sentido > 0 else "pierde"


def evaluar():
    fs = sorted(PROP.glob("*.csv"))
    if not fs or not RES.exists():
        return pd.DataFrame()
    p = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    p["jugador"] = p["jugador"].fillna("")
    # una fila por línea: la última descarga antes de empezar el partido
    p = p.sort_values("descarga").drop_duplicates(["clave", "mercado", "jugador", "lado"], keep="last")
    res = pd.read_csv(RES).set_index("clave")
    out = []
    for x in p.itertuples():
        r = res.loc[x.clave] if x.clave in res.index else None
        out.append(resolver(x, r))
    p["resultado"] = out
    p.to_csv(SEG, index=False, encoding="utf-8")
    return p


def resumen(p):
    h = p[p.resultado.isin(["gana", "pierde"])].copy()
    if h.empty:
        print(f"Aún no hay líneas resueltas ({len(p)} guardadas).")
        return
    h["acierto"] = h.resultado.eq("gana")
    h["beneficio"] = np.where(h.acierto, h.mejor_cuota - 1, -1.0)
    y = h.acierto.astype(float)
    br_mod = ((h.p_modelo - y) ** 2).mean()
    hp = h[h.p_pinnacle.notna()]
    br_pin = ((hp.p_pinnacle - hp.acierto.astype(float)) ** 2).mean()
    print(f"{len(h)} líneas resueltas (de {len(p)}; nulas {p.resultado.eq('nula').sum()}, sin resultado "
          f"{p.resultado.isna().sum()}). Brier modelo {br_mod:.4f} | Pinnacle {br_pin:.4f} (más bajo = mejor)")
    for col in ("nota", "mercado", "gira"):
        if col in h:
            t = h.groupby(col).agg(lineas=("acierto", "size"), acierto=("acierto", "mean"),
                                   dice_modelo=("p_modelo", "mean"), rinde=("beneficio", "mean"))
            print((t.assign(acierto=lambda t: (100 * t.acierto).round(1), dice_modelo=lambda t: (100 * t.dice_modelo).round(1),
                            rinde=lambda t: (100 * t.rinde).round(1))).to_string(), "\n")


def grupo(mercado, lado, linea):
    """Grupo de una línea: mercado + lado (en el hándicap, si es el favorito o no)."""
    if mercado == "spreads":
        return f"{mercado}|{'favorito' if linea < 0 else 'no favorito'}"
    return f"{mercado}|{lado}"


def aprender(p=None):
    """Recalcula datos/regla.json con las líneas resueltas y apunta una fila en datos/aprendizaje.csv.

    - Corrección por grupo: si un grupo acierta de forma distinta a lo que dice el modelo (encogido con PRIOR), se suma
      la diferencia a su probabilidad. Activa desde MIN_AJUSTE líneas y si es de UMBRAL o más (tope ±10 puntos).
    - Mezcla por mercado: peso del modelo frente a Pinnacle (0 a 1 de 0,25 en 0,25) que da el Brier más bajo; activa desde
      MIN_MEZCLA líneas con Pinnacle. Con 1 se usa solo el modelo (lo de siempre).
    lab.analizar aplica solo lo activo."""
    import json
    p = evaluar() if p is None else p
    h = p[p.resultado.isin(["gana", "pierde"])].copy() if len(p) else pd.DataFrame()
    regla = {"fecha": date.today().isoformat(), "grupos": {}, "mezcla": {}}
    if len(h):
        h["y"] = h.resultado.eq("gana").astype(float)
        base = h.p_modelo_bruto if "p_modelo_bruto" in h else h.p_modelo
        h["base"] = base.fillna(h.p_modelo)
        for m, x in h[h.p_pinnacle.notna()].groupby("mercado"):
            br = {w: (((w * x.base + (1 - w) * x.p_pinnacle) - x.y) ** 2).mean() for w in (0, .25, .5, .75, 1)}
            mejor = min(br, key=br.get)
            activa = len(x) >= MIN_MEZCLA and mejor < 1
            regla["mezcla"][m] = {"n": len(x), "peso_modelo": mejor if activa else 1.0, "mejor": mejor,
                                  "brier_modelo": round(br[1], 4), "brier_pinnacle": round(br[0], 4),
                                  "estado": "activa" if activa else "en espera"}
        # la corrección por grupo se mide sobre la probabilidad ya mezclada (lo que de verdad usará el Lab)
        for m, v in regla["mezcla"].items():
            if v["estado"] == "activa":
                sel = h.mercado.eq(m) & h.p_pinnacle.notna()
                h.loc[sel, "base"] = v["peso_modelo"] * h.base[sel] + (1 - v["peso_modelo"]) * h.p_pinnacle[sel]
        h["g"] = [grupo(m, l, x) for m, l, x in zip(h.mercado, h.lado, h.linea)]
        for g, x in h.groupby("g"):
            n = len(x)
            dif = (x.y.mean() - x.base.mean()) * n / (n + PRIOR)
            activa = n >= MIN_AJUSTE and abs(dif) >= UMBRAL
            regla["grupos"][g] = {"n": n, "acierto": round(x.y.mean(), 3), "modelo": round(x.base.mean(), 3),
                                  "ajuste": round(float(np.clip(dif, -0.10, 0.10)), 3) if activa else 0.0,
                                  "estado": "activa" if activa else "en espera"}
    REGLA.write_text(json.dumps(regla, indent=1, ensure_ascii=False), encoding="utf-8")
    fila = {"fecha": regla["fecha"], "resueltas": len(h)}
    if len(h):
        hp = h[h.p_pinnacle.notna()]
        bu = h[h.nota.isin(["Buena", "Muy buena"])]
        fila.update({"brier_modelo": round(((h.p_modelo - h.y) ** 2).mean(), 4),
                     "brier_pinnacle": round(((hp.p_pinnacle - hp.y) ** 2).mean(), 4),
                     "buenas": len(bu), "acierto_buenas": round(bu.y.mean(), 3) if len(bu) else np.nan,
                     "activas": sum(v["estado"] == "activa" for v in [*regla["grupos"].values(), *regla["mezcla"].values()])})
    d = pd.concat([pd.read_csv(DIARIO) if DIARIO.exists() else pd.DataFrame(), pd.DataFrame([fila])])
    d.drop_duplicates("fecha", keep="last").to_csv(DIARIO, index=False, encoding="utf-8")
    return regla


if __name__ == "__main__":
    if "ver" not in sys.argv:
        r = actualizar()
        print(f"Resultados guardados: {len(r)} partidos ({r.sets.notna().sum()} con sets de ESPN)")
    p = evaluar()
    if len(p):
        resumen(p)
    else:
        print("Aún no hay propuestas guardadas (py lab.py tras bajar cuotas).")
    r = aprender(p)
    act = [k for k, v in {**r["grupos"], **r["mezcla"]}.items() if v["estado"] == "activa"]
    print(f"Aprendizaje: {len(r['grupos'])} grupos medidos, activo: {', '.join(act) or 'nada todavía'}")
