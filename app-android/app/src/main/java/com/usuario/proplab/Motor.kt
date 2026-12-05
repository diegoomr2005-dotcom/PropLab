package com.usuario.proplab

import java.text.Normalizer
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

/** Cálculos del Prop Lab: el mismo método que la versión del ordenador (props_lab.py). */
object Motor {
    private val REF_CASAS = listOf("Pinnacle", "FanDuel", "DraftKings")
    val NY: ZoneId = ZoneId.of("America/New_York")

    fun norm(nombre: String): String {
        var s = Normalizer.normalize(nombre, Normalizer.Form.NFKD).replace(Regex("\\p{M}"), "").lowercase()
        s = s.replace(Regex("[.'\\-]"), "")
        s = s.replace(Regex("\\b(jr|sr|ii|iii|iv)\\b"), "")
        return s.split(Regex("\\s+")).filter { it.isNotBlank() }.joinToString(" ")
    }

    fun fechaUs(inicioUtc: String): String = Instant.parse(inicioUtc).atZone(NY).toLocalDate().toString()

    private fun <T> moda(xs: List<T>): T = xs.groupingBy { it }.eachCount().maxBy { it.value }.key

    fun analizar(
        props: List<CuotaProp>, jugadores: List<Jugador>, pj: List<PartidoJugador>, pe: List<PartidoEquipo>,
        equipos: List<Equipo>, historico: Map<Long, List<PartidoJugador>>,
        /** Aprendido en el ordenador cada mañana: "PTS|Menos" -> "baja nota" / "suma etiqueta" / "nada" (y su acierto). */
        aprendido: Map<String, Pair<String, Double>> = emptyMap(),
        /** Pistas que el ordenador ya ha dado por confirmadas con datos (pin_fav, min_contra, cinco_diez). */
        pistas: Set<String> = emptySet(),
        /** Jugadores «Out» hoy según ESPN (nombres normalizados), para las bajas de compañeros. */
        fuera: Set<String> = emptySet(),
    ): List<Propuesta> {
        if (props.isEmpty() || jugadores.isEmpty()) return emptyList()
        val porNombre = jugadores.associateBy { norm(it.nombre) }
        val ultPalabra = pe.distinctBy { it.equipo }.associate { it.nombreEquipo.split(" ").last() to it.equipo }
        fun abrev(nombreCompleto: String) = ultPalabra[nombreCompleto.split(" ").last()] ?: "?"
        val eqPorAbrev = equipos.associateBy { it.abrev }
        val ritmoLiga = equipos.map { it.ritmo }.average().takeIf { !it.isNaN() } ?: 100.0
        val logs = pj.groupBy { it.playerId }.mapValues { (_, v) -> v.sortedByDescending { it.fecha } }
        val juegosEquipo = pe.groupBy { it.equipo }.mapValues { (_, v) -> v.map { it.fecha }.toSet() }
        // bajas de compañeros (igual que props_lab.bajas_equipo): ≥26 min de media en 3+ partidos, jugó el último
        // partido de su equipo y hoy está «Out» en ESPN. Solo para partidos que no han empezado.
        val pjEquipo = pj.filter { it.min > 0 }.groupBy { it.equipo }
        val bajasEq = mutableMapOf<Pair<String, String>, List<Triple<Long, String, Double>>>()
        fun bajasEquipo(eq: String, fecha: String): List<Triple<Long, String, Double>> = bajasEq.getOrPut(eq to fecha) {
            val ant = (pjEquipo[eq] ?: emptyList()).filter { it.fecha < fecha }
            if (ant.isEmpty() || fuera.isEmpty()) return@getOrPut emptyList()
            val ultima = ant.maxOf { it.fecha }
            val prev = ant.filter { it.fecha == ultima }.map { it.playerId }.toSet()
            ant.groupBy { it.playerId }.filter { (id, v) ->
                v.size >= 3 && v.map { it.min }.average() >= 26 && id in prev && norm(v[0].nombre) in fuera
            }.map { (id, v) -> Triple(id, v[0].nombre, v.map { it.pts.toDouble() }.average()) }
        }
        val ahora = Instant.now()

        val salida = mutableListOf<Propuesta>()
        for ((clave, g) in props.groupBy { Triple(it.eventoId, it.jugador, it.mercado) }) {
            val (ev, jugCasa, mercado) = clave
            if (componentes(mercado).any { it !in listOf("PTS", "REB", "AST", "FG3M", "STL", "BLK") }) continue
            val info = porNombre[norm(jugCasa)] ?: continue
            val equipo = info.equipo
            val local = abrev(g[0].local)
            val visit = abrev(g[0].visitante)
            if (equipo != local && equipo != visit) continue
            val rival = if (equipo == local) visit else local
            val esLocal = equipo == local

            // línea de referencia
            val linea = REF_CASAS.firstNotNullOfOrNull { c -> g.filter { it.casa == c }.map { it.linea }.takeIf { it.isNotEmpty() }?.let { moda(it) } }
                ?: moda(g.map { it.linea })
            val gl = g.filter { it.linea == linea }

            // cuota justa sin margen
            var justa: Map<String, Double> = emptyMap()
            var casaRef: String? = null
            for (c in REF_CASAS) {
                val r = gl.filter { it.casa == c }.associate { it.lado to it.cuota }
                val m = r["Mas"]; val n = r["Menos"]
                if (m != null && n != null) {
                    val pm = 1 / m; val pn = 1 / n
                    justa = mapOf("Mas" to (pm + pn) / pm, "Menos" to (pm + pn) / pn)
                    casaRef = c
                    break
                }
            }

            val fUs = fechaUs(g[0].inicioUtc)
            val lg = (logs[info.id] ?: continue).filter { it.fecha < fUs }
            val vals = lg.map { it.valor(mercado) }
            if (vals.size < 5) continue
            val ult10 = vals.take(10)
            val ult15 = vals.take(15)
            val mediaTemp = vals.average()
            val media10 = ult10.average()

            // avisos
            val avisos = mutableListOf<String>()
            val ultimoSuyo = lg.first().fecha
            val sinJugar = (juegosEquipo[equipo] ?: emptySet()).count { it < fUs && it > ultimoSuyo }
            if (sinJugar > 0) avisos += if (sinJugar == 1) "No jugó el último partido de su equipo"
                                        else "No jugó los últimos $sinJugar partidos de su equipo"
            val bajas = if (Instant.parse(g[0].inicioUtc).isAfter(ahora)) bajasEquipo(equipo, fUs).filter { it.first != info.id } else emptyList()
            val ptsBaja = bajas.sumOf { it.third }
            if (bajas.isNotEmpty()) avisos += "🚑 Sin " + bajas.joinToString(", ") { "${it.second} (${it.third.toInt()} pts)" }
            val mins = lg.map { it.min }
            if (mins.size >= 6) {
                val m3 = mins.take(3).average(); val mt = mins.average()
                if (mt >= 10 && m3 < 0.75 * mt) avisos += "Minutos a la baja: ${mt.toInt()} → ${m3.toInt()} en los últimos 3"
            }

            // historial contra el rival
            val h = (lg.filter { it.matchup.endsWith(rival) } +
                (historico[info.id] ?: emptyList()).filter { it.matchup.endsWith(rival) })
                .sortedByDescending { it.fecha }.take(6).map { it.valor(mercado) }

            // partidos seguidos y casa/fuera
            val ayer = LocalDate.parse(fUs).minusDays(1).toString()
            val b2b = juegosEquipo[equipo]?.contains(ayer) == true
            val b2bRival = juegosEquipo[rival]?.contains(ayer) == true
            val sede = lg.filter { it.matchup.contains(if (esLocal) " vs. " else " @ ") }.take(10).map { it.valor(mercado) }

            // rival y ritmo
            val er = eqPorAbrev[rival]
            val permite = er?.permite(mercado)
            val liga = equipos.map { it.permite(mercado) }
            val rango = permite?.let { p -> liga.count { it < p } + 1 }
            val rPartido = ((eqPorAbrev[equipo]?.ritmo ?: ritmoLiga) + (er?.ritmo ?: ritmoLiga)) / 2 - ritmoLiga

            val base = 0.6 * media10 + 0.4 * mediaTemp
            val fRival = if (permite != null && liga.isNotEmpty()) 1 + 0.5 * (permite / liga.average() - 1) else 1.0
            val proy = base * fRival * (1 + rPartido / ritmoLiga)
            // proyección por minutos (pista en espera, igual que el ordenador)
            val pesos = listOf(5.0, 4.0, 3.0, 2.0, 1.0).take(minOf(5, mins.size))
            val proyMin: Double? = if (mins.take(10).sum() > 0 && mins.sum() > 0) {
                val mEsp = mins.zip(pesos).sumOf { (a, b) -> a * b } / pesos.sum()
                val rate = 0.5 * ult10.sum() / mins.take(10).sum() + 0.5 * vals.sum() / mins.sum()
                mEsp * rate * (if (base > 0) proy / base else 1.0)
            } else null

            var mejor: Propuesta? = null
            var mejorClave = Pair(-1, Double.NEGATIVE_INFINITY)
            for (lado in listOf("Mas", "Menos")) {
                val ok: (Double) -> Boolean = if (lado == "Mas") { v -> v > linea } else { v -> v < linea }
                val cl = gl.filter { it.lado == lado }
                if (cl.isEmpty()) continue
                val best = cl.maxBy { it.cuota }
                val a10 = ult10.count(ok); val a15 = ult15.count(ok)
                val margen = if (lado == "Mas") proy - linea else linea - proy
                val chkValor = justa.isNotEmpty() && best.cuota >= justa[lado]!! - 1e-9
                val chkRival = rango != null && (if (lado == "Mas") rango >= 21 else rango <= 10)
                val chkRitmo = if (lado == "Mas") rPartido >= 0.5 else rPartido <= -0.5
                val chkProy = margen > 0
                val chkMargen = margen >= maxOf(0.5, 0.15 * linea)
                val nChk = listOf(chkValor, chkRival, chkRitmo, chkProy, chkMargen).count { it }
                val pct10 = a10.toDouble() / ult10.size
                // lo aprendido de los resultados (igual que en el ordenador)
                val ap = aprendido["$mercado|$lado"]
                val avisosLado = avisos.toMutableList()
                val chkHist = ap?.first == "suma etiqueta"
                val hOk = h.count(ok); val sOk = sede.count(ok)
                val chkH2h = h.size >= 2 && hOk.toDouble() / h.size >= 0.6
                val chkSede = sede.size >= 3 && sOk.toDouble() / sede.size >= 0.6
                val chkB2b = (b2b && lado == "Menos") || (b2bRival && !b2b && lado == "Mas")
                // NOTA POR PUNTOS v2 (2026-12-04, igual que el ordenador): ritmo, rival histórico y aprendido ya no suman
                val m30 = margen >= 0.3 * maxOf(linea, 1.0)
                fun b(x: Boolean) = if (x) 1 else 0
                var puntos = 2 * b(chkValor) + 2 * b(m30) + b(chkMargen) + b(chkSede) + b(chkProy) - b(chkB2b)
                // pistas en espera: solo cuentan cuando el ordenador las da por confirmadas
                val pPin = justa[lado]?.let { 1 / it }
                val minContra = proyMin != null && (if (lado == "Mas") proyMin <= linea else proyMin >= linea)
                if ("pin_fav" in pistas && pPin != null && pPin >= 0.55) puntos += 1
                if ("min_contra" in pistas && minContra) puntos -= 1
                if ("baja_comp" in pistas && bajas.isNotEmpty()) {
                    if (lado == "Menos") puntos -= 1 else if (ptsBaja >= 15) puntos += 1
                }
                var nota = if (puntos >= 5) "MUY BUENA" else if (puntos >= 4) "BUENA" else "NORMAL"
                if ("cinco_diez" in pistas && nota == "MUY BUENA" && a10 <= 5) nota = "BUENA"
                if (ap?.first == "baja nota") {
                    nota = mapOf("MUY BUENA" to "BUENA", "BUENA" to "NORMAL")[nota] ?: nota
                    avisosLado += "📉 ${mapOf("PTS" to "puntos", "REB" to "rebotes", "AST" to "asistencias")[mercado] ?: mercado} " +
                        "${if (lado == "Mas") "Más" else "Menos"} acierta poco (${(ap.second * 100).toInt()}%)"
                }
                val p = Propuesta(
                    eventoId = ev, inicioUtc = g[0].inicioUtc, fechaUs = fUs, jugador = info.nombre, jugadorCasa = jugCasa,
                    playerId = info.id, posicion = info.posicion, equipo = equipo, rival = rival,
                    rivalNombre = if (esLocal) g[0].visitante else g[0].local, esLocal = esLocal, mercado = mercado,
                    lado = lado, linea = linea, cuota = best.cuota, casa = best.casa, casaRef = casaRef,
                    justa = justa[lado], aciertos10 = a10, n10 = ult10.size, aciertos15 = a15, n15 = ult15.size,
                    media15 = ult15.average(), barras = ult10.reversed().map(ok), rangoRival = rango, ritmo = rPartido,
                    proy = proy, margen = margen, chkValor = chkValor, chkRival = chkRival, chkRitmo = chkRitmo,
                    chkProy = chkProy, chkMargen = chkMargen,
                    chkH2h = chkH2h, chkSede = chkSede, chkB2b = chkB2b, puntos = puntos,
                    b2b = b2b, b2bRival = b2bRival, sedeN = sede.size, sedeOk = sOk, h2hN = h.size, h2hOk = hOk,
                    h2hMedia = if (h.isEmpty()) null else h.average(), aviso = avisosLado.joinToString(" · "), nota = nota,
                    chkHist = chkHist,
                )
                val k = Pair(a10, margen)
                if (k.first > mejorClave.first || (k.first == mejorClave.first && k.second > mejorClave.second)) {
                    mejor = p; mejorClave = k
                }
            }
            mejor?.let { salida += it }
        }
        val orden = mapOf("MUY BUENA" to 0, "BUENA" to 1, "NORMAL" to 2)
        return salida.sortedWith(compareBy<Propuesta> { orden[it.nota] }.thenByDescending { it.puntos }
            .thenByDescending { it.margen })
    }

    /** Aciertos en los últimos 10 partidos con otra línea (para «probar otra línea»). */
    fun aciertosCon(p: Propuesta, lg: List<PartidoJugador>, linea: Double): Pair<Int, Int> {
        val v = lg.filter { it.fecha < p.fechaUs }.sortedByDescending { it.fecha }.take(10).map { it.valor(p.mercado) }
        return v.count { if (p.lado == "Mas") it > linea else it < linea } to v.size
    }
}
