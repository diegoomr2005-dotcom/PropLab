"""Pestaña «Seguimiento»: ¿aciertan las propuestas del Prop Lab? Con gráficos sencillos."""
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

VERDE, AMBAR, ROJO, GRIS = "#2ee59d", "#f2c14e", "#ff5a4e", "#8a9a94"
ORDEN = ["MUY BUENA", "BUENA", "NORMAL"]
NOMBRE = {"MUY BUENA": "Muy buenas", "BUENA": "Buenas", "NORMAL": "Normales"}
ETIQUETAS = {"chk_valor": "Cuota ≥ cuota justa", "chk_rival": "Rival favorable", "chk_ritmo": "Ritmo favorable",
             "chk_proy": "Proyección a favor", "chk_margen": "Margen amplio", "chk_h2h": "Historial contra el rival",
             "chk_sede": "En casa / fuera", "chk_b2b": "Partidos seguidos",
             "chk_hist": "Su estadística acierta más (aprendido)", "m30": "Proyección >30 % de la línea"}

CSS = """
<style>
.sg-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:6px 0 14px}
.sg-k{background:#0f1c18;border:1px solid #1e332c;border-radius:16px;padding:16px 18px;color:#e8f5ef}
.sg-t{font-size:13px;color:#8fa9a0;font-weight:700;text-transform:uppercase;letter-spacing:.5px}
.sg-big{font-size:30px;font-weight:800;margin:6px 0 2px}
.sg-frase{font-size:14px;color:#c9d6d1}
.sg-bar{position:relative;height:12px;background:#1b2723;border-radius:7px;margin:12px 0 6px;overflow:visible}
.sg-fill{height:100%;border-radius:7px}
.sg-mark{position:absolute;top:-4px;width:2px;height:20px;background:#e8f5ef}
.sg-mini{font-size:12px;color:#8fa9a0}
.sg-eur{font-weight:800}
.sg-nota{background:#14241f;border-left:4px solid #2ee59d;border-radius:8px;padding:10px 14px;color:#c9d6d1;font-size:14px;margin:4px 0 12px}
</style>
"""


def _eur(x, signo=True):
    s = f"{abs(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if not signo:
        return f"{'−' if x < 0 else ''}{s} €"
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{s} €"


def _color(pct, necesario):
    return VERDE if pct >= necesario + 0.02 else AMBAR if pct >= necesario - 0.02 else ROJO


def _layout(fig, alto=320, titulo=None):
    fig.update_layout(height=alto, margin=dict(l=10, r=10, t=40 if titulo else 10, b=10), title=titulo,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#e8f5ef"),
                      legend=dict(orientation="h", y=-0.15))
    fig.update_xaxes(gridcolor="#1e332c")
    fig.update_yaxes(gridcolor="#1e332c")
    return fig


def _kpis(c):
    cajas = []
    for nota in ORDEN:
        g = c[c["nota"] == nota]
        if g.empty:
            continue
        n, a = len(g), int((g["resultado"] == "acierto").sum())
        pct = a / n
        necesario = 1 / g["cuota"].mean()  # % que hace falta acertar para no perder con esas cuotas
        gan = g["ganancia"].sum()
        de10 = round(pct * 10)
        col = _color(pct, necesario)
        cajas.append(
            f'<div class="sg-k"><div class="sg-t">{NOMBRE[nota]} · {n} comprobadas</div>'
            f'<div class="sg-big" style="color:{col}">{pct:.0%}</div>'
            f'<div class="sg-frase">Aciertan <b>{de10} de cada 10</b></div>'
            f'<div class="sg-bar"><div class="sg-fill" style="width:{pct * 100:.0f}%;background:{col}"></div>'
            f'<div class="sg-mark" style="left:{necesario * 100:.0f}%"></div></div>'
            f'<div class="sg-mini">La raya blanca ({necesario:.0%}) es lo que hace falta acertar para no perder con '
            f'esas cuotas</div>'
            f'<div class="sg-frase" style="margin-top:8px">Con 1 € a cada una: '
            f'<span class="sg-eur" style="color:{VERDE if gan >= 0 else ROJO}">{_eur(gan)}</span>'
            f' · rentabilidad <b style="color:{VERDE if gan >= 0 else ROJO}">{gan / n:+.0%}</b></div>'
            f'<div class="sg-mini" style="margin-top:6px">Ejemplo: apostando 1 € a cada una habrías puesto '
            f'{n} € y ahora tendrías {_eur(n + gan, False)}.</div></div>')
    st.html(CSS + '<div class="sg-kpis">' + "".join(cajas) + "</div>")


def _por_dia(c):
    sel = st.pills("Valoración", [NOMBRE[n] for n in ORDEN], selection_mode="multi",
                   default=["Muy buenas", "Buenas"], key="sg_dia")
    inv = {v: k for k, v in NOMBRE.items()}
    d = c[c["nota"].isin([inv[s] for s in (sel or [])])]
    if d.empty:
        return
    t = d.groupby("fecha_us")["resultado"].value_counts().unstack(fill_value=0).reindex(columns=["acierto", "fallo"],
                                                                                         fill_value=0)
    dias = pd.to_datetime(t.index).strftime("%d/%m")
    fig = go.Figure([
        go.Bar(x=dias, y=t["acierto"], name="Aciertos", marker_color=VERDE, text=t["acierto"], textposition="inside"),
        go.Bar(x=dias, y=t["fallo"], name="Fallos", marker_color=ROJO, text=t["fallo"], textposition="inside")])
    fig.update_layout(barmode="stack")
    fig.update_xaxes(type="category")
    st.plotly_chart(_layout(fig, 300, "Día a día: aciertos y fallos"), use_container_width=True)


def _etiquetas(c):
    filas = []
    for col, nombre in ETIQUETAS.items():
        if col not in c.columns:
            continue
        v = c[col].map(lambda x: str(x).lower() == "true")
        si, no = c[v], c[~v]
        if len(si) < 5 or len(no) < 5:
            continue
        a, b = (si["resultado"] == "acierto").mean(), (no["resultado"] == "acierto").mean()
        filas.append((nombre, (a - b) * 100, a, b, len(si)))
    if not filas:
        return
    t = pd.DataFrame(filas, columns=["Etiqueta", "dif", "con", "sin", "n"]).sort_values("dif")
    fig = go.Figure(go.Bar(
        x=t["dif"], y=t["Etiqueta"], orientation="h",
        marker_color=[VERDE if x > 2 else ROJO if x < -2 else GRIS for x in t["dif"]],
        text=[f"con ✓ {a:.0%} · sin ✓ {b:.0%}" for a, b in zip(t["con"], t["sin"])], textposition="auto",
        hovertemplate="%{y}: %{x:+.1f} puntos<extra></extra>"))
    fig.add_vline(x=0, line_color="#e8f5ef", line_width=1)
    fig.update_xaxes(title="Puntos de acierto que suma la etiqueta")
    st.plotly_chart(_layout(fig, 60 + 42 * len(t), "¿Qué etiquetas ayudan? (verde = acierta más cuando la lleva)"),
                    use_container_width=True)
    mejor = t.iloc[-1]
    st.html(CSS + f'<div class="sg-nota">💡 La que más ayuda ahora mismo: <b>{html.escape(mejor["Etiqueta"])}</b>. '
            f'Cuando la lleva, acierta el {mejor["con"]:.0%}; cuando no, el {mejor["sin"]:.0%}.</div>')


def _barras_simple(c, col, titulo, mapa=None):
    g = c.groupby(col, observed=True)["resultado"].agg(lambda s: (s == "acierto").mean()).reset_index()
    n = c.groupby(col, observed=True).size().values
    etiquetas = [mapa.get(x, x) if mapa else str(x) for x in g[col]]
    fig = go.Figure(go.Bar(x=etiquetas, y=g["resultado"], marker_color=[_color(p, 0.53) for p in g["resultado"]],
                           text=[f"{p:.0%}<br>({k})" for p, k in zip(g["resultado"], n)], textposition="outside"))
    fig.add_hline(y=0.53, line_dash="dot", line_color="#e8f5ef", annotation_text="53 %",
                  annotation_position="top right")
    fig.update_yaxes(tickformat=".0%", range=[0, 1.1])
    fig.update_xaxes(type="category")
    return _layout(fig, 280, titulo)


def mostrar(ev):
    st.html(CSS + '<div class="sg-nota">Cada propuesta del Prop Lab se guarda al descargar las cuotas y se comprueba '
            'sola cuando termina el partido. Aquí ves <b>cuántas aciertan</b> y si habrías ganado dinero poniendo '
            '1 € a cada una.</div>')
    if ev.empty:
        st.info("Todavía no hay propuestas guardadas.")
        return
    c = ev[ev["resultado"].isin(["acierto", "fallo"])].copy()
    pend = int((ev["resultado"] == "pendiente").sum())
    if c.empty:
        st.info(f"Hay {pend} propuestas esperando a que terminen sus partidos.")
        return

    _kpis(c)
    st.caption(f"⏳ {pend} propuestas esperan a que acaben sus partidos · "
               f"🚫 {int((ev['resultado'] == 'no jugó').sum())} no se cuentan porque el jugador no jugó.")
    dias = c["fecha_us"].nunique()
    if len(c) < 300 or dias < 10:
        st.warning(f"Solo hay {dias} días comprobados ({len(c)} propuestas): todavía puede ser suerte o un par de "
                   "noches raras. Los porcentajes serán fiables en 2–3 semanas.")

    _por_dia(c)
    _etiquetas(c)

    st.caption("En los tres gráficos de abajo, la línea de puntos (53 %) es más o menos lo que hace falta acertar "
               "para no perder con cuotas normales (≈1,90).")
    c1, c2, c3 = st.columns(3)
    c1.plotly_chart(_barras_simple(c, "lado", "Más o Menos", {"Mas": "Más", "Menos": "Menos"}),
                    use_container_width=True)
    c2.plotly_chart(_barras_simple(c, "mercado", "Por estadística", {"PTS": "Puntos", "REB": "Rebotes",
                                                                     "AST": "Asistencias"}),
                    use_container_width=True)
    c["ac10"] = c["aciertos10"].clip(upper=10).astype(int)
    c["tramo"] = pd.cut(c["ac10"], [-1, 5, 7, 8, 10], labels=["≤5 de 10", "6-7 de 10", "8 de 10", "9-10 de 10"])
    c3.plotly_chart(_barras_simple(c, "tramo", "Según sus últimos 10"), use_container_width=True)

    _cruce(c)
    _aprendizaje()

    _rachas(c)
    _mis_apuestas()
    _lo_que_te_sale()

    _regla()

    with st.expander("📋 Ver la lista de propuestas comprobadas"):
        filtro = st.pills("Valoración", ORDEN, selection_mode="multi", default=["MUY BUENA", "BUENA"],
                          format_func=NOMBRE.get, key="seg_f")
        v = ev[ev["resultado"] != "pendiente"]
        if filtro:
            v = v[v["nota"].isin(filtro)]
        v = v.sort_values(["fecha_us", "nota"], ascending=[False, True]).head(200)
        v = pd.DataFrame({
            "Día": pd.to_datetime(v["fecha_us"]).dt.strftime("%d/%m"), "Jugador": v["jugador"],
            "Propuesta": v["lado"].map({"Mas": "Más", "Menos": "Menos"}) + " " + v["linea"].astype(str) + " "
            + v["mercado"], "Hizo": v["real"], "Cuota": v["cuota"], "Valoración": v["nota"].map(NOMBRE),
            "Resultado": v["resultado"].map({"acierto": "✅ acierto", "fallo": "❌ fallo", "nula": "➖ nula",
                                             "no jugó": "🚫 no jugó"})})
        st.dataframe(v, hide_index=True, use_container_width=True,
                     column_config={"Cuota": st.column_config.NumberColumn(format="%.2f")})


def _cruce(c):
    """Estadística × Más/Menos y tramos de cuota: % de acierto y lo que habrías ganado con 1 € a cada una."""
    st.markdown("##### 🔍 Qué combinación funciona (todas las propuestas)")
    d = c.copy()
    d["ok"] = d["resultado"] == "acierto"
    d["gan"] = d.apply(lambda x: (x["cuota"] - 1) if x["ok"] else -1.0, axis=1)
    d["Estadística"] = d["mercado"].map({"PTS": "Puntos", "REB": "Rebotes", "AST": "Asistencias"}).fillna(d["mercado"])
    d["Lado"] = d["lado"].map({"Mas": "Más", "Menos": "Menos"})
    d["Cuota"] = pd.cut(d["cuota"], [1, 1.6, 1.8, 2.0, 2.5, 100],
                        labels=["hasta 1,60", "1,61–1,80", "1,81–2,00", "2,01–2,50", "más de 2,50"])

    def _tabla(por):
        t = d.groupby(por, observed=True).agg(n=("ok", "size"), acierto=("ok", "mean"), gan=("gan", "sum"))
        t = t[t["n"] >= 15].reset_index()
        t["Rentab."] = t["gan"] / t["n"]
        return t.rename(columns={"n": "Propuestas", "acierto": "Acierto", "gan": "Con 1 € a cada una"})
    cfg = {"Acierto": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
           "Con 1 € a cada una": st.column_config.NumberColumn(format="%+.2f €"),
           "Rentab.": st.column_config.NumberColumn(format="percent")}
    a, b = st.columns(2)
    a.dataframe(_tabla(["Estadística", "Lado"]), hide_index=True, use_container_width=True, column_config=cfg)
    b.dataframe(_tabla(["Cuota"]), hide_index=True, use_container_width=True, column_config=cfg)
    st.caption("Solo salen los grupos con 15 propuestas o más. «Rentab.» es lo que se ganó o perdió por cada euro: "
               "con pocos datos puede ser suerte. Es lo que pasó, no lo que va a pasar.")


def _aprendizaje():
    """Lo que el Prop Lab ha aprendido de los resultados (se recalcula cada mañana) y su diario."""
    import json
    import seguimiento
    st.markdown("##### 🧠 Lo que va aprendiendo (cada mañana)")
    try:
        r = json.loads(seguimiento.REGLA.read_text(encoding="utf-8"))
    except Exception:
        st.caption("Todavía no ha aprendido nada: se calcula cada mañana con los resultados.")
        return
    nombre = {"PTS": "Puntos", "REB": "Rebotes", "AST": "Asistencias"}
    filas = []
    for k, v in r.get("grupos", {}).items():
        m, l = k.split("|")
        filas.append({"Combinación": f"{nombre.get(m, m)} · {'Más' if l == 'Mas' else 'Menos'}", "Propuestas": v["n"],
                      "Acierto": v["acierto"], "Qué hace": {"baja nota": "📉 les baja la nota",
                                                            "suma etiqueta": "📈 suma una etiqueta a favor",
                                                            "nada": "–"}[v["efecto"]]})
    if filas:
        st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True,
                     column_config={"Acierto": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})
    st.caption(f"Con {r.get('grupo_min', 100)} propuestas o más, si una combinación acierta claramente menos que la "
               f"media ({r.get('global', 0):.0%}), sus Muy buenas pasan a Buenas y sus Buenas a Normales; si acierta "
               "claramente más, cuenta como una etiqueta a favor. Se recalcula cada mañana con los nuevos resultados.")
    if seguimiento.DIARIO.exists():
        d = pd.read_csv(seguimiento.DIARIO, encoding="utf-8-sig").sort_values("fecha", ascending=False)
        with st.expander("📓 Diario del aprendizaje"):
            st.dataframe(pd.DataFrame({
                "Día": pd.to_datetime(d["fecha"]).dt.strftime("%d/%m"), "Comprobadas": d["propuestas"],
                "Acierto": d["acierto"], "Muy buenas": d["acierto_muy"], "Buenas": d["acierto_buena"],
                "Sube": d["suben"].fillna(""), "Baja": d["bajan"].fillna("")}), hide_index=True, use_container_width=True,
                column_config={c: st.column_config.NumberColumn(format="percent") for c in ["Acierto", "Muy buenas", "Buenas"]})


def _rachas(c):
    """Mejor y peor noche de las Buenas+ y racha actual."""
    b = c[c["nota"].isin(["MUY BUENA", "BUENA"])]
    if b.empty:
        return
    por_dia = b.groupby("fecha_us").agg(n=("resultado", "size"), a=("resultado", lambda s: (s == "acierto").sum()),
                                        g=("ganancia", "sum"))
    por_dia["pct"] = por_dia["a"] / por_dia["n"]
    mejor, peor = por_dia["pct"].idxmax(), por_dia["pct"].idxmin()
    f = lambda d: pd.Timestamp(d).strftime("%d/%m")
    dias_pos = int((por_dia["g"] > 0).sum())
    cajas = [
        ("Mejor noche", f"{f(mejor)}: {int(por_dia.loc[mejor, 'a'])} de {int(por_dia.loc[mejor, 'n'])}",
         _eur(por_dia.loc[mejor, "g"]) + " con 1 € a cada una"),
        ("Peor noche", f"{f(peor)}: {int(por_dia.loc[peor, 'a'])} de {int(por_dia.loc[peor, 'n'])}",
         _eur(por_dia.loc[peor, "g"]) + " con 1 € a cada una"),
        ("Noches en positivo", f"{dias_pos} de {len(por_dia)}",
         "noches en las que las Buenas+ habrían dejado ganancia")]
    st.markdown("##### 🌙 Noche a noche (Muy buenas + Buenas)")
    st.html(CSS + '<div class="sg-kpis">' + "".join(
        f'<div class="sg-k"><div class="sg-t">{t}</div><div class="sg-big" style="font-size:22px">{v}</div>'
        f'<div class="sg-mini">{d}</div></div>' for t, v, d in cajas) + "</div>")


def _mis_apuestas():
    """Tus apuestas reales: balance, acierto y comparación de sueltas y combinadas."""
    import vista_apuestas
    df = vista_apuestas.leer()
    if not df.empty:
        df = df[~vista_apuestas._es_amigo(df) & df["estado"].isin(["ganada", "perdida"])]
    st.markdown("##### 💶 Tus apuestas reales")
    if df.empty:
        st.caption("Todavía no hay apuestas tuyas cerradas.")
        return
    df = df.copy()
    df["resultado"] = df.apply(vista_apuestas.resultado, axis=1)
    es_comb = df["descripcion"].fillna("").str.contains("ombinada|,", regex=True) | (df["cuota"] >= 3)
    df["tipo"] = es_comb.map({True: "Combinadas", False: "Sueltas"})
    cajas = []
    for tipo in ["Sueltas", "Combinadas"]:
        g = df[df["tipo"] == tipo]
        if g.empty:
            continue
        bal, apost = g["resultado"].sum(), g["importe"].sum()
        gan = int((g["estado"] == "ganada").sum())
        cajas.append(
            f'<div class="sg-k"><div class="sg-t">{tipo} · {len(g)} cerradas</div>'
            f'<div class="sg-big" style="color:{VERDE if bal >= 0 else ROJO}">{_eur(bal)}</div>'
            f'<div class="sg-frase">Ganadas <b>{gan} de {len(g)}</b> · apostado {_eur(apost, False)}</div>'
            f'<div class="sg-mini">Rentabilidad {bal / apost:+.0%}: por cada 10 € apostados, '
            f'{"has ganado" if bal >= 0 else "has perdido"} {_eur(abs(bal / apost * 10), False)}</div></div>')
    st.html(CSS + '<div class="sg-kpis">' + "".join(cajas) + "</div>")
    st.caption("Se cuentan como combinadas las que lo dicen en la descripción, las que llevan varios nombres "
               "separados por comas o las de cuota 3 o más.")


def _lo_que_te_sale():
    """Qué tipo de selecciones aciertas más tú (Usuario), con tus apuestas reales."""
    import apuestas_auto
    st.markdown("##### 🎯 Lo que mejor te sale (tus selecciones)")
    s = apuestas_auto.selecciones_jugadas()
    if s.empty:
        st.caption("Todavía no hay selecciones tuyas jugadas. Se llena solo con las apuestas que tienen jugadores "
                   "guardados (las que apuntas desde el Prop Lab o a las que añades jugadores).")
        return
    n, a = len(s), int(s["acierto"].sum())
    cajas = [("Selecciones acertadas", f"{a} de {n}", f"{a / n:.0%} de tus selecciones")]
    ap = s.drop_duplicates("apuesta")
    if len(ap):
        cajas.append(("Combinadas enteras ganadas", f"{int((ap['estado_apuesta'] == 'ganada').sum())} de {len(ap)}",
                      "basta un fallo para perder la combinada"))
    st.html(CSS + '<div class="sg-kpis">' + "".join(
        f'<div class="sg-k"><div class="sg-t">{t}</div><div class="sg-big" style="font-size:24px">{v}</div>'
        f'<div class="sg-mini">{d}</div></div>' for t, v, d in cajas) + "</div>")
    s = s.rename(columns={"acierto": "resultado"})
    s["resultado"] = s["resultado"].map({True: "acierto", False: "fallo"})
    s["n_sel"] = s["n_sel"].astype(str) + " selecciones"
    c1, c2, c3 = st.columns(3)
    c1.plotly_chart(_barras_simple(s, "mercado", "Por estadística", {"PTS": "Puntos", "REB": "Rebotes",
                                                                     "AST": "Asistencias"}), use_container_width=True)
    c2.plotly_chart(_barras_simple(s, "lado", "Más o Menos", {"Mas": "Más", "Menos": "Menos"}),
                    use_container_width=True)
    c3.plotly_chart(_barras_simple(s, "n_sel", "Según lo larga que es la combinada"), use_container_width=True)
    if n < 30:
        st.caption(f"Con {n} selecciones aún es pronto para sacar conclusiones; mira esto dentro de unas semanas.")


def _regla():
    """Recuadro con la regla de valoración: la de ahora y la que saldría con los datos."""
    import json
    import seguimiento
    st.markdown("##### ⚙️ Regla de «Muy buena» y «Buena»")
    try:
        r = json.loads(seguimiento.REGLA.read_text(encoding="utf-8"))
    except Exception:
        r = None
    st.html(CSS + '<div class="sg-nota"><b>Nota por puntos</b> (versión 2, desde el 04/12/2026): suman 2 la cuota '
            'mejor que la justa y la proyección muy por encima o por debajo de la línea (más del 30 %); 1 el margen, '
            'la sede y la proyección a favor; resta 1 jugar partidos seguidos. <b>Muy buena = 5 puntos o más · '
            'Buena = 4.</b><br>El ritmo, el historial contra el rival y lo aprendido ya no suman: apenas ayudaban y '
            'subían propuestas flojas. Con las 6 noches: Muy buenas 74 % y Buenas 66 % (antes 74 % y 56 %).</div>')
    if r and r.get("detalle"):
        filas = []
        for d in r["detalle"]:
            est = {"cuenta": "✅ contaría", "no ayuda": "❌ no ayuda", "pocos datos": "⏳ pocos datos"}[d["estado"]]
            filas.append({"Etiqueta": ETIQUETAS.get(d["etiqueta"], d["etiqueta"]), "Con los datos de ahora": est,
                          "Puntos de acierto que suma": f'{d["dif"]:+.1f}' if d.get("dif") is not None else "–"})
        st.caption("Cuánto ayuda cada etiqueta con los datos de hoy (se revisa cada día para mejorar los puntos):")
        st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True)
