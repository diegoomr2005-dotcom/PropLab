"""Pasa al proyecto del móvil (C:\\dev\\nba-app, pestaña 🎾 Tenis) los ajustes del modelo de tenis:
forma del día (datos/forma.json), superficies (histórico + Challenger/WTA 125, en el orden en que las busca el Lab)
y lo aprendido por el seguimiento (datos/regla.json). Después hay que compilar: C:\\dev\\nba-app\\compilar.bat.
py exportar_movil.py
"""
import json
import shutil
from pathlib import Path

import lab
from historico import AQUI

ASSETS = Path(__file__).resolve().parent.parent / "app-android" / "app" / "src" / "main" / "assets"


def exportar():
    ASSETS.mkdir(parents=True, exist_ok=True)
    shutil.copy(AQUI / "datos" / "forma.json", ASSETS / "tenis_forma.json")
    m = lab.mapa_superficies()
    orden = sorted(m.items(), key=lambda x: -len(x[0]))  # igual que lab.superficie
    (ASSETS / "tenis_superficies.json").write_text(json.dumps(orden, ensure_ascii=False), encoding="utf-8")
    regla = lab.leer_regla()
    (ASSETS / "tenis_regla.json").write_text(json.dumps(regla, ensure_ascii=False), encoding="utf-8")
    return len(orden), regla.get("fecha", "sin aprender aún")


if __name__ == "__main__":
    n, f = exportar()
    print(f"Móvil al día: {n} ciudades con superficie, regla del {f} -> {ASSETS}")
