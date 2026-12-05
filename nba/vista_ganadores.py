"""Pestaña «🏆 Ganadores» de la web NBA: el más probable de cada partido que no ha empezado, por día.

Probabilidad = media sin margen de las casas (las 5 de PropLine) de la última descarga de ganador
(datos/cuotas/cuotas_historial.csv; se baja con «Bajar cuotas», 1 petición de PropLine). Arriba, cuánto ha
acertado el favorito hasta ahora (vista_aciertos.banda_favorito).
"""
from datetime import datetime, timezone
from html import escape
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import vista_aciertos

MADRID = ZoneInfo("Europe/Madrid")
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
CSS = """<style>
.gn-head{background:radial-gradient(circle at 85% 0%,#1d5a45 0,#0f2a22 38%,#0b1714 100%);border:1px solid #1d3a31;
  border-radius:20px;padding:20px 24px;margin:4px 0 14px}
.gn-head h2{margin:0;color:#eafff6;font-size:28px;font-weight:800;padding:0}
.gn-head p{margin:6px 0 0;color:#9fc7b8;font-size:14px}
.gn-dia{background:#0f1c18;border:1px solid #1e332c;border-radius:18px;padding:14px 20px 6px;margin-bottom:16px;color:#e8f5ef}
.gn-cab{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.gn-cab h3{margin:0;font-size:21px;font-weight:800;color:#eafff6;padding:0}
.gn-n{margin-left:auto;color:#8fa9a0;font-size:13px}
.gn-fila{display:grid;grid-template-columns:80px 1fr 130px;gap:12px;align-items:center;padding:11px 0;border-top:1px solid #1b2723}
.gn-hora{color:#f2d16b;font-weight:700;font-size:14px}
.gn-fav{font-size:18px;font-weight:800;color:#38f0a8}
.gn-rival{color:#8fa9a0;font-size:13px;margin-top:2px}
.gn-pct{text-align:right;font-size:22px;font-weight:900;color:#e8f5ef}
.gn-barra{height:8px;border-radius:5px;background:#1b2723;overflow:hidden;margin-top:5px}
.gn-barra i{display:block;height:100%;border-radius:5px;background:#2ee59d}
.gn-sede{display:inline-block;font-size:11px;font-weight:800;border-radius:6px;padding:1px 6px;margin-left:6px;
  vertical-align:middle;background:#1b2d27;color:#9fc7b8}
.gn-aviso{color:#7d958c;font-size:12px;margin-top:8px}
</style>"""


def proximos(hist):
    """Un registro por partido sin empezar: favorito, rival, probabilidad, sede y nº de casas."""
    if not hist.exists():
        return pd.DataFrame()
    c = pd.read_csv(hist, encoding="utf-8-sig")
    c = c[c.mercado.eq("ganador")]
    ahora = pd.Timestamp(datetime.now(timezone.utc))
    c = c[pd.to_datetime(c.inicio_utc, utc=True) > ahora]
    if c.empty:
        return pd.DataFrame()
    c = c[c.descargado_utc.eq(c.groupby(["inicio_utc", "local", "visitante"]).descargado_utc.transform("max"))]
    filas = []
    for (ini, loc, vis), g in c.groupby(["inicio_utc", "local", "visitante"]):
        ps = []
        for _, gc in g.groupby("casa"):
            ql, qv = gc[gc.opcion.eq(loc)].cuota.mean(), gc[gc.opcion.eq(vis)].cuota.mean()
            if ql > 1 and qv > 1:
                ps.append((1 / ql) / (1 / ql + 1 / qv))
        if not ps:
            continue
        p = sum(ps) / len(ps)
        fav_local = p >= 0.5
        hora = pd.Timestamp(ini).tz_convert(MADRID)
        # la noche de la NBA (fecha de EE. UU.): un partido a la 01:10 en España es de «esta noche»
        filas.append({"hora": hora, "dia": pd.Timestamp(ini).tz_convert("America/New_York").date(), "favorito": loc if fav_local else vis,
                      "rival": vis if fav_local else loc, "p": p if fav_local else 1 - p,
                      "en_casa": fav_local, "casas": len(ps), "bajado": g.descargado_utc.iloc[0]})
    return pd.DataFrame(filas)


def mostrar(hist, hoja):
    st.html(CSS)
    vista_aciertos.banda_favorito(hoja.get("nba_ganador", {}), "la NBA")
    p = proximos(hist)
    if p.empty:
        st.info("No hay cuotas de ganador de partidos que no hayan empezado. Pulsa «Bajar cuotas» en la barra de la "
                "izquierda: ahora trae también el ganador de cada partido (1 petición más de PropLine).")
        return
    hoy = datetime.now(MADRID).date()
    nombre = lambda d: ("Esta noche" if d == hoy else "Mañana por la noche" if (d - hoy).days == 1
                        else f"Noche del {DIAS[d.weekday()]} {d:%d/%m}")
    bajado = pd.Timestamp(p.bajado.max(), tz="UTC").tz_convert(MADRID)
    st.html(f'<div class="gn-head"><h2>🏆 Más probable que gane</h2><p>{len(p)} partidos · media sin margen de '
            f'{int(p.casas.max())} casas · cuotas bajadas el {bajado:%d/%m a las %H:%M}</p></div>')
    for dia, g in p.sort_values("hora").groupby("dia"):
        filas = "".join(
            f'<div class="gn-fila"><div class="gn-hora">🕐 {r.hora:%H:%M}</div>'
            f'<div><div class="gn-fav">🏆 {escape(r.favorito)}<span class="gn-sede">{"EN CASA" if r.en_casa else "FUERA"}'
            f'</span></div><div class="gn-rival">vs {escape(r.rival)} ({100 * (1 - r.p):.0f} %)</div></div>'
            f'<div class="gn-pct">{100 * r.p:.0f} %<div class="gn-barra"><i style="width:{100 * r.p:.0f}%"></i></div></div></div>'
            for r in g.itertuples())
        st.html(CSS + f'<div class="gn-dia"><div class="gn-cab"><h3>{nombre(dia)}</h3>'
                      f'<span class="gn-n">{len(g)} partido{"s" if len(g) != 1 else ""}</span></div>{filas}</div>')
    st.html(CSS + '<div class="gn-aviso">Es la probabilidad del mercado, no una recomendación: con un 70 %, el favorito '
                  'pierde 3 de cada 10. Cuánto ha acertado de verdad, en «📊 Aciertos».</div>')
