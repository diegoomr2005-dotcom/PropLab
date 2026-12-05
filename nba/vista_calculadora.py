"""Pestaña «Calculadora»: ¿te sale mejor una combinada o las mismas apuestas sueltas? (cálculo como Winamax España)

Cómo calcula Winamax (y casi todas las casas en España), con cuotas decimales:
  - Apuesta suelta: cobras importe × cuota; ganancia = importe × (cuota − 1). Si falla, pierdes el importe.
  - Combinada: la cuota es el producto de las cuotas; solo cobras si aciertan TODAS.
No incluye promociones (cuotas mejoradas, apuestas gratis…), que cambian cada semana.
"""
from itertools import combinations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

VERDE, ROJO, AZUL = "#2ee59d", "#ff5a4e", "#5aa9ff"

CSS = """
<style>
.cc-res{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:10px 0}
.cc-k{background:#0f1c18;border:1px solid #1e332c;border-radius:16px;padding:16px 18px;color:#e8f5ef}
.cc-k.gana{border:2px solid #2ee59d}
.cc-t{font-size:13px;color:#8fa9a0;font-weight:700;text-transform:uppercase;letter-spacing:.5px}
.cc-big{font-size:30px;font-weight:800;margin:6px 0 2px}
.cc-f{font-size:14px;color:#c9d6d1}
.cc-nota{background:#14241f;border-left:4px solid #2ee59d;border-radius:8px;padding:10px 14px;color:#dbe8e3;font-size:15px;margin:8px 0}
@media (max-width:700px){.cc-res{grid-template-columns:1fr}}
</style>
"""


def _eur(x, signo=True):
    s = f"{abs(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'+' if signo and x > 0 else '−' if x < 0 else ''}{s} €"


def mostrar(df_props=None):
    st.html(CSS)
    st.markdown("#### 🧮 ¿Combinada o sueltas? Cálculo como en **Winamax**")
    st.caption("Winamax paga importe × cuota. En la combinada multiplica las cuotas y solo cobras si aciertan todas. "
               "No se incluyen promociones (cuotas mejoradas, freebets…).")
    _ejemplo()

    # selecciones: por defecto 4 a 1,80; o las marcadas en el Prop Lab
    if "cc_tabla" not in st.session_state:
        st.session_state["cc_tabla"] = pd.DataFrame({"Selección": [f"Selección {i}" for i in range(1, 5)],
                                                     "Cuota": [1.80] * 4})
    marcadas = st.session_state.get("pl_marcadas", [])
    if df_props is not None and not df_props.empty and marcadas:
        if st.button(f"📥 Usar las {len(marcadas)} propuestas marcadas en el Prop Lab"):
            claves = df_props.apply(lambda r: f"{r['evento_id']}|{r['jugador']}|{r['mercado']}", axis=1)
            s = df_props[claves.isin(marcadas)]
            st.session_state["cc_tabla"] = pd.DataFrame({
                "Selección": [f"{r['jugador']} {'Más' if r['lado'] == 'Mas' else 'Menos'} {r['linea']:g} {r['mercado']}"
                              for _, r in s.iterrows()],
                "Cuota": s["cuota"].round(2).tolist()})
            st.session_state.pop("cc_editor", None)
            st.rerun()

    c1, c2 = st.columns([3, 2])
    with c1:
        st.caption("Escribe las cuotas de Winamax (puedes añadir o borrar filas)")
        tabla = st.data_editor(st.session_state["cc_tabla"], num_rows="dynamic", use_container_width=True,
                               hide_index=True, key="cc_editor", column_config={
                                   "Selección": st.column_config.TextColumn(width="large"),
                                   "Cuota": st.column_config.NumberColumn(min_value=1.01, step=0.01, format="%.2f")})
    with c2:
        modo = st.radio("¿Cómo repartes el dinero?", ["El mismo total en las dos opciones",
                                                     "Lo mismo en cada suelta que en la combinada"], key="cc_modo")
        importe = st.number_input("Total (€)" if modo.startswith("El mismo") else "Importe de cada apuesta (€)",
                                  min_value=0.0, value=10.0, step=1.0, format="%.2f", key="cc_imp")

    cuotas = [float(c) for c in tabla["Cuota"].dropna() if float(c) > 1]
    n = len(cuotas)
    if n < 2 or importe <= 0:
        st.info("Pon al menos dos cuotas y un importe.")
        return
    comb_cuota = 1.0
    for c in cuotas:
        comb_cuota *= c
    comb_cuota = round(comb_cuota, 2)
    real = st.number_input(f"Cuota combinada que te muestra Winamax (la calculada es {comb_cuota:.2f})",
                           min_value=0.0, value=0.0, step=0.01, format="%.2f", key="cc_real",
                           help="Déjala en 0 para usar la calculada. Cámbiala si Winamax te enseña otra (por "
                                "ejemplo, con una cuota mejorada).")
    if real > 1:
        comb_cuota = real

    if modo.startswith("El mismo"):
        cada, comb_imp = importe / n, importe
    else:
        cada, comb_imp = importe, importe
    total_sueltas = cada * n

    # resultado de las sueltas según cuántas aciertes (media de todas las formas posibles, y mínimo/máximo)
    filas = []
    for k in range(n, -1, -1):
        posibles = [sum(cuotas[i] for i in combo) * cada - total_sueltas for combo in combinations(range(n), k)]
        sueltas_media = sum(posibles) / len(posibles)
        comb = comb_imp * comb_cuota - comb_imp if k == n else -comb_imp
        filas.append(dict(k=k, media=sueltas_media, minimo=min(posibles), maximo=max(posibles), comb=comb))
    t = pd.DataFrame(filas)

    todas = t.iloc[0]
    gana_comb = todas["comb"] > todas["media"]
    st.html(
        '<div class="cc-res">'
        f'<div class="cc-k {"gana" if not gana_comb else ""}"><div class="cc-t">{n} sueltas · {_eur(cada, False)} cada una'
        f'</div><div class="cc-big" style="color:{VERDE}">{_eur(todas["media"])}</div>'
        f'<div class="cc-f">si aciertas las {n} · arriesgas {_eur(total_sueltas, False)}</div></div>'
        f'<div class="cc-k {"gana" if gana_comb else ""}"><div class="cc-t">Combinada · cuota {comb_cuota:.2f}</div>'
        f'<div class="cc-big" style="color:{VERDE}">{_eur(todas["comb"])}</div>'
        f'<div class="cc-f">si aciertas las {n} · arriesgas {_eur(comb_imp, False)}</div></div></div>')

    # resumen en palabras
    if n >= 2:
        uno_menos = t.iloc[1]
        minimo_sin_perder = next((int(r["k"]) for _, r in t.iloc[::-1].iterrows() if r["media"] >= 0), None)
        frases = [f"Si aciertas <b>las {n}</b>, la combinada te da <b>{_eur(todas['comb'])}</b> y las sueltas "
                  f"<b>{_eur(todas['media'])}</b>.",
                  f"Si fallas <b>solo una</b>, la combinada pierde <b>{_eur(-comb_imp, False)}</b> y las sueltas te "
                  f"dejan <b>{_eur(uno_menos['media'])}</b>"
                  + (" (depende de cuál falles)." if abs(uno_menos["maximo"] - uno_menos["minimo"]) > 0.01 else ".")]
        if minimo_sin_perder is not None:
            frases.append(f"Con las sueltas <b>no pierdes dinero acertando {minimo_sin_perder} de {n}</b> o más; "
                          f"con la combinada necesitas las {n}.")
        st.html(CSS + '<div class="cc-nota">' + "<br>".join(frases) + "</div>")

    # gráfico por número de aciertos
    etiquetas = [f"{int(k)} de {n}" for k in t["k"]]
    fig = go.Figure([
        go.Bar(x=etiquetas, y=t["media"], name="Sueltas", marker_color=AZUL,
               text=[_eur(v) for v in t["media"]], textposition="outside"),
        go.Bar(x=etiquetas, y=t["comb"], name="Combinada",
               marker_color=[VERDE if v > 0 else ROJO for v in t["comb"]],
               text=[_eur(v) for v in t["comb"]], textposition="outside")])
    fig.add_hline(y=0, line_color="#e8f5ef", line_width=1)
    fig.update_layout(barmode="group", height=360, margin=dict(l=10, r=10, t=40, b=10),
                      title="Lo que ganas o pierdes según cuántas aciertes", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#e8f5ef"), legend=dict(orientation="h", y=-0.15))
    fig.update_yaxes(gridcolor="#1e332c", ticksuffix=" €")
    fig.update_xaxes(type="category")
    st.plotly_chart(fig, use_container_width=True)

    tabla_r = pd.DataFrame({
        "Aciertos": etiquetas,
        "Sueltas": [_eur(r["media"]) if abs(r["maximo"] - r["minimo"]) < 0.01
                    else f"{_eur(r['media'])} (entre {_eur(r['minimo'])} y {_eur(r['maximo'])})" for _, r in t.iterrows()],
        "Combinada": [_eur(v) for v in t["comb"]]})
    st.dataframe(tabla_r, hide_index=True, use_container_width=True)


def _ejemplo():
    """Ejemplo fijo: 10 € en una combinada de 4 a 1,80 frente a 4 sueltas de 2,50 €."""
    with st.expander("📘 Ejemplo: 10 € en una combinada de 4 cuotas de 1,80 o 4 sueltas de 2,50 €", expanded=True):
        st.html(CSS + """
<div class="cc-res">
 <div class="cc-k"><div class="cc-t">Combinada · 10 € · cuota 10,50</div>
  <div class="cc-f">1,80 × 1,80 × 1,80 × 1,80 = <b>10,50</b><br>
  Si aciertas las 4, Winamax te paga 10 € × 10,50 = <b>105,00 €</b><br>
  Ganas <b style="color:#2ee59d">+95,00 €</b>. Si falla una sola, pierdes los <b style="color:#ff5a4e">10 €</b>.</div></div>
 <div class="cc-k"><div class="cc-t">4 sueltas · 2,50 € cada una · cuota 1,80</div>
  <div class="cc-f">Cada acierto te paga 2,50 € × 1,80 = <b>4,50 €</b><br>
  Si aciertas las 4: 4 × 4,50 € = <b>18,00 €</b> → ganas <b style="color:#2ee59d">+8,00 €</b><br>
  Si aciertas 3: 13,50 € → <b style="color:#2ee59d">+3,50 €</b> · 2: 9,00 € → <b style="color:#ff5a4e">−1,00 €</b>
  · 1: 4,50 € → <b style="color:#ff5a4e">−5,50 €</b></div></div>
</div>""")
        st.dataframe(pd.DataFrame({
            "Aciertos": ["4 de 4", "3 de 4", "2 de 4", "1 de 4", "0 de 4"],
            "Combinada (10 €)": ["+95,00 €", "−10,00 €", "−10,00 €", "−10,00 €", "−10,00 €"],
            "4 sueltas (2,50 € cada una)": ["+8,00 €", "+3,50 €", "−1,00 €", "−5,50 €", "−10,00 €"]}),
            hide_index=True, use_container_width=True)
        st.html(CSS + '<div class="cc-nota">👉 La combinada gana <b>casi 12 veces más</b> si salen las 4, pero '
                'con <b>3 de 4</b> pierdes todo, mientras que con las sueltas <b>sigues ganando</b>. '
                'Las sueltas solo te hacen perder si fallas 2 o más.</div>')
        st.caption("Abajo puedes poner tus propias cuotas y dinero.")
