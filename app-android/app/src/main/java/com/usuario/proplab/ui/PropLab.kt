@file:OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)

package com.usuario.proplab.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil3.compose.AsyncImage
import com.usuario.proplab.Motor
import com.usuario.proplab.Propuesta
import java.time.Duration
import java.time.Instant
import java.time.ZoneOffset
import java.time.ZonedDateTime

private const val ORDEN_VAL = "Valoración"

@Composable
fun PantallaPropLab(vm: AppVM) {
    var nivel by rememberSaveable { mutableStateOf("Buenas+") }
    var minimo by rememberSaveable { mutableStateOf(0) }
    var orden by rememberSaveable { mutableStateOf(ORDEN_VAL) }
    var buscar by rememberSaveable { mutableStateOf("") }
    var partido by rememberSaveable { mutableStateOf("Todos") }
    var ficha by remember { mutableStateOf<Propuesta?>(null) }
    var terminar by remember { mutableStateOf(false) }
    var ajustes by remember { mutableStateOf(false) }
    var filtros by remember { mutableStateOf(false) }
    var verGanadores by rememberSaveable { mutableStateOf(false) }

    // solo partidos que todavía no han empezado (los de ayer ya no se pueden apostar)
    val ahora = java.time.Instant.now()
    var verFuera by rememberSaveable { mutableStateOf(false) }
    var unaPorJugador by rememberSaveable { mutableStateOf(true) }
    val proximas = vm.propuestas.filter { java.time.Instant.parse(it.inicioUtc).isAfter(ahora) }
    val nFuera = proximas.count { vm.lesionDe(it)?.estado == "fuera" }
    // quien no juega hoy (parte de lesiones) se oculta salvo que se pida verlo
    val todas = if (verFuera) proximas else proximas.filterNot { vm.lesionDe(it)?.estado == "fuera" }
    val nMuy = todas.count { it.nota == "MUY BUENA" }
    val nBuenas = todas.count { it.nota != "NORMAL" }
    fun partidoDe(it: Propuesta) = if (it.esLocal) "${it.rival} @ ${it.equipo}" else "${it.equipo} @ ${it.rival}"
    val partidos = todas.map { partidoDe(it) }.distinct().sorted()
    var lista = todas.filter {
        when (nivel) { "Muy buenas" -> it.nota == "MUY BUENA"; "Buenas+" -> it.nota != "NORMAL"; else -> true }
    }.filter { it.aciertos10 >= minimo }
    if (partido != "Todos") lista = lista.filter { partidoDe(it) == partido }
    if (unaPorJugador) lista = lista.sortedWith(compareBy<Propuesta> { mapOf("MUY BUENA" to 0, "BUENA" to 1)[it.nota] ?: 2 }
        .thenByDescending { it.puntos }.thenByDescending { it.margen }).distinctBy { it.eventoId to it.jugador }
    if (buscar.isNotBlank()) lista = lista.filter {
        it.jugador.contains(buscar, true) || it.equipo.contains(buscar, true) || it.rival.contains(buscar, true)
    }
    lista = when (orden) {
        "Hora" -> lista.sortedBy { it.inicioUtc }
        "Aciertos" -> lista.sortedWith(compareByDescending<Propuesta> { it.aciertos10 }.thenByDescending { it.aciertos15 })
        "Cuota" -> lista.sortedByDescending { it.cuota }
        "Margen" -> lista.sortedByDescending { it.margen }
        else -> lista
    }
    val marcadas = todas.filter { it.clave in vm.marcadas }
    val extras = listOf(minimo > 0, orden != ORDEN_VAL, partido != "Todos").count { it }

    Column(Modifier.fillMaxSize()) {
        LazyColumn(Modifier.weight(1f).padding(horizontal = 14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item { Spacer(Modifier.height(6.dp)) }
            item { Cabecera(vm, todas, onAjustes = { ajustes = true }) }
            item {
                Fila(listOf("🧪 Propuestas" to "p", "🏆 Ganadores" to "g"), if (verGanadores) "g" else "p") {
                    verGanadores = it == "g"
                }
            }
            if (verGanadores) {
                item { GanadoresNbaVista(vm.ganadoresNba, vm.aciertos?.nba_ganador) }
                return@LazyColumn
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Fila(listOf("Muy buenas · $nMuy" to "Muy buenas", "Buenas+ · $nBuenas" to "Buenas+", "Todas" to "Todas"), nivel) { nivel = it }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(buscar, { buscar = it }, Modifier.weight(1f).height(52.dp), singleLine = true,
                            placeholder = { Text("Buscar jugador o equipo", fontSize = 14.sp) }, leadingIcon = { Text("🔍") },
                            shape = RoundedCornerShape(14.dp))
                        OutlinedButton(onClick = { filtros = true }, shape = RoundedCornerShape(14.dp),
                            border = BorderStroke(1.dp, if (extras > 0) VERDE else BORDE)) {
                            Text(if (extras > 0) "Filtros · $extras" else "Filtros", color = if (extras > 0) VERDE else TEXTO)
                        }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Sub("${lista.size} de ${todas.size}" + if (orden != ORDEN_VAL) " · por ${orden.lowercase()}" else "", modifier = Modifier.weight(1f))
                        TextButton(onClick = { unaPorJugador = !unaPorJugador }) {
                            Text(if (unaPorJugador) "1 por jugador ✓" else "Todas las de cada jugador", fontSize = 12.sp,
                                color = if (unaPorJugador) VERDE else GRIS)
                        }
                        if (nFuera > 0) TextButton(onClick = { verFuera = !verFuera }) {
                            Text(if (verFuera) "Ocultar 🚑 ($nFuera)" else "Ver 🚑 que no juegan ($nFuera)", fontSize = 12.sp, color = GRIS)
                        }
                    }
                }
            }
            if (todas.isEmpty()) item {
                Caja { Text("Todavía no hay cuotas de jugadores. Pulsa «Cuotas» arriba (≈3 consultas por partido) " +
                    "o espera a la descarga automática de las 19:00.", color = TEXTO) }
            }
            items(lista.take(150), key = { it.clave }) { p ->
                Tarjeta(p, marcada = p.clave in vm.marcadas, linea = vm.lineaDe(p), vm = vm,
                    onMarcar = { vm.alternar(p) }, onFicha = { ficha = p })
            }
            item {
                Sub("Son datos y cálculos, no recomendaciones.", modifier = Modifier.padding(vertical = 16.dp))
            }
        }
        if (marcadas.isNotEmpty()) BarraMiApuesta(vm, marcadas, onTerminar = { terminar = true })
    }

    if (filtros) ModalBottomSheet(onDismissRequest = { filtros = false }, containerColor = CAJA) {
        Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 28.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Aciertos en los últimos 10", color = TEXTO, fontWeight = FontWeight.Bold)
            Fila(listOf("Todos" to "0", "7+" to "7", "8+" to "8", "9+" to "9", "10/10" to "10"), minimo.toString()) { minimo = it.toInt() }
            Text("Ordenar por", color = TEXTO, fontWeight = FontWeight.Bold)
            Fila(listOf(ORDEN_VAL, "Hora", "Aciertos", "Cuota", "Margen").map { it to it }, orden) { orden = it }
            Text("Partido", color = TEXTO, fontWeight = FontWeight.Bold)
            Fila((listOf("Todos") + partidos).map { it to it }, partido) { partido = it }
            TextButton(onClick = { minimo = 0; orden = ORDEN_VAL; partido = "Todos" }) { Text("Quitar filtros", color = GRIS) }
        }
    }
    ficha?.let { HojaFicha(vm, it) { ficha = null } }
    if (terminar) DialogoTerminar(vm, marcadas) { terminar = false }
    if (ajustes) DialogoAjustes(vm) { ajustes = false }
}

@Composable
private fun Cabecera(vm: AppVM, todas: List<Propuesta>, onAjustes: () -> Unit) {
    val a = vm.ajustes
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Prop Lab", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 26.sp)
                Sub("${todas.map { it.eventoId }.distinct().size} partidos · ${todas.size} propuestas")
            }
            if (a.proplineKey.isNotBlank()) {
                var tic by remember { mutableStateOf(0) }
                LaunchedEffect(Unit) { while (true) { kotlinx.coroutines.delay(30_000); tic++ } }
                Column(horizontalAlignment = Alignment.End, modifier = Modifier.padding(end = 10.dp)) {
                    val t = tic  // se vuelve a pintar cada 30 s
                    Text("🟠 ${vm.datos.proplineQuedan()}", color = AMBAR, fontWeight = FontWeight.Bold)
                    Sub("⏱️ ${faltaPropline(t)}")
                }
            }
            if (a.consultasQuedan != null && a.consultasUsadas != null) {
                Column(horizontalAlignment = Alignment.End) {
                    Text("🔋 ${a.consultasQuedan}", color = VERDE, fontWeight = FontWeight.Bold)
                    Sub("reinicio en ${faltaReinicio()}")
                }
            }
            TextButton(onClick = onAjustes) { Text("⚙️", fontSize = 20.sp) }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = { vm.actualizarEstadisticas() }, modifier = Modifier.weight(1f), enabled = vm.ocupado == null,
                shape = RoundedCornerShape(12.dp), border = BorderStroke(1.dp, BORDE)) { Text("🔄 Estadísticas", fontSize = 13.sp) }
            var elegir by remember { mutableStateOf(false) }
            if (elegir) DialogoCuotas(vm, a.consultasQuedan) { elegir = false }
            Button(onClick = { vm.calcularPresupuesto(); elegir = true }, modifier = Modifier.weight(1f), enabled = vm.ocupado == null,
                shape = RoundedCornerShape(12.dp)) { Text("⬇ Cuotas", fontSize = 13.sp) }
        }
        vm.ocupado?.let {
            LinearProgressIndicator(Modifier.fillMaxWidth().height(3.dp).clip(RoundedCornerShape(2.dp)), color = VERDE, trackColor = BORDE)
            Sub(it, AMBAR)
        }
    }
}

/** Elegir partidos y estadísticas antes de descargar: cada partido × estadística cuesta 1 consulta. */
@Composable
private fun DialogoCuotas(vm: AppVM, quedan: Int?, onCerrar: () -> Unit) {
    val lista = vm.proximos
    val mercados = vm.datos.MERCADOS.entries.map { it.value to it.key }
    val nombreM = mapOf("PTS" to "Puntos", "REB" to "Rebotes", "AST" to "Asistencias", "PTS+REB" to "Pts+Reb",
        "PTS+AST" to "Pts+Ast", "REB+AST" to "Reb+Ast", "PRA" to "Pts+Reb+Ast")
    var stats by remember { mutableStateOf(if (vm.ajustes.proplineKey.isNotBlank()) vm.datos.MERCADOS.values.toSet() else setOf("PTS")) }
    var marcados by remember(lista) { mutableStateOf(lista?.map { it.id }?.toSet() ?: emptySet()) }
    // coste: por partido marcado, las estadísticas elegidas que no estén ya al día
    // (si un partido tiene todas al día no se paga nada; si le falta alguna, se pagan todas las elegidas)
    val coste = lista.orEmpty().filter { it.id in marcados }.sumOf { p -> if (stats.all { it in p.alDia }) 0 else stats.size }
    val hora = java.time.format.DateTimeFormatter.ofPattern("EEE HH:mm", java.util.Locale("es", "ES"))
    fun corto(n: String) = n.substringAfterLast(" ")
    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA, title = { Text("¿Qué cuotas descargo?") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Sub("Cada partido y estadística cuesta 1 consulta. Marca solo lo que vayas a mirar.", TEXTO)
                mercados.chunked(4).forEach { fila ->
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        fila.forEach { (k, _) ->
                            FilterChip(k in stats, { stats = if (k in stats) stats - k else stats + k }, { Text(nombreM[k]!!, fontSize = 12.sp) },
                                colors = chipColores())
                        }
                    }
                }
                if (lista == null) Sub("Mirando qué partidos hay (esto no gasta)…", TEXTO)
                else if (lista.isEmpty()) Sub("No hay partidos en las próximas 24 horas.", TEXTO)
                else {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Sub("${lista.size} partidos", modifier = Modifier.weight(1f))
                        TextButton(onClick = { marcados = lista.map { it.id }.toSet() }) { Text("Todos", fontSize = 12.sp) }
                        TextButton(onClick = { marcados = emptySet() }) { Text("Ninguno", fontSize = 12.sp) }
                    }
                    lista.forEach { p ->
                        val alDia = stats.isNotEmpty() && stats.all { it in p.alDia }
                        Row(Modifier.fillMaxWidth().clickable { marcados = if (p.id in marcados) marcados - p.id else marcados + p.id },
                            verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(p.id in marcados, { marcados = if (it) marcados + p.id else marcados - p.id },
                                colors = CheckboxDefaults.colors(checkedColor = VERDE))
                            Column(Modifier.weight(1f)) {
                                Text("${corto(p.visitante)} @ ${corto(p.local)}", color = TEXTO, fontSize = 14.sp)
                                Sub(runCatching { hora.format(java.time.Instant.parse(p.inicio).atZone(java.time.ZoneId.systemDefault())) }
                                    .getOrDefault("") + if (alDia) " · ya al día, gratis" else "")
                            }
                        }
                    }
                }
                val aj = vm.ajustes
                val reserva = listOf("PropLine" to aj.proplineKey, "dino.markets" to aj.dinoKey).firstOrNull { it.second.isNotBlank() }?.first
                if (aj.proplineKey.isNotBlank())
                    Sub("Se usará PropLine: ${stats.size} petición(es), una por estadística (te quedan ${vm.datos.proplineQuedan()} hoy). " +
                        "Si fallara, The Odds API ($coste de tus ${quedan ?: "?"}).", VERDE)
                else if (coste > (quedan ?: 0))
                    Sub(if (reserva != null) "The Odds API no llega (te quedan ${quedan ?: 0}): se usará $reserva, 1 sola petición gratis."
                        else "The Odds API no llega (te quedan ${quedan ?: 0}). Pon la clave de PropLine en ⚙️ o elige menos.", AMBAR)
                else Sub("Se usará The Odds API: te quedan ${quedan ?: "?"} (el ordenador gasta de la misma clave).")
            }
        },
        confirmButton = {
            Button(onClick = {
                onCerrar()
                vm.descargarJugadores(mercados.filter { it.first in stats }.map { it.second }, marcados)
            }, enabled = lista != null && stats.isNotEmpty() && marcados.isNotEmpty() && coste > 0) {
                val aj2 = vm.ajustes
                Text(if (aj2.proplineKey.isNotBlank() || (coste > (quedan ?: 0) && aj2.dinoKey.isNotBlank())) "Descargar gratis"
                     else "Descargar ($coste)")
            }
        },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar", color = GRIS) } })
}

/** PropLine recarga las 1.000 peticiones cada día a medianoche UTC. */
private fun faltaPropline(@Suppress("UNUSED_PARAMETER") tic: Int = 0): String {
    val ahora = java.time.ZonedDateTime.now(java.time.ZoneOffset.UTC)
    val m = java.time.Duration.between(ahora, ahora.toLocalDate().plusDays(1).atStartOfDay(java.time.ZoneOffset.UTC)).toMinutes()
    return "${m / 60} h ${"%02d".format(m % 60)} min"
}

/** Las consultas se reinician el día 1 de cada mes (se supone medianoche UTC). */
private fun faltaReinicio(): String {
    val ahora = ZonedDateTime.now(ZoneOffset.UTC)
    val reinicio = ahora.withDayOfMonth(1).toLocalDate().plusMonths(1).atStartOfDay(ZoneOffset.UTC)
    val d = Duration.between(ahora, reinicio)
    return if (d.toDays() > 0) "${d.toDays()} d" else "${d.toHours()} h"
}

@Composable
private fun Fila(opciones: List<Pair<String, String>>, actual: String, onSel: (String) -> Unit) {
    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        items(opciones) { (texto, valor) ->
            FilterChip(selected = actual == valor, onClick = { onSel(valor) }, label = { Text(texto) },
                shape = RoundedCornerShape(50),
                colors = FilterChipDefaults.filterChipColors(selectedContainerColor = VERDE_OSC, selectedLabelColor = VERDE,
                    labelColor = GRIS))
        }
    }
}

private fun colorNota(n: String) = when (n) { "MUY BUENA" -> VERDE; "BUENA" -> Color(0xFF1B6E50); else -> Color(0xFF2A3632) }

@Composable
fun Tarjeta(p: Propuesta, marcada: Boolean, linea: Double, vm: AppVM, onMarcar: () -> Unit, onFicha: () -> Unit) {
    var abierta by rememberSaveable(p.clave) { mutableStateOf(false) }
    val lado = if (p.lado == "Mas") "Más" else "Menos"
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(CAJA)
        .border(if (marcada) 2.dp else 1.dp, if (marcada) VERDE else BORDE, RoundedCornerShape(18.dp))
        .clickable { abierta = !abierta }.padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        // cabecera: foto, nombre, rival y hora, propuesta
        Row(verticalAlignment = Alignment.CenterVertically) {
            AsyncImage("https://cdn.nba.com/headshots/nba/latest/260x190/${p.playerId}.png", null,
                Modifier.size(46.dp).clip(CircleShape).background(Color(0xFF1A2C26)).border(2.dp, colorNota(p.nota), CircleShape),
                contentScale = ContentScale.Crop, alignment = Alignment.TopCenter)
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text(p.jugador, color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 16.sp, maxLines = 1)
                Text("${if (p.esLocal) "vs" else "@"} ${p.rival} · ${horaPartido(p.inicioUtc)}", color = GRIS, fontSize = 12.sp, maxLines = 1)
            }
            Column(horizontalAlignment = Alignment.End) {
                Text("$lado ${num(p.linea)} ${p.mercado}", color = VERDE, fontWeight = FontWeight.ExtraBold, fontSize = 15.sp)
                Text("${"%.2f".format(p.cuota)} · ${p.casa}", color = GRIS, fontSize = 11.sp)
            }
        }
        // valoración, aciertos y barras en una línea
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (p.nota != "NORMAL") Pastilla(if (p.nota == "MUY BUENA") "MUY BUENA" else "BUENA",
                if (p.nota == "MUY BUENA") Color(0xFF05261A) else TEXTO, colorNota(p.nota))
            Text("${p.aciertos10}/${p.n10}", color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 13.sp)
            Row(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                p.barras.forEach { Box(Modifier.weight(1f).height(6.dp).clip(RoundedCornerShape(3.dp)).background(if (it) VERDE else ROJO)) }
            }
        }
        vm.lesionDe(p)?.takeIf { it.estado != "probable" }?.let { l ->
            Box(Modifier.fillMaxWidth().background(ROJO_OSC, RoundedCornerShape(10.dp)).padding(8.dp)) {
                Text((if (l.estado == "fuera") "🚑 NO JUEGA: " else "⚠️ ${l.estado.uppercase()}: ") + l.texto.take(120),
                    color = Color(0xFFFFB4AC), fontSize = 12.sp, fontWeight = FontWeight.Bold)
            }
        }
        if (p.aviso.isNotBlank()) Text("⚠️ ${p.aviso}", color = Color(0xFFFF8A80), fontSize = 12.sp)
        if (linea != p.linea) {
            val (a, n) = Motor.aciertosCon(p, vm.datos.partidosDe(p.playerId), linea)
            Text("🎯 Con tu línea ${num(linea)}: $a de $n", color = AMBAR, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
        }
        // detalles (se abren tocando la tarjeta)
        if (abierta) {
            val verbo = if (p.lado == "Mas") "superó" else "se quedó por debajo de"
            Text("${p.jugador} $verbo ${num(p.linea)} ${p.mercado} en ${p.aciertos15} de sus últimos ${p.n15} juegos " +
                "(${"%.1f".format(p.media15)}/juego).", color = TEXTO, fontSize = 13.sp)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                if (p.justa != null) Chip(p.chkValor, "Cuota ${"%.2f".format(p.cuota)} ${if (p.chkValor) "≥" else "<"} justa ${"%.2f".format(p.justa)}")
                p.rangoRival?.let { Chip(p.chkRival, "${p.rival} ${it}º que menos permite") }
                Chip(p.chkRitmo, "Ritmo ${"%+.1f".format(p.ritmo)}")
                Chip(p.chkProy, "Proyección ${"%.1f".format(p.proy)}")
                Chip(p.chkMargen, "Margen ${"%+.1f".format(p.margen)}")
                if (p.sedeN > 0) Chip(p.chkSede, "${if (p.esLocal) "En casa" else "Fuera"} ${p.sedeOk}/${p.sedeN}")
                if (p.b2b || p.b2bRival) Chip(p.chkB2b, if (p.b2b) "${p.equipo} 2 noches seguidas" else "${p.rival} 2 noches seguidas")
                if (p.h2hN > 0) Chip(p.chkH2h, "vs ${p.rival} ${p.h2hOk}/${p.h2hN}")
            }
        }
        // acciones
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Box(Modifier.clip(RoundedCornerShape(50)).background(if (marcada) VERDE else Color(0xFF13221D))
                .clickable(onClick = onMarcar).padding(horizontal = 14.dp, vertical = 7.dp)) {
                Text(if (marcada) "✓ En mi apuesta" else "＋ Añadir", color = if (marcada) Color(0xFF05261A) else TEXTO,
                    fontSize = 13.sp, fontWeight = FontWeight.Bold)
            }
            Box(Modifier.clip(RoundedCornerShape(50)).background(Color(0xFF13221D)).clickable(onClick = onFicha)
                .padding(horizontal = 14.dp, vertical = 7.dp)) { Text("📊 Ficha", color = TEXTO, fontSize = 13.sp) }
            Spacer(Modifier.weight(1f))
            Text(if (abierta) "Menos ▴" else "Detalles ▾", color = GRIS, fontSize = 12.sp)
        }
    }
}

@Composable
private fun Chip(ok: Boolean, texto: String) {
    Box(Modifier.background(if (ok) Color(0xFF12392D) else Color(0xFF1B2723), RoundedCornerShape(10.dp))
        .padding(horizontal = 9.dp, vertical = 4.dp)) {
        Text((if (ok) "✓ " else "· ") + texto, color = if (ok) Color(0xFF39EEA6) else Color(0xFFC9D6D1),
            fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun HojaFicha(vm: AppVM, p: Propuesta, onCerrar: () -> Unit) {
    val todo = remember(p) { vm.datos.partidosDe(p.playerId).filter { it.fecha < p.fechaUs }.sortedByDescending { it.fecha } }
    var ver by remember { mutableStateOf(10) }   // 10, 20 o 0 = toda la temporada
    val lg = todo.take(if (ver == 0) todo.size else ver).reversed()
    var texto by remember { mutableStateOf(num(vm.lineaDe(p)).replace(",", ".")) }
    val linea = texto.replace(",", ".").toDoubleOrNull() ?: p.linea
    ModalBottomSheet(onDismissRequest = onCerrar, containerColor = CAJA) {
        Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("${p.jugador} · ${p.equipo} · ${p.mercado} ${if (p.lado == "Mas") "Más" else "Menos"} de ${num(linea)}",
                color = TEXTO, fontWeight = FontWeight.Bold)
            // aciertos por tramos: L5 / L10 / L20 / contra este rival / temporada
            val masT = p.lado == "Mas"
            val cumple = todo.map { val v = it.valor(p.mercado); if (masT) v > linea else v < linea }
            val h2h = todo.mapIndexedNotNull { i, g -> if (g.matchup.takeLast(3) == p.rival) cumple[i] else null }
            Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                listOf("L5" to cumple.take(5), "L10" to cumple.take(10), "L20" to cumple.take(20),
                    "vs ${p.rival}" to h2h, "Temp." to cumple).forEach { (n, l) ->
                    val pct = if (l.isEmpty()) null else l.count { it } * 100 / l.size
                    Column(Modifier.weight(1f).clip(RoundedCornerShape(8.dp)).background(GRIS_OSC).padding(5.dp)) {
                        Text(n, color = GRIS, fontSize = 10.sp, maxLines = 1)
                        Text(pct?.let { "$it%" } ?: "–", fontWeight = FontWeight.ExtraBold, fontSize = 15.sp,
                            color = when { pct == null -> GRIS; pct >= 60 -> VERDE; pct >= 50 -> AMBAR; else -> ROJO })
                        Text(if (l.isEmpty()) "sin datos" else "${l.count { it }}/${l.size}", color = GRIS, fontSize = 10.sp)
                    }
                }
            }
            val todosV = todo.map { it.valor(p.mercado) }
            if (todosV.isNotEmpty()) {
                val ord = todosV.sorted()
                val mediana = if (ord.size % 2 == 1) ord[ord.size / 2] else (ord[ord.size / 2 - 1] + ord[ord.size / 2]) / 2
                Sub("Media en la temporada ${"%.1f".format(todosV.average())} · mediana ${num(mediana)} · últimos 5: " +
                    "%.1f".format(todosV.take(5).average()), TEXTO)
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                listOf(10 to "Últimos 10", 20 to "Últimos 20", 0 to "Temporada").forEach { (n, t) ->
                    FilterChip(ver == n, { ver = n }, { Text(t, fontSize = 12.sp) }, colors = chipColores())
                }
            }
            OutlinedTextField(texto, { texto = it; it.replace(",", ".").toDoubleOrNull()?.let { v ->
                if (v == p.linea) vm.lineasPropias.remove(p.clave) else vm.lineasPropias[p.clave] = v } },
                label = { Text("🎯 Línea en tu casa (cámbiala para probar)") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), modifier = Modifier.fillMaxWidth())
            val vals = lg.map { it.valor(p.mercado) }
            val mas = p.lado == "Mas"
            val ok = vals.count { if (mas) it > linea else it < linea }
            Sub("Con ${num(linea)}: $ok de ${vals.size} · con la del Prop Lab (${num(p.linea)}): " +
                "${vals.count { if (mas) it > p.linea else it < p.linea }} de ${vals.size}. Si marcas la tarjeta, la apuesta se guarda con tu línea.")
            val tope = ((vals.maxOrNull() ?: 1.0).coerceAtLeast(linea)).coerceAtLeast(1.0)
            Box(Modifier.fillMaxWidth().height(150.dp)) {
                Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(5.dp), verticalAlignment = Alignment.Bottom) {
                    vals.forEach { v ->
                        Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                            if (vals.size <= 20) Text(num(v), color = TEXTO, fontSize = if (vals.size > 12) 8.sp else 11.sp, fontWeight = FontWeight.Bold)
                            Box(Modifier.fillMaxWidth().height((120 * (v / tope)).coerceAtLeast(2.0).dp)
                                .clip(RoundedCornerShape(topStart = 5.dp, topEnd = 5.dp))
                                .background(if (if (mas) v > linea else v < linea) VERDE else ROJO))
                        }
                    }
                }
                Canvas(Modifier.fillMaxSize()) {
                    val y = size.height - (120.dp.toPx() * (linea / tope)).toFloat()
                    drawLine(AMBAR, Offset(0f, y), Offset(size.width, y), 4f, pathEffect = PathEffect.dashPathEffect(floatArrayOf(14f, 10f)))
                }
            }
            if (lg.size <= 12) Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                lg.forEach { g ->
                    Text("${if (" vs. " in g.matchup) "vs" else "@"} ${g.matchup.takeLast(3)}\n${g.min.toInt()} min",
                        Modifier.weight(1f), color = GRIS, fontSize = 9.sp, textAlign = TextAlign.Center)
                }
            }
            Sub("Raya amarilla: línea ${num(linea)} ${p.mercado} · verde = cumplió «${if (mas) "Más" else "Menos"}»")
            lg.reversed().forEach { g ->
                Row(Modifier.fillMaxWidth()) {
                    Text(g.fecha.substring(8, 10) + "/" + g.fecha.substring(5, 7), Modifier.width(48.dp), color = GRIS, fontSize = 12.sp)
                    Text(g.matchup, Modifier.weight(1f), color = TEXTO, fontSize = 12.sp)
                    Text("${g.min.toInt()}'  ${g.pts}p ${g.reb}r ${g.ast}a ${g.fg3m}t", color = TEXTO, fontSize = 12.sp)
                }
            }
        }
    }
}

@Composable
private fun BarraMiApuesta(vm: AppVM, s: List<Propuesta>, onTerminar: () -> Unit) {
    val cuota = s.fold(1.0) { acc, p -> acc * p.cuota }
    val justa = if (s.all { it.justa != null }) s.fold(1.0) { acc, p -> acc * p.justa!! } else null
    Row(Modifier.fillMaxWidth().background(VERDE_OSC).padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text("🧾 Mi apuesta · ${if (s.size == 1) "Simple" else "Combinada de ${s.size}"}", color = VERDE, fontWeight = FontWeight.Bold)
            Sub("Cuota estimada ${"%.2f".format(cuota)}" + (justa?.let { " · justa ${"%.2f".format(it)}" } ?: ""), TEXTO)
        }
        TextButton(onClick = { vm.marcadas.clear() }) { Text("Vaciar", color = GRIS) }
        Button(onClick = onTerminar, colors = ButtonDefaults.buttonColors(containerColor = VERDE)) { Text("✅ Terminar") }
    }
}

@Composable
private fun DialogoTerminar(vm: AppVM, s: List<Propuesta>, onCerrar: () -> Unit) {
    var imp by remember { mutableStateOf("") }
    var cuota by remember { mutableStateOf("") }
    var amigo by remember { mutableStateOf(false) }
    val i = imp.replace(",", ".").toDoubleOrNull() ?: 0.0
    val c = cuota.replace(",", ".").toDoubleOrNull() ?: 0.0
    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA,
        title = { Text("Apuntar mi apuesta") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Sub(s.joinToString(" · ") { "${it.jugador} ${if (it.lado == "Mas") "Más" else "Menos"} ${num(vm.lineaDe(it))} ${it.mercado}" }, TEXTO)
                OutlinedTextField(imp, { imp = it }, label = { Text("¿Cuánto apuestas? (€)") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                OutlinedTextField(cuota, { cuota = it }, label = { Text("¿Cuota final en tu móvil?") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(!amigo, { amigo = false }, { Text("👤 Usuario") })
                    FilterChip(amigo, { amigo = true }, { Text("👥 Amigo") })
                }
                if (i > 0 && c > 1) Sub("Si ganas: ${eur(i * (c - 1))} (cobrarías ${eur(i * c, false)}). Si pierdes: ${eur(-i)}.", TEXTO)
            }
        },
        confirmButton = { Button(onClick = { vm.apuntar(i, c, amigo); onCerrar() }, enabled = i > 0 && c > 1) { Text("Guardar") } },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar") } })
}
