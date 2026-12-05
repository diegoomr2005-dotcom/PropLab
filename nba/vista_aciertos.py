"""Pestaña «📊 Aciertos» (web de la NBA y del tenis): lo que acierta cada cosa, de nba/aciertos.py.

mostrar(d, primero="tenis" | "nba"): resumen arriba (4 anillos) y debajo una pestaña por bloque, con gráficos,
tablas y la lista completa de partidos.
"""
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

VERDE, AMBAR, ROJO, GRIS, TEXTO = "#2ee59d", "#f2c14e", "#ff5a4e", "#8fa9a0", "#e8f5ef"
GIRA_COLOR = {"ATP": "#7ab8ff", "WTA": "#f28cc6", "Challenger": "#f2d16b", "En casa": "#2ee59d", "Fuera": "#7ab8ff"}

CSS = """<style>
.ac-hero{background:radial-gradient(circle at 85% 0%,#1d5a45 0,#0f2a22 38%,#0b1714 100%);border:1px solid #1d3a31;
  border-radius:20px;padding:22px 26px;margin-bottom:14px}
.ac-hero h2{margin:0;color:#eafff6;font-size:30px;font-weight:800;padding:0}
.ac-hero p{margin:6px 0 0;color:#9fc7b8;font-size:14px}
.ac-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:6px 0 10px}
.ac-kpi{background:#0f1c18;border:1px solid #1e332c;border-radius:18px;padding:16px 18px;display:flex;gap:16px;
  align-items:center;transition:border-color .15s,transform .15s}
.ac-kpi:hover{border-color:#2ee59d66;transform:translateY(-2px)}
.ac-ring{width:84px;height:84px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;
  position:relative}
.ac-ring::before{content:"";position:absolute;inset:9px;border-radius:50%;background:#0f1c18}
.ac-ring b{position:relative;font-size:21px;font-weight:900}
.ac-kt{color:#8fa9a0;font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase}
.ac-kn{color:#e8f5ef;font-size:17px;font-weight:800;margin:3px 0}
.ac-ks{color:#8fa9a0;font-size:12.5px;line-height:1.35}
.ac-chip{display:inline-block;border-radius:8px;padding:2px 8px;font-size:12px;font-weight:800;margin-top:5px}
.ac-sec{font-size:20px;font-weight:800;color:#eafff6;margin:20px 0 2px}
.ac-sub{color:#8fa9a0;font-size:13px;margin-bottom:10px}
.ac-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.ac-card{background:#0f1c18;border:1px solid #1e332c;border-radius:16px;padding:14px 18px}
.ac-tit{color:#8fa9a0;font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase}
.ac-pct{font-size:32px;font-weight:900;line-height:1.1;margin:4px 0}
.ac-txt{color:#c9d6d1;font-size:13px;line-height:1.4}
.ac-bar{height:9px;border-radius:5px;background:#1b2723;margin:8px 0 4px;position:relative;overflow:hidden}
.ac-bar>i{position:absolute;left:0;top:0;bottom:0;border-radius:5px}
.ac-bar>b{position:absolute;top:0;bottom:0;width:3px;background:#e8f5ef;border-radius:2px}
.ac-sorp{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}
.ac-s{background:#1d1414;border:1px solid #3a2020;border-radius:14px;padding:12px 16px}
.ac-s b{color:#ffb0a8;font-size:16px}
.ac-s span{display:block;color:#c9b4b1;font-size:12.5px;margin-top:3px}
.ac-vacio{background:#0f1c18;border:1px dashed #2a3c36;border-radius:16px;padding:16px;color:#8fa9a0;font-size:14px}
.ac-nota{color:#7d958c;font-size:12px;margin-top:12px}
</style>"""


def _p(x):
    return f"{100 * x:.0f} %"


def _color(pct, necesario):
    return VERDE if pct >= necesario + 0.02 else AMBAR if pct >= necesario - 0.02 else ROJO


def _barra(pct, marca, color):
    return (f'<div class="ac-bar"><i style="width:{100 * pct:.0f}%;background:{color}"></i>'
            f'<b style="left:calc({100 * min(marca, 1):.0f}% - 1px)"></b></div>')


def _anillo(pct, color):
    if pct is None:
        return '<div class="ac-ring" style="background:#1b2723"><b style="color:#8fa9a0">—</b></div>'
    return (f'<div class="ac-ring" style="background:conic-gradient({color} {100 * pct:.1f}%,#1b2723 0)">'
            f'<b style="color:{color}">{_p(pct)}</b></div>')


def _fig(alto=300, horizontal=False):
    f = go.Figure()
    f.update_layout(height=alto, margin=dict(l=10, r=10, t=44, b=10), paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)", font=dict(color=GRIS, size=13), showlegend=True,
                    legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, bgcolor="rgba(0,0,0,0)"),
                    hoverlabel=dict(bgcolor="#0f1c18", font_color=TEXTO))
    pct = dict(gridcolor="#1b2723", zeroline=False, range=[0, 122], tickvals=[0, 25, 50, 75, 100],
               ticktext=["0 %", "25 %", "50 %", "75 %", "100 %"])
    if horizontal:
        f.update_xaxes(**pct, showgrid=True)
        f.update_yaxes(showgrid=False, linecolor="#1e332c", tickfont=dict(color=TEXTO, size=13))
        return f
    f.update_xaxes(showgrid=False, linecolor="#1e332c")
    f.update_yaxes(gridcolor="#1b2723", zeroline=False, ticksuffix=" %", range=[0, 122], tickvals=[0, 25, 50, 75, 100],
                   ticktext=["0 %", "25 %", "50 %", "75 %", "100 %"])
    return f


# ------------------------------------------------------------------------------------------------ resumen
def _kpis(d, primero):
    def kpi_gan(g, titulo):
        if not g.get("n"):
            return _kpi(None, GRIS, titulo, "Sin partidos todavía", "Se llena solo cada mañana")
        col = _color(g["pct"], g["esperado"])
        dif = g["pct"] - g["esperado"]
        chip = (f'<span class="ac-chip" style="background:{col}22;color:{col}">'
                f'{"+" if dif >= 0 else "−"}{abs(100 * dif):.0f} puntos vs lo esperado</span>')
        return _kpi(g["pct"], col, titulo, f'Ganó {g["aciertos"]} de {g["n"]}',
                    f'Las casas esperaban {_p(g["esperado"])} · {g["dias"]} días<br>{chip}')

    def kpi_lin(l, titulo, que):
        filas = [x for x in l.get("lineas", []) if x["nota"] in ("Muy buena", "Buena")]
        if not filas:
            return _kpi(None, GRIS, titulo, f"Sin {que} comprobadas", "Se llena solo cada mañana")
        n = sum(x["n"] for x in filas)
        a = sum(x["aciertos"] for x in filas)
        nec = sum(x["necesario"] * x["n"] for x in filas) / n
        gan = sum(x["ganancia"] for x in filas)
        col = _color(a / n, nec)
        chip = (f'<span class="ac-chip" style="background:{(VERDE if gan >= 0 else ROJO)}22;'
                f'color:{VERDE if gan >= 0 else ROJO}">1 € a cada una: {gan:+.2f} €</span>')
        return _kpi(a / n, col, titulo, f"Buenas y Muy buenas: {a} de {n}", f"Hace falta {_p(nec)} con sus cuotas<br>{chip}")

    tarjetas = {"tg": kpi_gan(d.get("tenis_ganador", {}), "🏆 Favorito · tenis"),
                "ng": kpi_gan(d.get("nba_ganador", {}), "🏆 Favorito · NBA"),
                "tl": kpi_lin(d.get("tenis", {}), "🎾 Lab tenis", "líneas"),
                "nl": kpi_lin(d.get("nba", {}), "🏀 Prop Lab NBA", "propuestas")}
    orden = ["tg", "ng", "tl", "nl"] if primero == "tenis" else ["ng", "tg", "nl", "tl"]
    return '<div class="ac-kpis">' + "".join(tarjetas[k] for k in orden) + "</div>"


def _kpi(pct, color, titulo, linea, sub):
    return (f'<div class="ac-kpi">{_anillo(pct, color)}<div><div class="ac-kt">{titulo}</div>'
            f'<div class="ac-kn">{linea}</div><div class="ac-ks">{sub}</div></div></div>')


# ------------------------------------------------------------------------------------------------ ganadores
def _ganadores(g, que, deporte):
    if not g.get("n"):
        st.html(CSS + f'<div class="ac-vacio">Todavía no hay {que} terminados con cuotas guardadas. '
                      f'Se llena solo cada mañana (resultados de las 10:10).</div>')
        return
    col = _color(g["pct"], g["esperado"])
    racha = (f'{g["racha"]} seguido{"s" if g["racha"] != 1 else ""} '
             f'{"ganando" if g["racha_gana"] else "perdiendo"}') if g.get("racha") else "—"
    cards = (f'<div class="ac-card"><div class="ac-tit">El más probable · {g["n"]} partidos</div>'
             f'<div class="ac-pct" style="color:{col}">{_p(g["pct"])}</div>{_barra(g["pct"], g["esperado"], col)}'
             f'<div class="ac-txt">Ganó <b>{g["aciertos"]}</b> y perdió <b>{g["n"] - g["aciertos"]}</b>. '
             f'Las casas le daban de media <b>{_p(g["esperado"])}</b> (raya blanca).</div></div>'
             f'<div class="ac-card"><div class="ac-tit">Racha del favorito</div>'
             f'<div class="ac-pct" style="color:{VERDE if g.get("racha_gana") else ROJO}">{racha.split()[0]}</div>'
             f'<div class="ac-txt">{racha} (los últimos partidos)</div></div>')
    for x in g.get("grupos", []):
        c = _color(x["pct"], x.get("esperado", x["pct"]))
        cards += (f'<div class="ac-card" style="border-top:3px solid {GIRA_COLOR.get(x["grupo"], GRIS)}">'
                  f'<div class="ac-tit">{escape(x["grupo"])} · {x["n"]} partidos</div>'
                  f'<div class="ac-pct" style="color:{c}">{_p(x["pct"])}</div>'
                  f'{_barra(x["pct"], x.get("esperado", 0), c)}'
                  f'<div class="ac-txt">{x["aciertos"]} de {x["n"]} · esperado {_p(x.get("esperado", 0))}</div></div>')
    st.html(CSS + f'<div class="ac-grid">{cards}</div>')

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.html(CSS + '<div class="ac-sec">¿Acierta lo que dice?</div><div class="ac-sub">Si las casas dicen 70 %, '
                      'el favorito debería ganar unos 7 de cada 10. Barra = lo que pasó; punto = lo que decían.</div>')
        t = pd.DataFrame(g.get("tramos", []))
        if len(t):
            f = _fig()
            f.add_bar(x=t.tramo, y=100 * t.pct, name="Ganó de verdad", showlegend=False, width=0.6,
                      marker_color=[_color(p, e) for p, e in zip(t.pct, t.esperado)],
                      text=[f"{100 * p:.0f} %<br>{a}/{n}" for p, a, n in zip(t.pct, t.aciertos, t.n)],
                      textposition="inside", insidetextanchor="end", cliponaxis=False,
                      textfont=dict(color="#05261a"), hovertemplate="%{x}: %{y:.0f} %<extra></extra>")
            f.add_scatter(x=t.tramo, y=100 * t.esperado, name="Lo que decían", mode="markers",
                          marker=dict(color=TEXTO, size=13, symbol="line-ew-open", line=dict(width=4)),
                          hovertemplate="Decían %{y:.0f} %<extra></extra>")
            st.plotly_chart(f, width="stretch", config={"displayModeBar": False})
    with c2:
        st.html(CSS + '<div class="ac-sec">Día a día</div><div class="ac-sub">% de favoritos que ganaron cada día '
                      '(el número es cuántos partidos hubo); la línea, lo que esperaban las casas.</div>')
        pdia = pd.DataFrame(g.get("por_dia", []))
        if len(pdia):
            pdia["dia_txt"] = pd.to_datetime(pdia.dia).dt.strftime("%d/%m")
            f = _fig()
            f.add_bar(x=pdia.dia_txt, y=100 * pdia.pct, name="Ganó", showlegend=False, width=0.6, marker_color=[_color(p, e) for p, e in
                                                                                   zip(pdia.pct, pdia.esperado)],
                      text=[f"{a}/{n}" for a, n in zip(pdia.aciertos, pdia.n)], textposition="outside",
                      cliponaxis=False, hovertemplate="%{x}: %{y:.0f} %<extra></extra>")
            f.add_scatter(x=pdia.dia_txt, y=100 * pdia.esperado, name="Esperado", mode="lines+markers",
                          line=dict(color=TEXTO, width=2, dash="dot"), hovertemplate="Esperado %{y:.0f} %<extra></extra>")
            st.plotly_chart(f, width="stretch", config={"displayModeBar": False})

    if g.get("competiciones"):
        st.html(CSS + '<div class="ac-sec">Por competición</div><div class="ac-sub">Torneos con más partidos '
                      'primero.</div>')
        c = pd.DataFrame(g["competiciones"])
        st.dataframe(pd.DataFrame({"Gira": c.gira, "Competición": c.comp, "Partidos": c.n, "Ganó el favorito": c.aciertos,
                                   "%": 100 * c.pct, "Esperado": 100 * c.esperado}),
                     hide_index=True, width="stretch",
                     column_config={"%": st.column_config.ProgressColumn("% acierto", format="%.0f %%",
                                                                         min_value=0, max_value=100),
                                    "Esperado": st.column_config.NumberColumn(format="%.0f %%")})

    if g.get("sorpresas"):
        st.html(CSS + '<div class="ac-sec">💥 Mayores sorpresas</div><div class="ac-sub">Los favoritos más claros '
                      'que perdieron.</div><div class="ac-sorp">' + "".join(
            f'<div class="ac-s"><b>❌ {escape(s["favorito"])} · {_p(s["p"])}</b><span>perdió con {escape(s["rival"])}'
            f'</span><span>{escape(s.get("comp") or s.get("grupo", ""))} · {s["fecha"][:10]}</span></div>'
            for s in g["sorpresas"]) + "</div>")

    todos = pd.DataFrame(g.get("todos") or g.get("ultimos", []))
    if len(todos):
        st.html(CSS + f'<div class="ac-sec">Todos los partidos</div><div class="ac-sub">{len(todos)} partidos, '
                      'del más reciente al más antiguo.</div>')
        filtro = st.segmented_control("Ver", ["Todos", "Ganó el favorito", "Perdió el favorito"], default="Todos",
                                      key=f"ac_filtro_{deporte}", label_visibility="collapsed") or "Todos"
        if filtro != "Todos":
            todos = todos[todos.gana.eq(filtro == "Ganó el favorito")]
        tabla = pd.DataFrame({"": todos.gana.map({True: "✅", False: "❌"}), "Fecha": todos.fecha.str[:10],
                              "Favorito": todos.favorito, "Prob.": 100 * todos.p, "Rival": todos.rival,
                              ("Competición" if deporte == "tenis" else "Juega"):
                                  (todos.comp if deporte == "tenis" and "comp" in todos else todos.grupo)})
        st.dataframe(tabla, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(tabla)),
                     column_config={"Prob.": st.column_config.ProgressColumn("Prob. favorito", format="%.0f %%",
                                                                             min_value=0, max_value=100)})


# ------------------------------------------------------------------------------------------------ líneas
def _lineas(l, que, nombre_mercado):
    filas = l.get("lineas", [])
    if not filas:
        st.html(CSS + f'<div class="ac-vacio">Todavía no hay {que} comprobadas. Se llena solo cada mañana.</div>')
        return
    cards = ""
    for x in filas:
        col = _color(x["pct"], x["necesario"])
        gan = x["ganancia"]
        cards += (f'<div class="ac-card"><div class="ac-tit">{x["nota"]}s · {x["n"]} comprobadas</div>'
                  f'<div class="ac-pct" style="color:{col}">{_p(x["pct"])}</div>'
                  f'{_barra(x["pct"], x["necesario"], col)}'
                  f'<div class="ac-txt">{x["aciertos"]} de {x["n"]} en {x["dias"]} días · hace falta '
                  f'{_p(x["necesario"])} con esas cuotas (raya blanca)<br>1 € a cada una: '
                  f'<b style="color:{VERDE if gan >= 0 else ROJO}">{gan:+.2f} €</b></div></div>')
    st.html(CSS + f'<div class="ac-grid">{cards}</div><div class="ac-nota">⏳ {l.get("pendientes", 0)} esperan a '
                  f'que acabe su partido.</div>')
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.html(CSS + '<div class="ac-sec">Día a día</div><div class="ac-sub">Buenas y Muy buenas (verde) y todas '
                      '(gris).</div>')
        pdia = pd.DataFrame(l.get("por_dia", []))
        if len(pdia):
            pdia["dia_txt"] = pd.to_datetime(pdia.dia).dt.strftime("%d/%m")
            f = _fig()
            f.add_bar(x=pdia.dia_txt, y=100 * pdia.pct_buenas.fillna(0), name="Buenas+", marker_color=VERDE,
                      text=[f"{n}" if n else "" for n in pdia.n_buenas], textposition="outside", cliponaxis=False,
                      hovertemplate="Buenas+ %{y:.0f} %<extra></extra>")
            f.add_bar(x=pdia.dia_txt, y=100 * pdia.pct, name="Todas", marker_color="#2a3c36",
                      text=pdia.n, textposition="outside", cliponaxis=False, hovertemplate="Todas %{y:.0f} %<extra></extra>")
            f.add_hline(y=50, line_dash="dot", line_color="#3d524b")
            st.plotly_chart(f, width="stretch", config={"displayModeBar": False})
    with c2:
        st.html(CSS + f'<div class="ac-sec">Por {nombre_mercado}</div><div class="ac-sub">Todas las notas juntas.</div>')
        m = pd.DataFrame(l.get("por_mercado", []))
        if len(m):
            m = m.sort_values("n")
            f = _fig(max(220, 44 * len(m) + 60), horizontal=True)
            f.add_bar(y=m.mercado, x=100 * m.pct, orientation="h", marker_color=[VERDE if p >= .55 else AMBAR if p >= .5
                                                                                  else ROJO for p in m.pct],
                      text=[f"{100 * p:.0f} % · {n}" for p, n in zip(m.pct, m.n)], textposition="outside",
                      cliponaxis=False, showlegend=False, hovertemplate="%{y}: %{x:.0f} %<extra></extra>")
            st.plotly_chart(f, width="stretch", config={"displayModeBar": False})


# ------------------------------------------------------------------------------------------------ todo
def mostrar(d, primero="tenis"):
    st.html(CSS + '<div class="ac-hero"><h2>📊 Aciertos</h2><p>Lo que ha pasado de verdad con lo que dicen las '
                  'casas y el Prop Lab. Son datos, no consejos: con pocos días todavía puede ser suerte · '
                  f'actualizado {escape(d.get("actualizado", "—"))} UTC</p></div>' + _kpis(d, primero))
    bloques = {"tg": ("🏆 Ganadores tenis", lambda: _ganadores(d.get("tenis_ganador", {}), "partidos de tenis", "tenis")),
               "ng": ("🏆 Ganadores NBA", lambda: _ganadores(d.get("nba_ganador", {}), "partidos de la NBA", "nba")),
               "tl": ("🎾 Lab tenis", lambda: _lineas(d.get("tenis", {}), "líneas", "mercado")),
               "nl": ("🏀 Prop Lab NBA", lambda: _lineas(d.get("nba", {}), "propuestas", "estadística"))}
    orden = ["tg", "ng", "tl", "nl"] if primero == "tenis" else ["ng", "tg", "nl", "tl"]
    for tab, k in zip(st.tabs([bloques[k][0] for k in orden]), orden):
        with tab:
            bloques[k][1]()
    st.html(CSS + '<div class="ac-nota">Favorito = el más probable según las casas (Pinnacle sin margen en tenis, '
                  'media sin margen de las casas en la NBA), con la última cuota bajada antes de empezar. En tenis '
                  'solo cuenta lo bajado en el ordenador y las retiradas no cuentan.</div>')


def banda_favorito(g, que="tenis"):
    """Franja corta para la pestaña 🏆 Ganadores: cuántas veces ha ganado de verdad el más probable."""
    if not g.get("n"):
        st.html(CSS + '<div class="ac-vacio">📊 Aún no hay partidos terminados para saber cuánto acierta el favorito: '
                      'se llena solo cada mañana. El detalle, en la pestaña «📊 Aciertos».</div>')
        return
    col = _color(g["pct"], g["esperado"])
    tramos = " · ".join(f'{t["tramo"]}: <b style="color:{_color(t["pct"], t["esperado"])}">{_p(t["pct"])}</b> '
                        f'({t["aciertos"]}/{t["n"]})' for t in g.get("tramos", []))
    st.html(CSS + f'<div class="ac-kpi" style="margin-bottom:14px">{_anillo(g["pct"], col)}<div>'
                  f'<div class="ac-kt">📊 Hasta ahora · el más probable ganó</div>'
                  f'<div class="ac-kn">{g["aciertos"]} de {g["n"]} partidos de {que} ({_p(g["pct"])})</div>'
                  f'<div class="ac-ks">Las casas esperaban {_p(g["esperado"])} · por tramos: {tramos}<br>'
                  f'Detalle (por día, competición, sorpresas y todos los partidos) en «📊 Aciertos».</div></div></div>')
