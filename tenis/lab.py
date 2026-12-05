"""Prop Lab de tenis: probabilidades del modelo frente a Pinnacle en cada mercado.

Para cada partido:
  p (gana el local) = cuota de Pinnacle del ganador sin margen (si no hay Pinnacle, media de las casas)
  superficie = la del torneo según el histórico (por la ciudad); si no se sabe, pista dura (se avisa)
  modelo = Markov con forma del día (datos/forma.json) -> distribución de juegos, hándicap, sets y juegos de cada uno
Para cada línea principal (la más igualada de Pinnacle): prob. del modelo, prob. de Pinnacle sin margen, mejor cuota
y valor esperado = prob. modelo × mejor cuota − 1. Son datos, no recomendaciones.
py lab.py   -> usa la última descarga de cuotas
"""
import json
import re
import unicodedata
from functools import lru_cache

import numpy as np
import pandas as pd

import cuotas
import modelo
from historico import AQUI, HIST

FORMA = AQUI / "datos" / "forma.json"
SUPERFICIES = AQUI / "datos" / "superficies.json"
GIRA_MODELO = {"ATP": "ATP", "WTA": "WTA", "Challenger": "ATP"}  # Challenger con el modelo ATP (sin probar aún)


def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c)).lower()


def mapa_superficies():
    """Ciudad -> superficie: la del histórico ATP/WTA y, debajo, la de Challenger y WTA 125 (superficies.py)."""
    extra = AQUI / "datos" / "superficies_extra.json"
    extra = json.loads(extra.read_text(encoding="utf-8")) if extra.exists() else {}
    return {**extra, **_mapa_historico()}


def _mapa_historico():
    if SUPERFICIES.exists():
        return json.loads(SUPERFICIES.read_text(encoding="utf-8"))
    m = {}
    for f in sorted(HIST.glob("*.xlsx")):
        d = pd.read_excel(f, usecols=["Location", "Surface"])
        for loc, sup in zip(d.Location, d.Surface):
            m[sin_tildes(loc)] = "Hard" if sup == "Carpet" else sup
    SUPERFICIES.write_text(json.dumps(m, indent=0, ensure_ascii=False), encoding="utf-8")
    return m


def ciudad(torneo, mapa):
    """Ciudad del torneo según la lista de superficies (la más larga que aparece en el nombre) o None."""
    t = sin_tildes(torneo)
    for loc in sorted(mapa, key=len, reverse=True):
        if re.search(rf"\b{re.escape(loc)}\b", t):
            return loc
    return None


def superficie(torneo, mapa):
    loc = ciudad(torneo, mapa)
    if loc:
        return mapa[loc], True
    t = sin_tildes(torneo)
    if "clay" in t or "tierra" in t:
        return "Clay", True
    return "Hard", False


def competicion(torneo, gira, mapa):
    """Nombre único de la competición: el mismo torneo llega con varios nombres («WTA Angers», «WTA 125K Angers,
    France Women Singles»...). Se junta por gira + ciudad: «WTA Angers», «Challenger Temuco»."""
    loc = ciudad(torneo, mapa)
    if not loc:
        return str(torneo).replace(" Men Singles", "").replace(" Women Singles", "").split(",")[0].strip()
    return f"{gira} {loc.title()}"


def mejor_de(torneo, gira):
    t = sin_tildes(torneo)
    grande = any(x in t for x in ("australian open", "roland garros", "french open", "wimbledon", "us open"))
    return 5 if grande and gira == "ATP" and "qualif" not in t else 3


@lru_cache(maxsize=None)
def distribucion(p_local, gira, sup, bo):
    f = json.loads(FORMA.read_text(encoding="utf-8"))[f"{gira}|{bo}"]
    nivel, sigma = f["base"][sup], f["sigma"]
    d = modelo.ajustar_forma(p_local, nivel, sigma, bo)
    return modelo.resumen(modelo.partido_forma(nivel, d, sigma, bo))


def sin_margen(a, b):
    ia, ib = 1 / a, 1 / b
    return ia / (ia + ib)


def prob_modelo(r, mercado, lado, linea, jugador, local):
    """Prob. de que gane la apuesta (las líneas enteras: empate devuelve el dinero -> prob. condicionada)."""
    if mercado == "totals":
        dist, sentido = r["total"], 1 if lado == "Más" else -1
    elif mercado == "total_sets":
        dist, sentido = r["sets"], 1 if lado == "Más" else -1
    elif mercado == "player_games_won":
        dist = r["juegos_a"] if jugador == local else r["juegos_b"]
        sentido = 1 if lado == "Más" else -1
    elif mercado == "spreads":
        # hándicap: el lado (jugador) gana si sus juegos + línea > los del rival
        h = r["handicap"] if lado == local else {-k: v for k, v in r["handicap"].items()}
        gana = sum(v for k, v in h.items() if k + linea > 0)
        empate = sum(v for k, v in h.items() if k + linea == 0)
        return gana / (1 - empate) if empate < 1 else np.nan
    elif mercado == "h2h":
        return r["gana_a"] if lado == local else 1 - r["gana_a"]
    else:
        return np.nan
    gana = sum(v for k, v in dist.items() if (k - linea) * sentido > 0)
    empate = sum(v for k, v in dist.items() if k == linea)
    return gana / (1 - empate) if empate < 1 else np.nan


def clave_partido(local, visitante, inicio):
    """El mismo partido llega a veces con dos códigos de PropLine: se reconoce por los dos apellidos y el día."""
    ap = sorted(sin_tildes(n).replace("-", " ").split()[-1] for n in (local, visitante))
    return f"{str(inicio)[:10]}|{ap[0]}|{ap[1]}"


def analizar(c):
    mapa = mapa_superficies()
    filas = []
    c = c.copy()
    c["jugador"] = c["jugador"].fillna("")
    c["clave"] = [clave_partido(a, b, i) for a, b, i in zip(c.local, c.visitante, c.inicio)]
    # nombres del primer código que aparece (los otros pueden ir al revés local/visitante)
    primero = c.drop_duplicates("clave").set_index("clave")[["local", "visitante"]]
    c["local"] = c.clave.map(primero.local)
    c["visitante"] = c.clave.map(primero.visitante)
    c = c.drop_duplicates(["clave", "casa", "mercado", "jugador", "lado", "linea"])
    for pid, g in c.groupby("clave"):
        x = g.iloc[0]
        gira = GIRA_MODELO.get(x.gira)
        if gira is None:
            continue
        h = g[g.mercado.eq("h2h")]
        pin = h[h.casa.eq("pinnacle")]
        fuente = pin if len(pin) >= 2 else h
        cl = fuente[fuente.lado.eq(x.local)].cuota.mean()
        cv = fuente[fuente.lado.eq(x.visitante)].cuota.mean()
        if not (cl > 1 and cv > 1):
            continue
        p_local = round(sin_margen(cl, cv), 3)
        sup, seguro = superficie(x.torneo, mapa)
        bo = mejor_de(x.torneo, gira)
        r = distribucion(p_local, gira, sup, bo)
        for (mercado, jugador), gm in g[g.mercado.ne("h2h")].groupby(["mercado", "jugador"]):
            gp = gm[gm.casa.eq("pinnacle")]
            # línea principal = la de Pinnacle con las dos cuotas más igualadas (si no hay Pinnacle, la de más casas)
            pares = []
            for (linea_), gl in (gp if len(gp) else gm).groupby(gm.linea.abs() if mercado == "spreads" else "linea"):
                lados = gl.groupby("lado").cuota.mean()
                if len(lados) == 2:
                    pares.append((abs(lados.iloc[0] - lados.iloc[1]), linea_))
            if not pares:
                continue
            linea_p = min(pares)[1]
            for lado in gm.lado.unique():
                if mercado == "spreads":
                    sel = gm[gm.lado.eq(lado) & gm.linea.abs().eq(linea_p)]
                else:
                    sel = gm[gm.lado.eq(lado) & gm.linea.eq(linea_p)]
                if sel.empty:
                    continue
                linea = sel.linea.iloc[0]
                otro = gm[gm.lado.ne(lado) & (gm.linea.abs().eq(abs(linea)) if mercado == "spreads" else gm.linea.eq(linea))]
                pin_a = sel[sel.casa.eq("pinnacle")].cuota
                pin_b = otro[otro.casa.eq("pinnacle")].cuota
                p_pin = sin_margen(pin_a.iloc[0], pin_b.iloc[0]) if len(pin_a) and len(pin_b) else np.nan
                mejor = sel.loc[sel.cuota.idxmax()]
                p_mod = prob_modelo(r, mercado, lado, linea, jugador, x.local)
                filas.append({
                    "clave": pid, "local": x.local, "visitante": x.visitante,
                    "inicio": x.inicio, "gira": x.gira, "torneo": x.torneo, "partido": f"{x.local} - {x.visitante}",
                    "superficie": {"Hard": "Dura", "Clay": "Tierra", "Grass": "Hierba"}[sup] + ("" if seguro else " (?)"), "mejor_de": bo, "p_local": p_local,
                    "mercado": mercado, "jugador": jugador, "lado": lado, "linea": linea,
                    "p_modelo": round(p_mod, 3), "p_pinnacle": round(p_pin, 3) if p_pin == p_pin else np.nan,
                    "mejor_cuota": mejor.cuota, "casa": mejor.casa,
                    "valor": round(p_mod * mejor.cuota - 1, 3), "casas": sel.casa.nunique(),
                })
    return pd.DataFrame(filas)


# Nota provisional (2026-12-04, sin datos todavía): el modelo tiene que ver bastante más que Pinnacle y la mejor
# cuota tiene que pagar por encima de lo que dice el modelo. Se revisará con el seguimiento (mín. ~100 por grupo).
NOTA = {"Muy buena": (0.07, 0.06), "Buena": (0.04, 0.03)}  # (modelo − Pinnacle, valor esperado)


def nota(p_mod, p_pin, valor):
    if p_pin != p_pin:  # sin Pinnacle no se puntúa
        return "Normal"
    for n, (dif, val) in NOTA.items():
        if p_mod - p_pin >= dif and valor >= val:
            return n
    return "Normal"


def leer_regla():
    f = AQUI / "datos" / "regla.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"grupos": {}, "mezcla": {}}


def aprendido(a, regla=None):
    """Aplica lo que el seguimiento ha aprendido (solo lo «activa»): mezcla con Pinnacle y corrección por grupo."""
    import seguimiento
    regla = regla or leer_regla()
    a = a.copy()
    a["p_modelo_bruto"] = a.p_modelo
    p = a.p_modelo.copy()
    for m, v in regla.get("mezcla", {}).items():
        if v.get("estado") == "activa":
            s = a.mercado.eq(m) & a.p_pinnacle.notna()
            p[s] = v["peso_modelo"] * p[s] + (1 - v["peso_modelo"]) * a.p_pinnacle[s]
    g = [seguimiento.grupo(m, l, x) for m, l, x in zip(a.mercado, a.lado, a.linea)]
    p = p + [regla.get("grupos", {}).get(k, {}).get("ajuste", 0.0) for k in g]
    a["p_modelo"] = p.clip(0.01, 0.99).round(3)
    a["valor"] = (a.p_modelo * a.mejor_cuota - 1).round(3)
    return a


def con_nota(a):
    a = aprendido(a)
    a["nota"] = [nota(m, p, v) for m, p, v in zip(a.p_modelo, a.p_pinnacle, a.valor)]
    return a


def analizar_y_guardar(c=None, f=None):
    """Analiza la última descarga (o la que se pase) y la guarda en datos/propuestas para el seguimiento."""
    if c is None:
        c, f = cuotas.ultima()
    if f is None or c.empty:
        return pd.DataFrame()
    a = con_nota(analizar(c))
    sal = AQUI / "datos" / "propuestas"
    sal.mkdir(parents=True, exist_ok=True)
    if len(a):
        a.assign(descarga=f.stem).to_csv(sal / f.name, index=False, encoding="utf-8")
    return a


NOMBRES = {"totals": "Juegos totales", "spreads": "Hándicap de juegos", "player_games_won": "Juegos de",
           "total_sets": "Número de sets"}

if __name__ == "__main__":
    c, f = cuotas.ultima()
    a = analizar_y_guardar(c, f)
    print(f"Cuotas de {f.name}: {len(a)} líneas en {a.partido.nunique()} partidos")
    a["dif"] = a.p_modelo - a.p_pinnacle
    print("Modelo − Pinnacle (puntos):", (100 * a.dif).describe().round(1).to_dict())
    pd.set_option("display.width", 220)
    print(a.sort_values("valor", ascending=False).head(15)[
        ["partido", "superficie", "mercado", "jugador", "lado", "linea", "p_modelo", "p_pinnacle", "mejor_cuota", "casa", "valor"]])
