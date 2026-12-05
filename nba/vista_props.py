"""Pestaña Prop Lab: tarjetas de tendencias de jugadores (estilo Outlier)."""
import html
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]

CSS = """
<style>
.pl-head{background:linear-gradient(135deg,#0f2a22,#0b1714);border:1px solid #1d3a31;border-radius:18px;padding:20px 24px;margin-bottom:6px}
.pl-head h2{margin:0;color:#eafff6;font-size:30px;font-weight:800}
.pl-head p{margin:6px 0 0;color:#9fc7b8;font-size:14px}
.pl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(430px,1fr));gap:18px}
.pl-card{background:#0f1c18;border:1px solid #1e332c;border-radius:18px;padding:18px 20px;color:#e8f5ef;font-family:inherit}
.pl-card{transition:border-color .15s,transform .15s}
.pl-card:hover{border-color:#2ee59d66;transform:translateY(-2px)}
.pl-foto.f-MUY{box-shadow:0 0 0 3px #2ee59d}.pl-foto.f-BUENA{box-shadow:0 0 0 3px #1b6e50}.pl-foto.f-NORMAL{box-shadow:0 0 0 2px #2a3632}
.pl-sel{border:2px solid #2ee59d;box-shadow:0 0 0 3px #2ee59d22}
.pl-top{display:flex;align-items:center;gap:12px}
.pl-foto{width:56px;height:56px;border-radius:50%;background:#1a2c26;object-fit:cover;object-position:top;flex:none}
.pl-nom{font-size:19px;font-weight:800;line-height:1.1}
.pl-sub{color:#8fa9a0;font-size:13px;margin-top:3px}
.pl-match{font-size:14px;font-weight:700;color:#e8f5ef;margin-top:4px}
.pl-match span{color:#8fa9a0;font-weight:500}
.pl-hora{display:inline-block;margin-top:4px;background:#1b2d27;color:#f2d16b;font-weight:700;font-size:13px;border-radius:8px;padding:2px 8px}
.pl-mia{margin-top:10px;border:1px solid;border-radius:10px;padding:5px 10px;font-size:13px;font-weight:600;background:#14211d}
.pl-warn{margin-top:10px;background:#3a1414;border:1px solid #7a2a26;color:#ffb4ac;border-radius:10px;padding:5px 10px;font-size:13px;font-weight:700}
.pl-lado{margin-left:auto;text-align:right;flex:none}
.pl-pill{display:inline-block;background:#123d31;color:#38f0a8;font-weight:800;border-radius:10px;padding:4px 12px;font-size:16px}
.pl-cuota{color:#aac4ba;font-size:13px;margin-top:4px}
.pl-frase{font-weight:700;font-size:15px;margin:12px 0 10px;line-height:1.35}
.pl-chips{display:flex;flex-wrap:wrap;gap:7px}
.pl-chip{border-radius:10px;padding:4px 10px;font-size:13px;font-weight:600}
.pl-ok{background:#12392d;color:#39eea6}
.pl-no{background:#1b2723;color:#c9d6d1}
.pl-pie{display:flex;align-items:center;gap:10px;margin-top:14px}
.pl-stat{font-weight:800;color:#d8e8e1}
.pl-nota{border-radius:8px;padding:3px 10px;font-weight:800;font-size:12px;letter-spacing:.5px}
.n-MUY{background:#2ee59d;color:#05261a}.n-BUENA{background:#1b6e50;color:#d9fff0}.n-NORMAL{background:#2a3632;color:#b8c7c1}
.pl-ac{margin-left:auto;background:#12392d;color:#39eea6;font-weight:800;border-radius:10px;padding:4px 12px;font-size:16px}
.pl-barras{display:flex;gap:6px;margin-top:10px}
.pl-b{flex:1;height:8px;border-radius:5px}
.b-1{background:#2ee59d}.b-0{background:#ff5a4e}
.pl-aviso{color:#7d958c;font-size:12px;margin-top:14px}
</style>
"""


def _num(x, dec=1):
    s = f"{x:.{dec}f}"
    return s


def _tarjeta(r, marcada=False, extra=None, lesion=None):
    ini = pd.Timestamp(r["inicio_utc"]).tz_convert("Europe/Madrid")
    hoy = pd.Timestamp.now(tz="Europe/Madrid").date()
    dias = (ini.date() - hoy).days
    if dias == 0:
        dia = "hoy" if ini.hour >= 8 else "esta madrugada"
    elif dias == 1 and ini.hour < 8:
        dia = "esta noche"  # partidos de EE. UU. que en España empiezan de madrugada
    elif dias == 1:
        dia = "mañana"
    else:
        dia = f"{DIAS[ini.weekday()]} {ini:%d/%m}"
    if ini <= pd.Timestamp.now(tz="Europe/Madrid"):
        dia = "🔴 en juego · empezó"
    vs = f"{r['equipo']} vs {r['rival']}" if r["es_local"] else f"{r['equipo']} @ {r['rival']}"
    rival_txt = html.escape(str(r.get("rival_nombre") or r["rival"]))
    casa_fuera = "en casa" if r["es_local"] else "fuera"
    pos = f" · {html.escape(str(r['posicion']))}" if isinstance(r["posicion"], str) and r["posicion"] else ""
    lado = "Más" if r["lado"] == "Mas" else "Menos"
    linea = f"{r['linea']:g}"
    verbo = "superó" if r["lado"] == "Mas" else "se quedó por debajo de"
    sufijo = r["mercado"]
    frase = (f"{html.escape(r['jugador'])} {verbo} {linea} {sufijo} en {r['aciertos15']} de sus últimos "
             f"{r['n15']} juegos ({_num(r['media15'])} {sufijo}/juego).")

    chips = []
    if pd.notna(r["justa"]):
        signo = "≥" if r["chk_valor"] else "<"
        chips.append((r["chk_valor"], f"{r['casa']} {r['cuota']:.2f} {signo} {r['casa_ref']} sin margen {r['justa']:.2f}"))
    if pd.notna(r["rango_rival"]):
        chips.append((r["chk_rival"], f"{r['rival']} {int(r['rango_rival'])}º que menos permite {r['stat']}"))
    chips.append((r["chk_ritmo"], f"Ritmo {r['ritmo']:+.1f}"))
    chips.append((r["chk_proy"], f"Proyección {_num(r['proy'])}"))
    chips.append((r["chk_margen"], f"Margen {r['margen']:+.1f}"))
    mia_html = ""
    if extra:
        mia, a10, n10 = extra
        col = "#2ee59d" if n10 and a10 / n10 >= 0.7 else "#f2c14e" if n10 and a10 / n10 >= 0.5 else "#ff5a4e"
        mia_html = (f'<div class="pl-mia" style="border-color:{col};color:{col}">🎯 Con tu línea {mia:g}: '
                    f'<b>{a10} de {n10}</b> (con {r["linea"]:g}: {r["aciertos10"]} de {r["n10"]})</div>')
    n_s = int(r.get("sede_n") or 0)
    if n_s:
        chips.append((bool(r["chk_sede"]),
                      f"{'En casa' if r['es_local'] else 'Fuera'}: {int(r['sede_ok'])} de {n_s}"))
    if r.get("b2b") is True or r.get("b2b_rival") is True:
        quien = (f"{r['equipo']} y {r['rival']} juegan" if r["b2b"] and r["b2b_rival"]
                 else f"{r['equipo'] if r['b2b'] else r['rival']} juega")
        chips.append((bool(r["chk_b2b"]), f"{quien} 2 noches seguidas"))
    n_h = int(r.get("h2h_n") or 0)
    if n_h:
        ok_h = int(r["h2h_ok"])
        chips.append((n_h >= 2 and ok_h / n_h >= 0.6,
                      f"vs {r['rival']}: {ok_h} de {n_h} (media {_num(r['h2h_media'])})"))
    if isinstance(r.get("mov_texto"), str) and r["mov_texto"]:
        chips.append((bool(r["mov_favor"]), f"Movimiento: {r['mov_texto']}"))
    chips_html = "".join(
        f'<span class="pl-chip {"pl-ok" if ok else "pl-no"}">{"✓" if ok else "·"} {html.escape(t)}</span>'
        for ok, t in chips)
    barras = "".join(f'<span class="pl-b b-{int(b)}"></span>' for b in r["barras"])
    foto = f"https://cdn.nba.com/headshots/nba/latest/260x190/{int(r['player_id'])}.png"
    nota_cls = r["nota"].split()[0]
    return (
        f'<div class="pl-card' + (" pl-sel" if marcada else "") + '"><div class="pl-top">'
        f'<img class="pl-foto f-{nota_cls}" src="{foto}" alt="">'
        f'<div><div class="pl-nom">{html.escape(r["jugador"])}</div>'
        f'<div class="pl-sub">{html.escape(str(r["equipo"]))}{pos}</div>'
        f'<div class="pl-match">🆚 {rival_txt} <span>({casa_fuera})</span></div>'
        f'<div class="pl-hora">🕐 {dia} {ini:%H:%M}</div></div>'
        f'<div class="pl-lado"><div class="pl-pill">{lado} {linea}</div>'
        f'<div class="pl-cuota">{r["cuota"]:.2f} · {html.escape(r["casa"])}</div></div></div>'
        + (f'<div class="pl-warn">{"🚑 NO JUEGA" if lesion["estado"] == "fuera" else "⚠️ " + lesion["estado"].upper()}: '
           f'{html.escape(lesion["texto"][:140])}</div>' if lesion and lesion["estado"] != "probable" else "")
        + (f'<div class="pl-warn">⚠️ {html.escape(r["aviso"])}</div>'
           if isinstance(r.get("aviso"), str) and r["aviso"] else "")
        + mia_html
        + f'<div class="pl-frase">{frase}</div><div class="pl-chips">{chips_html}</div>'
        f'<div class="pl-pie"><span class="pl-stat">{sufijo}</span>'
        f'<span class="pl-nota n-{nota_cls}">{r["nota"]}</span>'
        f'<span class="pl-ac">{r["aciertos10"]}/{r["n10"]}</span></div>'
        f'<div class="pl-barras">{barras}</div></div>')


def mostrar(df, props, estado, pj=None):
    st.html(CSS)
    if not df.empty:  # solo partidos que todavía no han empezado (los de ayer ya no se pueden apostar)
        df = df[pd.to_datetime(df["inicio_utc"], utc=True) > pd.Timestamp.now(tz="UTC")]
    if df.empty:
        st.info("No hay cuotas de jugadores para los próximos partidos. Pulsa «⬇ Cuotas de jugadores» en la barra "
                "de la izquierda.")
        return
    casas = ", ".join(sorted(props["casa"].unique()))
    n_part = df["evento_id"].nunique()
    hace = ""
    if estado:
        t = datetime.strptime(estado[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        mins = int((datetime.now(timezone.utc) - t).total_seconds() // 60)
        hace = f" · actualizado hace {mins} min" if mins < 120 else f" · actualizado hace {mins // 60} h"
    st.html(f'<div class="pl-head"><h2>Tendencias de hoy</h2>'
            f'<p>{n_part} partidos · cuotas de {html.escape(casas)}{hace}</p></div>')

    n_muy = int((df["nota"] == "MUY BUENA").sum())
    n_buenas = int(df["nota"].isin(["MUY BUENA", "BUENA"]).sum())
    c1, c2 = st.columns([3, 4])
    nivel = c1.pills("Valoración", [f"Muy buenas ({n_muy})", f"Buenas+ ({n_buenas})", "Todas"],
                     default=f"Buenas+ ({n_buenas})", label_visibility="collapsed", key="pl_nivel")
    ac = c2.pills("Aciertos", ["7+ de 10", "8+ de 10", "9+ de 10", "10/10", "Todos"], default="Todos",
                  label_visibility="collapsed", key="pl_ac")
    c3, c4, c5 = st.columns([3, 2, 3])
    df = df.copy()
    df["partido"] = df.apply(lambda r: f"{r['rival']} @ {r['equipo']}" if r["es_local"]
                             else f"{r['equipo']} @ {r['rival']}", axis=1)
    partido = c3.selectbox("Partido", ["Todos los partidos"] + sorted(df["partido"].unique()),
                           label_visibility="collapsed", key="pl_partido")
    mercado = c4.selectbox("Mercado", ["Todos"] + sorted(df["mercado"].unique()), label_visibility="collapsed",
                           key="pl_mercado")
    buscar = c5.text_input("Buscar", placeholder="🔍 Buscar jugador o equipo…", label_visibility="collapsed",
                           key="pl_buscar")

    total = len(df)
    todas = df
    if nivel and nivel.startswith("Muy"):
        df = df[df["nota"] == "MUY BUENA"]
    elif nivel and nivel.startswith("Buenas"):
        df = df[df["nota"].isin(["MUY BUENA", "BUENA"])]
    minimo = {"7+ de 10": 7, "8+ de 10": 8, "9+ de 10": 9, "10/10": 10}.get(ac or "Todos", 0)
    df = df[df["aciertos10"] >= minimo]
    if partido != "Todos los partidos":
        df = df[df["partido"] == partido]
    if mercado != "Todos":
        df = df[df["mercado"] == mercado]
    elif st.toggle("Una por jugador (la mejor)", value=True, key="pl_una",
                   help="Con las combinadas, un mismo jugador puede salir hasta 7 veces. Así sale solo su mejor "
                        "propuesta; elige un mercado arriba para ver todas de ese tipo."):
        rango = df["nota"].map({"MUY BUENA": 0, "BUENA": 1}).fillna(2)
        df = (df.assign(_r=rango).sort_values(["_r", "puntos", "margen"], ascending=[True, False, False])
              .drop_duplicates(["evento_id", "jugador"]).drop(columns="_r"))
    if buscar:
        b = buscar.lower()
        df = df[df["jugador"].str.lower().str.contains(b) | df["equipo"].str.lower().str.contains(b)
                | df["rival"].str.lower().str.contains(b)]
    orden = st.segmented_control("Ordenar", ["Valoración", "Hora", "Aciertos", "Cuota", "Margen"],
                                 default="Valoración", key="pl_orden", label_visibility="collapsed")
    if orden == "Hora":
        df = df.sort_values(["inicio_utc", "jugador"])
    elif orden == "Aciertos":
        df = df.sort_values(["aciertos10", "aciertos15"], ascending=False)
    elif orden == "Cuota":
        df = df.sort_values("cuota", ascending=False)
    elif orden == "Margen":
        df = df.sort_values("margen", ascending=False)
    # parte de lesiones (ESPN): quien no juega hoy se oculta salvo que se pida verlo
    import lesiones as _les
    from props_lab import norm as _norm
    partes = _les.lesiones()
    df = df.copy()
    df["_lesion"] = [partes.get(_norm(j)) for j in df["jugador"]]
    fuera = df["_lesion"].map(lambda x: bool(x) and x["estado"] == "fuera")
    if fuera.any() and not st.toggle(f"Mostrar los que no juegan ({int(fuera.sum())})", False, key="pl_fuera"):
        df = df[~fuera]
    st.caption(f"{len(df)} de {total} · ordenadas por {(orden or 'Valoración').lower()} · 🚑 parte de lesiones actualizado")

    marcadas = st.session_state.setdefault("pl_marcadas", [])
    _mi_apuesta(todas, marcadas)

    if df.empty:
        st.info("Ninguna propuesta con estos filtros.")
        return
    logs = dict(tuple(pj.groupby("PLAYER_ID"))) if pj is not None and not pj.empty else None
    filas = list(df.head(120).iterrows())
    for i in range(0, len(filas), 2):
        cols = st.columns(2, gap="medium")
        for col, (_, r) in zip(cols, filas[i:i + 2]):
            k = _clave(r)
            sk = f"pl_chk_{k}"
            st.session_state[sk] = k in marcadas
            with col:
                a, b = st.columns([3, 2])
                a.checkbox("Añadir a mi apuesta", key=sk, on_change=_alternar, args=(k,))
                lg = logs.get(r["player_id"]) if logs is not None else None
                if logs is not None:
                    with b.popover("📊 Ficha · otra línea", use_container_width=True):
                        _ficha(r, lg, k)
                mia = _linea_mia(r)
                extra = None
                if mia != float(r["linea"]):
                    a10, n10 = _aciertos(r, lg, mia)
                    extra = (mia, a10, n10)
                st.html(_tarjeta(r, k in marcadas, extra, r.get("_lesion")))
    st.html('<div class="pl-aviso">Son datos y cálculos, no recomendaciones. «Muy buena» solo quiere decir que '
            'casi todos los indicadores van en la misma dirección; los partidos pasados no garantizan el siguiente.</div>')


def _clave(r):
    return f"{r['evento_id']}|{r['jugador']}|{r['mercado']}"


def _linea_mia(r):
    """Línea que el usuario ha puesto para esta tarjeta (la de su casa) o la del Prop Lab."""
    v = st.session_state.get(f"pl_lin_{_clave(r)}")
    return float(v) if v else float(r["linea"])


def _aciertos(r, lg, linea):
    """Aciertos en los últimos 10 partidos con otra línea."""
    if lg is None or lg.empty:
        return 0, 0
    lg = lg[lg["GAME_DATE"] < r["fecha_us"]].sort_values("GAME_DATE", ascending=False).head(10)
    vals = sum(lg[c] for c in COMP_F.get(r["mercado"], ["PTS"])).tolist()
    ok = (lambda v: v > linea) if r["lado"] == "Mas" else (lambda v: v < linea)
    return sum(map(ok, vals)), len(vals)


def _con_mis_lineas(s):
    s = s.copy()
    s["linea"] = [_linea_mia(r) for _, r in s.iterrows()]
    return s


def _alternar(k):
    m = st.session_state.setdefault("pl_marcadas", [])
    if k in m:
        m.remove(k)
    else:
        m.append(k)


def _texto_sel(r):
    return f"{r['jugador']} {'Más' if r['lado'] == 'Mas' else 'Menos'} {r['linea']:g} {r['mercado']}"


def _mi_apuesta(df, marcadas):
    """Panel con las propuestas marcadas; «Terminar» pregunta importe y cuota final y la apunta."""
    claves = df.apply(_clave, axis=1)
    s = _con_mis_lineas(df[claves.isin(marcadas)])
    if s.empty:
        st.caption("☑️ Marca las propuestas que vayas a jugar con la casilla «Añadir a mi apuesta» de cada tarjeta.")
        return
    cuota = float(s["cuota"].prod())
    prob = float((1 / s["justa"]).prod()) if s["justa"].notna().all() else None
    with st.container(border=True):
        tipo = "Simple" if len(s) == 1 else f"Combinada de {len(s)}"
        st.markdown(f"**🧾 Mi apuesta · {tipo}**")
        for _, r in s.iterrows():
            ini = pd.Timestamp(r["inicio_utc"]).tz_convert("Europe/Madrid")
            st.markdown(f"- {_texto_sel(r)} · 🆚 {r['rival']} · 🕐 {ini:%H:%M} · {r['cuota']:.2f} ({r['casa']})")
        c1, c2, _ = st.columns(3)
        c1.metric("Cuota estimada", f"{cuota:.2f}")
        if prob:
            c2.metric("Cuota justa", f"{1 / prob:.2f}")
        if len(s) > 1 and s["evento_id"].duplicated().any():
            st.caption("⚠️ Hay selecciones del mismo partido: están relacionadas y la probabilidad real puede ser "
                       "distinta (muchas casas tampoco las dejan combinar).")
        b1, b2, _ = st.columns([2, 2, 4])
        if b1.button("✅ Terminar", type="primary"):
            _dialogo_terminar(s, prob)
        if b2.button("Vaciar"):
            marcadas.clear()
            st.rerun()


@st.dialog("Apuntar mi apuesta")
def _dialogo_terminar(s, prob):
    import vista_apuestas
    st.write("Selecciones: " + " · ".join(_texto_sel(r) for _, r in s.iterrows()))
    imp = st.number_input("¿Cuánto apuestas? (€)", min_value=0.0, step=1.0, format="%.2f")
    cuota = st.number_input("¿Cuál es la cuota final en tu móvil?", min_value=0.0, step=0.01, format="%.2f")
    if imp > 0 and cuota > 1:
        st.caption(f"Si ganas: +{imp * (cuota - 1):.2f} € (cobrarías {imp * cuota:.2f} €). Si pierdes: −{imp:.2f} €.")
        if prob:
            st.caption(f"Cuota justa estimada {1 / prob:.2f}: tu cuota está "
                       f"{'por encima' if cuota * prob >= 1 else 'por debajo'}.")
    if st.button("Guardar en Mis apuestas", type="primary", disabled=not (imp > 0 and cuota > 1)):
        tipo = "Simple" if len(s) == 1 else f"Combinada de {len(s)} props"
        desc = f"{tipo}: {_texto_sel(s.iloc[0])}" if len(s) == 1 else tipo
        import json
        sels = [{"player_id": int(r["player_id"]), "jugador": r["jugador"], "fecha_us": r["fecha_us"],
                 "equipo": r["equipo"], "rival": r["rival"], "inicio_utc": r["inicio_utc"],
                 "mercado": r["mercado"], "lado": r["lado"], "linea": float(r["linea"])} for _, r in s.iterrows()]
        vista_apuestas.anadir(desc, imp, cuota, " | ".join(_texto_sel(r) for _, r in s.iterrows()),
                              selecciones=json.dumps(sels, ensure_ascii=False))
        st.session_state["pl_marcadas"] = []
        st.toast("Apuesta guardada en Mis apuestas como pendiente")
        st.rerun()


COMP_F = {"PTS": ["PTS"], "REB": ["REB"], "AST": ["AST"], "FG3M": ["FG3M"], "STL": ["STL"], "BLK": ["BLK"],
          "PRA": ["PTS", "REB", "AST"], "PTS+AST": ["PTS", "AST"], "PTS+REB": ["PTS", "REB"], "REB+AST": ["REB", "AST"]}


def _ficha(r, lg, k=None):
    """Ficha rápida: aciertos en L5/L10/L20/contra el rival/temporada, y barras de sus partidos respecto a la línea."""
    if lg is None or lg.empty:
        st.caption("Sin partidos esta temporada.")
        return
    todo = lg[lg["GAME_DATE"] < r["fecha_us"]].sort_values("GAME_DATE", ascending=False)
    if todo.empty:
        st.caption("Sin partidos anteriores.")
        return
    comp = COMP_F.get(r["mercado"], ["PTS"])
    mas = r["lado"] == "Mas"
    linea = float(r["linea"])
    if k is not None:
        linea = float(st.number_input("🎯 Línea en tu casa (cámbiala para probar)", value=float(r["linea"]),
                                      step=1.0, format="%.1f", key=f"pl_lin_{k}"))
    # resumen de aciertos por tramos (como L5 / L10 / L20 / H2H / temporada)
    v_todo = sum(todo[c] for c in comp)
    cumple = (v_todo > linea) if mas else (v_todo < linea)
    rival = str(r.get("rival", ""))
    h2h = todo["MATCHUP"].astype(str).str.split().str[-1] == rival
    tramos = [("L5", cumple.head(5)), ("L10", cumple.head(10)), ("L20", cumple.head(20)),
              (f"vs {rival}", cumple[h2h]), ("Temporada", cumple)]

    def _pct(serie):
        if serie.empty:
            return '<b style="color:#6b7370">–</b><span>sin partidos</span>'
        p = serie.mean()
        color = "#2ee59d" if p >= 0.6 else "#f2d16b" if p >= 0.5 else "#ff5a4e"
        return f'<b style="color:{color}">{p:.0%}</b><span>{int(serie.sum())} de {len(serie)}</span>'
    celdas = "".join(f'<div class="fx-t"><i>{n}</i>{_pct(s)}</div>' for n, s in tramos)
    st.html(f"""<style>
.fx-ts{{display:flex;gap:6px;flex-wrap:wrap;margin:2px 0 8px}}
.fx-t{{flex:1;min-width:74px;background:#141a18;border:1px solid #2a3632;border-radius:10px;padding:6px 8px;
display:flex;flex-direction:column}}
.fx-t i{{font-style:normal;font-size:11px;color:#8fa9a0}}
.fx-t b{{font-size:19px;line-height:1.2}}
.fx-t span{{font-size:11px;color:#8fa9a0}}
.fx-med{{font-size:12px;color:#c9d6d1;margin-bottom:6px}}
</style>
<div class="fx-ts">{celdas}</div>
<div class="fx-med">{r["jugador"]} · {r["mercado"]} {"Más" if mas else "Menos"} de {linea:g} ·
media en la temporada <b>{v_todo.mean():.1f}</b> · mediana <b>{v_todo.median():g}</b> · últimos 5: <b>{v_todo.head(5).mean():.1f}</b></div>""")
    ver = st.segmented_control("Partidos", ["10", "20", "Temporada"], default="10",
                               key=f"pl_ver_{k if k is not None else r['jugador']}") or "10"
    n = len(todo) if ver == "Temporada" else int(ver)
    lg = todo.head(n).iloc[::-1]
    vals = sum(lg[c] for c in comp).tolist()
    st.markdown(f"**{r['jugador']}** · {r['equipo']} · últimos {len(lg)} partidos")
    if k is not None:
        a10 = sum(1 for v in vals if (v > linea if mas else v < linea))
        st.caption(f"Con {linea:g}: **{a10} de {len(vals)}** en estos partidos · con la del Prop Lab "
                   f"({r['linea']:g}): {sum(1 for v in vals if (v > r['linea'] if mas else v < r['linea']))}"
                   f" de {len(vals)}. Si marcas la tarjeta, la apuesta se guarda con tu línea.")
    tope = max(max(vals), linea) or 1
    cols, pies = [], []
    for (_, g), v in zip(lg.iterrows(), vals):
        ok = v > linea if mas else v < linea
        h = max(v / tope * 82, 2)
        riv = str(g["MATCHUP"]).split()[-1]
        donde = "vs" if " vs. " in str(g["MATCHUP"]) else "@"
        mins = int(float(g["MIN"])) if pd.notna(g["MIN"]) else 0
        cols.append(f'<div class="fx-c"><div class="fx-v">{v:g}</div>'
                    f'<div class="fx-b" style="height:{h:.0f}%;background:{"#2ee59d" if ok else "#ff5a4e"}"></div></div>')
        pies.append(f'<div class="fx-p">{donde} {riv}<br><span>{mins} min</span></div>')
    linea_pct = linea / tope * 82
    st.html(f"""<style>
.fx{{position:relative;display:flex;gap:6px;align-items:flex-end;height:130px;border-bottom:1px solid #2a3632}}
.fx-c{{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%}}
.fx-b{{width:100%;border-radius:5px 5px 0 0}}
.fx-v{{font-size:12px;font-weight:800;color:#e8f5ef;margin-bottom:2px}}
.fx-line{{position:absolute;left:0;right:0;border-top:2px dashed #f2d16b;z-index:2}}
.fx-pies{{display:flex;gap:6px}}
.fx-p{{flex:1;text-align:center;font-size:10px;color:#8fa9a0;margin-top:4px;line-height:1.3}}
.fx-p span{{color:#6b7370}}
.fx-cap{{font-size:12px;color:#c9d6d1;margin-top:8px}}
</style>
<div class="fx">{"".join(cols)}<div class="fx-line" style="bottom:{linea_pct:.0f}%"></div></div>
<div class="fx-pies">{"".join(pies)}</div>
<div class="fx-cap">Raya amarilla: línea {linea:g} {r["mercado"]} · verde = cumplió «{"Más" if mas else "Menos"}» ·
debajo, rival y minutos jugados (de más antiguo a más reciente)</div>""")
    tabla = pd.DataFrame({
        "Día": pd.to_datetime(lg["GAME_DATE"]).dt.strftime("%d/%m"), "Partido": lg["MATCHUP"], "V/D": lg["WL"],
        "MIN": lg["MIN"], "PTS": lg["PTS"], "REB": lg["REB"], "AST": lg["AST"], "3PM": lg["FG3M"]}).iloc[::-1]
    st.dataframe(tabla, hide_index=True, use_container_width=True, height=250)
