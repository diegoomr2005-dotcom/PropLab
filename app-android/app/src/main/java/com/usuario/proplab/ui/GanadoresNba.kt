package com.usuario.proplab.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.serialization.Serializable
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import kotlin.math.roundToInt

/** Ganador de un partido NBA: media sin margen de las casas de PropLine (se baja con las cuotas de jugadores). */
@Serializable
data class GanadorNba(val local: String, val visitante: String, val inicio: String, val pLocal: Double, val casas: Int,
                      val bajado: String = "") {
    val favorito get() = if (pLocal >= 0.5) local else visitante
    val rival get() = if (pLocal >= 0.5) visitante else local
    val p get() = if (pLocal >= 0.5) pLocal else 1 - pLocal
    val enCasa get() = pLocal >= 0.5
}

private val NY: ZoneId = ZoneId.of("America/New_York")
private val DIAS = listOf("lun", "mar", "mié", "jue", "vie", "sáb", "dom")

/** Vista «🏆 Ganadores» del Prop Lab NBA: el más probable de cada partido que no ha empezado, por noche. */
@Composable
fun GanadoresNbaVista(lista: List<GanadorNba>, estadistica: Ganadores?) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        BandaFavorito(estadistica, "la NBA")
        val ahora = Instant.now()
        val prox = lista.filter { runCatching { Instant.parse(it.inicio).isAfter(ahora) }.getOrDefault(false) }
        if (prox.isEmpty()) {
            Caja { Text("No hay cuotas de ganador de partidos por empezar. Pulsa «Cuotas» arriba: con PropLine trae " +
                "también el ganador de cada partido (1 petición más).", color = TEXTO, fontSize = 14.sp) }
            return
        }
        val hoy = LocalDate.now(MADRID)
        prox.sortedBy { it.inicio }.groupBy { Instant.parse(it.inicio).atZone(NY).toLocalDate() }.forEach { (dia, g) ->
            val nombre = when (java.time.temporal.ChronoUnit.DAYS.between(hoy, dia)) {
                0L -> "Esta noche"; 1L -> "Mañana por la noche"
                else -> "Noche del ${DIAS[dia.dayOfWeek.value - 1]} ${"%02d/%02d".format(dia.dayOfMonth, dia.monthValue)}"
            }
            Caja {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(nombre, color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 19.sp, modifier = Modifier.weight(1f))
                    Sub("${g.size} partido${if (g.size != 1) "s" else ""}")
                }
                g.forEach { x ->
                    val hora = Instant.parse(x.inicio).atZone(MADRID)
                    Row(Modifier.fillMaxWidth().padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("%02d:%02d".format(hora.hour, hora.minute), color = AMBAR, fontWeight = FontWeight.Bold,
                            fontSize = 13.sp, modifier = Modifier.width(46.dp))
                        Column(Modifier.weight(1f)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text("🏆 ${x.favorito}", color = VERDE, fontWeight = FontWeight.ExtraBold, fontSize = 15.sp)
                                Text(if (x.enCasa) "  EN CASA" else "  FUERA", color = GRIS, fontSize = 10.sp,
                                    fontWeight = FontWeight.Bold)
                            }
                            Text("vs ${x.rival} (${((1 - x.p) * 100).roundToInt()} %)", color = GRIS, fontSize = 12.sp)
                        }
                        Column(Modifier.width(70.dp), horizontalAlignment = Alignment.End) {
                            Text("${(x.p * 100).roundToInt()} %", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 19.sp)
                            Box(Modifier.fillMaxWidth().height(7.dp).clip(RoundedCornerShape(4.dp)).background(BORDE)) {
                                Box(Modifier.fillMaxHeight().fillMaxWidth(x.p.toFloat()).clip(RoundedCornerShape(4.dp)).background(VERDE))
                            }
                        }
                    }
                }
            }
        }
        Sub("Media sin margen de ${prox.maxOf { it.casas }} casas. Es la probabilidad del mercado, no una recomendación: " +
            "con un 70 %, el favorito pierde 3 de cada 10.")
        Spacer(Modifier.height(4.dp))
    }
}
