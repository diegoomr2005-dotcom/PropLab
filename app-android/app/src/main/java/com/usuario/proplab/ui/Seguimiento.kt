package com.usuario.proplab.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

private val NOMBRE = mapOf("MUY BUENA" to "Muy buenas", "BUENA" to "Buenas", "NORMAL" to "Normales")

@Composable
fun PantallaSeguimiento(vm: AppVM) {
    val ev = vm.seguimiento
    val c = ev.filter { it.resultado in listOf("acierto", "fallo") }
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Spacer(Modifier.height(8.dp)) }
        item {
            Caja(fondo = androidx.compose.ui.graphics.Color(0xFF14241F)) {
                Text("Cada propuesta del Prop Lab se guarda al descargar las cuotas y se comprueba sola cuando termina " +
                    "el partido. Aquí ves cuántas aciertan y si habrías ganado dinero poniendo 1 € a cada una.",
                    color = TEXTO, fontSize = 14.sp)
            }
        }
        if (c.isEmpty()) {
            item { Sub("Todavía no hay propuestas comprobadas. Se llena solo cada día.") }
            return@LazyColumn
        }
        listOf("MUY BUENA", "BUENA", "NORMAL").forEach { nota ->
            val g = c.filter { it.p.nota == nota }
            if (g.isNotEmpty()) item { TarjetaNota(nota, g) }
        }
        item {
            val pend = ev.count { it.resultado == "pendiente" }
            val nj = ev.count { it.resultado == "no jugó" }
            Sub("⏳ $pend esperan a que acaben sus partidos · 🚫 $nj no se cuentan porque el jugador no jugó.")
        }
        val dias = c.map { it.p.fechaUs }.distinct().size
        if (dias < 10) item {
            Caja(borde = androidx.compose.ui.graphics.Color(0xFF6B5A22), fondo = AMBAR_OSC) {
                Text("Solo hay $dias días comprobados (${c.size} propuestas): todavía puede ser suerte. Los porcentajes " +
                    "serán fiables en 2–3 semanas.", color = androidx.compose.ui.graphics.Color(0xFFF6E3A1), fontSize = 13.sp)
            }
        }
        item { Cruce(c) }
        item { PorDia(c) }
        item { Spacer(Modifier.height(24.dp)) }
    }
}

@Composable
private fun TarjetaNota(nota: String, g: List<com.usuario.proplab.Datos.Evaluada>) {
    val n = g.size
    val a = g.count { it.resultado == "acierto" }
    val pct = a.toDouble() / n
    val necesario = 1 / g.map { it.p.cuota }.average()
    val gan = g.sumOf { it.ganancia }
    val color = if (pct >= necesario + 0.02) VERDE else if (pct >= necesario - 0.02) AMBAR else ROJO
    Caja {
        Sub("${NOMBRE[nota]!!.uppercase()} · $n COMPROBADAS")
        Text("${(pct * 100).roundToInt()} %", color = color, fontWeight = FontWeight.ExtraBold, fontSize = 30.sp)
        Text("Aciertan ${(pct * 10).roundToInt()} de cada 10", color = TEXTO, fontSize = 14.sp)
        Spacer(Modifier.height(10.dp))
        Box(Modifier.fillMaxWidth().height(14.dp)) {
            Box(Modifier.fillMaxSize().padding(vertical = 2.dp).clip(RoundedCornerShape(6.dp)).background(com.usuario.proplab.ui.GRIS_OSC))
            Box(Modifier.fillMaxWidth(pct.toFloat().coerceIn(0f, 1f)).fillMaxHeight().padding(vertical = 2.dp)
                .clip(RoundedCornerShape(6.dp)).background(color))
            Row(Modifier.fillMaxSize()) {
                if (necesario > 0) Spacer(Modifier.fillMaxWidth(necesario.toFloat().coerceIn(0.01f, 0.99f)))
                Box(Modifier.width(2.dp).fillMaxHeight().background(TEXTO))
            }
        }
        Sub("La raya blanca (${(necesario * 100).roundToInt()} %) es lo que hace falta acertar para no perder con esas cuotas")
        Spacer(Modifier.height(6.dp))
        Text("Con 1 € a cada una: ${eur(gan)} · rentabilidad ${"%+.0f".format(gan / n * 100)} %",
            color = if (gan >= 0) VERDE else ROJO, fontWeight = FontWeight.Bold, fontSize = 14.sp)
        Sub("Ejemplo: apostando 1 € a cada una habrías puesto $n € y ahora tendrías ${eur(n + gan, false)}.")
    }
}

/** Estadística × Más/Menos y tramos de cuota: % de acierto y lo que se habría ganado con 1 € a cada una. */
@Composable
private fun Cruce(c: List<com.usuario.proplab.Datos.Evaluada>) {
    val nombres = mapOf("PTS" to "Puntos", "REB" to "Rebotes", "AST" to "Asistencias")
    fun tramo(q: Double) = when { q <= 1.6 -> "hasta 1,60"; q <= 1.8 -> "1,61–1,80"; q <= 2.0 -> "1,81–2,00"; q <= 2.5 -> "2,01–2,50"; else -> "más de 2,50" }
    @Composable
    fun Filas(grupos: Map<String, List<com.usuario.proplab.Datos.Evaluada>>) {
        grupos.filterValues { it.size >= 15 }.forEach { (nombre, g) ->
            val pct = g.count { it.resultado == "acierto" } * 100 / g.size
            val gan = g.sumOf { it.ganancia }
            Row(Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(nombre, Modifier.weight(1f), color = TEXTO, fontSize = 13.sp)
                Text("${g.size}", Modifier.width(36.dp), color = GRIS, fontSize = 12.sp, textAlign = TextAlign.End)
                Text("$pct %", Modifier.width(52.dp), color = if (pct >= 55) VERDE else if (pct >= 50) AMBAR else ROJO,
                    fontWeight = FontWeight.Bold, fontSize = 13.sp, textAlign = TextAlign.End)
                Text("%+.0f %%".format(gan / g.size * 100), Modifier.width(58.dp), color = if (gan >= 0) VERDE else ROJO,
                    fontSize = 12.sp, textAlign = TextAlign.End)
            }
        }
    }
    Caja {
        Text("🔍 Qué combinación funciona", color = TEXTO, fontWeight = FontWeight.Bold)
        Sub("Todas las propuestas · columnas: cuántas, % de acierto y rentabilidad con 1 € a cada una")
        Spacer(Modifier.height(6.dp))
        Filas(c.groupBy { "${nombres[it.p.mercado] ?: it.p.mercado} · ${if (it.p.lado == "Mas") "Más" else "Menos"}" }.toSortedMap())
        Spacer(Modifier.height(8.dp))
        Sub("Según la cuota")
        val orden = listOf("hasta 1,60", "1,61–1,80", "1,81–2,00", "2,01–2,50", "más de 2,50")
        Filas(c.groupBy { tramo(it.p.cuota) }.toSortedMap(compareBy { orden.indexOf(it) }))
        Sub("Solo grupos con 15 o más. Es lo que pasó, no lo que va a pasar: con pocos datos puede ser suerte.")
    }
}

@Composable
private fun PorDia(c: List<com.usuario.proplab.Datos.Evaluada>) {
    val b = c.filter { it.p.nota != "NORMAL" }
    val porDia = b.groupBy { it.p.fechaUs }.toSortedMap()
    Caja {
        Text("Día a día: aciertos y fallos (Muy buenas + Buenas)", color = TEXTO, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(10.dp))
        if (porDia.isEmpty()) { Sub("Sin datos todavía."); return@Caja }
        val maxN = porDia.values.maxOf { it.size }.coerceAtLeast(1)
        Row(Modifier.fillMaxWidth().height(180.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Bottom) {
            porDia.forEach { (dia, g) ->
                val a = g.count { it.resultado == "acierto" }
                val f = g.size - a
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("$a/${g.size}", color = TEXTO, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                    Box(Modifier.fillMaxWidth().height((140f * f / maxN).dp).clip(RoundedCornerShape(topStart = 6.dp, topEnd = 6.dp)).background(ROJO))
                    Box(Modifier.fillMaxWidth().height((140f * a / maxN).dp).background(VERDE))
                    Text("${dia.substring(8, 10)}/${dia.substring(5, 7)}", color = GRIS, fontSize = 10.sp, textAlign = TextAlign.Center,
                        modifier = Modifier.offset(y = 2.dp))
                }
            }
        }
        Spacer(Modifier.height(6.dp))
        Row { Pastilla("Aciertos", VERDE); Spacer(Modifier.width(8.dp)); Pastilla("Fallos", ROJO, ROJO_OSC) }
    }
}
