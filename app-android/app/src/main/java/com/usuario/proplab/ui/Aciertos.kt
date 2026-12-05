package com.usuario.proplab.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.serialization.Serializable
import kotlin.math.abs
import kotlin.math.roundToInt

/** Hoja de aciertos que calcula el ordenador cada mañana (nba/aciertos.py) y llega por la nube o por wifi. */
@Serializable
data class HojaAciertos(val actualizado: String = "", val nba: Lineas = Lineas(), val tenis: Lineas = Lineas(),
                        val nba_ganador: Ganadores = Ganadores(), val tenis_ganador: Ganadores = Ganadores())

@Serializable
data class Lineas(val lineas: List<PorNota> = emptyList(), val pendientes: Int = 0,
                  val por_mercado: List<PorMercado> = emptyList(), val por_dia: List<DiaLineas> = emptyList())

@Serializable
data class PorNota(val nota: String = "", val n: Int = 0, val aciertos: Int = 0, val pct: Double = 0.0,
                   val necesario: Double = 0.0, val ganancia: Double = 0.0, val dias: Int = 0)

@Serializable
data class PorMercado(val mercado: String = "", val n: Int = 0, val aciertos: Int = 0, val pct: Double = 0.0)

@Serializable
data class DiaLineas(val dia: String = "", val n: Int = 0, val pct: Double = 0.0, val n_buenas: Int = 0, val pct_buenas: Double? = null)

@Serializable
data class Ganadores(val n: Int = 0, val aciertos: Int = 0, val pct: Double = 0.0, val esperado: Double = 0.0,
                     val dias: Int = 0, val racha: Int = 0, val racha_gana: Boolean = false,
                     val tramos: List<Tramo> = emptyList(), val grupos: List<Grupo> = emptyList(),
                     val por_dia: List<Tramo> = emptyList(), val competiciones: List<Comp> = emptyList(),
                     val sorpresas: List<Ultimo> = emptyList(), val ultimos: List<Ultimo> = emptyList())

/** Tramo de probabilidad o día (en por_dia, «dia» en lugar de «tramo»). */
@Serializable
data class Tramo(val tramo: String = "", val dia: String = "", val n: Int = 0, val aciertos: Int = 0,
                 val pct: Double = 0.0, val esperado: Double = 0.0)

@Serializable
data class Grupo(val grupo: String = "", val n: Int = 0, val aciertos: Int = 0, val pct: Double = 0.0, val esperado: Double = 0.0)

@Serializable
data class Comp(val comp: String = "", val gira: String = "", val n: Int = 0, val aciertos: Int = 0,
                val pct: Double = 0.0, val esperado: Double = 0.0)

@Serializable
data class Ultimo(val fecha: String = "", val favorito: String = "", val rival: String = "", val p: Double = 0.0,
                  val gana: Boolean = false, val grupo: String = "", val comp: String = "")

private fun pc(x: Double) = "${(x * 100).roundToInt()} %"
private fun colorDe(pct: Double, necesario: Double) =
    if (pct >= necesario + 0.02) VERDE else if (pct >= necesario - 0.02) AMBAR else ROJO
private val GIRA = mapOf("ATP" to Color(0xFF7AB8FF), "WTA" to Color(0xFFF28CC6), "Challenger" to Color(0xFFF2D16B),
    "En casa" to VERDE, "Fuera" to Color(0xFF7AB8FF))
private fun diaCorto(d: String) = runCatching { d.substring(8, 10) + "/" + d.substring(5, 7) }.getOrDefault(d)

@Composable
fun PantallaAciertos(vm: AppVM) {
    val h = vm.aciertos
    var bloque by rememberSaveable { mutableStateOf("🏆 Tenis") }
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Spacer(Modifier.height(8.dp)) }
        item {
            Caja(fondo = Color(0xFF14241F)) {
                Text("📊 Aciertos", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 24.sp)
                Text("Lo que ha pasado de verdad con lo que dicen las casas y el Prop Lab. Son datos, no consejos: " +
                    "con pocos días todavía puede ser suerte.", color = GRIS, fontSize = 13.sp)
                if (h != null) Sub("Calculado en el ordenador · ${h.actualizado} UTC · llega al sincronizar")
            }
        }
        if (h == null) {
            item {
                Vacio("Todavía no ha llegado la hoja de aciertos. La calcula el ordenador cada mañana y llega al " +
                    "sincronizar (nube o wifi): cierra y abre la app con internet.")
            }
            return@LazyColumn
        }
        item { Resumen(h) }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                listOf("🏆 Tenis", "🏆 NBA", "🎾 Lab", "🏀 Lab").forEach { Chip(it, bloque == it, Modifier.weight(1f)) { bloque = it } }
            }
        }
        when (bloque) {
            "🏆 Tenis" -> bloqueGanadores(h.tenis_ganador, "partidos de tenis", "¿Gana el favorito de Pinnacle (sin margen)?")
            "🏆 NBA" -> bloqueGanadores(h.nba_ganador, "partidos de la NBA", "¿Gana el favorito de las casas (media sin margen)?")
            "🎾 Lab" -> bloqueLineas(h.tenis, "líneas", "Líneas de tenis comprobadas (las bajadas en el ordenador).", "Por mercado")
            else -> bloqueLineas(h.nba, "propuestas", "Propuestas de jugadores comprobadas.", "Por estadística")
        }
        item { Spacer(Modifier.height(24.dp)) }
    }
}

@Composable
private fun Chip(t: String, sel: Boolean, modifier: Modifier = Modifier, onClick: () -> Unit) =
    Box(modifier.clip(RoundedCornerShape(12.dp)).background(if (sel) VERDE_OSC else CAJA)
        .border(1.dp, if (sel) VERDE else BORDE, RoundedCornerShape(12.dp)).clickable(onClick = onClick)
        .padding(vertical = 9.dp), contentAlignment = Alignment.Center) {
        Text(t, color = if (sel) VERDE else TEXTO, fontWeight = FontWeight.Bold, fontSize = 13.sp, maxLines = 1)
    }

/** Anillo con el porcentaje en medio. */
@Composable
fun Anillo(pct: Double?, color: Color, tam: Dp = 70.dp) = Box(Modifier.size(tam), contentAlignment = Alignment.Center) {
    Canvas(Modifier.fillMaxSize().padding(4.dp)) {
        val grosor = size.minDimension * 0.13f
        val s = Size(size.width - grosor, size.height - grosor)
        val o = androidx.compose.ui.geometry.Offset(grosor / 2, grosor / 2)
        drawArc(BORDE, 0f, 360f, false, o, s, style = Stroke(grosor))
        if (pct != null) drawArc(color, -90f, (360 * pct.coerceIn(0.0, 1.0)).toFloat(), false, o, s,
            style = Stroke(grosor, cap = StrokeCap.Round))
    }
    Text(if (pct == null) "—" else pc(pct), color = if (pct == null) GRIS else color, fontWeight = FontWeight.ExtraBold,
        fontSize = (tam.value * 0.22f).sp)
}

@Composable
private fun Resumen(h: HojaAciertos) = Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        MiniGanador(h.tenis_ganador, "🏆 Favorito tenis", Modifier.weight(1f))
        MiniGanador(h.nba_ganador, "🏆 Favorito NBA", Modifier.weight(1f))
    }
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        MiniLineas(h.tenis, "🎾 Lab tenis", Modifier.weight(1f))
        MiniLineas(h.nba, "🏀 Prop Lab NBA", Modifier.weight(1f))
    }
}

@Composable
private fun Mini(pct: Double?, color: Color, titulo: String, l1: String, l2: String, modifier: Modifier) =
    Caja(modifier) {
        Sub(titulo)
        Row(verticalAlignment = Alignment.CenterVertically) {
            Anillo(pct, color, 62.dp)
            Column(Modifier.padding(start = 8.dp)) {
                Text(l1, color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Text(l2, color = GRIS, fontSize = 11.sp)
            }
        }
    }

@Composable
private fun MiniGanador(g: Ganadores, titulo: String, modifier: Modifier) =
    if (g.n == 0) Mini(null, GRIS, titulo, "Sin datos", "cada mañana", modifier)
    else Mini(g.pct, colorDe(g.pct, g.esperado), titulo, "${g.aciertos} de ${g.n}", "esperado ${pc(g.esperado)}", modifier)

@Composable
private fun MiniLineas(l: Lineas, titulo: String, modifier: Modifier) {
    val b = l.lineas.filter { it.nota == "Muy buena" || it.nota == "Buena" }
    if (b.isEmpty()) { Mini(null, GRIS, titulo, "Sin datos", "cada mañana", modifier); return }
    val n = b.sumOf { it.n }; val a = b.sumOf { it.aciertos }
    val nec = b.sumOf { it.necesario * it.n } / n
    Mini(a.toDouble() / n, colorDe(a.toDouble() / n, nec), titulo, "Buenas+ $a de $n", "hace falta ${pc(nec)}", modifier)
}

/** Franja para la vista «Ganadores» del tenis: cuántas veces ha ganado de verdad el más probable. */
@Composable
fun BandaFavorito(g: Ganadores?, que: String = "tenis") = Caja(fondo = Color(0xFF14241F)) {
    if (g == null || g.n == 0) {
        Sub("📊 Aún no hay partidos terminados para saber cuánto acierta el favorito. Se llena solo cada mañana " +
            "(pestaña 📊 Aciertos).")
        return@Caja
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Anillo(g.pct, colorDe(g.pct, g.esperado), 64.dp)
        Column(Modifier.padding(start = 10.dp)) {
            Sub("📊 HASTA AHORA, EL MÁS PROBABLE GANÓ")
            Text("${g.aciertos} de ${g.n} partidos de $que", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Text("Las casas esperaban ${pc(g.esperado)} · detalle en 📊 Aciertos", color = GRIS, fontSize = 12.sp)
        }
    }
}

// ------------------------------------------------------------------------------------------- ganadores
private fun LazyListScope.bloqueGanadores(g: Ganadores, que: String, sub: String) {
    item { Titulo("Ganador más probable", sub) }
    if (g.n == 0) { item { Vacio("Todavía no hay $que terminados con cuotas guardadas. Se llena solo cada mañana.") }; return }
    item {
        val col = colorDe(g.pct, g.esperado)
        val dif = g.pct - g.esperado
        Caja {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Anillo(g.pct, col, 92.dp)
                Column(Modifier.padding(start = 12.dp)) {
                    Sub("FAVORITO · ${g.n} PARTIDOS · ${g.dias} DÍAS")
                    Text("Ganó ${g.aciertos}, perdió ${g.n - g.aciertos}", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 17.sp)
                    Text("Las casas le daban ${pc(g.esperado)} de media", color = GRIS, fontSize = 13.sp)
                    Text("${if (dif >= 0) "+" else "−"}${abs(dif * 100).roundToInt()} puntos vs lo esperado", color = col,
                        fontWeight = FontWeight.Bold, fontSize = 13.sp)
                    if (g.racha > 0) Text("Racha: ${g.racha} seguido${if (g.racha != 1) "s" else ""} " +
                        if (g.racha_gana) "ganando" else "perdiendo", color = if (g.racha_gana) VERDE else ROJO, fontSize = 13.sp)
                }
            }
        }
    }
    if (g.grupos.isNotEmpty()) item {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            g.grupos.take(3).forEach { x ->
                val c = colorDe(x.pct, x.esperado)
                Caja(Modifier.weight(1f), borde = GIRA[x.grupo] ?: BORDE) {
                    Sub("${x.grupo.uppercase()} · ${x.n}")
                    Text(pc(x.pct), color = c, fontWeight = FontWeight.ExtraBold, fontSize = 22.sp)
                    Barra(x.pct, x.esperado, c)
                    Sub("${x.aciertos} de ${x.n} · esp. ${pc(x.esperado)}")
                }
            }
        }
    }
    item {
        Caja {
            Text("¿Acierta lo que dice?", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Sub("Si dice 70 %, debería ganar unos 7 de cada 10. Raya blanca = lo que decían.")
            Spacer(Modifier.height(6.dp))
            g.tramos.forEach { t -> FilaBarra(t.tramo, t.pct, t.esperado, "${pc(t.pct)} · ${t.aciertos}/${t.n}") }
        }
    }
    if (g.por_dia.isNotEmpty()) item {
        Caja {
            Text("Día a día", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Sub("Favoritos que ganaron cada día. Raya blanca = lo esperado.")
            Spacer(Modifier.height(6.dp))
            g.por_dia.takeLast(10).reversed().forEach { t ->
                FilaBarra(diaCorto(t.dia), t.pct, t.esperado, "${pc(t.pct)} · ${t.aciertos}/${t.n}")
            }
        }
    }
    if (g.competiciones.isNotEmpty()) item {
        Caja {
            Text("Por competición", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Spacer(Modifier.height(6.dp))
            g.competiciones.take(12).forEach { c ->
                Row(Modifier.fillMaxWidth().padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(8.dp).clip(RoundedCornerShape(4.dp)).background(GIRA[c.gira] ?: GRIS))
                    Text(c.comp, color = TEXTO, fontSize = 13.sp, modifier = Modifier.weight(1f).padding(start = 8.dp),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text("${c.aciertos}/${c.n} · ${pc(c.pct)}", color = colorDe(c.pct, c.esperado), fontSize = 13.sp,
                        fontWeight = FontWeight.Bold)
                }
            }
        }
    }
    if (g.sorpresas.isNotEmpty()) item {
        Caja(fondo = Color(0xFF1D1414), borde = Color(0xFF3A2020)) {
            Text("💥 Mayores sorpresas", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Sub("Los favoritos más claros que perdieron.")
            g.sorpresas.forEach { s ->
                Column(Modifier.padding(vertical = 5.dp)) {
                    Text("❌ ${s.favorito} · ${pc(s.p)}", color = Color(0xFFFFB0A8), fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    Sub("perdió con ${s.rival} · ${s.comp.ifBlank { s.grupo }} · ${diaCorto(s.fecha.take(10))}")
                }
            }
        }
    }
    if (g.ultimos.isNotEmpty()) item {
        Caja {
            Text("Últimos partidos", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Spacer(Modifier.height(4.dp))
            g.ultimos.forEach { u ->
                Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(if (u.gana) "✅" else "❌", fontSize = 13.sp)
                    Column(Modifier.weight(1f).padding(start = 6.dp)) {
                        Text(u.favorito, color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 13.sp, maxLines = 1,
                            overflow = TextOverflow.Ellipsis)
                        Text("vs ${u.rival}", color = GRIS, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    Text("${pc(u.p)} · ${diaCorto(u.fecha.take(10))}", color = GRIS, fontSize = 12.sp)
                }
            }
        }
    }
}

@Composable
private fun FilaBarra(etiqueta: String, pct: Double, marca: Double, texto: String) {
    val c = colorDe(pct, marca)
    Row(Modifier.fillMaxWidth().padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(etiqueta, color = TEXTO, fontSize = 13.sp, fontWeight = FontWeight.Bold, modifier = Modifier.width(70.dp))
        Barra(pct, marca, c, Modifier.weight(1f))
        Text(texto, color = c, fontSize = 12.sp, fontWeight = FontWeight.Bold, modifier = Modifier.width(92.dp).padding(start = 8.dp))
    }
}

// ------------------------------------------------------------------------------------------- líneas
private fun LazyListScope.bloqueLineas(l: Lineas, que: String, sub: String, porQue: String) {
    item { Titulo("Por nota", sub) }
    if (l.lineas.isEmpty()) { item { Vacio("Todavía no hay $que comprobadas. Se llena solo cada mañana.") }; return }
    l.lineas.forEach { x -> item { TarjetaPorNota(x) } }
    item { Sub("⏳ ${l.pendientes} esperan a que acabe su partido.") }
    if (l.por_dia.isNotEmpty()) item {
        Caja {
            Text("Día a día", color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Sub("Buenas y Muy buenas de cada día (gris: todas).")
            Spacer(Modifier.height(6.dp))
            l.por_dia.takeLast(10).reversed().forEach { d ->
                val pb = d.pct_buenas
                FilaBarra(diaCorto(d.dia), pb ?: d.pct, 0.5,
                    if (pb != null) "${pc(pb)} · ${d.n_buenas}" else "— · todas ${pc(d.pct)}")
            }
        }
    }
    if (l.por_mercado.isNotEmpty()) item {
        Caja {
            Text(porQue, color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Sub("Todas las notas juntas. Raya blanca = 50 %.")
            Spacer(Modifier.height(6.dp))
            l.por_mercado.forEach { m -> FilaBarra(m.mercado, m.pct, 0.5, "${pc(m.pct)} · ${m.n}") }
        }
    }
}

@Composable
private fun Titulo(t: String, sub: String) = Column(Modifier.padding(top = 4.dp)) {
    Text(t, color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 19.sp)
    Sub(sub)
}

@Composable
private fun Vacio(t: String) = Caja(borde = Color(0xFF2E3B36)) { Text(t, color = GRIS, fontSize = 14.sp) }

/** Barra con el porcentaje y una raya blanca en lo que hacía falta (o lo esperado). */
@Composable
private fun Barra(pct: Double, marca: Double, color: Color, modifier: Modifier = Modifier.fillMaxWidth()) {
    var ancho by remember { mutableStateOf(0) }
    Box(modifier.height(10.dp).clip(RoundedCornerShape(5.dp)).background(BORDE).onSizeChanged { ancho = it.width }) {
        Box(Modifier.fillMaxHeight().fillMaxWidth(pct.coerceIn(0.0, 1.0).toFloat()).clip(RoundedCornerShape(5.dp)).background(color))
        val px = with(LocalDensity.current) { (ancho * marca.coerceIn(0.0, 1.0)).toInt().toDp() }
        Box(Modifier.offset(x = px - 1.dp).width(3.dp).fillMaxHeight().background(TEXTO))
    }
}

@Composable
private fun TarjetaPorNota(x: PorNota) {
    val col = colorDe(x.pct, x.necesario)
    Caja {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Anillo(x.pct, col, 70.dp)
            Column(Modifier.padding(start = 12.dp)) {
                Sub("${x.nota.uppercase()}S · ${x.n} COMPROBADAS")
                Text("${x.aciertos} de ${x.n} en ${x.dias} días", color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                Text("Hace falta ${pc(x.necesario)} con esas cuotas", color = GRIS, fontSize = 12.sp)
                Text("1 € a cada una: ${"%+.2f".format(java.util.Locale.forLanguageTag("es-ES"), x.ganancia)} €",
                    color = if (x.ganancia >= 0) VERDE else ROJO, fontSize = 13.sp, fontWeight = FontWeight.Bold)
            }
        }
        Spacer(Modifier.height(6.dp))
        Barra(x.pct, x.necesario, col)
    }
}
