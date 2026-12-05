@file:OptIn(ExperimentalLayoutApi::class)

package com.usuario.proplab.tenis

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.usuario.proplab.ui.AMBAR
import com.usuario.proplab.ui.BORDE
import com.usuario.proplab.ui.Caja
import com.usuario.proplab.ui.GRIS
import com.usuario.proplab.ui.MADRID
import com.usuario.proplab.ui.Pastilla
import com.usuario.proplab.ui.Sub
import com.usuario.proplab.ui.TEXTO
import com.usuario.proplab.ui.VERDE
import com.usuario.proplab.ui.VERDE_OSC
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.Locale

private val MERCADO = mapOf("totals" to "Juegos totales", "spreads" to "Hándicap de juegos",
    "player_games_won" to "Juegos del jugador", "total_sets" to "Número de sets")
private val GIRA_COLOR = mapOf("ATP" to Color(0xFF7AB8FF), "WTA" to Color(0xFFF28CC6), "Challenger" to Color(0xFFF2D16B))
private val SUP_COLOR = mapOf("Tierra" to (Color(0xFF3A2014) to Color(0xFFFF9B6A)),
    "Hierba" to (Color(0xFF13321F) to Color(0xFF6BE38F)), "Dura" to (Color(0xFF142538) to Color(0xFF7AB8FF)))
private val GRIS_CHIP = Color(0xFF1B2723)
private val FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm")
private val DIAS = listOf("lun", "mar", "mié", "jue", "vie", "sáb", "dom")

private fun instante(inicio: String): Instant = LocalDateTime.parse(inicio, FMT).toInstant(ZoneOffset.UTC)

private fun cuando(inicio: String): String {
    val t = instante(inicio).atZone(MADRID)
    val dias = t.toLocalDate().toEpochDay() - Instant.now().atZone(MADRID).toLocalDate().toEpochDay()
    val dia = when (dias) { 0L -> "hoy"; 1L -> "mañana"; else -> DIAS[t.dayOfWeek.value - 1] }
    return "$dia ${"%02d:%02d".format(t.hour, t.minute)}"
}

private fun ape(n: String) = n.trim().split(Regex("\\s+")).last()
private fun pct(x: Double) = "${Math.round(100 * x)} %"
private fun lin(x: Double) = if (x % 1.0 == 0.0) x.toInt().toString() else String.format(Locale("es", "ES"), "%.1f", x)
private fun torneoCorto(t: String) = t.replace(" Men Singles", "").replace(" Women Singles", "").replace(" Singles", "")
    .substringBefore(",").trim()

private fun apuesta(l: LineaT): Pair<String, String> = when (l.mercado) {
    "player_games_won" -> "${l.lado} ${lin(l.linea)}" to "juegos de ${ape(l.jugador)}"
    "spreads" -> "${ape(l.lado)} ${if (l.linea > 0) "+" else ""}${lin(l.linea)}" to "hándicap de juegos"
    "total_sets" -> "${l.lado} ${lin(l.linea)}" to "sets"
    else -> "${l.lado} ${lin(l.linea)}" to "juegos en total"
}

private fun favorito(l: LineaT) = if (l.pLocal >= 0.5) l.local to l.pLocal else l.visitante to 1 - l.pLocal

@Composable
fun PantallaTenis(vm: TenisVM, favorito: com.usuario.proplab.ui.Ganadores? = null) {
    var challenger by rememberSaveable { mutableStateOf(true) }
    var vista by rememberSaveable { mutableStateOf("Líneas") }
    var nivel by rememberSaveable { mutableStateOf("Buenas+") }
    val ahora = Instant.now()
    val todas = vm.descarga.lineas.filter { instante(it.inicio).isAfter(ahora) }
    // un lado por línea: el de más valor
    val lineas = todas.groupBy { "${it.clave}|${it.mercado}|${it.jugador}|${kotlin.math.abs(it.linea)}" }
        .map { (_, g) -> g.maxBy { it.valor } }
    val nMuy = lineas.count { it.nota == "Muy buena" }
    val nBue = lineas.count { it.nota == "Muy buena" || it.nota == "Buena" }
    val rango = mapOf("Muy buena" to 0, "Buena" to 1)
    val vistas = when (nivel) {
        "Muy buenas" -> lineas.filter { it.nota == "Muy buena" }
        "Buenas+" -> lineas.filter { it.nota != "Normal" }
        else -> lineas
    }.sortedWith(compareBy<LineaT>({ rango[it.nota] ?: 2 }, { -it.valor }))
    val partidos = todas.distinctBy { it.clave }.sortedBy { it.inicio }
    val diaDe = { l: LineaT -> instante(l.inicio).atZone(MADRID).toLocalDate() }
    val dias = partidos.map(diaDe).distinct().sorted()
    var diaSel by rememberSaveable { mutableStateOf("") }
    val dia = dias.firstOrNull { it.toString() == diaSel } ?: dias.firstOrNull()
    val ordenGira = mapOf("ATP" to 0, "WTA" to 1, "Challenger" to 2)
    val comps = partidos.filter { diaDe(it) == dia }.groupBy { TenisLab.competicion(it.torneo, it.gira) }
        .entries.sortedWith(compareBy({ ordenGira[it.value.first().gira] ?: 9 }, { it.key }))

    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 14.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            Column(Modifier.padding(top = 14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("🎾 Tenis", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 26.sp)
                        val f = runCatching { Instant.parse(vm.descarga.fecha).atZone(MADRID) }.getOrNull()
                        Sub("${partidos.size} partidos · ${lineas.size} líneas" +
                            (f?.let { " · bajadas ${"%02d:%02d".format(it.hour, it.minute)}" } ?: ""))
                    }
                    if (vm.hayClave()) Column(horizontalAlignment = Alignment.End) {
                        Text("🟠 ${vm.quedanPropline()}", color = AMBAR, fontWeight = FontWeight.Bold)
                        Sub("PropLine hoy")
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Switch(challenger, { challenger = it }, colors = SwitchDefaults.colors(checkedTrackColor = VERDE))
                    Sub("Challenger", modifier = Modifier.weight(1f))
                    Button(onClick = { vm.bajar(challenger) }, enabled = vm.ocupado == null, shape = RoundedCornerShape(12.dp)) {
                        Text("⬇ Cuotas de tenis", fontSize = 13.sp)
                    }
                }
                vm.ocupado?.let {
                    LinearProgressIndicator(Modifier.fillMaxWidth().height(3.dp).clip(RoundedCornerShape(2.dp)), color = VERDE, trackColor = BORDE)
                    Sub(it, AMBAR)
                }
                vm.mensaje?.let { Sub(it, VERDE) }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("Líneas", "Ganadores", "Partidos").forEach { Chip(it, vista == it) { vista = it } }
                }
                if (vista == "Ganadores" && dias.size > 1) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    dias.forEach { d -> Chip(nombreDia(d), diaSel == d.toString()) { diaSel = d.toString() } }
                }
                if (vista == "Líneas") FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Chip("Muy buenas ($nMuy)", nivel == "Muy buenas") { nivel = "Muy buenas" }
                    Chip("Buenas+ ($nBue)", nivel == "Buenas+") { nivel = "Buenas+" }
                    Chip("Todas (${lineas.size})", nivel == "Todas") { nivel = "Todas" }
                }
            }
        }
        if (vista == "Ganadores") item { com.usuario.proplab.ui.BandaFavorito(favorito) }
        if (todas.isEmpty()) item {
            Caja { Sub("No hay líneas de partidos que no hayan empezado. Pulsa «⬇ Cuotas de tenis» (1 petición de PropLine con todos los partidos de las próximas 36 h).") }
        } else if (vista == "Líneas") {
            if (vistas.isEmpty()) item { Caja { Sub("Ninguna línea con esta nota. Prueba con «Todas».") } }
            items(vistas.take(150), key = { "${it.clave}|${it.mercado}|${it.jugador}|${it.lado}|${it.linea}" }) { TarjetaLinea(it) }
        } else if (vista == "Ganadores") {
            items(comps, key = { it.key }) { (comp, g) -> TarjetaCompeticion(comp, g) }
            item { Sub("Probabilidad de Pinnacle sin margen (lo que piensa el mercado), no una recomendación: con un 70 %, " +
                "el favorito pierde 3 de cada 10.") }
        } else {
            items(partidos, key = { it.clave }) { TarjetaPartido(it) }
        }
        item {
            Sub("Son datos y cálculos, no recomendaciones. Nota provisional: Buena = el modelo ve ≥4 puntos más que Pinnacle y " +
                "la mejor cuota da ≥3 % de valor; Muy buena = ≥7 puntos y ≥6 %. Lo bajado en el móvil no entra en el seguimiento del PC.",
                modifier = Modifier.padding(vertical = 16.dp))
        }
    }
}

@Composable
private fun Chip(t: String, sel: Boolean, onClick: () -> Unit) = FilterChip(sel, onClick, { Text(t) },
    colors = FilterChipDefaults.filterChipColors(selectedContainerColor = VERDE_OSC, selectedLabelColor = VERDE, labelColor = GRIS))

@Composable
private fun Etiqueta(t: String, color: Color, fondo: Color = GRIS_CHIP) =
    Box(Modifier.background(fondo, RoundedCornerShape(8.dp)).padding(horizontal = 8.dp, vertical = 2.dp)) {
        Text(t, color = color, fontWeight = FontWeight.Bold, fontSize = 12.sp)
    }

@Composable
private fun Etiquetas(l: LineaT) = FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
    Etiqueta("🕐 ${cuando(l.inicio)}", Color(0xFFF2D16B), Color(0xFF1B2D27))
    Etiqueta(l.gira, GIRA_COLOR[l.gira] ?: TEXTO)
    val s = SUP_COLOR[l.superficie.removeSuffix(" (?)")] ?: (GRIS_CHIP to TEXTO)
    Etiqueta(l.superficie, s.second, s.first)
    Etiqueta("a ${l.mejorDe} sets", GRIS)
}

@Composable
private fun Barra(t: String, p: Double, color: Color) = Row(verticalAlignment = Alignment.CenterVertically) {
    Sub(t, modifier = Modifier.width(66.dp))
    Box(Modifier.weight(1f).height(8.dp).clip(RoundedCornerShape(5.dp)).background(GRIS_CHIP)) {
        Box(Modifier.fillMaxHeight().fillMaxWidth(p.toFloat().coerceIn(0f, 1f)).clip(RoundedCornerShape(5.dp)).background(color))
    }
    Text(pct(p), color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 12.sp, textAlign = TextAlign.End, modifier = Modifier.width(44.dp))
}

@Composable
private fun TarjetaLinea(l: LineaT) {
    val (pill, que) = apuesta(l)
    val anillo = when (l.nota) { "Muy buena" -> VERDE; "Buena" -> Color(0xFF1B6E50); else -> Color(0xFF2A3632) }
    Caja {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(46.dp).border(3.dp, anillo, CircleShape).background(Color(0xFF1A2C26), CircleShape),
                contentAlignment = Alignment.Center) { Text("🎾", fontSize = 22.sp) }
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text("${l.local} vs ${l.visitante}", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
                Sub(torneoCorto(l.torneo))
            }
            Column(horizontalAlignment = Alignment.End) {
                Pastilla(pill)
                Sub(que); Sub("${"%.2f".format(l.mejorCuota)} · ${l.casa}")
            }
        }
        Spacer(Modifier.height(6.dp))
        Etiquetas(l)
        Spacer(Modifier.height(8.dp))
        Text("El modelo da un ${pct(l.pModelo)} a «$pill $que»" + (l.pPinnacle?.let { "; Pinnacle, un ${pct(it)}." } ?: "; Pinnacle no la da."),
            color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 14.sp)
        Spacer(Modifier.height(8.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            l.pPinnacle?.let { val d = l.pModelo - it
                Pastilla("${if (d >= 0.04) "✓" else "·"} Modelo ${if (d >= 0) "+" else ""}${Math.round(100 * d)} puntos sobre Pinnacle",
                    if (d >= 0.04) VERDE else TEXTO, if (d >= 0.04) VERDE_OSC else GRIS_CHIP) }
            Pastilla("${if (l.valor >= 0.03) "✓" else "·"} Valor ${if (l.valor >= 0) "+" else ""}${Math.round(100 * l.valor)} %",
                if (l.valor >= 0.03) VERDE else TEXTO, if (l.valor >= 0.03) VERDE_OSC else GRIS_CHIP)
            val (fav, pf) = favorito(l)
            Pastilla("· Favorito: ${ape(fav)} ${pct(pf)}", TEXTO, GRIS_CHIP)
        }
        Spacer(Modifier.height(10.dp))
        Barra("Modelo", l.pModelo, VERDE)
        l.pPinnacle?.let { Barra("Pinnacle", it, Color(0xFF7D958C)) }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(MERCADO[l.mercado] ?: l.mercado, color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 14.sp)
            Spacer(Modifier.width(8.dp))
            val (fondo, color) = when (l.nota) { "Muy buena" -> VERDE to Color(0xFF05261A); "Buena" -> Color(0xFF1B6E50) to Color(0xFFD9FFF0)
                else -> Color(0xFF2A3632) to Color(0xFFB8C7C1) }
            Pastilla(l.nota.uppercase(), color, fondo)
            Spacer(Modifier.weight(1f))
            Pastilla(pct(l.pModelo))
        }
    }
}

private fun nombreDia(d: java.time.LocalDate): String {
    val dias = d.toEpochDay() - Instant.now().atZone(MADRID).toLocalDate().toEpochDay()
    return when (dias) { 0L -> "Hoy"; 1L -> "Mañana"; else -> "${DIAS[d.dayOfWeek.value - 1]} ${"%02d/%02d".format(d.dayOfMonth, d.monthValue)}" }
}

@Composable
private fun TarjetaCompeticion(comp: String, g: List<LineaT>) {
    val x = g.first()
    Caja {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Etiqueta(x.gira, GIRA_COLOR[x.gira] ?: TEXTO)
            Text(comp, color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp)
            val s = SUP_COLOR[x.superficie.removeSuffix(" (?)")] ?: (GRIS_CHIP to TEXTO)
            Etiqueta(x.superficie, s.second, s.first)
            Spacer(Modifier.weight(1f))
            Sub("${g.size} partido${if (g.size != 1) "s" else ""}")
        }
        g.sortedBy { it.inicio }.forEach { l ->
            val (fav, pf) = favorito(l)
            val rival = if (fav == l.local) l.visitante else l.local
            Box(Modifier.padding(top = 8.dp).fillMaxWidth().height(1.dp).background(GRIS_CHIP))
            Row(Modifier.padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                val t = instante(l.inicio).atZone(MADRID)
                Text("🕐 ${"%02d:%02d".format(t.hour, t.minute)}", color = Color(0xFFF2D16B), fontWeight = FontWeight.Bold,
                    fontSize = 13.sp, modifier = Modifier.width(66.dp))
                Column(Modifier.weight(1f)) {
                    Text("🏆 $fav", color = VERDE, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
                    Sub("vs $rival (${pct(1 - pf)})")
                }
                Column(horizontalAlignment = Alignment.End, modifier = Modifier.width(70.dp)) {
                    Text(pct(pf), color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp)
                    Box(Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(4.dp)).background(GRIS_CHIP)) {
                        Box(Modifier.fillMaxHeight().fillMaxWidth(pf.toFloat()).clip(RoundedCornerShape(4.dp)).background(VERDE))
                    }
                }
            }
        }
    }
}

@Composable
private fun TarjetaPartido(l: LineaT) {
    val favL = l.pLocal >= 0.5
    Caja {
        Etiquetas(l)
        Sub(torneoCorto(l.torneo), modifier = Modifier.padding(top = 4.dp))
        Row(Modifier.padding(top = 6.dp)) {
            Text(l.local, color = if (favL) VERDE else TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp, modifier = Modifier.weight(1f))
            Text(l.visitante, color = if (!favL) VERDE else TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp,
                textAlign = TextAlign.End, modifier = Modifier.weight(1f))
        }
        Row(Modifier.padding(vertical = 6.dp).fillMaxWidth().height(12.dp).clip(RoundedCornerShape(7.dp))) {
            Box(Modifier.weight(l.pLocal.toFloat().coerceIn(0.01f, 0.99f)).fillMaxHeight().background(if (favL) VERDE else Color(0xFF2A3632)))
            Box(Modifier.weight((1 - l.pLocal).toFloat().coerceIn(0.01f, 0.99f)).fillMaxHeight().background(if (!favL) VERDE else Color(0xFF2A3632)))
        }
        Row { Sub(pct(l.pLocal), modifier = Modifier.weight(1f)); Sub(pct(1 - l.pLocal)) }
        Spacer(Modifier.height(8.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Pastilla("🏆 Más probable: ${ape(favorito(l).first)}")
            if (l.mediaJuegos > 0) {
                Pastilla("· Juegos esperados ${lin(Math.round(l.mediaJuegos * 10) / 10.0)}", TEXTO, GRIS_CHIP)
                Pastilla("· Set decisivo ${pct(l.decisivo)}", TEXTO, GRIS_CHIP)
            }
        }
    }
}

