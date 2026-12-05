"""Ajusta la forma del día (sigma) y el nivel de saque por gira × mejor de con 2025, y lo comprueba con 2026.

Objetivo: que cuadren a la vez el % de partidos al set decisivo y los juegos medios.
py ajustar_forma.py  -> guarda datos/forma.json
"""
import json
import time

import numpy as np

import modelo
from historico import AQUI, cargar

FORMA = AQUI / "datos" / "forma.json"


def prever(x, base, sigma, off, bo):
    dec, tot = [], []
    for r in x.itertuples():
        nivel = base[r.superficie] + off
        d = modelo.ajustar_forma(r.p_w, nivel, sigma, bo)
        s = modelo.resumen(modelo.partido_forma(nivel, d, sigma, bo))
        dec.append(s["sets"].get(bo, 0))
        tot.append(s["media_total"])
    return np.array(dec), np.array(tot)


def leer():
    return json.loads(FORMA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    # Rápido (2026-12-04, la versión con 20 combinaciones tardaba >30 min): 1) sigma que cuadra el % de partidos
    # al set decisivo (con nivel +0.02), interpolando; 2) con esa sigma, nivel que cuadra los juegos medios.
    t0 = time.time()
    d = cargar()
    rng = np.random.default_rng(7)
    res = json.loads(FORMA.read_text(encoding="utf-8")) if FORMA.exists() else {}
    BASES = {"ATP": {"Clay": .580, "Grass": .615, "Hard": .597}, "WTA": {"Clay": .549, "Grass": .563, "Hard": .555}}
    for gira, bo in (("ATP", 3), ("WTA", 3), ("ATP", 5)):
        if f"{gira}|{bo}" in res:
            continue
        base = BASES[gira]
        ent = d[(d.Date.dt.year <= 2025) & (d.gira == gira) & (d.mejor_de == bo)]
        x = ent.iloc[rng.choice(len(ent), min(250, len(ent)), replace=False)]
        real_dec, real_tot = (x.sets == bo).mean(), x.total.mean()
        sig_l, dec_l = [], []
        for sigma in (0.0, 0.02, 0.04):
            dec, _ = prever(x, base, sigma, 0.02, bo)
            sig_l.append(sigma); dec_l.append(dec.mean())
            print(f"{gira} bo{bo} sigma {sigma}: decisivo {dec.mean():.3f} (real {real_dec:.3f}) {time.time()-t0:.0f}s", flush=True)
        sigma = float(np.interp(real_dec, dec_l[::-1], sig_l[::-1]))
        sigma = round(min(max(sigma, 0.0), 0.05) / 0.0025) * 0.0025
        off_l, tot_l = [], []
        for off in (0.0, 0.02, 0.04):
            _, tot = prever(x, base, sigma, off, bo)
            off_l.append(off); tot_l.append(tot.mean())
            print(f"{gira} bo{bo} sigma {sigma} nivel+{off}: juegos {tot.mean():.2f} (real {real_tot:.2f}) {time.time()-t0:.0f}s", flush=True)
        off = round(float(np.interp(real_tot, tot_l, off_l)), 4)
        pru = d[(d.Date.dt.year == 2026) & (d.gira == gira) & (d.mejor_de == bo)]
        pru = pru.iloc[rng.choice(len(pru), min(500, len(pru)), replace=False)]
        dec, tot = prever(pru, base, sigma, off, bo)
        _, tot0 = prever(pru, base, 0.0, 0.0, bo)
        brier = ((dec - (pru.sets == bo)) ** 2).mean()
        res[f"{gira}|{bo}"] = {"sigma": sigma, "base": {k: round(v + off, 4) for k, v in base.items()}}
        FORMA.write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(f"== {gira} bo{bo}: sigma={sigma} nivel+{off} | 2026 ({len(pru)}): decisivo {dec.mean():.3f} vs "
              f"{(pru.sets == bo).mean():.3f} (Brier {brier:.4f}), juegos {tot.mean():.2f} vs {pru.total.mean():.2f}, "
              f"error medio {np.abs(pru.total - tot).mean():.2f} (sin forma {np.abs(pru.total - tot0).mean():.2f})", flush=True)
    print("Guardado", FORMA)
