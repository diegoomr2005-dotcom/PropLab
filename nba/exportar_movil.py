"""Mete tus datos del ordenador dentro de la app del móvil (para cuando no está vinculada con OneDrive).

Uso:  py nba/exportar_movil.py   y luego compilar la app (app-android/compilar.bat)
Al instalar el APK nuevo, la app junta estas apuestas con las suyas (por su uid: gana el cambio más reciente,
sin duplicar ni borrar nada) y añade los movimientos de dinero con Amigo que no tenga.

Crea en app-android/app/src/main/assets:
  apuestas.json      todas las apuestas (mismo formato que apuestas_sync.json)
  movimientos.json   dinero con Amigo (importe > 0 = Amigo te dio; < 0 = le devolviste)
  propuestas.json    propuestas del seguimiento (solo se usan en la primera instalación)
  ajustes.json       límite y avisos (solo primera instalación)
  datos_version.txt  marca para que la app sepa que hay datos nuevos
"""
import json
import time
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
DESTINO = Path("app-android/app/src/main/assets")
DESTINO.mkdir(parents=True, exist_ok=True)

import sys
sys.path.insert(0, str(AQUI))
import sync_apuestas  # noqa: E402

# apuestas: primero se sincroniza para que el archivo compartido esté al día
sync_apuestas.sincronizar()
(DESTINO / "apuestas.json").write_text(sync_apuestas.SYNC.read_text(encoding="utf-8"), encoding="utf-8")
n_ap = len(json.loads(sync_apuestas.SYNC.read_text(encoding="utf-8")))

# dinero con Amigo
movs = []
f = AQUI / "datos" / "cuentas_amigo.csv"
if f.exists():
    for _, r in pd.read_csv(f, encoding="utf-8-sig").iterrows():
        movs.append({"fecha": str(r["fecha"]), "concepto": str(r["concepto"]), "importe": float(r["importe"])})
(DESTINO / "movimientos.json").write_text(json.dumps(movs, ensure_ascii=False), encoding="utf-8")

# propuestas del seguimiento
pr = pd.read_csv(AQUI / "datos" / "props" / "propuestas.csv", encoding="utf-8-sig")
props = [{"guardado": r["guardado_utc"], "eventoId": r["evento_id"], "fechaUs": r["fecha_us"], "jugador": r["jugador"],
          "playerId": int(r["player_id"]), "mercado": r["mercado"], "lado": r["lado"], "linea": float(r["linea"]),
          "cuota": float(r["cuota"]), "nota": r["nota"]} for _, r in pr.iterrows()]
(DESTINO / "propuestas.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")

# límite y avisos
cfg = {}
c = AQUI / "datos" / "apuestas_config.json"
if c.exists():
    j = json.loads(c.read_text(encoding="utf-8"))
    cfg = {"limiteMensual": float(j.get("limite_mensual", 0)), "avisoRacha": int(j.get("aviso_racha", 3)),
           "avisoSemana": float(j.get("aviso_semana", 20))}
(DESTINO / "ajustes.json").write_text(json.dumps(cfg), encoding="utf-8")

(DESTINO / "datos_version.txt").write_text(str(int(time.time())), encoding="utf-8")
print(f"{n_ap} apuestas, {len(movs)} movimientos con Amigo y {len(props)} propuestas copiadas a la app")
