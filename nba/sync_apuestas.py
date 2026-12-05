"""Sincroniza las apuestas del ordenador (datos/apuestas.csv) con la app del móvil.

Las dos partes comparten el archivo datos/apuestas_sync.json, que está en OneDrive:
la app del móvil lo lee y lo escribe a través de la app de OneDrive, y el ordenador hace lo mismo aquí.

Cada apuesta lleva:
  uid         identificador único (las antiguas usan uno fijo calculado con fecha, importe, cuota y texto,
              igual en el móvil y en el ordenador, para no duplicarlas)
  modificado  momento del último cambio (milisegundos); al juntar, gana el cambio más reciente
  borrado     True si se borró (se guarda para que el borrado llegue al otro lado)

Uso suelto:  py nba/sync_apuestas.py
"""
import json
import math
import time
import uuid
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
CSV = AQUI / "datos" / "apuestas.csv"
SYNC = AQUI / "datos" / "apuestas_sync.json"
COLS = ["id", "fecha", "descripcion", "importe", "cuota", "estado", "notas", "selecciones", "uid", "modificado",
        "borrado", "parte_usuario"]


def ahora_ms():
    return int(time.time() * 1000)


def uid_antiguo(fecha, importe, cuota, descripcion):
    return f"legacy|{fecha}|{float(importe):.2f}|{float(cuota):.2f}|{descripcion}"


def _txt(x):
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else str(x)


def leer_csv():
    if not CSV.exists():
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(CSV, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str,
                                                        "uid": str})
    for c, defecto in (("selecciones", ""), ("uid", ""), ("modificado", 0), ("borrado", False), ("notas", ""),
                       ("parte_usuario", 0.0)):
        if c not in df.columns:
            df[c] = defecto
    df["notas"] = df["notas"].map(_txt)
    df["selecciones"] = df["selecciones"].map(_txt)
    df["uid"] = df["uid"].map(_txt)
    df["modificado"] = pd.to_numeric(df["modificado"], errors="coerce").fillna(0).astype("int64")
    df["borrado"] = df["borrado"].map(lambda x: str(x).lower() == "true")
    df["parte_usuario"] = pd.to_numeric(df["parte_usuario"], errors="coerce").fillna(0.0)
    sin = df["uid"] == ""
    df.loc[sin, "uid"] = [uid_antiguo(r["fecha"], r["importe"], r["cuota"], r["descripcion"])
                          for _, r in df[sin].iterrows()]
    return df[COLS]


# ---------- conversión fila CSV <-> formato JSON de la app
def _sel_a_app(s):
    return {"playerId": int(s["player_id"]), "jugador": s["jugador"], "fechaUs": s["fecha_us"],
            "equipo": s.get("equipo", ""), "rival": s.get("rival", ""), "inicioUtc": s.get("inicio_utc", ""),
            "mercado": s["mercado"], "lado": s["lado"], "linea": float(s["linea"])}


def _sel_a_pc(s):
    return {"player_id": int(s["playerId"]), "jugador": s["jugador"], "fecha_us": s["fechaUs"],
            "equipo": s.get("equipo", ""), "rival": s.get("rival", ""), "inicio_utc": s.get("inicioUtc", ""),
            "mercado": s["mercado"], "lado": s["lado"], "linea": float(s["linea"])}


def fila_a_app(r):
    sels = json.loads(r["selecciones"]) if r["selecciones"].strip() else []
    return {"id": int(r["id"]), "fecha": str(r["fecha"]), "descripcion": _txt(r["descripcion"]) or "Apuesta",
            "importe": float(r["importe"]), "cuota": float(r["cuota"]), "estado": r["estado"],
            "notas": _txt(r["notas"]), "selecciones": [_sel_a_app(s) for s in sels], "uid": r["uid"],
            "modificado": int(r["modificado"]), "borrado": bool(r["borrado"]),
            "parteUsuario": float(r.get("parte_usuario", 0) or 0)}


def app_a_fila(a):
    sels = a.get("selecciones") or []
    return {"id": int(a.get("id", 0)), "fecha": a["fecha"], "descripcion": a.get("descripcion", "Apuesta"),
            "importe": float(a["importe"]), "cuota": float(a["cuota"]), "estado": a.get("estado", "pendiente"),
            "notas": a.get("notas", ""),
            "selecciones": json.dumps([_sel_a_pc(s) for s in sels], ensure_ascii=False) if sels else "",
            "uid": a.get("uid") or uid_antiguo(a["fecha"], a["importe"], a["cuota"], a.get("descripcion", "")),
            "modificado": int(a.get("modificado", 0)), "borrado": bool(a.get("borrado", False)),
            "parte_usuario": float(a.get("parteUsuario", 0) or 0)}


def sincronizar():
    """Junta el CSV del ordenador con el archivo compartido; gana el cambio más reciente. Devuelve cuántas
    apuestas llegaron o cambiaron desde el móvil."""
    remotas = []
    if SYNC.exists():
        try:
            remotas = json.loads(SYNC.read_text(encoding="utf-8"))
        except Exception:
            remotas = []
    return fusionar(remotas)


def todas_en_formato_app():
    """Todas las apuestas (también las borradas, para que el borrado llegue al otro lado) en formato de la app."""
    return [fila_a_app(r) for _, r in leer_csv().sort_values(["fecha", "id"]).iterrows()]


def fusionar(remotas):
    """Junta una lista de apuestas en formato de la app con el CSV del ordenador; gana el cambio más reciente."""
    local = leer_csv()
    por_uid = {r["uid"]: r.to_dict() for _, r in local.iterrows()}
    cambios = 0
    for a in remotas:
        f = app_a_fila(a)
        actual = por_uid.get(f["uid"])
        if actual is None:
            f["id"] = 0  # se le da número abajo
            por_uid[f["uid"]] = f
            cambios += 1
        elif f["modificado"] > int(actual["modificado"]):
            f["id"] = actual["id"]
            por_uid[f["uid"]] = f
            cambios += 1
    filas = list(por_uid.values())
    siguiente = max([int(r["id"]) for r in filas] + [0]) + 1
    for r in filas:
        if not r["id"]:
            r["id"] = siguiente
            siguiente += 1
    df = pd.DataFrame(filas, columns=COLS).sort_values(["fecha", "id"])
    df.to_csv(CSV, index=False, encoding="utf-8-sig")
    SYNC.write_text(json.dumps([fila_a_app(r) for _, r in df.iterrows()], ensure_ascii=False), encoding="utf-8")
    return cambios


if __name__ == "__main__":
    print(f"Sincronizado: {sincronizar()} cambios llegados del móvil")
