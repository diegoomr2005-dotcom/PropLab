"""Sincronización en la nube entre el ordenador y el móvil, sin que el otro tenga que estar encendido.

Las apuestas y los pagos con Amigo se guardan en un pequeño "buzón" privado en tu cuenta de Google
(un Google Apps Script que solo responde a quien sepa la clave). Cada lado, al sincronizar:
  1. baja lo que hay en la nube,
  2. lo junta con lo suyo (por uid; gana el cambio más reciente; los pagos se unen sin repetir),
  3. vuelve a subir el resultado.
Así, si apuntas algo en el móvil con el ordenador apagado, el ordenador lo recoge la próxima vez que abras la web.

Configuración en datos/nube.json: {"url": "https://script.google.com/macros/s/.../exec", "clave": "..."}
El código que hay que pegar en Google está en datos/nube_google_script.js (lo crea este módulo con la clave ya puesta).

Uso suelto:  py nba/nube.py
"""
import json
import secrets
import threading
from pathlib import Path

import requests

AQUI = Path(__file__).parent
CONFIG = AQUI / "datos" / "nube.json"
SCRIPT = AQUI / "datos" / "nube_google_script.js"

CODIGO_GOOGLE = r"""// Prop Lab NBA · buzón en la nube para sincronizar el ordenador y el móvil.
// Pega esto entero en un proyecto nuevo de https://script.google.com y publícalo como "Aplicación web".
const CLAVE = '__CLAVE__';
const TROZO = 2000;   // las propiedades de Google admiten ~9 KB cada una: se guarda en trozos

function leer_() {
  const p = PropertiesService.getScriptProperties();
  const n = Number(p.getProperty('n') || 0);
  let s = '';
  for (let i = 0; i < n; i++) s += p.getProperty('t' + i) || '';
  return s || '{"apuestas":[],"pagos":[]}';
}

function guardar_(s) {
  const m = {};
  let n = 0;
  for (let i = 0; i < s.length; i += TROZO) m['t' + (n++)] = s.substring(i, i + TROZO);
  m.n = String(n);
  PropertiesService.getScriptProperties().setProperties(m, true);
}

function salida_(texto) {
  return ContentService.createTextOutput(texto).setMimeType(ContentService.MimeType.JSON);
}

function doGet(e) {
  if ((e.parameter.clave || '') !== CLAVE) return salida_('{"error":"clave"}');
  return salida_(leer_());
}

function doPost(e) {
  if ((e.parameter.clave || '') !== CLAVE) return salida_('{"error":"clave"}');
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    JSON.parse(e.postData.contents);   // solo se guarda si es un JSON válido
    guardar_(e.postData.contents);
  } finally {
    lock.releaseLock();
  }
  return salida_('{"ok":true}');
}
"""


def config():
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        c = {}
    if not c.get("clave"):
        c["clave"] = secrets.token_urlsafe(18)
        c.setdefault("url", "")
        CONFIG.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    SCRIPT.write_text(CODIGO_GOOGLE.replace("__CLAVE__", c["clave"]), encoding="utf-8")
    return c


def guardar_url(url):
    c = config()
    c["url"] = url.strip()
    CONFIG.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


def configurada():
    c = config()
    return url_valida(c.get("url", ""))


def url_valida(url):
    """La de "Aplicación web" acaba en /exec (la de "Biblioteca" acaba en /library/…/1 y no sirve)."""
    url = (url or "").strip()
    return url.startswith("https://script.google.com/") and url.endswith("/exec")


def codigo_google():
    config()
    return SCRIPT.read_text(encoding="utf-8")


def _bajar(c):
    r = requests.get(c["url"], params={"clave": c["clave"]}, timeout=25)
    r.raise_for_status()
    d = r.json()
    if d.get("error"):
        raise RuntimeError("La nube no acepta la clave: vuelve a pegar el código de Google y publica una versión nueva")
    return d


_cerrojo = threading.Lock()


def sincronizar():
    """Baja, junta y sube. Devuelve cuántas cosas llegaron de la nube (None si no está configurada)."""
    if not configurada():
        return None
    import servidor_sync
    import sync_apuestas
    c = config()
    with _cerrojo:
        d = _bajar(c)
        llegadas = sync_apuestas.fusionar(d.get("apuestas", []))
        pagos, nuevos = servidor_sync.juntar_pagos(d.get("pagos", []))
        regla = {}
        try:
            regla = json.loads((AQUI / "datos" / "props" / "regla.json").read_text(encoding="utf-8"))
        except Exception:
            pass
        import aciertos
        cuerpo = json.dumps({"apuestas": sync_apuestas.todas_en_formato_app(), "pagos": pagos, "regla": regla,
                             "aciertos": aciertos.leer()},
                            ensure_ascii=False)
        r = requests.post(c["url"], params={"clave": c["clave"]}, data=cuerpo.encode("utf-8"),
                          headers={"Content-Type": "application/json; charset=utf-8"}, timeout=25)
        r.raise_for_status()
        return llegadas + nuevos


def sincronizar_en_segundo_plano():
    """Para después de guardar algo: sube el cambio sin hacer esperar a la web."""
    def _hilo():
        try:
            sincronizar()
        except Exception:
            pass
    threading.Thread(target=_hilo, daemon=True).start()


if __name__ == "__main__":
    try:
        n = sincronizar()
        print("Nube sin configurar" if n is None else f"Nube sincronizada: {n} cambios llegados")
    except Exception as e:
        print(f"No se pudo sincronizar con la nube: {e}")
