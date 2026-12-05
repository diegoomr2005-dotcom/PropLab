"""Cálculos del Prop Lab: cruza las cuotas de jugadores con sus partidos.

analizar(datos) devuelve un DataFrame con una fila por (partido, jugador, mercado), ya con el lado
elegido (Más / Menos), aciertos, cuota justa, rival, ritmo, proyección, margen y valoración.
"""
import re
import unicodedata

import pandas as pd

REF_CASAS = ["Pinnacle", "FanDuel", "DraftKings"]  # orden de preferencia para la cuota justa
JUSTA_MODO, CONSENSO_MIN, VALOR_MIN = "ref", 2, 0.0  # "ref" = primera casa de REF_CASAS; "consenso" = media de casas
COMPONENTES = {"PTS": ["PTS"], "REB": ["REB"], "AST": ["AST"], "FG3M": ["FG3M"], "STL": ["STL"], "BLK": ["BLK"],
               "PRA": ["PTS", "REB", "AST"], "PTS+AST": ["PTS", "AST"], "PTS+REB": ["PTS", "REB"],
               "REB+AST": ["REB", "AST"]}
NOMBRE_STAT = {"PTS": "puntos", "REB": "rebotes", "AST": "asistencias", "FG3M": "triples", "STL": "robos",
               "BLK": "tapones", "PRA": "PTS+REB+AST", "PTS+AST": "PTS+AST", "PTS+REB": "PTS+REB",
               "REB+AST": "REB+AST"}


def norm(nombre):
    s = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'\-]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def _valor(df, mercado):
    return sum(df[c] for c in COMPONENTES[mercado])


def clave_partido(local, visitante, inicio_utc):
    """El mismo partido tiene un código distinto en cada fuente de cuotas: se reconoce por equipos y fecha (EE. UU.)."""
    fecha = pd.Timestamp(inicio_utc).tz_convert("America/New_York").strftime("%Y-%m-%d")
    return f"{str(local).split()[-1]}|{str(visitante).split()[-1]}|{fecha}"


def sin_repetir(props):
    """De cada partido y estadística, solo las cuotas de la descarga más reciente (aunque vengan de otra fuente)."""
    if props.empty:
        return props
    p = props.copy()
    p["_partido"] = [clave_partido(l, v, i) for l, v, i in zip(p["local"], p["visitante"], p["inicio_utc"])]
    ultima = p.groupby(["_partido", "mercado"])["descargado_utc"].transform("max")
    return p[p["descargado_utc"] == ultima].drop(columns="_partido")


def analizar(props, jpp, pj, pe, eav, rivales, indice, pj_hist=None):
    if props.empty or jpp.empty:
        return pd.DataFrame()
    props = sin_repetir(props)

    # --- tablas auxiliares ---
    id_por_nombre = {norm(n): i for n, i in zip(jpp["PLAYER_NAME"], jpp["PLAYER_ID"])}
    jug = jpp.set_index("PLAYER_ID")
    pos = dict(zip(indice["PERSON_ID"], indice["POSITION"])) if not indice.empty else {}
    abrevs = pe[["TEAM_NAME", "TEAM_ABBREVIATION"]].drop_duplicates()

    def abrev(nombre_completo):
        ult = str(nombre_completo).split()[-1]
        for n, a in zip(abrevs["TEAM_NAME"], abrevs["TEAM_ABBREVIATION"]):
            if n.split()[-1] == ult:
                return a
        return "?"

    eq_id = dict(zip(pe["TEAM_ABBREVIATION"], pe["TEAM_ID"]))
    ritmo = dict(zip(eav["TEAM_ID"], eav["PACE"]))
    ritmo_liga = eav["PACE"].mean()
    riv = rivales.set_index("TEAM_ID")
    logs = pj.sort_values("GAME_DATE", ascending=False).groupby("PLAYER_ID")
    regla = leer_regla()
    grupos = leer_grupos()
    pistas = leer_pistas()  # pistas que los datos ya han confirmado (seguimiento.py las activa solo)
    # bajas de compañeros (2026-12-04): solo para partidos que no han empezado (los lesionados de ESPN son los de hoy)
    futuro = (pd.to_datetime(props["inicio_utc"], utc=True) > pd.Timestamp.now(tz="UTC")).any()
    fuera = leer_lesionados() if futuro else set()
    bajas_eq = {}
    hist_jug = dict(tuple(pj_hist.groupby("PLAYER_ID"))) if pj_hist is not None and not pj_hist.empty else {}

    filas = []
    por_jugador = {}  # lo que no depende de la estadística se calcula una vez por jugador y partido
    for (ev, jugador, mercado), g in props.groupby(["evento_id", "jugador", "mercado"]):
        if mercado not in COMPONENTES:
            continue
        pid = id_por_nombre.get(norm(jugador))
        if pid is None or pid not in jug.index:
            continue
        info = jug.loc[pid]
        equipo = info["TEAM_ABBREVIATION"]
        local, visit = abrev(g["local"].iloc[0]), abrev(g["visitante"].iloc[0])
        if equipo not in (local, visit):
            continue
        rival = visit if equipo == local else local

        # línea de referencia: la de Pinnacle/FanDuel/DraftKings, si no la más repetida
        linea = None
        for c in REF_CASAS:
            l = g[g["casa"] == c]["linea"]
            if not l.empty:
                linea = l.mode().iloc[0]
                break
        if linea is None:
            linea = g["linea"].mode().iloc[0]
        gl = g[g["linea"] == linea]

        # cuota justa (sin margen) de la primera casa de referencia que tenga los dos lados
        justa, casa_ref = {}, None
        for c in REF_CASAS:
            r = gl[gl["casa"] == c].drop_duplicates("lado").set_index("lado")["cuota"]
            if {"Mas", "Menos"} <= set(r.index):
                pm, pn = 1 / r["Mas"], 1 / r["Menos"]
                justa = {"Mas": (pm + pn) / pm, "Menos": (pm + pn) / pn}
                casa_ref = c
                break
        if JUSTA_MODO == "consenso":
            # consenso: media de la probabilidad sin margen de todas las casas con los dos lados en esa línea
            probs = []
            for c, gc in gl.groupby("casa"):
                r = gc.drop_duplicates("lado").set_index("lado")["cuota"]
                if {"Mas", "Menos"} <= set(r.index):
                    pm, pn = 1 / r["Mas"], 1 / r["Menos"]
                    probs.append(pm / (pm + pn))
            if len(probs) >= CONSENSO_MIN:
                p = sum(probs) / len(probs)
                justa, casa_ref = {"Mas": 1 / p, "Menos": 1 / (1 - p)}, f"Consenso ({len(probs)} casas)"

        # partidos del jugador ANTERIORES a este partido (fecha de EE. UU.), para no mirar el futuro
        if pid not in logs.groups:
            continue
        fecha_us = pd.Timestamp(g["inicio_utc"].iloc[0]).tz_convert("America/New_York").strftime("%Y-%m-%d")
        es_local = equipo == local
        cj = por_jugador.get((pid, fecha_us, rival, es_local))
        if cj is None:
            lg = logs.get_group(pid)
            lg = lg[lg["GAME_DATE"] < fecha_us]
            # avisos: no jugó los últimos partidos de su equipo o le están dando menos minutos
            avisos = []
            eq_partidos = pe[(pe["TEAM_ABBREVIATION"] == equipo) & (pe["GAME_DATE"] < fecha_us)]["GAME_DATE"]
            sin_jugar = int((eq_partidos > lg["GAME_DATE"].max()).sum()) if not lg.empty else 0
            if sin_jugar:
                avisos.append(f"No jugó {'el último partido' if sin_jugar == 1 else f'los últimos {sin_jugar} partidos'}"
                              " de su equipo")
            mins = pd.to_numeric(lg["MIN"], errors="coerce").dropna().tolist()
            if len(mins) >= 6:
                m3, mt = sum(mins[:3]) / 3, sum(mins) / len(mins)
                if mt >= 10 and m3 < 0.75 * mt:
                    avisos.append(f"Minutos a la baja: {mt:.0f} → {m3:.0f} en los últimos 3")
            # historial contra este rival (esta temporada antes del partido + temporadas anteriores)
            h = lg[lg["MATCHUP"].str.endswith(rival)]
            if pid in hist_jug:
                hh = hist_jug[pid]
                h = pd.concat([h, hh[hh["MATCHUP"].str.endswith(rival)]])
            h = h.sort_values("GAME_DATE", ascending=False).head(6)
            # partidos seguidos: ¿su equipo (o el rival) jugó la noche anterior?
            ayer = (pd.Timestamp(fecha_us) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            b2b = bool(((pe["TEAM_ABBREVIATION"] == equipo) & (pe["GAME_DATE"] == ayer)).any())
            b2b_rival = bool(((pe["TEAM_ABBREVIATION"] == rival) & (pe["GAME_DATE"] == ayer)).any())
            # mismo escenario: sus partidos en casa (vs.) o fuera (@) de esta temporada, últimos 10
            sede = lg[lg["MATCHUP"].str.contains(" vs. " if es_local else " @ ", regex=False)].head(10)
            cj = (lg, " · ".join(avisos), h, b2b, b2b_rival, sede)
            por_jugador[(pid, fecha_us, rival, es_local)] = cj
        lg, aviso, h, b2b, b2b_rival, sede = cj
        # compañeros importantes (≥26 min de media) que jugaron el último partido y hoy están «Out» en ESPN
        if fuera and pd.Timestamp(g["inicio_utc"].iloc[0]) > pd.Timestamp.now(tz="UTC"):
            if (equipo, fecha_us) not in bajas_eq:
                bajas_eq[(equipo, fecha_us)] = bajas_equipo(pj, equipo, fecha_us, fuera)
            bajas = [b for b in bajas_eq[(equipo, fecha_us)] if b[0] != pid]
        else:
            bajas = []
        if bajas:
            aviso = ((aviso + " · ") if aviso else "") + "🚑 Sin " + ", ".join(
                f"{b[1]} ({b[2]:.0f} pts)" for b in bajas)
        vals = _valor(lg, mercado).tolist()  # más reciente primero
        if len(vals) < 5:
            continue
        ult10, ult15 = vals[:10], vals[:15]
        media_temp = sum(vals) / len(vals)  # media de la temporada hasta antes de este partido
        media10 = sum(ult10) / len(ult10)
        h2h = _valor(h, mercado).tolist() if not h.empty else []
        v_sede = _valor(sede, mercado).tolist() if not sede.empty else []

        # rival y ritmo
        rid = eq_id.get(rival)
        permite = sum(riv.loc[rid, f"OPP_{c}"] for c in COMPONENTES[mercado]) if rid in riv.index else None
        liga = sum(rivales[f"OPP_{c}"] for c in COMPONENTES[mercado])
        rango = int((liga < permite).sum() + 1) if permite is not None else None  # 1 = el que menos permite
        r_partido = (ritmo.get(eq_id.get(equipo), ritmo_liga) + ritmo.get(rid, ritmo_liga)) / 2 - ritmo_liga

        # proyección: media (60 % últimos 10, 40 % temporada) ajustada por rival y ritmo
        base = 0.6 * media10 + 0.4 * media_temp
        f_rival = 1 + 0.5 * ((permite / liga.mean()) - 1) if permite is not None else 1
        proy = base * f_rival * (1 + r_partido / ritmo_liga)
        # proyección por minutos (pista en espera): minutos esperados (últimos 5, más peso a los recientes)
        # × lo que produce por minuto (mitad últimos 10, mitad temporada), con el mismo ajuste de rival y ritmo
        mn = pd.to_numeric(lg["MIN"], errors="coerce").fillna(0).tolist()
        proy_min = None
        if sum(mn[:10]) > 0 and sum(mn) > 0:
            w = [5, 4, 3, 2, 1][:min(5, len(mn))]
            m_esp = sum(a * b for a, b in zip(mn, w)) / sum(w)
            rate = 0.5 * sum(ult10) / sum(mn[:10]) + 0.5 * sum(vals) / sum(mn)
            proy_min = m_esp * rate * (proy / base if base > 0 else 1)

        mejor_lado = None
        for lado in ("Mas", "Menos"):
            ok = (lambda v: v > linea) if lado == "Mas" else (lambda v: v < linea)
            a10, a15 = sum(map(ok, ult10)), sum(map(ok, ult15))
            cl = gl[gl["lado"] == lado]
            if cl.empty:
                continue
            best = cl.loc[cl["cuota"].idxmax()]
            margen = (proy - linea) if lado == "Mas" else (linea - proy)
            chk_valor = bool(justa) and best["cuota"] >= justa[lado] * (1 + VALOR_MIN) - 1e-9
            if rango is None:
                chk_rival = False
            else:
                chk_rival = rango >= 21 if lado == "Mas" else rango <= 10
            chk_ritmo = (r_partido >= 0.5) if lado == "Mas" else (r_partido <= -0.5)
            chk_proy = margen > 0
            chk_margen = margen >= max(0.5, 0.15 * linea)
            n_chk = sum([chk_valor, chk_rival, chk_ritmo, chk_proy, chk_margen])
            pct10 = a10 / len(ult10)
            if pct10 >= 0.8 and n_chk >= 4:
                nota = "MUY BUENA"
            elif pct10 >= 0.7 and n_chk >= 3:
                nota = "BUENA"
            else:
                nota = "NORMAL"
            cand = dict(
                b2b=b2b, b2b_rival=b2b_rival, sede_n=len(v_sede), sede_ok=sum(map(ok, v_sede)),
                chk_h2h=len(h2h) >= 2 and sum(map(ok, h2h)) / len(h2h) >= 0.6,
                chk_sede=len(v_sede) >= 3 and sum(map(ok, v_sede)) / len(v_sede) >= 0.6,
                chk_b2b=(b2b and lado == "Menos") or (b2b_rival and not b2b and lado == "Mas"),
                aviso=aviso, h2h_n=len(h2h), h2h_ok=sum(map(ok, h2h)),
                h2h_media=(sum(h2h) / len(h2h)) if h2h else None,
                evento_id=ev, inicio_utc=g["inicio_utc"].iloc[0], fecha_us=fecha_us,
                jugador_casa=jugador, jugador=info["PLAYER_NAME"], player_id=pid,
                posicion=pos.get(pid, ""), equipo=equipo, rival=rival, es_local=(equipo == local),
                rival_nombre=g["visitante"].iloc[0] if equipo == local else g["local"].iloc[0],
                mercado=mercado, stat=NOMBRE_STAT[mercado], lado=lado, linea=linea,
                cuota=best["cuota"], casa=best["casa"], casa_ref=casa_ref, justa=justa.get(lado),
                aciertos10=a10, n10=len(ult10), aciertos15=a15, n15=len(ult15),
                media15=sum(ult15) / len(ult15),
                barras=[ok(v) for v in reversed(ult10)],  # de más antiguo a más reciente
                rango_rival=rango, ritmo=r_partido, proy=proy, margen=margen,
                chk_valor=chk_valor, chk_rival=chk_rival, chk_ritmo=chk_ritmo, chk_proy=chk_proy,
                chk_margen=chk_margen, n_chk=n_chk, nota=nota)
            # lo aprendido de los resultados: combinaciones estadística × lado que fallan o aciertan de más
            gr = grupos.get(f"{mercado}|{lado}")
            cand["chk_hist"] = bool(gr and gr["efecto"] == "suma etiqueta")
            # NOTA POR PUNTOS (v2, 2026-12-04). Solo cuentan las señales que ayudan todas las noches: cuota mejor que
            # la justa y proyección >30 % de la línea (2 cada una), margen, sede y proyección a favor (1), partidos
            # seguidos (−1). Ritmo, historial contra el rival y lo aprendido apenas ayudaban (+1–2 puntos) y subían
            # a Muy buena propuestas flojas (noche del 03/12: 54 %). Se siguen enseñando como etiquetas.
            m30 = margen >= 0.3 * max(linea, 1)
            puntos = (2 * chk_valor + 2 * m30 + chk_margen + cand["chk_sede"] + chk_proy - cand["chk_b2b"])
            cand["m30"], cand["puntos"] = bool(m30), int(puntos)
            # pistas en espera (guardadas el 2026-12-04): solo cuentan cuando seguimiento.py las da por confirmadas
            p_pin = (1 / justa[lado]) if justa else None
            cand["p_pin"] = p_pin
            cand["proy_min"] = proy_min
            cand["bajas"] = ", ".join(b[1] for b in bajas)
            cand["pts_baja"] = round(sum(b[2] for b in bajas), 1)
            min_contra = proy_min is not None and ((proy_min <= linea) if lado == "Mas" else (proy_min >= linea))
            if "pin_fav" in pistas and p_pin is not None and p_pin >= 0.55:
                puntos += 1
            if "min_contra" in pistas and min_contra:
                puntos -= 1
            if "baja_comp" in pistas and bajas:
                puntos += 1 if (lado == "Mas" and cand["pts_baja"] >= 15) else -1 if lado == "Menos" else 0
            cand["puntos"] = int(puntos)
            cand["nota"] = "MUY BUENA" if puntos >= 5 else "BUENA" if puntos >= 4 else "NORMAL"
            if "cinco_diez" in pistas and cand["nota"] == "MUY BUENA" and a10 <= 5:
                cand["nota"] = "BUENA"
            if gr and gr["efecto"] == "baja nota":
                cand["nota"] = {"MUY BUENA": "BUENA", "BUENA": "NORMAL"}.get(cand["nota"], cand["nota"])
                cand["aviso"] = ((cand["aviso"] + " · ") if cand["aviso"] else "") +                     f"📉 {NOMBRE_STAT[mercado]} {'Más' if lado == 'Mas' else 'Menos'} acierta poco ({gr['acierto']:.0%})"
            clave = (a10, margen)
            if mejor_lado is None or clave > mejor_lado[0]:
                mejor_lado = (clave, cand)
        if mejor_lado:
            filas.append(mejor_lado[1])

    df = pd.DataFrame(filas)
    if not df.empty:
        orden = {"MUY BUENA": 0, "BUENA": 1, "NORMAL": 2}
        df["_o"] = df["nota"].map(orden)
        df = df.sort_values(["_o", "puntos", "margen"], ascending=[True, False, False]).drop(columns="_o")
    return df.reset_index(drop=True)


def movimiento(df, hist):
    """Añade cómo se ha movido la línea (o la cuota de la casa de referencia) desde la primera descarga.

    Columnas nuevas: mov_texto (o vacío), mov_favor (True si el mercado se ha movido hacia el lado elegido).
    """
    df = df.copy()
    df["mov_texto"], df["mov_favor"] = "", False
    if df.empty or hist.empty:
        return df
    h = hist.sort_values("descargado_utc")
    grupos = h.groupby(["evento_id", "jugador", "mercado"])
    textos, favor = [], []
    for _, r in df.iterrows():
        clave = (r["evento_id"], r.get("jugador_casa", r["jugador"]), r["mercado"])
        t, f = "", False
        if clave in grupos.groups:
            g = grupos.get_group(clave)
            if g["descargado_utc"].nunique() > 1:
                casa = r["casa_ref"] if isinstance(r["casa_ref"], str) else g["casa"].mode().iloc[0]
                gc = g[g["casa"] == casa]
                if not gc.empty:
                    primera = gc[gc["descargado_utc"] == gc["descargado_utc"].min()]
                    l0 = primera["linea"].mode().iloc[0]
                    if l0 != r["linea"]:
                        t = f"Línea {l0:g} → {r['linea']:g}"
                        f = (r["linea"] > l0) == (r["lado"] == "Mas")
                    else:
                        ultima = gc[gc["descargado_utc"] == gc["descargado_utc"].max()]
                        c0 = primera[(primera["lado"] == r["lado"]) & (primera["linea"] == l0)]["cuota"]
                        c1 = ultima[(ultima["lado"] == r["lado"]) & (ultima["linea"] == l0)]["cuota"]
                        if not c0.empty and not c1.empty and abs(c1.iloc[0] - c0.iloc[0]) >= 0.05:
                            t = f"{casa} {c0.iloc[0]:.2f} → {c1.iloc[0]:.2f}"
                            f = c1.iloc[0] < c0.iloc[0]  # la cuota baja = el mercado apuesta por ese lado
        textos.append(t)
        favor.append(f)
    df["mov_texto"], df["mov_favor"] = textos, favor
    return df


def historico(carpeta_datos, temporada_actual="2026-27"):
    """Junta los partidos jugador a jugador de las temporadas anteriores descargadas (datos/<temporada>/)."""
    from pathlib import Path
    partes = []
    for d in sorted(Path(carpeta_datos).iterdir()):
        f = d / "partidos_jugadores.csv"
        if d.is_dir() and d.name != temporada_actual and f.exists():
            partes.append(pd.read_csv(f, encoding="utf-8-sig",
                                      usecols=["PLAYER_ID", "GAME_DATE", "MATCHUP", "MIN", "PTS", "REB", "AST",
                                               "FG3M", "STL", "BLK"]))
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()



REGLA = None


def leer_grupos():
    """Lo aprendido por combinación estadística × lado (datos/props/regla.json → grupos). Se usa siempre."""
    import json
    from pathlib import Path
    try:
        r = json.loads((Path(__file__).parent / "datos" / "props" / "regla.json").read_text(encoding="utf-8"))
        return r.get("grupos", {})
    except Exception:
        return {}


def bajas_equipo(pj, equipo, fecha_us, fuera):
    """[(player_id, nombre, puntos de media)] de los compañeros con ≥26 min de media (3+ partidos) que jugaron el
    último partido de su equipo y que están en `fuera` (nombres normalizados) o, si `fuera` es None, que no
    jugaron esa noche (para medirlo con partidos ya jugados)."""
    t = pj[(pj["TEAM_ABBREVIATION"] == equipo) & (pd.to_numeric(pj["MIN"], errors="coerce") > 0)]
    ant = t[t["GAME_DATE"] < fecha_us]
    if ant.empty:
        return []
    m = ant.groupby("PLAYER_ID").agg(nombre=("PLAYER_NAME", "first"), m=("MIN", "mean"), n=("MIN", "size"),
                                     pts=("PTS", "mean"))
    prev = set(ant[ant["GAME_DATE"] == ant["GAME_DATE"].max()]["PLAYER_ID"])
    hoy = set(t[t["GAME_DATE"] == fecha_us]["PLAYER_ID"])
    m = m[(m["m"] >= 26) & (m["n"] >= 3) & m.index.isin(prev)]
    if fuera is None:
        m = m[~m.index.isin(hoy)]
    else:
        m = m[m["nombre"].map(norm).isin(fuera)]
    return [(p, r["nombre"], float(r["pts"])) for p, r in m.iterrows()]


def leer_lesionados(minutos=30):
    """Nombres normalizados de los jugadores «Out» hoy según ESPN (gratis, no gasta consultas de cuotas).
    Se guarda en datos/props/lesionados.json y se reutiliza durante `minutos`."""
    import json
    import time
    import urllib.request
    from pathlib import Path
    f = Path(__file__).parent / "datos" / "props" / "lesionados.json"
    try:
        if f.exists() and time.time() - f.stat().st_mtime < minutos * 60:
            return set(json.loads(f.read_text(encoding="utf-8"))["fuera"])
        req = urllib.request.Request("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries",
                                     headers={"User-Agent": "Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        fuera = sorted({norm(i["athlete"]["displayName"]) for t in d.get("injuries", [])
                        for i in t.get("injuries", []) if i.get("status") in ("Out", "Suspension")})
        f.write_text(json.dumps({"fuera": fuera}, ensure_ascii=False), encoding="utf-8")
        return set(fuera)
    except Exception:
        try:  # sin internet: lo último guardado
            return set(json.loads(f.read_text(encoding="utf-8"))["fuera"])
        except Exception:
            return set()


def leer_pistas():
    """Pistas activas (datos/props/regla.json → pistas con estado «activa»)."""
    import json
    from pathlib import Path
    try:
        r = json.loads((Path(__file__).parent / "datos" / "props" / "regla.json").read_text(encoding="utf-8"))
        return {k for k, v in r.get("pistas", {}).items() if v.get("estado") == "activa"}
    except Exception:
        return set()


def leer_regla():
    """Regla automática (datos/props/regla.json) si está activa; si no, None (regla por defecto)."""
    import json
    from pathlib import Path
    f = Path(__file__).parent / "datos" / "props" / "regla.json"
    try:
        r = json.loads(f.read_text(encoding="utf-8"))
        return r if r.get("activa") and r.get("etiquetas") else None
    except Exception:
        return None
