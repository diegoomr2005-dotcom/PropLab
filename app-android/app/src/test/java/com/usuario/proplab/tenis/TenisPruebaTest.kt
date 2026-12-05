package com.usuario.proplab.tenis

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assumptions.assumeTrue
import org.junit.jupiter.api.Test
import java.io.File
import kotlin.math.abs

/** Comprueba que el tenis del móvil da lo mismo que el del PC (tenis/modelo.py y tenis/lab.py).
 *  Se lanza con: gradle testDebugUnitTest --tests "*TenisPrueba*" */
class TenisPruebaTest {
    private val assets = File("src/main/assets")
    private val pc = File(System.getenv("TENIS_PRUEBA") ?: "")

    @Test
    fun modeloIgualQueElPc() {
        // valores del PC: resumen(partido_forma(0.6336, 0.05, 0.04, 3)) y ajustar_forma(0.7, 0.6336, 0.04, 3)
        val r = TenisModelo.resumen(TenisModelo.partidoForma(0.6336, 0.05, 0.04, 3))
        assertEquals(0.81289, r.ganaA, 1e-5)
        assertEquals(22.254262, r.mediaTotal, 1e-5)
        assertEquals(0.302471, r.sets[3]!!, 1e-5)
        assertEquals(0.029850769042968742, TenisModelo.ajustarForma(0.7, 0.6336, 0.04, 3), 1e-9)
    }

    @Test
    fun labIgualQueElPc() {
        assumeTrue(File(pc, "cuotas.csv").exists())
        TenisLab.cargarTextos(File(assets, "tenis_forma.json").readText(), File(assets, "tenis_superficies.json").readText(),
            File(assets, "tenis_regla.json").readText())
        assertEquals("WTA Angers", TenisLab.competicion("WTA 125K Angers, France Women Singles", "WTA"))
        assertEquals("Challenger Soma Bay", TenisLab.competicion("ATP Soma Bay Challenger", "Challenger"))
        val cuotas = leerCsv(File(pc, "cuotas.csv")).map {
            CuotaT(it["partido"]!!, it["gira"]!!, it["torneo"]!!, it["inicio"]!!, it["local"]!!, it["visitante"]!!,
                it["casa"]!!, it["mercado"]!!, it["jugador"]!!, it["lado"]!!, it["linea"]!!.toDoubleOrNull(), it["cuota"]!!.toDouble())
        }
        val k = TenisLab.analizar(cuotas).associateBy { "${it.clave}|${it.mercado}|${it.jugador}|${it.lado}|${it.linea}" }
        val py = leerCsv(File(pc, "py_lab.csv"))
        var malas = 0
        for (f in py) {
            val l = k["${f["clave"]}|${f["mercado"]}|${f["jugador"]}|${f["lado"]}|${f["linea"]!!.toDouble()}"]
            if (l == null || abs(l.pModelo - f["p_modelo"]!!.toDouble()) > 0.0015 || l.nota != f["nota"] ||
                l.mejorCuota != f["mejor_cuota"]!!.toDouble()) {
                malas++
                println("DISTINTA: $f -> ${l?.pModelo} ${l?.nota} ${l?.mejorCuota}")
            }
        }
        println("Líneas PC ${py.size}, móvil ${k.size}, distintas $malas")
        assertEquals(py.size, k.size)
        assertEquals(0, malas)
    }

    private fun leerCsv(f: File): List<Map<String, String>> {
        val lineas = f.readLines(Charsets.UTF_8).filter { it.isNotBlank() }
        fun partir(s: String): List<String> {
            val out = mutableListOf<String>(); val b = StringBuilder(); var q = false
            for (c in s) when {
                c == '"' -> q = !q
                c == ',' && !q -> { out.add(b.toString()); b.clear() }
                else -> b.append(c)
            }
            out.add(b.toString()); return out
        }
        val cab = partir(lineas[0].removePrefix("﻿"))
        return lineas.drop(1).map { cab.zip(partir(it)).toMap() }
    }
}
