package com.usuario.proplab.ui

import kotlinx.serialization.json.Json
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Assumptions.assumeTrue
import org.junit.jupiter.api.Test
import java.io.File

/** La hoja de aciertos del PC (nba/datos/props/aciertos.json) se lee entera en el móvil. */
class AciertosTest {
    @Test
    fun leeLaHojaDelPc() {
        val f = File("../../nba/datos/props/aciertos.json")
        assumeTrue(f.exists())
        val h = Json { ignoreUnknownKeys = true; encodeDefaults = true }.decodeFromString<HojaAciertos>(f.readText())
        println("NBA ${h.nba.lineas.map { it.nota to it.pct }} · tenis ${h.tenis.lineas.size} · " +
            "ganador NBA ${h.nba_ganador.n} (${h.nba_ganador.pct}) · ganador tenis ${h.tenis_ganador.n}")
        assertTrue(h.nba.lineas.isNotEmpty())
        assertTrue(h.nba_ganador.n > 0)
        assertEquals(h.nba_ganador.tramos.sumOf { it.n }, h.nba_ganador.n)
        assertEquals(h.nba_ganador.por_dia.sumOf { it.n }, h.nba_ganador.n)
        assertTrue(h.nba.por_mercado.isNotEmpty())
        if (h.tenis_ganador.n > 0) assertEquals(h.tenis_ganador.competiciones.sumOf { it.n }, h.tenis_ganador.n)
    }
}
