"""Interfaz de las estadísticas y cuotas NBA guardadas en nba/datos.

Abrir:  py -m streamlit run nba/app.py
(o doble clic en nba/abrir_interfaz.bat)
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

AQUI = Path(__file__).parent
TEMPORADA = "2026-27"
DATOS = AQUI / "datos" / TEMPORADA
for _c in (DATOS, AQUI / "datos" / "props", AQUI / "datos" / "cuotas"):  # primera vez: crear las carpetas de datos
    _c.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="NBA 2026-27", page_icon="🏀", layout="wide")
st.html("""<style>
/* pestañas más grandes y legibles */
button[data-baseweb="tab"] p{font-size:15px;font-weight:700}
button[data-baseweb="tab"]{padding:10px 14px}
div[data-baseweb="tab-highlight"]{height:3px;border-radius:3px}
/* menos hueco arriba */
.block-container{padding-top:2.2rem}
/* casillas «Añadir a mi apuesta» como botoncito */
div[data-testid="stCheckbox"] label{background:#13221d;border:1px solid #1e332c;border-radius:999px;padding:4px 14px 4px 8px;
  transition:background .15s,border-color .15s}
div[data-testid="stCheckbox"] label:hover{border-color:#2ee59d88}
div[data-testid="stCheckbox"]:has(input:checked) label{background:#123d31;border-color:#2ee59d}
/* barra lateral */
section[data-testid="stSidebar"] div[data-testid="stMetricValue"]{font-size:30px;font-weight:800;color:#2ee59d}
section[data-testid="stSidebar"] button{width:100%}
/* tablas y desplegables con bordes redondeados */
div[data-testid="stExpander"] details{border-radius:14px}
</style>""")


@st.cache_data(ttl=600)
def _leer_csv(ruta, mtime):  # mtime forma parte de la clave de la caché
    return pd.read_csv(ruta, encoding="utf-8-sig")


def leer(nombre, carpeta=DATOS):
    """Lee un CSV; la caché se renueva en cuanto el archivo cambia (por su fecha de modificación)."""
    ruta = carpeta / f"{nombre}.csv"
    return _leer_csv(str(ruta), ruta.stat().st_mtime) if ruta.exists() else pd.DataFrame()


def fecha_archivo(ruta):
    return datetime.fromtimestamp(ruta.stat().st_mtime).strftime("%d/%m %H:%M") if ruta.exists() else "nunca"


jpp = leer("jugadores_por_partido")
eav = leer("equipos_avanzadas")
pj = leer("partidos_jugadores")
pe = leer("partidos_equipos")
PROPS = AQUI / "datos" / "props"
props = leer("props_actuales", PROPS)
rivales = leer("equipos_rivales")
indice = leer("jugadores_indice")

sys.path.insert(0, str(AQUI))
import props_lab  # noqa: E402
import vista_props  # noqa: E402
import vista_apuestas  # noqa: E402
import vista_seguimiento  # noqa: E402
import vista_calculadora  # noqa: E402
import live_nba  # noqa: E402
import imagen_mes  # noqa: E402
import seguimiento  # noqa: E402
import importlib  # noqa: E402
import aciertos  # noqa: E402
import vista_aciertos  # noqa: E402
import vista_ganadores  # noqa: E402

# recargar los módulos propios en cada ejecución, para que los cambios se vean sin reiniciar la interfaz
import apuestas_auto  # noqa: E402
for _m in (props_lab, seguimiento, apuestas_auto, live_nba, imagen_mes, vista_props, vista_apuestas, vista_seguimiento,
           vista_calculadora, aciertos, vista_aciertos, vista_ganadores):
    importlib.reload(_m)


@st.cache_data(ttl=600)
def evaluacion(marca):
    return seguimiento.evaluar(pj)


@st.cache_data(ttl=600)
def analisis_props(marca):
    df = props_lab.analizar(props, jpp, pj, pe, eav, rivales, indice, props_lab.historico(AQUI / "datos"))
    return props_lab.movimiento(df, leer("props_historial", PROPS))


@st.cache_data(ttl=300)
def consultas_api():
    """Consultas restantes y usadas del plan de The Odds API (esta consulta no gasta ninguna)."""
    import requests
    try:
        clave = next(l.split("=", 1)[1].strip() for l in (AQUI / ".env").read_text(encoding="utf-8").splitlines()
                     if l.startswith("ODDS_API_KEY="))
        r = requests.get("https://api.the-odds-api.com/v4/sports", params={"apiKey": clave}, timeout=10)
        return int(r.headers["x-requests-remaining"]), int(r.headers["x-requests-used"])
    except Exception:
        return None


@st.fragment(run_every=60)
def _propline_contador():
    """Peticiones de PropLine que quedan hoy y cuánto falta para que se recarguen (medianoche UTC = 01:00 en España)."""
    if not _env("PROPLINE_API_KEY"):
        return
    import json
    ahora = pd.Timestamp.now(tz="UTC")
    try:
        d = json.loads((PROPS / "propline.json").read_text(encoding="utf-8"))
        quedan = d["quedan"] if d.get("dia_utc") == ahora.strftime("%Y-%m-%d") else 1000
    except Exception:
        quedan = 1000
    falta = (ahora.normalize() + pd.Timedelta(days=1)) - ahora
    h, m = falta.seconds // 3600, falta.seconds % 3600 // 60
    st.metric("🟠 PropLine (se usa primero)", f"{quedan} de 1000 hoy")
    st.progress(quedan / 1000)
    st.caption(f"⏱️ Se recargan en **{h} h {m:02d} min** (a la 01:00 en España; a las 00:00 en verano). "
               "Cada descarga gasta 1, con todos los partidos.")


def _env(nombre):
    f = AQUI / ".env"
    for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        if l.startswith(nombre + "="):
            return l.split("=", 1)[1].strip()
    return ""


def _guardar_env(nombre, valor):
    f = AQUI / ".env"
    lineas = [l for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []) if not l.startswith(nombre + "=")]
    f.write_text("\n".join(lineas + [f"{nombre}={valor.strip()}"]) + "\n", encoding="utf-8")


@st.dialog("¿Qué cuotas descargo?", width="large")
def _dialogo_cuotas():
    """Elegir partidos y estadísticas: cada partido × estadística cuesta 1 consulta (ver la lista no gasta)."""
    import requests
    try:
        clave = next(l.split("=", 1)[1].strip() for l in (AQUI / ".env").read_text(encoding="utf-8").splitlines()
                     if l.startswith("ODDS_API_KEY="))
        evs = requests.get("https://api.the-odds-api.com/v4/sports/basketball_nba/events",
                           params={"apiKey": clave}, timeout=20).json()
    except Exception as e:
        st.error(f"No se pudo ver la lista de partidos: {e}")
        return
    ahora = pd.Timestamp.now(tz="UTC")
    evs = [e for e in evs if ahora < pd.Timestamp(e["commence_time"]) <= ahora + pd.Timedelta(hours=24)]
    if not evs:
        st.info("No hay partidos en las próximas 24 horas.")
        return
    nombres = {"player_points": "Puntos", "player_rebounds": "Rebotes", "player_assists": "Asistencias",
               "player_points_rebounds": "Pts+Reb", "player_points_assists": "Pts+Ast",
               "player_rebounds_assists": "Reb+Ast", "player_points_rebounds_assists": "Pts+Reb+Ast"}
    stats = st.pills("Estadísticas", list(nombres), selection_mode="multi", default=["player_points"],
                     format_func=nombres.get, key="dc_stats")
    elegidos = []
    for e in sorted(evs, key=lambda e: e["commence_time"]):
        hora = pd.Timestamp(e["commence_time"]).tz_convert("Europe/Madrid")
        if st.checkbox(f"{e['away_team'].split()[-1]} @ {e['home_team'].split()[-1]} · {hora:%d/%m %H:%M}",
                       value=True, key=f"dc_{e['id']}"):
            elegidos.append(e["id"])
    coste = len(elegidos) * len(stats or [])
    quedan = (consultas_api() or (0, 0))[0]
    hay = [n for n, k in (("PropLine", "PROPLINE_API_KEY"), ("dino.markets", "DINO_API_KEY")) if _env(k)]
    if _env("PROPLINE_API_KEY"):
        st.caption("Se usará **PropLine**: 1 sola petición con todo (de 1.000 al día). Si fallara, "
                   f"The Odds API ({coste} de tus {quedan}) y luego dino.markets.")
        txt = "Descargar gratis con PropLine"
    elif coste and quedan >= coste:
        st.caption(f"Se usará **The Odds API**: {coste} de tus {quedan} consultas de este mes.")
        txt = f"Descargar ({coste} consultas)"
    elif hay:
        st.caption(f"The Odds API no llega ({quedan} y harían falta {coste}): se usará **{hay[0]}**, "
                   "1 sola petición gratis con todo.")
        txt = f"Descargar gratis con {hay[0]}"
    else:
        st.caption(f"The Odds API no llega ({quedan} y harían falta {coste}) y no hay clave de PropLine ni de "
                   "dino.markets: elige menos o pon una clave en la barra lateral.")
        txt = "No llega"
    if st.button(txt, type="primary", disabled=coste == 0 or txt == "No llega", use_container_width=True):
        _args = [sys.executable, str(AQUI / "descargar_props.py"), "--mercados", ",".join(stats),
                 "--eventos", ",".join(elegidos)]
        with st.spinner("Descargando cuotas de jugadores…"):
            r = subprocess.run(_args, capture_output=True, text=True, encoding="utf-8",
                               env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        st.cache_data.clear()
        st.session_state["msg_cuotas"] = (r.stdout or r.stderr).strip().splitlines()[-2:]
        st.rerun()


# ---------- barra lateral ----------
with st.sidebar:
    st.title("🏀 NBA 2026-27")
    _c = consultas_api()
    if _c:
        _quedan, _usadas = _c
        _total = _quedan + _usadas
        st.metric("🔋 Consultas que te quedan", f"{_quedan} de {_total}")
        st.progress(_quedan / _total if _total else 0)
        # The Odds API las reinicia el día 1 de cada mes (no dice la zona horaria: se supone medianoche UTC)
        _ahora = pd.Timestamp.now(tz="UTC")
        _reinicio = (_ahora + pd.offsets.MonthBegin(1)).normalize()
        _falta = _reinicio - _ahora
        _dias, _horas = _falta.days, _falta.seconds // 3600
        _txt = (f"{_dias} día{'s' if _dias != 1 else ''} y {_horas} h" if _dias
                else f"{_horas} h y {_falta.seconds % 3600 // 60} min")
        _meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                  "octubre", "noviembre", "diciembre"]
        _local = _reinicio.tz_convert("Europe/Madrid")
        st.caption(f"🔄 Se reinician a {_total} el **1 de {_meses[_local.month - 1]}** "
                   f"(hacia las {_local:%H:%M}): **faltan {_txt}**.")
    _propline_contador()
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as _s:
            _s.connect(("192.168.0.1", 1))  # no envía nada: solo sirve para saber la IP de la wifi
            _ip = _s.getsockname()[0]
    except OSError:
        _ip = None
    if _ip and st.get_option("server.address") == "0.0.0.0":
        st.success(f"📱 En el móvil (misma wifi):  \n**http://{_ip}:{st.get_option('server.port')}**")
    # servidor de sincronización por wifi con la app: se arranca solo si no está ya en marcha
    import servidor_sync
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as _s:
        _s.settimeout(0.3)
        _en_marcha = _s.connect_ex(("127.0.0.1", servidor_sync.PUERTO)) == 0
    if not _en_marcha:
        subprocess.Popen([sys.executable, str(AQUI / "servidor_sync.py")], cwd=str(AQUI),
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if _ip:
        st.info(f"📶 **Sincronizar el móvil** (misma wifi)  \nEn la app → ⚙️ → «Sincronizar por wifi»:  \n"
                f"dirección **{_ip}** · código **{servidor_sync.codigo()}**")
    import nube
    with st.expander("☁️ Sincronizar por la nube" + (" · activada" if nube.configurada() else " · sin activar"),
                     expanded=False):
        if nube.configurada():
            st.caption("Las apuestas y los pagos se guardan también en tu cuenta de Google: el móvil y el "
                       "ordenador se ponen al día aunque el otro esté apagado.")
            if st.button("Sincronizar ahora", key="nube_ya"):
                try:
                    st.toast(f"☁️ Nube al día ({nube.sincronizar()} cambios llegados)")
                except Exception as e:
                    st.error(f"No se pudo: {e}")
            st.caption("Para el móvil: se configura solo al sincronizar una vez por wifi, o en ⚙️ → «Nube» "
                       "pegando la dirección y esta clave:")
            st.code(nube.config()["clave"], language=None)
        else:
            st.caption("1) Abre script.google.com con tu cuenta de Google → «Nuevo proyecto».  \n"
                       "2) Borra lo que haya y pega el código de abajo (botón de copiar arriba a la derecha).  \n"
                       "3) «Implementar» → «Nueva implementación» → tipo «Aplicación web»; «Ejecutar como»: yo; "
                       "«Quién tiene acceso»: cualquier usuario. Autoriza los permisos.  \n"
                       "4) Copia la «URL de la aplicación web» y pégala aquí.")
        st.code(nube.codigo_google(), language="javascript")
        _url = st.text_input("URL de la aplicación web", nube.config().get("url", ""), key="nube_url",
                             placeholder="https://script.google.com/macros/s/…/exec")
        if _url.strip() != nube.config().get("url", "") and st.button("Guardar y probar", key="nube_guardar"):
            if not nube.url_valida(_url):
                st.error("Esa no es la dirección de la «Aplicación web»: tiene que acabar en /exec. Si acaba en "
                         "/library/…, en Google elegiste «Biblioteca»: haz otra «Nueva implementación» y en la rueda ⚙️ "
                         "elige «Aplicación web».")
                st.stop()
            nube.guardar_url(_url)
            try:
                st.success(f"☁️ Funciona: {nube.sincronizar()} cambios llegados")
            except Exception as e:
                st.error(f"No funciona todavía: {e}")
    st.caption(f"Estadísticas: {fecha_archivo(DATOS / 'jugadores_totales.csv')}")
    if st.button("Actualizar estadísticas"):
        with st.spinner("Descargando de la NBA…"):
            subprocess.run([sys.executable, str(AQUI / "descargar_temporada.py")], capture_output=True)
        st.cache_data.clear()
        st.rerun()
    st.caption(f"Cuotas de jugadores: {fecha_archivo(PROPS / 'props_actuales.csv')}")
    st.markdown("**⬇ Cuotas de jugadores (Prop Lab)**")
    if st.button("Elegir partidos y estadísticas…", type="primary", use_container_width=True):
        _dialogo_cuotas()
    with st.expander("🔑 Cuotas gratis de reserva" + (" · listas" if _env("PROPLINE_API_KEY") else "")):
        st.caption("Primero se usa PropLine (1.000 al día); si falla, The Odds API (500 al mes) y luego dino.markets "
                   "(1.000 al mes). Pega aquí cada clave (no se enseña).")
        for _n, _k in (("PropLine", "PROPLINE_API_KEY"), ("dino.markets", "DINO_API_KEY")):
            _v = st.text_input(f"Clave de {_n}" + (" ✓ guardada" if _env(_k) else ""), type="password", key=f"k_{_k}",
                               placeholder="pega la clave y pulsa Intro")
            if _v and _v.strip() != _env(_k):
                _guardar_env(_k, _v)
                st.success(f"Clave de {_n} guardada")
    for m in st.session_state.get("msg_cuotas", []):
        st.caption(m)


# traer las apuestas apuntadas en el móvil (archivo compartido en OneDrive)
import sync_apuestas  # noqa: E402
try:
    _llegadas = sync_apuestas.sincronizar()
    if _llegadas:
        st.toast(f"📱 {_llegadas} cambio(s) de apuestas llegados del móvil")
except Exception as _e:
    st.toast(f"No se pudo sincronizar con el móvil: {_e}")
# y con la nube (lo que apuntó el móvil aunque el ordenador estuviera apagado), como mucho cada 2 minutos
import time as _time  # noqa: E402
if _time.time() - st.session_state.get("_nube_t", 0) > 120:
    st.session_state["_nube_t"] = _time.time()
    try:
        import nube as _nube
        _n = _nube.sincronizar()
        if _n:
            st.toast(f"☁️ {_n} cambio(s) llegados del móvil por la nube")
            st.cache_data.clear()
    except Exception as _e:
        st.toast(f"☁️ No se pudo sincronizar con la nube: {_e}")

# resumen de la mañana y aviso de rachas, encima de las pestañas
_f_prop = seguimiento.ARCHIVO
_ev = evaluacion((_f_prop.stat().st_mtime if _f_prop.exists() else 0,
                  (DATOS / "partidos_jugadores.csv").stat().st_mtime))
vista_apuestas.resumen_manana(_ev)
vista_apuestas.resumen_semanal(_ev, arriba=True)
vista_apuestas.aviso_racha()

tab_props, tab_gan, tab_calc, tab_seg, tab_aci, tab_apu = st.tabs(
    ["🧪 Prop Lab", "🏆 Ganadores", "🧮 Calculadora", "📈 Seguimiento", "📊 Aciertos", "💶 Mis apuestas"])


@st.cache_data(ttl=600)
def hoja_aciertos(_marca):
    return aciertos.calcular()


with tab_aci:
    _fs = [seguimiento.ARCHIVO, DATOS / "partidos_equipos.csv", AQUI.parent / "tenis" / "datos" / "seguimiento.csv",
           AQUI.parent / "tenis" / "datos" / "resultados.csv", AQUI / "datos" / "cuotas" / "cuotas_historial.csv"]
    vista_aciertos.mostrar(hoja_aciertos(tuple(f.stat().st_mtime if f.exists() else 0 for f in _fs)), primero="nba")

with tab_gan:
    vista_ganadores.mostrar(AQUI / "datos" / "cuotas" / "cuotas_historial.csv",
                            hoja_aciertos(tuple(f.stat().st_mtime if f.exists() else 0 for f in _fs)))

with tab_seg:
    f_prop = seguimiento.ARCHIVO
    vista_seguimiento.mostrar(evaluacion((f_prop.stat().st_mtime if f_prop.exists() else 0,
                                          (DATOS / "partidos_jugadores.csv").stat().st_mtime)))

# ---------- prop lab ----------
with tab_props:
    estado_f = PROPS / "estado.txt"
    estado = estado_f.read_text(encoding="utf-8").split() if estado_f.exists() else None
    if estado:
        estado = [f"{estado[0]} {estado[1]}", estado[2]]
    marca = (estado_f.stat().st_mtime if estado_f.exists() else 0, (AQUI / "props_lab.py").stat().st_mtime,
             (DATOS / "partidos_jugadores.csv").stat().st_mtime,
             seguimiento.REGLA.stat().st_mtime if seguimiento.REGLA.exists() else 0)
    _df_props = analisis_props(marca)
    vista_props.mostrar(_df_props, props, estado, pj)

with tab_calc:
    vista_calculadora.mostrar(_df_props)

with tab_apu:
    vista_apuestas.mostrar(_df_props, dict(zip(jpp["PLAYER_ID"], jpp["TEAM_ABBREVIATION"])))
