"""Pestaña «Mis apuestas»: calendario mensual con lo ganado (verde) y perdido (rojo) cada día.

Los datos están en nba/datos/apuestas.csv, una fila por apuesta:
  id, fecha (AAAA-MM-DD, día en que se apostó), descripcion, importe (€ apostados), cuota,
  estado (pendiente / ganada / perdida / nula), notas
Resultado de cada apuesta: ganada = importe × (cuota − 1), perdida = −importe, nula o pendiente = 0.
"""
import calendar
import html
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

ARCHIVO = Path(__file__).parent / "datos" / "apuestas.csv"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
ESTADOS = ["pendiente", "ganada", "perdida", "nula"]

CSS = """
<style>
.ca-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:8px}
.ca-dow{color:#8fa9a0;font-size:13px;font-weight:700;text-align:center;padding:4px 0}
.ca-dia{background:#1c1f1e;border:1px solid #2a2e2d;border-radius:12px;min-height:92px;padding:8px 10px;color:#e8f5ef;transition:transform .12s}
.ca-dia:not(.ca-vacio):hover{transform:translateY(-2px)}
.ca-link{text-decoration:none!important;color:inherit!important;display:block;cursor:pointer}
.ca-dia .ca-num{color:#6b7370}
.ca-g .ca-num,.ca-p .ca-num,.ca-pdte .ca-num{color:#e8f5ef}
.ca-pdte{background:#2e2814;border-color:#6b5a22}
.ca-vacio{background:transparent;border:none}
.ca-hoy{outline:2px solid #2ee59d;outline-offset:1px}
.ca-num{font-size:13px;color:#8fa9a0;font-weight:700}
.ca-eur{font-size:clamp(12px,1.4vw,20px);font-weight:800;margin-top:10px;white-space:nowrap}
.ca-g{background:#0f3326;border-color:#1f6b4e}.ca-g .ca-eur{color:#39eea6}
.ca-p{background:#3a1414;border-color:#7a2a26}.ca-p .ca-eur{color:#ff6b5e}
.ca-0 .ca-eur{color:#c9d6d1}
.ca-pend{font-size:12px;color:#e6c35c;margin-top:4px}
.ca-res{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:6px 0 16px}
.ca-box{background:#0f1c18;border:1px solid #1e332c;border-radius:12px;padding:12px 14px}
.ca-box b{display:block;font-size:22px;margin-top:4px}
.ca-box span{color:#8fa9a0;font-size:13px}
.v{color:#39eea6}.r{color:#ff6b5e}
@media (max-width:700px){.ca-dia{min-height:64px;padding:5px}.ca-eur{font-size:14px}}
</style>
"""


def eur(x, signo=True):
    s = f"{abs(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if not signo:
        return f"{s} €"
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{s} €"


def leer():
    if not ARCHIVO.exists():
        return pd.DataFrame(columns=["id", "fecha", "descripcion", "importe", "cuota", "estado", "notas",
                                     "selecciones"])
    df = pd.read_csv(ARCHIVO, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str,
                                                          "uid": str})
    if "selecciones" not in df.columns:
        df["selecciones"] = ""
    if "borrado" in df.columns:  # las borradas se guardan para sincronizar, pero no se muestran
        df = df[df["borrado"].astype(str).str.lower() != "true"]
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    return df


def guardar(df):
    d = df.copy()
    d["fecha"] = pd.to_datetime(d["fecha"]).dt.strftime("%Y-%m-%d")
    d.to_csv(ARCHIVO, index=False, encoding="utf-8-sig")
    import sync_apuestas
    sync_apuestas.sincronizar()  # que el cambio llegue al móvil
    import nube
    nube.sincronizar_en_segundo_plano()  # y a la nube, para el móvil aunque el ordenador se apague


CONFIG = Path(__file__).parent / "datos" / "apuestas_config.json"


def leer_limite():
    import json
    try:
        return float(json.loads(CONFIG.read_text(encoding="utf-8")).get("limite_mensual", 0))
    except Exception:
        return 0.0


def guardar_limite(x):
    _guardar_config(limite_mensual=x)


def anadir(descripcion, importe, cuota, notas="", fecha=None, estado="pendiente", selecciones=""):
    df = leer()
    nid = int(df["id"].max()) + 1 if not df.empty else 1
    import sync_apuestas
    import uuid
    nueva = pd.DataFrame([{"id": nid, "fecha": fecha or date.today(), "descripcion": descripcion,
                           "uid": str(uuid.uuid4()), "modificado": sync_apuestas.ahora_ms(), "borrado": False,
                           "importe": importe, "cuota": cuota, "estado": estado, "notas": notas,
                           "selecciones": selecciones}])
    guardar(pd.concat([df, nueva], ignore_index=True))


def leer_pagos():
    """Pagos entre Usuario y Amigo: importe > 0 = Usuario recibe de Amigo; < 0 = Usuario le da a Amigo."""
    return pd.read_csv(MOVS, encoding="utf-8-sig") if MOVS.exists() else pd.DataFrame(columns=["fecha", "concepto", "importe"])


def con_pagos_amigo(df, es_usuario):
    """Añade los pagos con Amigo al mes: para Usuario, recibir es ganancia y dar es pérdida; para Amigo, al revés."""
    pagos = leer_pagos()
    if pagos.empty:
        return df
    signo = 1 if es_usuario else -1
    extra = pd.DataFrame({"id": -(pd.RangeIndex(len(pagos)) + 1), "fecha": pagos["fecha"].astype(str),
                          "descripcion": [("💰 " if x * signo > 0 else "💸 ") + str(c) for x, c in zip(pagos["importe"], pagos["concepto"])],
                          "importe": 0.0, "cuota": 0.0, "estado": "extra", "notas": "",
                          "resultado": pagos["importe"].astype(float) * signo})
    extra["fecha"] = pd.to_datetime(extra["fecha"]).dt.date
    return pd.concat([df, extra], ignore_index=True)


def resultado(r):
    if r["estado"] == "ganada":
        parte = r.get("parte_usuario", 0) if hasattr(r, "get") else 0
        parte = float(parte) if pd.notna(parte) else 0.0  # en las de Amigo, menos lo que te quedas tú
        return (r["importe"] * (r["cuota"] - 1) if pd.notna(r["cuota"]) else 0.0) - parte
    if r["estado"] == "perdida":
        return -r["importe"]
    if r["estado"] == "ajuste":  # ganancia o pérdida del día puesta a mano (va en parte_usuario, con signo)
        v = r.get("parte_usuario", 0) if hasattr(r, "get") else 0
        return float(v) if pd.notna(v) else 0.0
    return 0.0


AJUSTE = "✍️ Resultado del día"


@st.dialog("Día del calendario")
def _dialogo_dia(d, es_usuario):
    """Ver lo de un día y poner a mano su ganancia o pérdida (se suma a las apuestas que ya haya ese día)."""
    import sync_apuestas
    import uuid
    nombre = "Usuario" if es_usuario else "Amigo"
    st.markdown(f"**{d:%d/%m/%Y}** · {nombre}")
    todo = leer()
    mio = todo[~_es_amigo(todo)] if es_usuario else todo[_es_amigo(todo)]
    del_dia = mio[mio["fecha"] == d].copy() if not mio.empty else mio
    ajuste = del_dia[del_dia["estado"] == "ajuste"] if not del_dia.empty else del_dia
    otras = del_dia[del_dia["estado"] != "ajuste"] if not del_dia.empty else del_dia
    if not otras.empty:
        otras["resultado"] = otras.apply(resultado, axis=1)
        for _, r in otras.iterrows():
            st.caption(f"{r['descripcion']} · {r['estado']} · {eur(r['resultado'])}")
    else:
        st.caption("No hay apuestas apuntadas este día.")
    previo = float(ajuste["parte_usuario"].iloc[0]) if not ajuste.empty else 0.0
    nota_prev = str(ajuste["notas"].iloc[0]) if not ajuste.empty and pd.notna(ajuste["notas"].iloc[0]) else ""
    tipo = st.segmented_control("Resultado", ["Ganancia", "Pérdida"],
                                default="Pérdida" if previo < 0 else "Ganancia", key="dia_tipo") or "Ganancia"
    cant = st.number_input("€", 0.0, step=1.0, format="%.2f", value=abs(previo), key="dia_eur")
    nota = st.text_input("Nota (opcional)", nota_prev, key="dia_nota", placeholder="Ej.: combinada en otra casa")
    st.caption("Se suma a las apuestas que ya tengas ese día. Para quitarlo, pon 0.")
    if st.button("Guardar", type="primary", use_container_width=True):
        poner_resultado_dia(d, es_usuario, cant if tipo == "Ganancia" else -cant, nota)
        st.rerun()


def poner_resultado_dia(d, es_usuario, valor, nota=""):
    """Guarda la ganancia/pérdida puesta a mano de un día (una por día y persona). 0 = quitarla (queda marcada como
    borrada para que el borrado llegue al móvil)."""
    import sync_apuestas
    import uuid
    crudo = pd.read_csv(ARCHIVO, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str,
                                                             "uid": str})
    for c, defecto in (("parte_usuario", 0.0), ("borrado", False), ("modificado", 0)):
        if c not in crudo.columns:
            crudo[c] = defecto
    vivo = crudo["borrado"].astype(str).str.lower() != "true"
    m = vivo & (crudo["estado"] == "ajuste") & (crudo["fecha"].astype(str) == str(d)) & (_es_amigo(crudo) != es_usuario)
    ahora = sync_apuestas.ahora_ms()
    if m.any():
        if valor == 0:
            crudo.loc[m, "borrado"] = True
        else:
            crudo.loc[m, "parte_usuario"] = valor
            crudo.loc[m, "notas"] = nota
        crudo.loc[m, "modificado"] = ahora
    elif valor != 0:
        nid = int(crudo["id"].max()) + 1 if not crudo.empty else 1
        crudo = pd.concat([crudo, pd.DataFrame([{
            "id": nid, "fecha": str(d), "descripcion": AJUSTE if es_usuario else f"Amigo · {AJUSTE}", "importe": 0.0,
            "cuota": 1.0, "estado": "ajuste", "notas": nota, "selecciones": "", "uid": str(uuid.uuid4()),
            "modificado": ahora, "borrado": False, "parte_usuario": valor}])], ignore_index=True)
    else:
        return
    crudo.to_csv(ARCHIVO, index=False, encoding="utf-8-sig")
    sync_apuestas.sincronizar()
    import nube
    nube.sincronizar_en_segundo_plano()


def mostrar(df_props=None, equipos=None):
    st.html(CSS)
    import apuestas_auto
    for c in apuestas_auto.copiar_amigo() + apuestas_auto.resolver():
        st.toast(c)
    directo(df_props, equipos)

    resumen_semanal(_ev_global())
    _qp = st.query_params
    if _qp.get("quien") == "m" and "ca_persona" not in st.session_state:
        st.session_state["ca_persona"] = "👥 Amigo"
    persona = st.segmented_control("Apuestas de", ["👤 Usuario", "👥 Amigo"], default="👤 Usuario",
                                   key="ca_persona") or "👤 Usuario"
    es_usuario = persona.endswith("Usuario")
    nombre = "Usuario" if es_usuario else "Amigo"
    todo = leer()
    df = todo[~_es_amigo(todo)] if es_usuario else todo[_es_amigo(todo)]
    df = df.copy()
    if not df.empty:
        df["resultado"] = df.apply(resultado, axis=1)
    df = con_pagos_amigo(df, es_usuario)

    hoy = date.today()
    if _qp.get("dia"):
        try:
            _d = date.fromisoformat(_qp["dia"])
            st.session_state.setdefault("ca_mes", _d.month)
            st.session_state.setdefault("ca_anio", _d.year)
            del st.query_params["dia"]
            _dialogo_dia(_d, _qp.get("quien") != "m")
        except ValueError:
            pass
    c1, c2, _ = st.columns([2, 1, 3])
    mes = c1.selectbox("Mes", range(1, 13), index=hoy.month - 1, format_func=lambda m: MESES[m - 1].capitalize(),
                       key="ca_mes")
    anio = c2.number_input("Año", 2024, 2100, hoy.year, key="ca_anio")

    dm = df[(pd.to_datetime(df["fecha"]).dt.month == mes) & (pd.to_datetime(df["fecha"]).dt.year == anio)] \
        if not df.empty else df

    # resumen del mes
    cerr = dm[dm["estado"].isin(["ganada", "perdida"])] if not dm.empty else dm
    neto = float(dm["resultado"].sum()) if not dm.empty else 0.0
    apostado = float(cerr["importe"].sum()) if not cerr.empty else 0.0
    gan = int((cerr["estado"] == "ganada").sum()) if not cerr.empty else 0
    per = int((cerr["estado"] == "perdida").sum()) if not cerr.empty else 0
    pend = int((dm["estado"] == "pendiente").sum()) if not dm.empty else 0
    acierto = f"{gan / (gan + per):.0%}" if gan + per else "–"
    roi = f"{neto / apostado:+.1%}" if apostado else "–"
    total = float(df["resultado"].sum()) if not df.empty else 0.0
    cls = lambda x: "v" if x > 0 else "r" if x < 0 else ""
    st.html(
        f'<div class="ca-res">'
        f'<div class="ca-box"><span>Balance de {nombre} · {MESES[mes - 1]}</span><b class="{cls(neto)}">{eur(neto)}</b></div>'
        f'<div class="ca-box"><span>Apostado (cerradas)</span><b>{eur(apostado, False)}</b></div>'
        f'<div class="ca-box"><span>Ganadas / perdidas</span><b>{gan} / {per}</b></div>'
        f'<div class="ca-box"><span>Acierto · rentabilidad</span><b>{acierto} · {roi}</b></div>'
        f'<div class="ca-box"><span>Pendientes</span><b>{pend}</b></div>'
        f'<div class="ca-box"><span>Balance total</span><b class="{cls(total)}">{eur(total)}</b></div>'
        f'</div>')

    # imagen del mes para compartir
    import imagen_mes
    png = imagen_mes.generar(df, nombre, int(anio), int(mes)) if not df.empty else None
    if png:
        i1, i2 = st.columns([1, 3])
        i1.download_button("📸 Descargar imagen del mes", png, file_name=f"apuestas_{nombre}_{anio}_{mes:02d}.png",
                           mime="image/png", use_container_width=True)
        with i2.expander("Ver la imagen"):
            st.image(png, width=360)

    # límite mensual (incluye pendientes: es lo que ya has puesto en juego este mes) — solo Usuario
    limite = leer_limite() if es_usuario else 0.0
    puesto = float(dm["importe"].sum()) if not dm.empty else 0.0
    l1, l2 = st.columns([3, 1])
    if limite > 0:
        frac = puesto / limite
        l1.progress(min(frac, 1.0), text=f"Límite de {MESES[mes - 1]}: {eur(puesto, False)} apostados de "
                                         f"{eur(limite, False)}")
        if frac >= 1:
            l1.error("Has llegado a tu límite de este mes.")
        elif frac >= 0.8:
            l1.warning(f"Te quedan {eur(limite - puesto, False)} para llegar a tu límite del mes.")
    elif es_usuario:
        l1.caption("Sin límite mensual. Puedes poner uno a la derecha.")
    if es_usuario:
        nuevo = l2.number_input("Límite mensual €", 0.0, step=10.0, value=limite, format="%.0f", key="ca_lim")
        if nuevo != limite:
            guardar_limite(nuevo)
            st.rerun()
        with st.expander("⚠️ Avisos de rachas malas"):
            ajustes_racha()
            st.caption("Solo cuentan tus apuestas, no las de Amigo.")
    else:
        st.caption("Apuestas de Amigo: llevan los mismos jugadores que la tuya de ese día, con su dinero y su "
                   "cuota. No cuentan en tu saldo, tu límite ni tus avisos.")

    # calendario
    celdas =[f'<div class="ca-dow">{d}</div>' for d in ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]]
    for semana in calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes):
        for d in semana:
            if d.month != mes:
                celdas.append('<div class="ca-dia ca-vacio"></div>')
                continue
            ddia = dm[dm["fecha"] == d] if not dm.empty else dm
            extra = " ca-hoy" if d == hoy else ""
            contenido = ""
            if not ddia.empty:
                n = float(ddia["resultado"].sum())
                cerradas = ddia["estado"].isin(["ganada", "perdida", "nula", "extra", "ajuste"]).any()
                p = int((ddia["estado"] == "pendiente").sum())
                if cerradas:
                    extra += " ca-g" if n > 0 else " ca-p" if n < 0 else " ca-0"
                    contenido += f'<div class="ca-eur">{eur(n)}</div>'
                if p:
                    contenido += f'<div class="ca-pend">⏳ {p} pendiente{"s" if p > 1 else ""}</div>'
                    if not cerradas:
                        extra += " ca-pdte"
            celdas.append(f'<a class="ca-link" href="?dia={d.isoformat()}&quien={"d" if es_usuario else "m"}" target="_self" '
                          f'title="Pincha para poner la ganancia o pérdida del día">'
                          f'<div class="ca-dia{extra}"><div class="ca-num">{d.day}</div>{contenido}</div></a>')
    st.html(f'<div class="ca-grid">{"".join(celdas)}</div>')
    st.caption("✍️ Pincha en un día para poner directamente su ganancia o pérdida.")

    # evolución del saldo (todas las apuestas cerradas)
    if not df.empty and df["estado"].isin(["ganada", "perdida"]).any():
        import plotly.graph_objects as go
        s = (df[df["estado"].isin(["ganada", "perdida", "nula", "extra", "ajuste"])].groupby("fecha")["resultado"].sum()
             .sort_index().cumsum().reset_index())
        s["fecha"] = pd.to_datetime(s["fecha"])
        s = pd.concat([pd.DataFrame([{"fecha": s["fecha"].min() - pd.Timedelta(days=1), "resultado": 0.0}]), s])
        color = "#2ee59d" if s["resultado"].iloc[-1] >= 0 else "#ff5a4e"
        fig = go.Figure(go.Scatter(x=s["fecha"], y=s["resultado"], mode="lines+markers", line=dict(color=color, width=3),
                                   fill="tozeroy", fillcolor=color + "22",
                                   hovertemplate="%{x|%d/%m/%Y}: %{y:+.2f} €<extra></extra>"))
        fig.add_hline(y=0, line_dash="dot", line_color="#666")
        fig.update_layout(height=260, margin=dict(l=0, r=0, t=30, b=0), title=f"Evolución del saldo de {nombre}",
                          yaxis_title="€", xaxis=dict(tickformat="%d/%m", dtick=86400000))
        st.plotly_chart(fig, use_container_width=True)

    # lista del mes (editable)
    st.subheader(f"Apuestas de {nombre} · {MESES[mes - 1]}")
    if dm.empty:
        st.caption("No hay apuestas este mes.")
    else:
        extras = dm[dm["estado"].isin(["extra", "ajuste"])]
        for _, x in extras.iterrows():
            st.caption(f"💰 {pd.Timestamp(x['fecha']):%d/%m} · {x['descripcion']}: {eur(x['resultado'])}")
        vista = dm[~dm["estado"].isin(["extra", "ajuste"])].sort_values(["fecha", "id"])[["id", "fecha", "descripcion", "importe", "cuota",
                                                                           "estado", "notas"]]
        editado = st.data_editor(
            vista, hide_index=True, use_container_width=True, key=f"ca_ed_{nombre}_{anio}_{mes}",
            column_config={
                "id": st.column_config.NumberColumn("Nº", disabled=True, width="small"),
                "fecha": st.column_config.DateColumn("Día", format="DD/MM/YYYY"),
                "descripcion": st.column_config.TextColumn("Apuesta", width="large"),
                "importe": st.column_config.NumberColumn("Importe €", format="%.2f", min_value=0),
                "cuota": st.column_config.NumberColumn("Cuota", format="%.2f", min_value=1),
                "estado": st.column_config.SelectboxColumn("Estado", options=ESTADOS),
                "notas": st.column_config.TextColumn("Notas")})
        if st.button("Guardar cambios"):
            import sync_apuestas
            base = leer().set_index("id")
            antes = base.copy()
            base.update(editado.set_index("id"))
            cols = ["fecha", "descripcion", "importe", "cuota", "estado", "notas"]
            cambiadas = [i for i in base.index if not antes.loc[i, cols].astype(str).equals(base.loc[i, cols].astype(str))]
            base.loc[cambiadas, "modificado"] = sync_apuestas.ahora_ms()
            guardar(base.reset_index())
            st.rerun()

    editar_finalizar(df[~df["estado"].isin(["extra", "ajuste"])] if not df.empty else df, nombre)
    if es_usuario:
        cuentas_amigo()

    with st.expander("➕ Añadir apuesta"):
        with st.form("ca_nueva", clear_on_submit=True):
            f1, f2, f3, f4 = st.columns([2, 4, 2, 2])
            fecha = f1.date_input("Día", hoy, format="DD/MM/YYYY")
            desc = f2.text_input("Apuesta", placeholder="Ej.: Maxey menos de 27,5 puntos")
            imp = f3.number_input("Importe €", 0.0, step=1.0, format="%.2f")
            cuota = f4.number_input("Cuota", 1.0, step=0.01, format="%.2f")
            estado = st.radio("Estado", ESTADOS, horizontal=True)
            if st.form_submit_button("Añadir") and imp > 0:
                if not es_usuario and not desc.strip().lower().startswith("amigo"):
                    desc = f"Amigo · {desc}".strip(" ·")
                anadir(desc, imp, cuota, fecha=fecha, estado=estado)
                st.rerun()


def calculadora():
    """Compara apostar a varias selecciones por separado o en una combinada."""
    with st.expander("🧮 Calculadora: ¿individuales o combinada?"):
        c1, c2 = st.columns([3, 1])
        texto = c1.text_input("Cuotas (separadas por espacios o punto y coma)", "1,80; 1,80; 1,80; 1,80",
                              key="calc_cuotas")
        total = c2.number_input("Dinero total €", 0.0, value=10.0, step=1.0, format="%.2f", key="calc_total")
        try:
            cuotas = [float(x.replace(",", ".")) for x in texto.replace(";", " ").split() if x.strip()]
        except ValueError:
            st.error("Escribe las cuotas con números, por ejemplo: 1,80; 2,10; 1,65")
            return
        cuotas = [c for c in cuotas if c > 1]
        n = len(cuotas)
        if n < 2 or total <= 0:
            st.caption("Pon al menos dos cuotas mayores que 1 y el dinero total.")
            return
        cada = total / n
        comb = 1.0
        for c in cuotas:
            comb *= c
        orden = sorted(cuotas)
        filas = []
        for k in range(n, -1, -1):
            peor = sum(orden[:k]) * cada - total          # aciertan las de cuota más baja
            mejor = sum(orden[n - k:]) * cada - total if k else -total  # aciertan las de cuota más alta
            ind = eur(peor) if abs(mejor - peor) < 0.005 else f"{eur(peor)} a {eur(mejor)}"
            filas.append({"Aciertos": f"{k} de {n}", f"Individuales ({eur(cada, False)} cada una)": ind,
                          f"Combinada (cuota {comb:.2f})": eur(comb * total - total) if k == n else eur(-total)})
        st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True)
        st.caption("Ganancia o pérdida sobre el dinero total. Con cuotas distintas, lo que ganas con las individuales "
                   "depende de cuáles aciertes: por eso sale un intervalo.")


# ---------------------------------------------------------------- en directo
CSS_DIR = """
<style>
.dv-bet{background:#0f1c18;border:1px solid #1e332c;border-radius:16px;padding:14px 16px;margin-bottom:12px;color:#e8f5ef}
.dv-head{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:4px}
.dv-tit{font-weight:800;font-size:16px}
.dv-est{font-weight:800;border-radius:999px;padding:3px 12px;font-size:13px}
.dv-sel{display:grid;grid-template-columns:minmax(150px,1.3fr) 2fr minmax(140px,1.2fr);gap:12px;align-items:center;
  padding:8px 0;border-top:1px solid #1e332c;font-size:14px}
.dv-bar{height:10px;background:#1b2723;border-radius:6px;overflow:hidden}
.dv-fill{height:100%;border-radius:6px}
.dv-mini{color:#8fa9a0;font-size:12px;margin-top:3px}
.dv-tag{font-weight:700;text-align:right}
@media (max-width:700px){.dv-sel{grid-template-columns:1fr}.dv-tag{text-align:left}}
</style>
"""
_COMP = {"PTS": ["PTS"], "REB": ["REB"], "AST": ["AST"], "FG3M": ["FG3M"], "STL": ["STL"], "BLK": ["BLK"],
         "PRA": ["PTS", "REB", "AST"], "PTS+AST": ["PTS", "AST"], "PTS+REB": ["PTS", "REB"], "REB+AST": ["REB", "AST"]}


@st.cache_data(ttl=45, show_spinner=False)
def _vivo():
    import live_nba
    try:
        return live_nba.en_directo()
    except Exception:
        return None


def _estado_sel(s, vivo, equipos):
    """(estado, texto, valor, color) de una selección; estado en espera / juego / ok / ko / pasado."""
    linea, mas = float(s["linea"]), s["lado"] == "Mas"
    eq = s.get("equipo") or equipos.get(s["player_id"])
    hora = ""
    if s.get("inicio_utc"):
        hora = pd.Timestamp(s["inicio_utc"]).tz_convert("Europe/Madrid").strftime("%H:%M")
    if not vivo or s["fecha_us"] > vivo["fecha"]:
        return "espera", "⏳ Empieza " + (f"a las {hora}" if hora else "más tarde"), None, "#8fa9a0"
    if s["fecha_us"] < vivo["fecha"]:
        return "pasado", "Terminado: se resuelve con las estadísticas", None, "#8fa9a0"
    p = vivo["partidos"].get(eq)
    if not p:
        return "espera", "No encuentro su partido en el marcador de hoy", None, "#8fa9a0"
    if p["estado"] == 1:
        h = pd.Timestamp(p["inicio_utc"]).tz_convert("Europe/Madrid").strftime("%H:%M")
        return "espera", f"⏳ Empieza a las {h}", None, "#8fa9a0"
    j = vivo["jugadores"].get(s["player_id"], {})
    v = sum(j.get(c, 0) for c in _COMP.get(s["mercado"], ["PTS"]))
    fin = p["estado"] == 3
    reloj = "Final" if fin else p["texto"]
    if mas:
        if v > linea:
            return "ok", f"✅ Cumplida · {reloj}", v, "#2ee59d"
        if fin:
            return "ko", f"❌ Se quedó en {v:g} · Final", v, "#ff5a4e"
        return "juego", f"🔴 {reloj} · le faltan {linea - v + 0.5:g}", v, "#f2c14e"
    if v > linea:
        return "ko", f"❌ Pasó la línea · {reloj}", v, "#ff5a4e"
    if fin:
        return "ok", "✅ Cumplida · Final", v, "#2ee59d"
    return "juego", f"🔴 {reloj} · margen {linea - v:g}", v, "#2ee59d" if linea - v >= 3 else "#f2c14e"


def directo(df_props, equipos):
    """Panel «En directo»: cómo van tus apuestas pendientes (se actualiza solo cada minuto)."""
    import json
    df = leer()
    pend = df[df["estado"] == "pendiente"] if not df.empty else df
    if pend.empty:
        return
    equipos = equipos or {}
    st.markdown("### 🔴 Tus apuestas en directo")

    @st.fragment(run_every=60)
    def _panel():
        vivo = _vivo()
        con = pend[pend["selecciones"].fillna("").str.strip() != ""]
        if vivo is None:
            st.caption("No se ha podido leer el marcador de la NBA ahora mismo; se reintenta en un minuto.")
        bloques = []
        for _, b in con.iterrows():
            sels = json.loads(b["selecciones"])
            filas, estados = [], []
            for s in sels:
                est, txt, v, col = _estado_sel(s, vivo, equipos)
                estados.append(est)
                lado = "Más" if s["lado"] == "Mas" else "Menos"
                linea = float(s["linea"])
                if v is None:
                    barra = '<div class="dv-mini">todavía sin datos</div>'
                else:
                    pct = min(v / (linea + 0.5), 1) * 100 if linea > 0 else 100
                    barra = (f'<div class="dv-bar"><div class="dv-fill" style="width:{pct:.0f}%;background:{col}">'
                             f'</div></div><div class="dv-mini">lleva <b>{v:g}</b> · línea {linea:g} '
                             f'{s["mercado"]}</div>')
                filas.append(f'<div class="dv-sel"><div><b>{html.escape(s["jugador"])}</b><br>'
                             f'<span class="dv-mini">{lado} {linea:g} {s["mercado"]}</span></div>'
                             f'<div>{barra}</div><div class="dv-tag" style="color:{col}">{txt}</div></div>')
            if "ko" in estados:
                tot, ctot = "❌ Perdida", "#ff5a4e"
            elif estados and all(e == "ok" for e in estados):
                tot, ctot = "✅ Ganada (se confirma con las estadísticas)", "#2ee59d"
            elif "juego" in estados or "ok" in estados:
                tot, ctot = f"🔴 En juego · {estados.count('ok')} de {len(estados)} cumplidas", "#f2c14e"
            else:
                tot, ctot = "⏳ Sin empezar", "#8fa9a0"
            bloques.append(
                f'<div class="dv-bet"><div class="dv-head"><span class="dv-tit">'
                f'{"👥 Amigo" if str(b["descripcion"]).strip().lower().startswith("amigo") else "👤 Usuario"} · '
                f'{eur(b["importe"], False)} a {b["cuota"]:.2f}</span>'
                f'<span class="dv-est" style="background:{ctot}22;color:{ctot}">{tot}</span></div>'
                + "".join(filas) + "</div>")
        if bloques:
            st.html(CSS_DIR + "".join(bloques))
            st.caption("Se actualiza solo cada minuto con el marcador oficial de la NBA (no gasta consultas).")

    _panel()

    # apuestas pendientes sin selecciones: dejar añadirlas para poder seguirlas
    sin = pend[pend["selecciones"].fillna("").str.strip() == ""]
    if not sin.empty and df_props is not None and not df_props.empty:
        with st.expander(f"➕ Añade los jugadores de {len(sin)} apuesta(s) para seguirlas en directo"):
            opciones = {}
            for _, r in df_props.iterrows():
                lado = "Más" if r["lado"] == "Mas" else "Menos"
                opciones[f"{r['jugador']} · {lado} {r['linea']:g} {r['mercado']} · {r['equipo']} vs {r['rival']}"] = r
            for _, b in sin.iterrows():
                st.markdown(f"**{b['descripcion']}** · {eur(b['importe'], False)} a {b['cuota']:.2f}")
                elegidas = st.multiselect("Selecciones de esta apuesta", list(opciones), key=f"dv_sel_{b['id']}",
                                          placeholder="Escribe el nombre del jugador…")
                if elegidas and st.button("Guardar selecciones", key=f"dv_ok_{b['id']}"):
                    sels = [{"player_id": int(r["player_id"]), "jugador": r["jugador"], "fecha_us": r["fecha_us"],
                             "equipo": r["equipo"], "rival": r["rival"], "inicio_utc": r["inicio_utc"],
                             "mercado": r["mercado"], "lado": r["lado"], "linea": float(r["linea"])}
                            for r in (opciones[e] for e in elegidas)]
                    todo = leer()
                    todo.loc[todo["id"] == b["id"], "selecciones"] = json.dumps(sels, ensure_ascii=False)
                    guardar(todo)
                    st.rerun()


# ---------------------------------------------------------------- resumen de la mañana y rachas
def _config():
    import json
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _guardar_config(**cambios):
    import json
    c = _config()
    c.update(cambios)
    CONFIG.write_text(json.dumps(c), encoding="utf-8")


def _es_amigo(df):
    return df["descripcion"].fillna("").str.strip().str.lower().str.startswith("amigo")


def racha():
    """(perdidas seguidas, balance de los últimos 7 días) de TUS apuestas (sin contar las de Amigo)."""
    df = leer()
    if df.empty:
        return 0, 0.0
    df = df[~_es_amigo(df) & df["estado"].isin(["ganada", "perdida"])].copy()
    if df.empty:
        return 0, 0.0
    df["resultado"] = df.apply(resultado, axis=1)
    df = df.sort_values(["fecha", "id"])
    seguidas = 0
    for e in reversed(df["estado"].tolist()):
        if e != "perdida":
            break
        seguidas += 1
    desde = date.today() - pd.Timedelta(days=6)
    semana = float(df[df["fecha"] >= desde]["resultado"].sum())
    return seguidas, semana


def aviso_racha():
    """Aviso suave si llevas varias perdidas seguidas o has perdido más de lo que marcaste en la semana."""
    c = _config()
    max_seg, max_sem = int(c.get("aviso_racha", 3)), float(c.get("aviso_semana", 20))
    seguidas, semana = racha()
    msgs = []
    if max_seg and seguidas >= max_seg:
        msgs.append(f"llevas <b>{seguidas} apuestas perdidas seguidas</b>")
    if max_sem and semana <= -max_sem:
        msgs.append(f"esta semana vas <b>{eur(semana)}</b>")
    if msgs:
        st.html('<div style="background:#2e2814;border:1px solid #6b5a22;border-radius:14px;padding:12px 16px;'
                'color:#f6e3a1;font-size:15px;margin-bottom:10px">⚠️ Ojo: ' + " y ".join(msgs) +
                '. Es el momento en que más fácil es apostar de más para recuperar: quizá toca parar un día '
                'o bajar el importe.</div>')


def ajustes_racha():
    c = _config()
    a, b = st.columns(2)
    n = a.number_input("Avisarme tras X perdidas seguidas (0 = nunca)", 0, 20, int(c.get("aviso_racha", 3)),
                       key="cf_racha")
    m = b.number_input("Avisarme si pierdo más de X € en 7 días (0 = nunca)", 0.0, 10000.0,
                       float(c.get("aviso_semana", 20)), step=5.0, format="%.0f", key="cf_semana")
    if n != int(c.get("aviso_racha", 3)) or m != float(c.get("aviso_semana", 20)):
        _guardar_config(aviso_racha=int(n), aviso_semana=float(m))
        st.rerun()


def resumen_manana(ev):
    """Recuadro con lo que pasó anoche: tus apuestas (y las de Amigo) y cómo fueron las propuestas."""
    ayer = date.today() - pd.Timedelta(days=1)
    df = leer()
    trozos = []
    if not df.empty:
        b = df[df["fecha"] == ayer].copy()
        if not b.empty:
            b["resultado"] = b.apply(resultado, axis=1)
            b["quien"] = _es_amigo(b).map({True: "Amigo", False: "Usuario"})
            for _, r in b.sort_values("quien").iterrows():
                if r["estado"] == "ganada":
                    t = f'✅ ganada, <b style="color:#2ee59d">{eur(r["resultado"])}</b>'
                elif r["estado"] == "perdida":
                    t = f'❌ perdida, <b style="color:#ff5a4e">{eur(r["resultado"])}</b>'
                elif r["estado"] == "nula":
                    t = "➖ nula"
                elif r["estado"] == "ajuste":
                    t = f'✍️ resultado del día, <b>{eur(r["resultado"])}</b>'
                else:
                    t = "⏳ aún pendiente"
                quien = "👥 Amigo" if r["quien"] == "Amigo" else "👤 Usuario"
                trozos.append(f'{quien}: {t}')

    pagos = leer_pagos()
    if not pagos.empty:
        for _, p in pagos[pagos["fecha"].astype(str) == ayer.strftime("%Y-%m-%d")].iterrows():
            x = float(p["importe"])
            trozos.append(f'🤝 {"Amigo te dio" if x > 0 else "Le diste a Amigo"} '
                          f'<b style="color:{"#2ee59d" if x > 0 else "#ff5a4e"}">{eur(x)}</b>')
    if ev is not None and not ev.empty:
        e = ev[(ev["fecha_us"] == ayer.strftime("%Y-%m-%d")) & ev["resultado"].isin(["acierto", "fallo"])]
        for nota, nombre in (("MUY BUENA", "Muy buenas"), ("BUENA", "Buenas")):
            g = e[e["nota"] == nota]
            if len(g):
                trozos.append(f'{nombre} del Prop Lab: <b>{int((g["resultado"] == "acierto").sum())} de {len(g)}</b> '
                              f'acertadas')
    if not trozos:
        return
    st.html('<div style="background:linear-gradient(135deg,#10261f,#0c1916);border:1px solid #1e332c;'
            'border-radius:14px;padding:12px 16px;color:#e8f5ef;font-size:15px;margin-bottom:10px">'
            f'<b>☀️ Anoche ({ayer:%d/%m})</b> · ' + " · ".join(trozos) + "</div>")



# ---------------------------------------------------------------- finalizar y editar
def editar_finalizar(df, nombre):
    """Finalizar una apuesta (preguntando si cambió la cuota) o editar cualquiera, sea del día que sea."""
    import sync_apuestas
    st.subheader("✏️ Finalizar o editar")
    if df.empty:
        st.caption("No hay apuestas.")
        return
    pend = df[df["estado"] == "pendiente"]
    if not pend.empty:
        st.warning(f"Tienes {len(pend)} apuesta(s) de {nombre} por finalizar. Si algún jugador no jugó, la cuota final "
                   "suele cambiar: pon la que te dio tu casa.")
    d = df.sort_values(["fecha", "id"], ascending=False)
    etiquetas = {int(r["id"]): (f"{'⏳ ' if r['estado'] == 'pendiente' else ''}{pd.Timestamp(r['fecha']):%d/%m} · "
                                f"{r['descripcion']} · {eur(r['importe'], False)} a {r['cuota']:.2f} · {r['estado']}")
                 for _, r in d.iterrows()}
    elegida = st.selectbox("Apuesta", list(etiquetas), format_func=etiquetas.get, key=f"ed_sel_{nombre}")
    r = d[d["id"] == elegida].iloc[0]
    if isinstance(r.get("notas"), str) and r["notas"].strip():
        st.caption(f"Notas: {r['notas']}")
    with st.form(f"ed_form_{nombre}_{elegida}"):
        c1, c2, c3 = st.columns(3)
        estado = c1.radio("Resultado", ESTADOS, index=ESTADOS.index(r["estado"]) if r["estado"] in ESTADOS else 0,
                          horizontal=False)
        cuota = c2.number_input("Cuota final (cámbiala si varió)", 1.0, value=float(r["cuota"]), step=0.01,
                                format="%.2f")
        importe = c3.number_input("Importe €", 0.0, value=float(r["importe"]), step=0.5, format="%.2f")
        c4, c5 = st.columns([1, 3])
        fecha = c4.date_input("Día", pd.Timestamp(r["fecha"]).date(), format="DD/MM/YYYY")
        desc = c5.text_input("Apuesta", str(r["descripcion"]))
        if estado == "ganada":
            st.caption(f"Con cuota {cuota:.2f}: cobras {eur(importe * cuota, False)}, ganancia {eur(importe * (cuota - 1))}.")
        parte = 0.0
        b1, b2 = st.columns([1, 1])
        ok = b1.form_submit_button("✅ Guardar", type="primary")
        borrar = b2.form_submit_button("🗑 Borrar apuesta")
    if ok or borrar:
        todo = pd.read_csv(ARCHIVO, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str,
                                                                   "uid": str})
        m = todo["id"] == elegida
        if borrar:
            todo.loc[m, "borrado"] = True
        else:
            todo.loc[m, ["estado", "cuota", "importe", "fecha", "descripcion"]] = [estado, cuota, importe, str(fecha), desc]
            if "parte_usuario" not in todo.columns:
                todo["parte_usuario"] = 0.0
            todo.loc[m, "parte_usuario"] = parte if estado == "ganada" else 0.0
        todo.loc[m, "modificado"] = sync_apuestas.ahora_ms()
        todo.to_csv(ARCHIVO, index=False, encoding="utf-8-sig")
        sync_apuestas.sincronizar()
        st.toast("Apuesta borrada" if borrar else "Apuesta guardada")
        st.rerun()


# ---------------------------------------------------------------- pagos con Amigo
MOVS = Path(__file__).parent / "datos" / "cuentas_amigo.csv"


def cuentas_amigo():
    st.subheader("🤝 Pagos con Amigo")
    st.caption("Lo que recibes de Amigo cuenta como ganancia tuya ese día y lo que le das, como pérdida "
               "(para Amigo, al revés). Sus apuestas cuentan solo en su balance.")
    pagos = leer_pagos()
    neto = float(pagos["importe"].sum()) if not pagos.empty else 0.0
    c1, c2 = st.columns(2)
    c1.metric("Has recibido de Amigo", eur(float(pagos[pagos["importe"] > 0]["importe"].sum()) if not pagos.empty else 0, False))
    c2.metric("Le has dado", eur(-float(pagos[pagos["importe"] < 0]["importe"].sum()) if not pagos.empty else 0, False),
              f"neto {eur(neto)}", delta_color="off")
    with st.form("mov_amigo", clear_on_submit=True):
        a, b, c, d = st.columns([2, 2, 3, 2])
        quien = a.radio("Pago", ["Amigo me dio", "Le di a Amigo"])
        imp = b.number_input("€", 0.0, step=1.0, format="%.2f")
        conc = c.text_input("Concepto", placeholder="Ej.: parte del premio del 30/11")
        fecha = d.date_input("Día", date.today(), format="DD/MM/YYYY")
        if st.form_submit_button("Apuntar") and imp > 0:
            nuevo = pd.DataFrame([{"fecha": str(fecha), "concepto": conc or quien,
                                   "importe": imp if quien == "Amigo me dio" else -imp}])
            pd.concat([pagos, nuevo]).to_csv(MOVS, index=False, encoding="utf-8-sig")
            import nube
            nube.sincronizar_en_segundo_plano()
            st.rerun()
    if not pagos.empty:
        t = pagos.copy().sort_values("fecha", ascending=False)
        t["Día"] = pd.to_datetime(t["fecha"]).dt.strftime("%d/%m")
        t["Para ti"] = t["importe"].map(lambda x: eur(float(x)))
        st.dataframe(t[["Día", "concepto", "Para ti"]].rename(columns={"concepto": "Concepto"}), hide_index=True,
                     use_container_width=True)


# ---------------------------------------------------------------- resumen semanal
def _semana(lunes, ev=None):
    """Datos de la semana que empieza en [lunes]: balance de cada uno (con pagos), mejor/peor apuesta y Muy buenas."""
    domingo = lunes + pd.Timedelta(days=6)
    todo = leer()
    out = {}
    for es_usuario, nombre in ((True, "Usuario"), (False, "Amigo")):
        d = todo[~_es_amigo(todo)] if es_usuario else todo[_es_amigo(todo)]
        d = d.copy()
        if not d.empty:
            d["resultado"] = d.apply(resultado, axis=1)
        d = con_pagos_amigo(d, es_usuario)
        if not d.empty:
            f = pd.to_datetime(d["fecha"]).dt.date
            d = d[(f >= lunes) & (f <= domingo)]
        cerr = d[d["estado"].isin(["ganada", "perdida"])] if not d.empty else d
        out[nombre] = {"neto": float(d["resultado"].sum()) if not d.empty else 0.0,
                       "ganadas": int((cerr["estado"] == "ganada").sum()) if not cerr.empty else 0,
                       "perdidas": int((cerr["estado"] == "perdida").sum()) if not cerr.empty else 0,
                       "mejor": cerr.loc[cerr["resultado"].idxmax()] if not cerr.empty else None,
                       "peor": cerr.loc[cerr["resultado"].idxmin()] if not cerr.empty else None}
    if ev is not None and not ev.empty:
        f = pd.to_datetime(ev["fecha_us"]).dt.date
        e = ev[(f >= lunes) & (f <= domingo) & ev["resultado"].isin(["acierto", "fallo"]) & (ev["nota"] == "MUY BUENA")]
        out["muy"] = (int((e["resultado"] == "acierto").sum()), len(e))
    return out


def resumen_semanal(ev=None, arriba=False):
    """Esta semana y la pasada. Con arriba=True solo se enseña los lunes (resumen de la semana pasada)."""
    hoy = date.today()
    lunes = hoy - pd.Timedelta(days=hoy.weekday())
    if arriba:
        if hoy.weekday() != 0:
            return
        periodos = [("📅 Semana pasada", lunes - pd.Timedelta(days=7))]
    else:
        periodos = [("📅 Esta semana", lunes), ("Semana pasada", lunes - pd.Timedelta(days=7))]
    cajas = []
    for titulo, ini in periodos:
        s = _semana(ini, ev)
        dg, mt = s["Usuario"], s["Amigo"]
        col = "#2ee59d" if dg["neto"] > 0 else "#ff5a4e" if dg["neto"] < 0 else "#e8f5ef"
        lineas = [f'👤 Usuario: <b style="color:{col}">{eur(dg["neto"])}</b> · {dg["ganadas"]} ganadas / {dg["perdidas"]} perdidas']
        if dg["mejor"] is not None and dg["mejor"]["resultado"] > 0:
            lineas.append(f'🏆 Mejor: {html.escape(str(dg["mejor"]["descripcion"]))[:40]} ({eur(dg["mejor"]["resultado"])})')
        if dg["peor"] is not None and dg["peor"]["resultado"] < 0:
            lineas.append(f'💥 Peor: {html.escape(str(dg["peor"]["descripcion"]))[:40]} ({eur(dg["peor"]["resultado"])})')
        if "muy" in s and s["muy"][1]:
            lineas.append(f'🧪 Muy buenas: {s["muy"][0]} de {s["muy"][1]} acertadas')
        if mt["neto"] or mt["ganadas"] or mt["perdidas"]:
            lineas.append(f'👥 Amigo: {eur(mt["neto"])}')
        rango = f'{ini:%d/%m} – {(ini + pd.Timedelta(days=6)):%d/%m}'
        cajas.append(f'<div style="background:#0f1c18;border:1px solid #1e332c;border-radius:14px;padding:12px 16px;'
                     f'color:#e8f5ef;font-size:14px;flex:1;min-width:260px"><b>{titulo}</b> <span style="color:#8fa9a0">'
                     f'{rango}</span><br>' + "<br>".join(lineas) + "</div>")
    st.html('<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:10px">' + "".join(cajas) + "</div>")


def _ev_global():
    """Evaluación del seguimiento (para las Muy buenas del resumen semanal)."""
    try:
        import seguimiento
        return seguimiento.evaluar(pd.read_csv(Path(__file__).parent / "datos" / "2026-27" / "partidos_jugadores.csv",
                                               encoding="utf-8-sig"))
    except Exception:
        return None
