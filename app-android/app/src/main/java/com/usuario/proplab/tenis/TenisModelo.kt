package com.usuario.proplab.tenis

import kotlin.math.pow
import kotlin.math.sqrt

/** Modelo de tenis (copia exacta de tenis/modelo.py del PC): Markov punto -> juego -> tie-break -> set -> partido,
 *  con la «forma del día» (la diferencia varía ~Normal(d, sigma), Gauss-Hermite de 5 nodos). */
object TenisModelo {
    private const val PASO = 0.0025

    class Resumen(val ganaA: Double, val mediaTotal: Double, val total: Map<Int, Double>, val juegosA: Map<Int, Double>,
                  val juegosB: Map<Int, Double>, val sets: Map<Int, Double>, val handicap: Map<Int, Double>)

    fun pJuego(p: Double): Double {
        val q = 1 - p
        val deuce = p * p / (p * p + q * q)
        return p.pow(4) * (1 + 4 * q + 10 * q * q) + 20 * p.pow(3) * q.pow(3) * deuce
    }

    fun pTiebreak(pa: Double, pb: Double, aSaca: Boolean): Double {
        val memo = HashMap<Int, Double>()
        fun probPunto(n: Int): Double {
            val sacaPrimero = (n % 4) == 0 || (n % 4) == 3
            val aAlSaque = if (sacaPrimero) aSaca else !aSaca
            return if (aAlSaque) pa else 1 - pb
        }
        fun f(a: Int, b: Int): Double {
            val k = a * 100 + b
            memo[k]?.let { return it }
            val r = when {
                a >= 7 && a - b >= 2 -> 1.0
                b >= 7 && b - a >= 2 -> 0.0
                a >= 6 && b >= 6 && a == b -> {
                    val p1 = probPunto(a + b); val p2 = probPunto(a + b + 1)
                    val gana2 = p1 * p2; val pierde2 = (1 - p1) * (1 - p2)
                    gana2 / (gana2 + pierde2)
                }
                else -> { val p = probPunto(a + b); p * f(a + 1, b) + (1 - p) * f(a, b + 1) }
            }
            memo[k] = r
            return r
        }
        return f(0, 0)
    }

    private val cacheSet = HashMap<String, List<Triple<Int, Int, Double>>>()

    /** Marcadores de un set (juegos A, juegos B, prob). Tie-break a 6-6. */
    fun setDist(pa: Double, pb: Double, aSaca: Boolean): List<Triple<Int, Int, Double>> = synchronized(cacheSet) {
        cacheSet.getOrPut("$pa|$pb|$aSaca") {
            val ga = pJuego(pa); val gb = pJuego(pb); val tb = pTiebreak(pa, pb, aSaca)
            val out = HashMap<Int, Double>()
            var estados = hashMapOf(0 to 1.0)
            while (estados.isNotEmpty()) {
                val nuevos = HashMap<Int, Double>()
                for ((k, pr) in estados) {
                    val a = k / 100; val b = k % 100
                    if ((a >= 6 && a - b >= 2) || (b >= 6 && b - a >= 2) || a == 7 || b == 7) {
                        out.merge(k, pr, Double::plus); continue
                    }
                    if (a == 6 && b == 6) {
                        out.merge(706, pr * tb, Double::plus); out.merge(607, pr * (1 - tb), Double::plus); continue
                    }
                    val sacaA = if ((a + b) % 2 == 0) aSaca else !aSaca
                    val g = if (sacaA) ga else 1 - gb
                    nuevos.merge((a + 1) * 100 + b, pr * g, Double::plus)
                    nuevos.merge(a * 100 + b + 1, pr * (1 - g), Double::plus)
                }
                estados = nuevos
            }
            out.map { (k, v) -> Triple(k / 100, k % 100, v) }
        }
    }

    fun redondear(x: Double): Double = Math.rint(Math.rint(x / PASO) * PASO * 1e4) / 1e4

    private val cachePartido = HashMap<String, Map<Long, Double>>()

    private fun clave(sa: Int, sb: Int, ja: Int, jb: Int): Long = (sa.toLong() shl 24) or (sb.toLong() shl 16) or (ja.toLong() shl 8) or jb.toLong()

    /** Partido: {clave(sets A, sets B, juegos A, juegos B): prob}. Quién saca primero se sortea; luego, paridad. */
    fun partido(pa0: Double, pb0: Double, mejorDe: Int): Map<Long, Double> {
        val pa = redondear(pa0); val pb = redondear(pb0)
        val k = "$pa|$pb|$mejorDe"
        synchronized(cachePartido) { cachePartido[k]?.let { return it } }
        val gana = mejorDe / 2 + 1
        val fin = HashMap<Long, Double>()
        // estado: sa, sb, aSaca, ja, jb
        var estados = HashMap<String, Double>()
        estados["0|0|1|0|0"] = 0.5; estados["0|0|0|0|0"] = 0.5
        while (estados.isNotEmpty()) {
            val nuevos = HashMap<String, Double>()
            for ((e, pr) in estados) {
                val v = e.split('|').map { it.toInt() }
                val sa = v[0]; val sb = v[1]; val aSaca = v[2] == 1; val ja = v[3]; val jb = v[4]
                for ((x, y, q) in setDist(pa, pb, aSaca)) {
                    val nsa = sa + if (x > y) 1 else 0; val nsb = sb + if (y > x) 1 else 0
                    val sig = if ((x + y) % 2 == 0) aSaca else !aSaca
                    if (nsa == gana || nsb == gana) fin.merge(clave(nsa, nsb, ja + x, jb + y), pr * q, Double::plus)
                    else nuevos.merge("$nsa|$nsb|${if (sig) 1 else 0}|${ja + x}|${jb + y}", pr * q, Double::plus)
                }
            }
            estados = nuevos
        }
        synchronized(cachePartido) { cachePartido[k] = fin }
        return fin
    }

    private val NODOS = listOf(-2.0202 to 0.0200, -0.9586 to 0.3936, 0.0 to 0.9453, 0.9586 to 0.3936, 2.0202 to 0.0200)
    private val SUMA = NODOS.sumOf { it.second }

    fun partidoForma(nivel: Double, d: Double, sigma: Double, mejorDe: Int): Map<Long, Double> {
        if (sigma <= 0) return partido(nivel + d, nivel - d, mejorDe)
        val out = HashMap<Long, Double>()
        for ((x, w) in NODOS) {
            val dd = d + sigma * x * sqrt(2.0)
            for ((k, p) in partido(nivel + dd, nivel - dd, mejorDe)) out.merge(k, p * w / SUMA, Double::plus)
        }
        return out
    }

    private fun ganaA(dist: Map<Long, Double>) = dist.entries.sumOf { (k, p) -> if (((k shr 24) and 0xFF) > ((k shr 16) and 0xFF)) p else 0.0 }

    /** d tal que, con la forma del día, A gana con prob pMercado (bisección, como en el PC). */
    fun ajustarForma(pMercado: Double, nivel: Double, sigma: Double, mejorDe: Int): Double {
        var lo = -0.3; var hi = 0.3
        repeat(16) {
            val d = (lo + hi) / 2
            if (ganaA(partidoForma(nivel, d, sigma, mejorDe)) < pMercado) lo = d else hi = d
        }
        return (lo + hi) / 2
    }

    fun resumen(dist: Map<Long, Double>): Resumen {
        val total = HashMap<Int, Double>(); val ja = HashMap<Int, Double>(); val jb = HashMap<Int, Double>()
        val sets = HashMap<Int, Double>(); val hand = HashMap<Int, Double>()
        var gana = 0.0
        for ((k, p) in dist) {
            val sa = ((k shr 24) and 0xFF).toInt(); val sb = ((k shr 16) and 0xFF).toInt()
            val a = ((k shr 8) and 0xFF).toInt(); val b = (k and 0xFF).toInt()
            if (sa > sb) gana += p
            total.merge(a + b, p, Double::plus); ja.merge(a, p, Double::plus); jb.merge(b, p, Double::plus)
            sets.merge(sa + sb, p, Double::plus); hand.merge(a - b, p, Double::plus)
        }
        return Resumen(gana, total.entries.sumOf { it.key * it.value }, total, ja, jb, sets, hand)
    }
}
