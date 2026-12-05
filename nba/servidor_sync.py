"""Servidor de sincronización por wifi entre el ordenador y la app del móvil.

Escucha en el puerto 8765 de la red de casa. El móvil (en la misma wifi) manda sus apuestas y pagos con el amigo,
el ordenador los junta con los suyos (gana el cambio más reciente) y le devuelve el resultado.
Pide un código de 6 cifras (datos/sync_codigo.txt) para que nadie más de la wifi pueda tocar los datos.

Lo arranca solo la web (app.py). Uso suelto:  py nba/servidor_sync.py
"""
import json
import random
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import sync_apuestas  # noqa: E402

PUERTO = 8765
CODIGO_F = AQUI / "datos" / "sync_codigo.txt"
PAGOS = AQUI / "datos" / "cuentas_amigo.csv"


def codigo():
    if not CODIGO_F.exists():
        CODIGO_F.write_text(f"{random.randint(0, 999999):06d}", encoding="utf-8")
    return CODIGO_F.read_text(encoding="utf-8").strip()


def leer_pagos():
    if not PAGOS.exists():
        return []
    return [{"fecha": str(r["fecha"]), "concepto": str(r["concepto"]), "importe": float(r["importe"])}
            for _, r in pd.read_csv(PAGOS, encoding="utf-8-sig").iterrows()]


def juntar_pagos(remotos):
    """Une los pagos de los dos lados sin repetir (mismo día, concepto e importe = mismo pago)."""
    locales = leer_pagos()
    clave = lambda p: (p["fecha"], p["concepto"], round(float(p["importe"]), 2))
    vistos = {clave(p) for p in locales}
    nuevos = [p for p in remotos if clave(p) not in vistos]
    todos = locales + [{"fecha": p["fecha"], "concepto": p["concepto"], "importe": float(p["importe"])} for p in nuevos]
    if nuevos:
        pd.DataFrame(todos, columns=["fecha", "concepto", "importe"]).to_csv(PAGOS, index=False, encoding="utf-8-sig")
    return todos, len(nuevos)


def _regla():
    """Lo aprendido cada mañana (datos/props/regla.json), para que el móvil puntúe igual."""
    try:
        return json.loads((AQUI / "datos" / "props" / "regla.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, estado, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _autorizado(self):
        q = parse_qs(urlparse(self.path).query)
        return q.get("codigo", [""])[0] == codigo()

    def do_GET(self):
        if urlparse(self.path).path == "/ping":
            return self._responder(200 if self._autorizado() else 403, {"ok": self._autorizado()})
        self._responder(404, {"error": "no existe"})

    def do_POST(self):
        if urlparse(self.path).path != "/sync":
            return self._responder(404, {"error": "no existe"})
        if not self._autorizado():
            return self._responder(403, {"error": "código incorrecto"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            datos = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            llegadas = sync_apuestas.fusionar(datos.get("apuestas", []))
            pagos, pagos_nuevos = juntar_pagos(datos.get("pagos", []))
            import nube
            import aciertos
            c = nube.config()
            self._responder(200, {"apuestas": sync_apuestas.todas_en_formato_app(), "pagos": pagos,
                                  "llegadas": llegadas + pagos_nuevos,
                                  # el móvil copia la configuración de la nube la primera vez que se conecta por wifi
                                  "nube": {"url": c.get("url", ""), "clave": c["clave"]} if nube.configurada() else None,
                                  "regla": _regla(),
                                  "aciertos": aciertos.leer()})  # cuánto acierta cada cosa (nba/aciertos.py)
        except Exception as e:
            self._responder(500, {"error": str(e)})

    def log_message(self, *args):  # sin ruido en la consola
        pass


if __name__ == "__main__":
    codigo()
    ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador).serve_forever()
