"""Resuelve solas las apuestas pendientes que tienen selecciones guardadas (columna «selecciones», JSON).

Cada selección: {"player_id", "jugador", "fecha_us", "mercado", "lado", "linea"}.
- Alguna selección fallada  -> la apuesta queda «perdida».
- Todas acertadas           -> «ganada».
- Un jugador no jugó o quedó justo en la línea -> se deja pendiente con una nota para que la revises.

Uso suelto:  py nba/apuestas_auto.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
ARCHIVO = AQUI / "datos" / "apuestas.csv"
PJ = AQUI / "datos" / "2026-27" / "partidos_jugadores.csv"


def copiar_amigo():
    """Las apuestas de un amigo (que copia las tuyas) llevan las mismas selecciones que tu apuesta
    de ese día. Si una apuesta cuya descripción empieza por «Amigo» no tiene selecciones, se copian de la
    otra apuesta del mismo día que sí las tenga (la más reciente)."""
    if not ARCHIVO.exists():
        return []
    df = pd.read_csv(ARCHIVO, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str})
    if "selecciones" not in df.columns:
        return []
    tiene = df["selecciones"].fillna("").str.strip() != ""
    es_amigo = df["descripcion"].fillna("").str.strip().str.lower().str.startswith("amigo")
    cambios = []
    for i, r in df[es_amigo & ~tiene].iterrows():
        origen = df[(df["fecha"] == r["fecha"]) & ~es_amigo & tiene]
        if origen.empty:
            continue
        o = origen.iloc[-1]
        df.at[i, "selecciones"] = o["selecciones"]
        if not (isinstance(r["notas"], str) and r["notas"].strip()):
            df.at[i, "notas"] = o["notas"]
        if "modificado" in df.columns:
            df.at[i, "modificado"] = _ahora_ms()
        cambios.append(f"Apuesta {r['id']} (Amigo): copiadas las selecciones de «{o['descripcion']}»")
    if cambios:
        df.to_csv(ARCHIVO, index=False, encoding="utf-8-sig")
        _sincronizar()
    return cambios


def resolver(pj=None):
    if not ARCHIVO.exists():
        return []
    copiar_amigo()
    sys.path.insert(0, str(AQUI))
    from props_lab import COMPONENTES

    if pj is None:
        pj = pd.read_csv(PJ, encoding="utf-8-sig")
    df = pd.read_csv(ARCHIVO, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str})
    if "selecciones" not in df.columns:
        return []
    jugado = pj.set_index(["PLAYER_ID", "GAME_DATE"])
    ultimo_dia = pj["GAME_DATE"].max()
    cambios = []
    for i, r in df.iterrows():
        if r["estado"] != "pendiente" or not isinstance(r["selecciones"], str) or not r["selecciones"].strip():
            continue
        sels = json.loads(r["selecciones"])
        perdida, pendientes, revisar = False, 0, []
        for s in sels:
            k = (s["player_id"], s["fecha_us"])
            if k not in jugado.index:
                if s["fecha_us"] <= ultimo_dia:
                    revisar.append(f"{s['jugador']} no jugó")
                else:
                    pendientes += 1
                continue
            fila = jugado.loc[k]
            fila = fila.iloc[0] if isinstance(fila, pd.DataFrame) else fila
            v = float(sum(fila[c] for c in COMPONENTES[s["mercado"]]))
            if v == s["linea"]:
                revisar.append(f"{s['jugador']} hizo justo {v:g}")
            elif (v > s["linea"]) != (s["lado"] == "Mas"):
                perdida = True
        if perdida:
            df.at[i, "estado"] = "perdida"
            if "modificado" in df.columns:
                df.at[i, "modificado"] = _ahora_ms()
            cambios.append(f"Apuesta {r['id']} ({r['descripcion']}): perdida")
        elif revisar:
            nota = "⚠ Revisar: " + ", ".join(revisar)
            if nota not in str(r.get("notas", "")):
                df.at[i, "notas"] = (str(r["notas"]) + " | " if isinstance(r["notas"], str) and r["notas"] else "") + nota
                cambios.append(f"Apuesta {r['id']}: {nota}")
        elif pendientes == 0:
            df.at[i, "estado"] = "ganada"
            if "modificado" in df.columns:
                df.at[i, "modificado"] = _ahora_ms()
            cambios.append(f"Apuesta {r['id']} ({r['descripcion']}): ganada")
    if cambios:
        df.to_csv(ARCHIVO, index=False, encoding="utf-8-sig")
        _sincronizar()
    return cambios


def _ahora_ms():
    import time
    return int(time.time() * 1000)


def _sincronizar():
    sys.path.insert(0, str(AQUI))
    import sync_apuestas
    sync_apuestas.sincronizar()


if __name__ == "__main__":
    for c in resolver() or ["Nada que resolver."]:
        print(c)


def selecciones_jugadas(pj=None, persona="Usuario"):
    """Una fila por cada selección de tus apuestas ya jugada: jugador, mercado, lado, línea, real y si acertó.
    También el nº de selecciones de su apuesta y si la apuesta entera se ganó."""
    if not ARCHIVO.exists():
        return pd.DataFrame()
    sys.path.insert(0, str(AQUI))
    from props_lab import COMPONENTES
    if pj is None:
        pj = pd.read_csv(PJ, encoding="utf-8-sig")
    df = pd.read_csv(ARCHIVO, encoding="utf-8-sig", dtype={"notas": str, "descripcion": str, "selecciones": str})
    if "selecciones" not in df.columns:
        return pd.DataFrame()
    amigo = df["descripcion"].fillna("").str.strip().str.lower().str.startswith("amigo")
    df = df[amigo] if persona == "Amigo" else df[~amigo]
    jugado = pj.set_index(["PLAYER_ID", "GAME_DATE"])
    filas = []
    for _, r in df.iterrows():
        if not isinstance(r["selecciones"], str) or not r["selecciones"].strip():
            continue
        sels = json.loads(r["selecciones"])
        for s in sels:
            k = (s["player_id"], s["fecha_us"])
            if k not in jugado.index:
                continue
            fila = jugado.loc[k]
            fila = fila.iloc[0] if isinstance(fila, pd.DataFrame) else fila
            v = float(sum(fila[c] for c in COMPONENTES[s["mercado"]]))
            if v == s["linea"]:
                continue
            filas.append({"apuesta": r["id"], "fecha": r["fecha"], "jugador": s["jugador"], "mercado": s["mercado"],
                          "lado": s["lado"], "linea": s["linea"], "real": v, "n_sel": len(sels),
                          "estado_apuesta": r["estado"],
                          "acierto": (v > s["linea"]) == (s["lado"] == "Mas")})
    return pd.DataFrame(filas)
