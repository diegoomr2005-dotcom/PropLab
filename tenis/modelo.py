"""Modelo de partido de tenis (cadena de Markov punto -> juego -> set -> partido).

pa = probabilidad de que A gane un punto con su saque; pb = lo mismo para B con el suyo.
`partido(pa, pb, mejor_de)` da la distribución exacta de juegos totales, juegos de cada uno y sets.
Sin datos punto a punto: pa y pb salen de la cuota del ganador (diferencia) y del nivel de saque
esperado de la pareja en esa superficie (suma), ver `ajustar`.
"""
from functools import lru_cache
from collections import defaultdict

PASO = 0.0025  # redondeo de pa/pb para la caché


def p_juego(p):
    """Probabilidad de ganar un juego al saque ganando cada punto con p."""
    q = 1 - p
    deuce = p * p / (p * p + q * q)
    return p**4 * (1 + 4 * q + 10 * q * q) + 20 * p**3 * q**3 * deuce


@lru_cache(maxsize=None)
def p_tiebreak(pa, pb, a_saca):
    """Prob. de que A gane un tie-break a 7 (saca primero quien `a_saca`; luego de 2 en 2)."""
    # estado (a, b): puntos; el punto n (0-based) lo saca el primero si n % 4 in (0, 3)
    memo = {}

    def f(a, b):
        if (a, b) in memo:
            return memo[(a, b)]
        if a >= 7 and a - b >= 2:
            return 1.0
        if b >= 7 and b - a >= 2:
            return 0.0
        if a >= 6 and b >= 6 and a == b:
            # a partir de 6-6 el ciclo se repite cada 2 puntos: resolver con fórmula cerrada
            n = a + b
            s1 = (n % 4) in (0, 3)  # saca el primero
            p1 = (pa if a_saca else 1 - pb) if s1 else (1 - pb if a_saca else pa)
            s2 = ((n + 1) % 4) in (0, 3)
            p2 = (pa if a_saca else 1 - pb) if s2 else (1 - pb if a_saca else pa)
            gana2 = p1 * p2
            pierde2 = (1 - p1) * (1 - p2)
            r = gana2 / (gana2 + pierde2)
            memo[(a, b)] = r
            return r
        n = a + b
        saca_primero = (n % 4) in (0, 3)
        a_al_saque = a_saca if saca_primero else not a_saca
        p = pa if a_al_saque else 1 - pb
        r = p * f(a + 1, b) + (1 - p) * f(a, b + 1)
        memo[(a, b)] = r
        return r

    return f(0, 0)


@lru_cache(maxsize=None)
def set_dist(pa, pb, a_saca):
    """Distribución de marcadores de un set {(juegos A, juegos B): prob}. Tie-break a 6-6."""
    ga, gb = p_juego(pa), p_juego(pb)
    tb = p_tiebreak(pa, pb, a_saca)
    out = defaultdict(float)
    estados = {(0, 0): 1.0}
    while estados:
        nuevos = defaultdict(float)
        for (a, b), pr in estados.items():
            if (a >= 6 and a - b >= 2) or (b >= 6 and b - a >= 2) or a == 7 or b == 7:
                out[(a, b)] += pr
                continue
            if a == 6 and b == 6:
                out[(7, 6)] += pr * tb
                out[(6, 7)] += pr * (1 - tb)
                continue
            saca_a = a_saca if (a + b) % 2 == 0 else not a_saca
            g = ga if saca_a else 1 - gb
            nuevos[(a + 1, b)] += pr * g
            nuevos[(a, b + 1)] += pr * (1 - g)
        estados = nuevos
    return dict(out)


def redondear(x):
    return round(round(x / PASO) * PASO, 4)


@lru_cache(maxsize=None)
def partido(pa, pb, mejor_de=3):
    """Distribución del partido: {(sets A, sets B, juegos A, juegos B): prob}.
    Quién saca primero se sortea (50 %); los sets siguientes siguen la regla de paridad."""
    pa, pb = redondear(pa), redondear(pb)
    gana = mejor_de // 2 + 1
    fin = defaultdict(float)
    estados = defaultdict(float)
    estados[(0, 0, True, 0, 0)] += 0.5
    estados[(0, 0, False, 0, 0)] += 0.5
    while estados:
        nuevos = defaultdict(float)
        for (sa, sb, a_saca, ja, jb), pr in estados.items():
            for (x, y), q in set_dist(pa, pb, a_saca).items():
                nsa, nsb = sa + (x > y), sb + (y > x)
                sig = a_saca if (x + y) % 2 == 0 else not a_saca
                clave = (nsa, nsb, ja + x, jb + y)
                if nsa == gana or nsb == gana:
                    fin[clave] += pr * q
                else:
                    nuevos[(nsa, nsb, sig, ja + x, jb + y)] += pr * q
        estados = nuevos
    return dict(fin)


def resumen(dist):
    """Prob. de que gane A, media de juegos, y distribuciones de total, juegos A/B, sets y hándicap."""
    total, ja_d, jb_d, sets, hand = (defaultdict(float) for _ in range(5))
    gana_a = 0.0
    for (sa, sb, ja, jb), p in dist.items():
        gana_a += p * (sa > sb)
        total[ja + jb] += p
        ja_d[ja] += p
        jb_d[jb] += p
        sets[sa + sb] += p
        hand[ja - jb] += p
    media = sum(k * v for k, v in total.items())
    return {"gana_a": gana_a, "media_total": media, "total": dict(total), "juegos_a": dict(ja_d),
            "juegos_b": dict(jb_d), "sets": dict(sets), "handicap": dict(hand)}


def p_gana(pa, pb, mejor_de=3):
    return sum(p for (sa, sb, _, _), p in partido(pa, pb, mejor_de).items() if sa > sb)


def ajustar(p_mercado, nivel, mejor_de=3):
    """pa, pb tales que (pa+pb)/2 = nivel y A gana con prob p_mercado (bisección sobre la diferencia)."""
    lo, hi = -0.25, 0.25
    for _ in range(18):
        d = (lo + hi) / 2
        if p_gana(nivel + d, nivel - d, mejor_de) < p_mercado:
            lo = d
        else:
            hi = d
    d = (lo + hi) / 2
    return redondear(nivel + d), redondear(nivel - d)


# --- Forma del día: la diferencia d=(pa-pb)/2 no es fija, varía ~Normal(d, sigma) de un partido a otro.
# Así salen más palizas y menos partidos a 3 sets, como en la realidad (el Markov fijo da ~10 puntos de más).
NODOS = [(-2.0202, 0.0200), (-0.9586, 0.3936), (0.0, 0.9453), (0.9586, 0.3936), (2.0202, 0.0200)]  # Gauss-Hermite 5
_SUMA = sum(w for _, w in NODOS)


def partido_forma(nivel, d, sigma, mejor_de=3):
    if sigma <= 0:
        return partido(nivel + d, nivel - d, mejor_de)
    out = defaultdict(float)
    for x, w in NODOS:
        dd = d + sigma * x * 2 ** 0.5
        for k, p in partido(nivel + dd, nivel - dd, mejor_de).items():
            out[k] += p * w / _SUMA
    return dict(out)


def ajustar_forma(p_mercado, nivel, sigma, mejor_de=3):
    """d tal que, con la forma del día, A gana con prob p_mercado."""
    lo, hi = -0.3, 0.3
    for _ in range(16):
        d = (lo + hi) / 2
        g = sum(p for (sa, sb, _, _), p in partido_forma(nivel, d, sigma, mejor_de).items() if sa > sb)
        lo, hi = (d, hi) if g < p_mercado else (lo, d)
    return (lo + hi) / 2


def p_mas(dist_1d, linea):
    """Prob. de pasar de la línea (x.5) en una distribución {valor: prob}."""
    return sum(p for k, p in dist_1d.items() if k > linea)


if __name__ == "__main__":
    import time
    t = time.time()
    pa, pb = ajustar(0.70, 0.63, 3)
    r = resumen(partido(pa, pb, 3))
    print(pa, pb, round(r["gana_a"], 3), round(r["media_total"], 2), "Más de 22.5:", round(p_mas(r["total"], 22.5), 3),
          "sets 3:", round(r["sets"].get(3, 0), 3), f"{time.time()-t:.2f}s")
    print("p_juego(0.63)=", round(p_juego(0.63), 3))
