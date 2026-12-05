package com.usuario.proplab.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.time.Instant
import java.time.ZoneId
import java.util.Locale

val FONDO = Color(0xFF0B1411)
val CAJA = Color(0xFF0F1C18)
val BORDE = Color(0xFF1E332C)
val VERDE = Color(0xFF2EE59D)
val VERDE_OSC = Color(0xFF123D31)
val ROJO = Color(0xFFFF5A4E)
val ROJO_OSC = Color(0xFF3A1414)
val AMBAR = Color(0xFFF2C14E)
val AMBAR_OSC = Color(0xFF2E2814)
val TEXTO = Color(0xFFE8F5EF)
val GRIS = Color(0xFF8FA9A0)
val GRIS_OSC = Color(0xFF1C1F1E)
val MADRID: ZoneId = ZoneId.of("Europe/Madrid")

@Composable
fun TemaApp(contenido: @Composable () -> Unit) = MaterialTheme(
    colorScheme = darkColorScheme(
        primary = VERDE, onPrimary = Color(0xFF05261A), background = FONDO, surface = CAJA, onSurface = TEXTO,
        onBackground = TEXTO, secondaryContainer = VERDE_OSC, onSecondaryContainer = VERDE, surfaceVariant = CAJA,
        outline = BORDE, error = ROJO,
    ), content = contenido)

@Composable
fun Caja(modifier: Modifier = Modifier, borde: Color = BORDE, fondo: Color = CAJA, contenido: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth().background(fondo, RoundedCornerShape(16.dp))
        .border(1.dp, borde, RoundedCornerShape(16.dp)).padding(14.dp), content = contenido)
}

@Composable
fun Pastilla(texto: String, color: Color = VERDE, fondo: Color = VERDE_OSC, modifier: Modifier = Modifier) {
    Box(modifier.background(fondo, RoundedCornerShape(10.dp)).padding(horizontal = 10.dp, vertical = 4.dp)) {
        Text(texto, color = color, fontWeight = FontWeight.Bold, fontSize = 13.sp)
    }
}

@Composable
fun Titulo(t: String, modifier: Modifier = Modifier) =
    Text(t, modifier, color = TEXTO, fontWeight = FontWeight.ExtraBold, fontSize = 22.sp)

@Composable
fun Sub(t: String, color: Color = GRIS, modifier: Modifier = Modifier) = Text(t, modifier, color = color, fontSize = 13.sp)

fun eur(x: Double, signo: Boolean = true): String {
    val s = String.format(Locale("es", "ES"), "%,.2f", kotlin.math.abs(x))
    if (!signo) return (if (x < 0) "−" else "") + "$s €"
    return (if (x > 0) "+" else if (x < 0) "−" else "") + "$s €"
}

fun num(x: Double) = if (x % 1.0 == 0.0) x.toInt().toString() else String.format(Locale("es", "ES"), "%.1f", x)

private val DIAS = listOf("lun", "mar", "mié", "jue", "vie", "sáb", "dom")

/** «hoy 21:40», «esta noche 01:40», «mañana 21:40»… en hora de España. */
fun horaPartido(inicioUtc: String): String {
    val ini = Instant.parse(inicioUtc).atZone(MADRID)
    val ahora = Instant.now().atZone(MADRID)
    if (!ini.isAfter(ahora)) return "🔴 en juego · ${"%02d:%02d".format(ini.hour, ini.minute)}"
    val dias = ini.toLocalDate().toEpochDay() - ahora.toLocalDate().toEpochDay()
    val dia = when {
        dias == 0L -> if (ini.hour >= 8) "hoy" else "esta madrugada"
        dias == 1L && ini.hour < 8 -> "esta noche"
        dias == 1L -> "mañana"
        else -> DIAS[ini.dayOfWeek.value - 1]
    }
    return "$dia ${"%02d:%02d".format(ini.hour, ini.minute)}"
}
