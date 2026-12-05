"""Prop Lab Tenis (interfaz, mismo estilo que el Prop Lab NBA).
Abrir: doble clic en el icono «Tenis Prop Lab» (tenis/abrir_interfaz.bat, puerto 8502; la NBA usa el 8501)."""
import html
import importlib
import socket
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import cuotas
import lab
import seguimiento

import sys  # noqa: E402
sys.path.append(str(Path(__file__).parent.parent / "nba"))
import aciertos  # noqa: E402  (nba/aciertos.py: hoja común NBA + tenis)
import vista_aciertos  # noqa: E402

for _m in (cuotas, lab, seguimiento, aciertos, vista_aciertos):  # los cambios en el código se ven sin reiniciar
    importlib.reload(_m)

AQUI = Path(__file__).parent
for _c in (AQUI / "datos", AQUI.parent / "nba" / "datos" / "props"):  # primera vez: crear las carpetas de datos
    _c.mkdir(parents=True, exist_ok=True)
MADRID = ZoneInfo("Europe/Madrid")
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MERCADO = {"totals": "Juegos totales", "spreads": "Hándicap de juegos", "player_games_won": "Juegos del jugador",
           "total_sets": "Número de sets"}
SUP_EN = {"Dura": "Hard", "Tierra": "Clay", "Hierba": "Grass"}
SUP_COLOR = {"Tierra": ("#3a2014", "#ff9b6a"), "Hierba": ("#13321f", "#6be38f"), "Dura": ("#142538", "#7ab8ff")}
GIRA_COLOR = {"ATP": "#7ab8ff", "WTA": "#f28cc6", "Challenger": "#f2d16b"}

st.set_page_config(page_title="Prop Lab Tenis", page_icon="🎾", layout="wide")

CSS = """<style>
button[data-baseweb="tab"] p{font-size:15px;font-weight:700}
button[data-baseweb="tab"]{padding:10px 14px}
div[data-baseweb="tab-highlight"]{height:3px;border-radius:3px}
.block-container{padding-top:2.2rem}
section[data-testid="stSidebar"] div[data-testid="stMetricValue"]{font-size:30px;font-weight:800;color:#2ee59d}
section[data-testid="stSidebar"] button{width:100%}
div[data-testid="stExpander"] details{border-radius:14px}
.pl-head{background:linear-gradient(135deg,#0f2a22,#0b1714);border:1px solid #1d3a31;border-radius:18px;padding:20px 24px;margin-bottom:6px}
.pl-head h2{margin:0;color:#eafff6;font-size:30px;font-weight:800}
.pl-head p{margin:6px 0 0;color:#9fc7b8;font-size:14px}
.pl-card{background:#0f1c18;border:1px solid #1e332c;border-radius:18px;padding:18px 20px;color:#e8f5ef;font-family:inherit;
  transition:border-color .15s,transform .15s;margin-bottom:4px}
.pl-card:hover{border-color:#2ee59d66;transform:translateY(-2px)}
.pl-top{display:flex;align-items:center;gap:12px}
.pl-bola{width:56px;height:56px;border-radius:50%;background:#1a2c26;flex:none;display:flex;align-items:center;
  justify-content:center;font-size:28px}
.f-Muy{box-shadow:0 0 0 3px #2ee59d}.f-Buena{box-shadow:0 0 0 3px #1b6e50}.f-Normal{box-shadow:0 0 0 2px #2a3632}
.pl-nom{font-size:18px;font-weight:800;line-height:1.15}
.pl-sub{color:#8fa9a0;font-size:13px;margin-top:3px}
.pl-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:5px;align-items:center}
.pl-hora{display:inline-block;background:#1b2d27;color:#f2d16b;font-weight:700;font-size:13px;border-radius:8px;padding:2px 8px}
.pl-tag{display:inline-block;font-weight:700;font-size:12px;border-radius:8px;padding:2px 8px}
.pl-lado{margin-left:auto;text-align:right;flex:none;max-width:45%}
.pl-pill{display:inline-block;background:#123d31;color:#38f0a8;font-weight:800;border-radius:10px;padding:4px 12px;font-size:16px}
.pl-cuota{color:#aac4ba;font-size:13px;margin-top:4px}
.pl-frase{font-weight:700;font-size:15px;margin:12px 0 10px;line-height:1.35}
.pl-chips{display:flex;flex-wrap:wrap;gap:7px}
.pl-chip{border-radius:10px;padding:4px 10px;font-size:13px;font-weight:600}
.pl-ok{background:#12392d;color:#39eea6}.pl-no{background:#1b2723;color:#c9d6d1}
.pl-pie{display:flex;align-items:center;gap:10px;margin-top:14px}
.pl-stat{font-weight:800;color:#d8e8e1}
.pl-nota{border-radius:8px;padding:3px 10px;font-weight:800;font-size:12px;letter-spacing:.5px}
.n-Muy{background:#2ee59d;color:#05261a}.n-Buena{background:#1b6e50;color:#d9fff0}.n-Normal{background:#2a3632;color:#b8c7c1}
.pl-ac{margin-left:auto;background:#12392d;color:#39eea6;font-weight:800;border-radius:10px;padding:4px 12px;font-size:16px}
.pl-cmp{margin-top:12px;display:grid;grid-template-columns:70px 1fr 44px;gap:6px 8px;align-items:center;font-size:12px;color:#8fa9a0}
.pl-barra{height:8px;border-radius:5px;background:#1b2723;overflow:hidden}
.pl-barra i{display:block;height:100%;border-radius:5px}
.pl-cmp b{color:#e8f5ef;text-align:right}
.pl-aviso{color:#7d958c;font-size:12px;margin-top:14px}
.pt-card{background:#0f1c18;border:1px solid #1e332c;border-radius:18px;padding:16px 20px;color:#e8f5ef;margin-bottom:14px}
.pt-jug{display:flex;justify-content:space-between;gap:10px;font-size:17px;font-weight:800;margin-top:8px}
.pt-jug span:last-child{text-align:right}
.pt-fav{color:#38f0a8}
.pt-barra{display:flex;height:12px;border-radius:7px;overflow:hidden;margin:8px 0 4px;background:#1b2723}
.pt-pct{display:flex;justify-content:space-between;font-size:13px;font-weight:700;color:#aac4ba}
.pt-datos{display:flex;flex-wrap:wrap;gap:7px;margin-top:12px}
.gn-comp{background:#0f1c18;border:1px solid #1e332c;border-radius:18px;padding:14px 20px 8px;margin-bottom:16px;color:#e8f5ef}
.gn-cab{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.gn-cab h3{margin:0;font-size:21px;font-weight:800;color:#eafff6;padding:0}
.gn-n{margin-left:auto;color:#8fa9a0;font-size:13px}
.gn-fila{display:grid;grid-template-columns:92px 1fr 120px;gap:12px;align-items:center;padding:10px 0;border-top:1px solid #1b2723}
.gn-hora{color:#f2d16b;font-weight:700;font-size:13px}
.gn-fav{font-size:17px;font-weight:800;color:#38f0a8}
.gn-rival{color:#8fa9a0;font-size:13px;margin-top:2px}
.gn-pct{text-align:right;font-size:20px;font-weight:800;color:#e8f5ef}
.gn-pct .pl-barra{margin-top:4px}
.sg-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:8px 0 14px}
.sg-kpi{background:#0f1c18;border:1px solid #1e332c;border-radius:16px;padding:14px 18px}
.sg-kpi i{font-style:normal;color:#8fa9a0;font-size:13px}
.sg-kpi b{display:block;font-size:28px;font-weight:800;color:#2ee59d;line-height:1.2}
.sg-kpi span{color:#8fa9a0;font-size:12px}
</style>"""
st.html(CSS)


@st.cache_data(ttl=600)
def leer_csv(ruta, mtime):  # mtime en la clave: se recarga en cuanto cambia el archivo
    return pd.read_csv(ruta)


def propuestas_ultimas():
    fs = sorted((AQUI / "datos" / "propuestas").glob("*.csv"))
    if not fs:
        return pd.DataFrame(), None
    a = leer_csv(str(fs[-1]), fs[-1].stat().st_mtime).copy()
    a["jugador"] = a["jugador"].fillna("")
    return a, fs[-1]


def hora(txt):
    return datetime.strptime(str(txt), "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).astimezone(MADRID)


def cuando(txt):
    t = hora(txt)
    dias = (t.date() - datetime.now(MADRID).date()).days
    dia = "hoy" if dias == 0 else "mañana" if dias == 1 else f"{DIAS[t.weekday()]} {t:%d/%m}"
    return f"{dia} {t:%H:%M}"


def apellido(n):
    return str(n).split()[-1] if str(n).strip() else ""


def torneo_corto(t):
    t = str(t).replace(" Men Singles", "").replace(" Women Singles", "").replace(" Singles", "")
    return t.split(",")[0].strip()


def favorito(r):
    """Jugador con más probabilidad de ganar (Pinnacle sin margen) y esa probabilidad."""
    return (r.local, r.p_local) if r.p_local >= 0.5 else (r.visitante, 1 - r.p_local)


def apuesta(r):
    """(texto de la pastilla, qué es) de cada línea."""
    if r.mercado == "player_games_won":
        return f"{r.lado} {r.linea:g}", f"juegos de {apellido(r.jugador)}"
    if r.mercado == "spreads":
        return f"{apellido(r.lado)} {r.linea:+g}", "hándicap de juegos"
    if r.mercado == "total_sets":
        return f"{r.lado} {r.linea:g}", "sets"
    return f"{r.lado} {r.linea:g}", "juegos en total"


def esc(x):
    return html.escape(str(x))


def tag_sup(sup):
    fondo, color = SUP_COLOR.get(str(sup).replace(" (?)", ""), ("#1b2723", "#c9d6d1"))
    return f'<span class="pl-tag" style="background:{fondo};color:{color}">{esc(sup)}</span>'


def tag_gira(g):
    c = GIRA_COLOR.get(g, "#c9d6d1")
    return f'<span class="pl-tag" style="background:#1b2723;color:{c}">{esc(g)}</span>'


def barra(p, color):
    return f'<div class="pl-barra"><i style="width:{100 * p:.0f}%;background:{color}"></i></div>'


def tarjeta(r):
    pill, que = apuesta(r)
    nota_cls = r.nota.split()[0]
    fav, pf = favorito(r)
    dif = r.p_modelo - r.p_pinnacle if r.p_pinnacle == r.p_pinnacle else None
    frase = (f"El modelo da un {100 * r.p_modelo:.0f} % a «{esc(pill)} {esc(que)}»"
             + (f"; Pinnacle, un {100 * r.p_pinnacle:.0f} %." if dif is not None else "; Pinnacle no la da."))
    chips = []
    if dif is not None:
        chips.append((dif >= 0.04, f"Modelo {100 * dif:+.0f} puntos sobre Pinnacle"))
    chips.append((r.valor >= 0.03, f"Valor {100 * r.valor:+.0f} % con {r.mejor_cuota:.2f}"))
    if r.p_pinnacle == r.p_pinnacle:
        chips.append((False, f"Cuota justa de Pinnacle {1 / r.p_pinnacle:.2f}"))
    chips.append((False, f"Favorito: {apellido(fav)} {100 * pf:.0f} %"))
    chips.append((False, f"{int(r.casas)} casa{'s' if r.casas != 1 else ''} con esta línea"))
    chips_html = "".join(f'<span class="pl-chip {"pl-ok" if ok else "pl-no"}">{"✓" if ok else "·"} {esc(t)}</span>'
                         for ok, t in chips)
    cmp = (f'<span>Modelo</span>{barra(r.p_modelo, "#2ee59d")}<b>{100 * r.p_modelo:.0f} %</b>'
           + (f'<span>Pinnacle</span>{barra(r.p_pinnacle, "#7d958c")}<b>{100 * r.p_pinnacle:.0f} %</b>'
              if dif is not None else ""))
    return (f'<div class="pl-card"><div class="pl-top">'
            f'<div class="pl-bola f-{nota_cls}">🎾</div>'
            f'<div><div class="pl-nom">{esc(r.local)} <span style="color:#8fa9a0;font-weight:600">vs</span> {esc(r.visitante)}</div>'
            f'<div class="pl-sub">{esc(torneo_corto(r.torneo))}</div>'
            f'<div class="pl-tags"><span class="pl-hora">🕐 {cuando(r.inicio)}</span>{tag_gira(r.gira)}{tag_sup(r.superficie)}'
            f'<span class="pl-tag" style="background:#1b2723;color:#c9d6d1">a {r.mejor_de} sets</span></div></div>'
            f'<div class="pl-lado"><div class="pl-pill">{esc(pill)}</div>'
            f'<div class="pl-cuota">{esc(que)}<br>{r.mejor_cuota:.2f} · {esc(r.casa)}</div></div></div>'
            f'<div class="pl-frase">{frase}</div><div class="pl-chips">{chips_html}</div>'
            f'<div class="pl-cmp">{cmp}</div>'
            f'<div class="pl-pie"><span class="pl-stat">{esc(MERCADO.get(r.mercado, r.mercado))}</span>'
            f'<span class="pl-nota n-{nota_cls}">{esc(r.nota.upper())}</span>'
            f'<span class="pl-ac">{100 * r.p_modelo:.0f} %</span></div></div>')


def ip_wifi():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.0.1", 1))  # no envía nada: solo sirve para saber la IP de la wifi
            return s.getsockname()[0]
    except OSError:
        return None


# ---------------------------------------------------------------------------------------------------- barra lateral
@st.fragment(run_every=60)
def contador_propline():
    quedan = cuotas.quedan_hoy()
    ahora = pd.Timestamp.now(tz="UTC")
    falta = (ahora.normalize() + pd.Timedelta(days=1)) - ahora
    st.metric("🟠 PropLine", f"{quedan} de 1000 hoy")
    st.progress(quedan / 1000)
    st.caption(f"⏱️ Se recargan en **{falta.seconds // 3600} h {falta.seconds % 3600 // 60:02d} min** (a la 01:00 en "
               "España). Compartidas con la NBA. Cada descarga gasta 1, con todos los partidos.")


with st.sidebar:
    st.title("🎾 Prop Lab Tenis")
    contador_propline()
    ip = ip_wifi()
    if ip and st.get_option("server.address") == "0.0.0.0":
        st.success(f"📱 En el móvil (misma wifi):  \n**http://{ip}:{st.get_option('server.port')}**")
    st.markdown("**⬇ Cuotas de tenis**")
    con_challenger = st.toggle("Incluir Challenger", value=True,
                               help="El Challenger usa el ajuste de la ATP (aún sin probar con sus resultados).")
    if st.button("Bajar cuotas", icon=":material/download:", type="primary",
                 help="1 petición de PropLine con todos los partidos de las próximas 36 h."):
        with st.spinner("Bajando cuotas y calculando…"):
            try:
                c, f, quedan = cuotas.descargar(cuotas.GIRAS | ({"Challenger"} if con_challenger else set()))
                if c.empty:
                    st.warning("No hay partidos en las próximas 36 h.")
                else:
                    lab.analizar_y_guardar(c, f)
                    st.toast(f"{c.partido.nunique()} partidos bajados", icon="🎾")
            except Exception as e:  # sin clave, sin red...
                st.error(str(e), title="No se pudieron bajar las cuotas")
    _, _f = propuestas_ultimas()
    if _f is not None:
        st.caption(f"Últimas cuotas: {datetime.strptime(_f.stem, '%Y-%m-%d_%H%M').replace(tzinfo=timezone.utc).astimezone(MADRID):%d/%m %H:%M}")
    st.divider()
    if st.button("Actualizar resultados", icon=":material/refresh:",
                 help="1 petición de PropLine (resultados de los últimos 3 días) + ESPN gratis para los sets. "
                      "La tarea de las 10:10 ya lo hace cada mañana."):
        with st.spinner("Bajando resultados…"):
            try:
                seguimiento.actualizar()
                seguimiento.evaluar()
                st.toast("Seguimiento al día", icon="📈")
            except Exception as e:
                st.error(str(e), title="No se pudieron bajar los resultados")

tab_lab, tab_gan, tab_par, tab_seg, tab_aci = st.tabs(["🧪 Prop Lab", "🏆 Ganadores", "🎾 Partidos", "📈 Seguimiento",
                                                       "📊 Aciertos"])


@st.cache_data(ttl=600)
def hoja_aciertos(_marca):
    return aciertos.calcular()


with tab_aci:
    _fs = [seguimiento.SEG, seguimiento.RES, AQUI.parent / "nba" / "datos" / "props" / "propuestas.csv",
           AQUI.parent / "nba" / "datos" / "2026-27" / "partidos_equipos.csv"]
    vista_aciertos.mostrar(hoja_aciertos(tuple(f.stat().st_mtime if f.exists() else 0 for f in _fs)))

# ---------------------------------------------------------------------------------------------------- Prop Lab
with tab_lab:
    a, f = propuestas_ultimas()
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    a = a[a.inicio > ahora] if len(a) else a
    if a.empty:
        st.info("No hay líneas de partidos que no hayan empezado. Pulsa «Bajar cuotas» en la barra de la izquierda.")
    else:
        mins = int((datetime.now(timezone.utc) - datetime.strptime(f.stem, "%Y-%m-%d_%H%M").replace(tzinfo=timezone.utc))
                   .total_seconds() // 60)
        hace = f"hace {mins} min" if mins < 120 else f"hace {mins // 60} h"
        st.html(f'<div class="pl-head"><h2>Líneas de hoy</h2><p>{a.clave.nunique()} partidos · '
                f'{esc(", ".join(sorted(a.gira.unique())))} · cuotas de {esc(", ".join(sorted(a.casa.unique())))} · '
                f'actualizado {hace}</p></div>')
        n_muy, n_bue = int(a.nota.eq("Muy buena").sum()), int(a.nota.isin(["Muy buena", "Buena"]).sum())
        opciones = [f"Muy buenas ({n_muy})", f"Buenas+ ({n_bue})", "Todas"]
        c1, c2 = st.columns([3, 4])
        nivel = c1.pills("Valoración", opciones, default=opciones[1] if n_bue else "Todas",
                         label_visibility="collapsed", key="pl_nivel")
        giras = c2.pills("Gira", sorted(a.gira.unique()), selection_mode="multi", default=sorted(a.gira.unique()),
                         label_visibility="collapsed", key="pl_giras")
        c3, c4, c5 = st.columns([3, 2, 3])
        a["vs"] = a.local + " vs " + a.visitante
        partido = c3.selectbox("Partido", ["Todos los partidos"] + sorted(a.vs.unique()), label_visibility="collapsed",
                               key="pl_partido")
        mercado = c4.selectbox("Mercado", ["Todos"] + list(MERCADO), format_func=lambda m: MERCADO.get(m, m),
                               label_visibility="collapsed", key="pl_mercado")
        buscar = c5.text_input("Buscar", placeholder="🔍 Buscar jugador o torneo…", label_visibility="collapsed",
                               key="pl_buscar")
        total = len(a)
        v = a[a.gira.isin(giras or [])]
        if nivel and nivel.startswith("Muy"):
            v = v[v.nota.eq("Muy buena")]
        elif nivel and nivel.startswith("Buenas"):
            v = v[v.nota.isin(["Muy buena", "Buena"])]
        if partido != "Todos los partidos":
            v = v[v.vs.eq(partido)]
        if mercado != "Todos":
            v = v[v.mercado.eq(mercado)]
        if buscar:
            b = lab.sin_tildes(buscar)
            v = v[[b in lab.sin_tildes(f"{x.vs} {x.torneo}") for x in v.itertuples()]]
        if st.toggle("Un lado por línea (el de más valor)", value=True, key="pl_uno",
                     help="Cada línea tiene dos lados (Más y Menos, o un jugador y el otro). Así sale solo el lado "
                          "que mejor sale en los números."):
            v = (v.assign(_g=v.mercado + v.jugador + v.linea.abs().astype(str))
                 .sort_values("valor", ascending=False).drop_duplicates(["clave", "_g"]).drop(columns="_g"))
        orden = st.segmented_control("Ordenar", ["Valoración", "Hora", "Valor", "Cuota"], default="Valoración",
                                     label_visibility="collapsed", key="pl_orden") or "Valoración"
        if orden == "Hora":
            v = v.sort_values(["inicio", "vs"])
        elif orden == "Valor":
            v = v.sort_values("valor", ascending=False)
        elif orden == "Cuota":
            v = v.sort_values("mejor_cuota", ascending=False)
        else:
            v = (v.assign(_r=v.nota.map({"Muy buena": 0, "Buena": 1}).fillna(2))
                 .sort_values(["_r", "valor"], ascending=[True, False]).drop(columns="_r"))
        st.caption(f"{len(v)} de {total} · ordenadas por {orden.lower()}")
        if v.empty:
            st.info("Ninguna línea con estos filtros. Prueba con «Todas».")
        filas = list(v.head(120).itertuples())
        for i in range(0, len(filas), 2):
            cols = st.columns(2, gap="medium")
            for col, r in zip(cols, filas[i:i + 2]):
                col.html(tarjeta(r))
        st.html('<div class="pl-aviso">Son datos y cálculos, no recomendaciones. La nota es provisional hasta tener '
                'unas 100 líneas resueltas por grupo: Buena = el modelo ve ≥4 puntos más que Pinnacle y la mejor cuota '
                'da ≥3 % de valor; Muy buena = ≥7 puntos y ≥6 %. Una superficie con (?) es una suposición (pista dura).</div>')

# ---------------------------------------------------------------------------------------------------- Ganadores
@st.cache_data(ttl=3600)
def mapa_sup():
    return lab.mapa_superficies()


with tab_gan:
    vista_aciertos.banda_favorito(hoja_aciertos(tuple(f.stat().st_mtime if f.exists() else 0 for f in _fs))
                                  .get("tenis_ganador", {}))
    a, f = propuestas_ultimas()
    p = a[a.inicio > datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")].drop_duplicates("clave") if len(a) else a
    if p.empty:
        st.info("Baja cuotas en la barra de la izquierda para ver los partidos.")
    else:
        m = mapa_sup()
        p = p.assign(comp=[lab.competicion(t, g, m) for t, g in zip(p.torneo, p.gira)],
                     sup=[{"Hard": "Dura", "Clay": "Tierra", "Grass": "Hierba"}[lab.superficie(t, m)[0]]
                          + ("" if lab.superficie(t, m)[1] else " (?)") for t in p.torneo],
                     dia=[hora(x).date() for x in p.inicio])
        dias = sorted(p.dia.unique())
        hoy = datetime.now(MADRID).date()
        nombre_dia = lambda d: "Hoy" if d == hoy else "Mañana" if (d - hoy).days == 1 else f"{DIAS[d.weekday()]} {d:%d/%m}"
        dia = st.segmented_control("Día", dias, format_func=nombre_dia, default=dias[0], key="gn_dia",
                                   label_visibility="collapsed") or dias[0]
        p = p[p.dia.eq(dia)]
        st.html(f'<div class="pl-head"><h2>Más probable que gane · {nombre_dia(dia).lower()}</h2><p>{len(p)} partidos en '
                f'{p.comp.nunique()} competiciones · probabilidad de Pinnacle sin margen (lo que piensa el mercado)</p></div>')
        orden_gira = {"ATP": 0, "WTA": 1, "Challenger": 2}
        comps = sorted(p.groupby("comp"), key=lambda kv: (orden_gira.get(kv[1].gira.iloc[0], 9), kv[0]))
        for comp, g in comps:
            filas = []
            for r in g.sort_values("inicio").itertuples():
                fav, pf = favorito(r)
                rival = r.visitante if fav == r.local else r.local
                filas.append(f'<div class="gn-fila"><div class="gn-hora">🕐 {hora(r.inicio):%H:%M}</div>'
                             f'<div><div class="gn-fav">🏆 {esc(fav)}</div><div class="gn-rival">vs {esc(rival)} '
                             f'({100 * (1 - pf):.0f} %)</div></div>'
                             f'<div class="gn-pct">{100 * pf:.0f} %{barra(pf, "#2ee59d")}</div></div>')
            x = g.iloc[0]
            st.html(f'<div class="gn-comp"><div class="gn-cab">{tag_gira(x.gira)}<h3>{esc(comp)}</h3>{tag_sup(x.sup)}'
                    f'<span class="gn-n">{len(g)} partido{"s" if len(g) != 1 else ""}</span></div>{"".join(filas)}</div>')
        st.html('<div class="pl-aviso">Es la probabilidad del mercado, no una recomendación: en tenis el favorito '
                'pierde muchas veces (con un 70 %, 3 de cada 10).</div>')

# ---------------------------------------------------------------------------------------------------- Partidos
with tab_par:
    a, f = propuestas_ultimas()
    p = a[a.inicio > datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")].drop_duplicates("clave").sort_values("inicio") \
        if len(a) else a
    if p.empty:
        st.info("Baja cuotas en la barra de la izquierda para ver los partidos.")
    else:
        st.html(f'<div class="pl-head"><h2>Partidos</h2><p>{len(p)} partidos por empezar · probabilidad de ganar '
                'de Pinnacle sin margen · juegos y sets que espera el modelo</p></div>')
        giras_p = st.pills("Gira", sorted(p.gira.unique()), selection_mode="multi", default=sorted(p.gira.unique()),
                           label_visibility="collapsed", key="pt_giras")
        p = p[p.gira.isin(giras_p or [])]
        filas = list(p.itertuples())
        for i in range(0, len(filas), 2):
            cols = st.columns(2, gap="medium")
            for col, r in zip(cols, filas[i:i + 2]):
                sup = str(r.superficie).replace(" (?)", "")
                try:
                    d = lab.distribucion(round(r.p_local, 3), lab.GIRA_MODELO.get(r.gira, "ATP"), SUP_EN[sup], int(r.mejor_de))
                    tres = d["sets"].get(int(r.mejor_de), 0)
                    extra = (f'<span class="pl-chip pl-no">· Juegos esperados {d["media_total"]:.1f}</span>'
                             f'<span class="pl-chip pl-no">· Llega al set decisivo {100 * tres:.0f} %</span>')
                except Exception:
                    extra = ""
                fl, fv = ("pt-fav", "") if r.p_local >= 0.5 else ("", "pt-fav")
                col.html(
                    f'<div class="pt-card"><div class="pl-tags"><span class="pl-hora">🕐 {cuando(r.inicio)}</span>'
                    f'{tag_gira(r.gira)}{tag_sup(r.superficie)}<span class="pl-sub" style="margin:0">'
                    f'{esc(torneo_corto(r.torneo))} · a {r.mejor_de} sets</span></div>'
                    f'<div class="pt-jug"><span class="{fl}">{esc(r.local)}</span><span class="{fv}">{esc(r.visitante)}</span></div>'
                    f'<div class="pt-barra"><i style="width:{100 * r.p_local:.1f}%;background:{"#2ee59d" if fl else "#2a3632"}"></i>'
                    f'<i style="width:{100 - 100 * r.p_local:.1f}%;background:{"#2ee59d" if fv else "#2a3632"}"></i></div>'
                    f'<div class="pt-pct"><span>{100 * r.p_local:.0f} %</span><span>{100 - 100 * r.p_local:.0f} %</span></div>'
                    f'<div class="pt-datos"><span class="pl-chip pl-ok">🏆 Más probable: {esc(apellido(favorito(r)[0]))}</span>'
                    f'{extra}</div></div>')

# ---------------------------------------------------------------------------------------------------- Seguimiento
with tab_seg:
    if not seguimiento.SEG.exists():
        st.info("Aún no hay seguimiento: hace falta haber bajado cuotas antes de los partidos y que se actualicen los "
                "resultados (cada mañana a las 10:10, o «Actualizar resultados» en la barra de la izquierda).")
    else:
        s = leer_csv(str(seguimiento.SEG), seguimiento.SEG.stat().st_mtime)
        h = s[s.resultado.isin(["gana", "pierde"])].copy()
        h["acierto"] = h.resultado.eq("gana")
        h["beneficio"] = (h.mejor_cuota - 1).where(h.acierto, -1.0)
        st.html('<div class="pl-head"><h2>Seguimiento</h2><p>Cómo acabaron las líneas que se bajaron antes de cada '
                'partido (la última descarga de cada una). Retiradas y w.o. no cuentan.</p></div>')
        kp = [("Líneas resueltas", f"{len(h)}", f"de {len(s)} guardadas"),
              ("Sin resolver", f"{int(s.resultado.isna().sum())}", "sin terminar, retiradas o sin sets de ESPN")]
        if len(h):
            y = h.acierto.astype(float)
            hp = h[h.p_pinnacle.notna()]
            bm, bp = ((h.p_modelo - y) ** 2).mean(), ((hp.p_pinnacle - hp.acierto.astype(float)) ** 2).mean()
            bu = h[h.nota.isin(["Buena", "Muy buena"])]
            kp += [("Brier modelo / Pinnacle", f"{bm:.3f} / {bp:.3f}", "más bajo = mejor"),
                   ("Buenas+ acertadas", f"{100 * bu.acierto.mean():.0f} %" if len(bu) else "–",
                    f"{len(bu)} líneas · rinde {100 * bu.beneficio.mean():+.0f} %" if len(bu) else "aún ninguna")]
        st.html('<div class="sg-kpis">' + "".join(f'<div class="sg-kpi"><i>{t}</i><b>{v}</b><span>{d}</span></div>'
                                                   for t, v, d in kp) + "</div>")
        if len(h):
            cols = st.columns(3)
            for col, (c, titulo) in zip(cols, (("nota", "Por nota"), ("mercado", "Por mercado"), ("gira", "Por gira"))):
                t = h.groupby(c).agg(Líneas=("acierto", "size"), Acierto=("acierto", "mean"),
                                     Modelo=("p_modelo", "mean"), Rinde=("beneficio", "mean")).reset_index()
                if c == "mercado":
                    t["mercado"] = t.mercado.map(MERCADO)
                with col.container(border=True):
                    st.markdown(f"**{titulo}**")
                    st.dataframe(t, hide_index=True, alt=f"Seguimiento {titulo.lower()}", column_config={
                        "Acierto": st.column_config.NumberColumn(format="percent"),
                        "Modelo": st.column_config.NumberColumn(format="percent", help="Lo que decía el modelo de media"),
                        "Rinde": st.column_config.NumberColumn(format="percent", help="1 € a la mejor cuota en cada línea"),
                    })
        regla = lab.leer_regla()
        with st.expander("🧠 Lo que va aprendiendo", expanded=bool(len(h))):
            st.caption(f"Se recalcula cada mañana (tarea de las 10:10). Un grupo solo cambia la probabilidad con "
                       f"{seguimiento.MIN_AJUSTE}+ líneas resueltas y una diferencia de {100 * seguimiento.UMBRAL:.0f}+ puntos; "
                       f"la mezcla con Pinnacle, con {seguimiento.MIN_MEZCLA}+ líneas de un mercado. Última vez: "
                       f"{regla.get('fecha', 'nunca')}.")
            nombre_g = lambda g: f"{MERCADO.get(g.split('|')[0], g)} · {g.split('|')[1]}"
            if regla.get("grupos"):
                st.dataframe(pd.DataFrame([{"Grupo": nombre_g(g), "Líneas": v["n"], "Acierto": v["acierto"],
                                            "Decía": v["modelo"], "Corrección": v["ajuste"], "Estado": v["estado"]}
                                           for g, v in regla["grupos"].items()]),
                             hide_index=True, alt="Corrección por grupo", column_config={
                                 "Acierto": st.column_config.NumberColumn(format="percent"),
                                 "Decía": st.column_config.NumberColumn(format="percent"),
                                 "Corrección": st.column_config.NumberColumn(format="%+.3f")})
            if regla.get("mezcla"):
                st.dataframe(pd.DataFrame([{"Mercado": MERCADO.get(m, m), "Líneas": v["n"],
                                            "Peso del modelo": v["peso_modelo"], "Brier modelo": v["brier_modelo"],
                                            "Brier Pinnacle": v["brier_pinnacle"], "Estado": v["estado"]}
                                           for m, v in regla["mezcla"].items()]),
                             hide_index=True, alt="Mezcla con Pinnacle por mercado")
            if not regla.get("grupos"):
                st.info("Todavía no hay líneas resueltas: empezará a medir en cuanto terminen los partidos bajados.")
        with st.expander("Todas las líneas"):
            st.dataframe(s[["inicio", "partido", "mercado", "jugador", "lado", "linea", "p_modelo", "p_pinnacle",
                            "mejor_cuota", "nota", "resultado"]], hide_index=True, alt="Líneas del seguimiento")
