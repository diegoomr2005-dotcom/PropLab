@file:OptIn(ExperimentalMaterial3Api::class)

package com.usuario.proplab.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.usuario.proplab.Apuesta
import com.usuario.proplab.Red
import com.usuario.proplab.Seleccion
import kotlinx.coroutines.delay
import java.time.Instant
import java.time.LocalDate
import java.time.YearMonth

private val MESES = listOf("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
    "octubre", "noviembre", "diciembre")

@Composable
fun PantallaApuestas(vm: AppVM) {
    var amigo by rememberSaveable { mutableStateOf(false) }
    var mes by rememberSaveable { mutableStateOf(YearMonth.now().toString()) }
    var nueva by remember { mutableStateOf(false) }
    var avisos by remember { mutableStateOf(false) }
    var dia by rememberSaveable { mutableStateOf<String?>(null) }
    var editando by remember { mutableStateOf<Apuesta?>(null) }
    var pago by remember { mutableStateOf(false) }
    var ponerDia by remember { mutableStateOf<String?>(null) }
    val ym = YearMonth.parse(mes)
    val todas = vm.apuestas
    // pagos con Amigo: para Usuario, recibir es ganancia y dar es pérdida; para Amigo, al revés
    val extras = vm.movimientos.mapIndexed { i, m ->
        val x = if (amigo) -m.importe else m.importe
        Apuesta(-(i + 1), m.fecha, (if (x > 0) "💰 " else "💸 ") + m.concepto, 0.0, 0.0, "extra", parteUsuario = x)
    }
    val mias = todas.filter { it.esAmigo == amigo } + extras
    val delMes = mias.filter { YearMonth.from(LocalDate.parse(it.fecha)) == ym }

    // directo cada minuto
    LaunchedEffect(Unit) { while (true) { vm.refrescarDirecto(); delay(60_000) } }

    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Spacer(Modifier.height(8.dp)) }
        item { AvisoRacha(vm) }
        item { ResumenSemana(vm) }
        val pendientes = todas.filter { it.estado == "pendiente" && it.selecciones.isNotEmpty() }
        if (pendientes.isNotEmpty()) {
            item { Titulo("🔴 En directo") }
            pendientes.forEach { a -> item(key = "d${a.id}") { TarjetaDirecto(a, vm.directo) } }
            item { Sub("Se actualiza solo cada minuto con el marcador oficial de la NBA (no gasta consultas).") }
        }
        item {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(!amigo, { amigo = false }, { Text("👤 Usuario") }, colors = chipColores())
                FilterChip(amigo, { amigo = true }, { Text("👥 Amigo") }, colors = chipColores())
                Spacer(Modifier.weight(1f))
                IconButton(onClick = { avisos = true }) { Text("⚙️") }
                Button(onClick = { nueva = true }) { Text("➕ Apuesta") }
            }
        }
        item { Resumen(delMes, mias, ym, if (amigo) "Amigo" else "Usuario") }
        if (!amigo) item { Limite(vm, delMes, ym) }
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = { mes = ym.minusMonths(1).toString() }) { Text("◀", color = TEXTO) }
                Text("${MESES[ym.monthValue - 1].replaceFirstChar { it.uppercase() }} ${ym.year}", Modifier.weight(1f),
                    color = TEXTO, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
                IconButton(onClick = { mes = ym.plusMonths(1).toString() }) { Text("▶", color = TEXTO) }
            }
        }
        item { Calendario(delMes, ym, dia) { d -> dia = if (dia == d) null else d } }
        val lista = if (dia != null) delMes.filter { it.fecha == dia } else delMes
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Titulo(if (dia != null) "Apuestas del ${dia!!.substring(8, 10)}/${dia!!.substring(5, 7)}"
                       else "Apuestas de ${if (amigo) "Amigo" else "Usuario"}", Modifier.weight(1f))
                if (dia != null) TextButton(onClick = { dia = null }) { Text("Ver todo el mes") }
            }
        }
        if (dia == null) item { Sub("Toca un día del calendario para ver sus apuestas o poner directamente su ganancia o pérdida.") }
        else item {
            OutlinedButton(onClick = { ponerDia = dia }, modifier = Modifier.fillMaxWidth()) {
                val hay = delMes.any { it.fecha == dia && it.estado == "ajuste" }
                Text(if (hay) "✍️ Cambiar la ganancia o pérdida del día" else "✍️ Poner la ganancia o pérdida del día")
            }
        }
        if (lista.isEmpty()) item { Sub("No hay apuestas.") }
        lista.sortedWith(compareByDescending<Apuesta> { it.fecha }.thenByDescending { it.id }).forEach { a ->
            item(key = "a${a.id}") { FilaApuesta(a) { if (a.estado == "ajuste") ponerDia = a.fecha else if (a.estado != "extra") editando = a } }
        }
        if (!amigo) item { CuentasAmigo(vm) { pago = true } }
        item { Spacer(Modifier.height(24.dp)) }
    }
    if (nueva) DialogoNueva(vm, amigo) { nueva = false }
    editando?.let { DialogoEditar(vm, it) { editando = null } }
    if (pago) DialogoPago(vm) { pago = false }
    ponerDia?.let { d -> DialogoDia(vm, d, amigo, mias.firstOrNull { it.fecha == d && it.estado == "ajuste" }) { ponerDia = null } }
    if (avisos) DialogoAjustes(vm) { avisos = false }
}

@Composable
internal fun chipColores() = FilterChipDefaults.filterChipColors(selectedContainerColor = VERDE_OSC, selectedLabelColor = VERDE, labelColor = GRIS)

@Composable
private fun AvisoRacha(vm: AppVM) {
    val a = vm.ajustes
    val mias = vm.apuestas.filter { !it.esAmigo && it.estado in listOf("ganada", "perdida") }.sortedWith(compareBy({ it.fecha }, { it.id }))
    val seguidas = mias.reversed().takeWhile { it.estado == "perdida" }.size
    val semana = mias.filter { LocalDate.parse(it.fecha) >= LocalDate.now().minusDays(6) }.sumOf { it.resultado }
    val msgs = buildList {
        if (a.avisoRacha > 0 && seguidas >= a.avisoRacha) add("llevas $seguidas apuestas perdidas seguidas")
        if (a.avisoSemana > 0 && semana <= -a.avisoSemana) add("esta semana vas ${eur(semana)}")
    }
    if (msgs.isNotEmpty()) Caja(borde = Color(0xFF6B5A22), fondo = AMBAR_OSC) {
        Text("⚠️ Ojo: ${msgs.joinToString(" y ")}. Es cuando más fácil es apostar de más para recuperar: quizá toca parar un día o bajar el importe.",
            color = Color(0xFFF6E3A1))
    }
}

private fun colorDe(e: com.usuario.proplab.EstadoVivo) = when (e.tipo) {
    "ok" -> VERDE; "ko" -> ROJO; "juego" -> if (e.holgado) VERDE else AMBAR; else -> GRIS
}

@Composable
private fun TarjetaDirecto(a: Apuesta, d: Red.Directo?) {
    val estados = a.selecciones.map { com.usuario.proplab.estadoSel(it, d) }
    val (tot, ct) = when {
        estados.any { it.tipo == "ko" } -> "❌ Perdida" to ROJO
        estados.all { it.tipo == "ok" } -> "✅ Ganada" to VERDE
        estados.any { it.tipo in listOf("juego", "ok") } -> "🔴 ${estados.count { it.tipo == "ok" }} de ${estados.size} cumplidas" to AMBAR
        else -> "⏳ Sin empezar" to GRIS
    }
    Caja {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("${if (a.esAmigo) "👥 Amigo" else "👤 Usuario"} · ${eur(a.importe, false)} a ${"%.2f".format(a.cuota)}",
                Modifier.weight(1f), color = TEXTO, fontWeight = FontWeight.ExtraBold)
            Pastilla(tot, ct, ct.copy(alpha = 0.15f))
        }
        a.selecciones.zip(estados).forEach { (s, e) ->
            Spacer(Modifier.height(8.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(s.jugador, color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    Sub("${if (s.lado == "Mas") "Más" else "Menos"} ${num(s.linea)} ${s.mercado}")
                }
                Text(e.texto, color = colorDe(e), fontWeight = FontWeight.Bold, fontSize = 12.sp, textAlign = TextAlign.End)
            }
            e.valor?.let { v ->
                LinearProgressIndicator(progress = { (v / (s.linea + 0.5)).toFloat().coerceIn(0f, 1f) },
                    Modifier.fillMaxWidth().padding(top = 4.dp).height(8.dp).clip(RoundedCornerShape(4.dp)), color = colorDe(e), trackColor = BORDE)
                Sub("lleva ${num(v)} · línea ${num(s.linea)}")
            }
        }
    }
}

@Composable
private fun Resumen(delMes: List<Apuesta>, mias: List<Apuesta>, ym: YearMonth, nombre: String) {
    val cerr = delMes.filter { it.estado in listOf("ganada", "perdida") }
    val neto = delMes.sumOf { it.resultado }
    val apost = cerr.sumOf { it.importe }
    val gan = cerr.count { it.estado == "ganada" }
    val per = cerr.count { it.estado == "perdida" }
    val total = mias.sumOf { it.resultado }
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Cifra("Balance $nombre · ${MESES[ym.monthValue - 1]}", eur(neto), if (neto > 0) VERDE else if (neto < 0) ROJO else TEXTO, Modifier.weight(1f))
        Cifra("Balance total", eur(total), if (total > 0) VERDE else if (total < 0) ROJO else TEXTO, Modifier.weight(1f))
    }
    Spacer(Modifier.height(8.dp))
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Cifra("Apostado", eur(apost, false), TEXTO, Modifier.weight(1f))
        Cifra("Ganadas / perdidas", "$gan / $per", TEXTO, Modifier.weight(1f))
        Cifra("Pendientes", delMes.count { it.estado == "pendiente" }.toString(), TEXTO, Modifier.weight(1f))
    }
}

@Composable
private fun Cifra(t: String, v: String, c: Color, modifier: Modifier) {
    Column(modifier.background(CAJA, RoundedCornerShape(12.dp)).border(1.dp, BORDE, RoundedCornerShape(12.dp)).padding(10.dp)) {
        Sub(t)
        Text(v, color = c, fontWeight = FontWeight.ExtraBold, fontSize = 20.sp)
    }
}

@Composable
private fun Limite(vm: AppVM, delMes: List<Apuesta>, ym: YearMonth) {
    val lim = vm.ajustes.limiteMensual
    if (lim <= 0) return
    val puesto = delMes.sumOf { it.importe }
    val f = (puesto / lim).toFloat()
    Column {
        Sub("Límite de ${MESES[ym.monthValue - 1]}: ${eur(puesto, false)} de ${eur(lim, false)}")
        LinearProgressIndicator(progress = { f.coerceAtMost(1f) }, Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
            color = if (f >= 1f) ROJO else if (f >= 0.8f) AMBAR else VERDE, trackColor = BORDE)
        if (f >= 1f) Sub("Has llegado a tu límite de este mes.", ROJO)
        else if (f >= 0.8f) Sub("Te quedan ${eur(lim - puesto, false)} para tu límite.", AMBAR)
    }
}

@Composable
private fun Calendario(delMes: List<Apuesta>, ym: YearMonth, elegido: String?, onDia: (String) -> Unit) {
    val hoy = LocalDate.now()
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row { listOf("L", "M", "X", "J", "V", "S", "D").forEach { Text(it, Modifier.weight(1f), color = GRIS, textAlign = TextAlign.Center, fontSize = 12.sp) } }
        val primero = ym.atDay(1)
        val huecos = primero.dayOfWeek.value - 1
        val dias = (1..ym.lengthOfMonth()).map { ym.atDay(it) }
        val celdas: List<LocalDate?> = List(huecos) { null } + dias
        celdas.chunked(7).forEach { semana ->
            Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                (0 until 7).forEach { i ->
                    val d = semana.getOrNull(i)
                    Box(Modifier.weight(1f).aspectRatio(0.85f).clip(RoundedCornerShape(10.dp))
                        .then(if (d != null) Modifier.clickable { onDia(d.toString()) } else Modifier)
                        .then(if (d != null && d.toString() == elegido) Modifier.border(2.dp, TEXTO, RoundedCornerShape(10.dp)) else Modifier)) {
                        if (d != null) {
                            val del = delMes.filter { it.fecha == d.toString() }
                            val n = del.sumOf { it.resultado }
                            val cerradas = del.any { it.estado in listOf("ganada", "perdida", "nula", "extra", "ajuste") }
                            val pend = del.count { it.estado == "pendiente" }
                            val (fondo, borde, color) = when {
                                cerradas && n > 0 -> Triple(Color(0xFF0F3326), Color(0xFF1F6B4E), VERDE)
                                cerradas && n < 0 -> Triple(ROJO_OSC, Color(0xFF7A2A26), ROJO)
                                pend > 0 -> Triple(AMBAR_OSC, Color(0xFF6B5A22), AMBAR)
                                else -> Triple(GRIS_OSC, Color(0xFF2A2E2D), GRIS)
                            }
                            Column(Modifier.fillMaxSize().background(fondo, RoundedCornerShape(10.dp))
                                .border(if (d == hoy) 2.dp else 1.dp, if (d == hoy) VERDE else borde, RoundedCornerShape(10.dp)).padding(4.dp)) {
                                Text(d.dayOfMonth.toString(), color = if (del.isEmpty()) Color(0xFF6B7370) else TEXTO, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                                Spacer(Modifier.weight(1f))
                                if (cerradas) Text(eur(n).replace(",00", "").replace(" €", "€"), color = color, fontSize = 10.sp, fontWeight = FontWeight.ExtraBold, maxLines = 1)
                                else if (pend > 0) Text("⏳$pend", color = AMBAR, fontSize = 10.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun FilaApuesta(a: Apuesta, onEditar: () -> Unit) {
    val color = when (a.estado) { "ganada" -> VERDE; "perdida" -> ROJO; "pendiente" -> AMBAR; else -> GRIS }
    Caja(Modifier.clickable(onClick = onEditar)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(a.descripcion, color = TEXTO, fontWeight = FontWeight.Bold, maxLines = 2)
                Sub(if (a.estado == "extra") "${a.fecha.substring(8, 10)}/${a.fecha.substring(5, 7)} · pago con Amigo"
                    else if (a.estado == "ajuste") "${a.fecha.substring(8, 10)}/${a.fecha.substring(5, 7)} · puesto a mano · tocar para cambiar"
                    else "${a.fecha.substring(8, 10)}/${a.fecha.substring(5, 7)} · ${eur(a.importe, false)} a ${"%.2f".format(a.cuota)}")
                if (a.notas.isNotBlank()) Sub(a.notas, modifier = Modifier.padding(top = 2.dp))
            }
            Column(horizontalAlignment = Alignment.End) {
                if (a.estado == "pendiente") Button(onClick = onEditar) { Text("Finalizar", fontSize = 13.sp) }
                else if (a.estado == "extra" || a.estado == "ajuste") Text(eur(a.resultado), color = if (a.resultado >= 0) VERDE else ROJO, fontWeight = FontWeight.Bold)
                else {
                    Pastilla(a.estado, color, color.copy(alpha = 0.15f))
                    Text(eur(a.resultado), color = color, fontWeight = FontWeight.Bold)
                    Sub("tocar para editar")
                }
            }
        }
    }
}

@Composable
private fun DialogoNueva(vm: AppVM, amigo: Boolean, onCerrar: () -> Unit) {
    var desc by remember { mutableStateOf("") }
    var imp by remember { mutableStateOf("") }
    var cuota by remember { mutableStateOf("") }
    val i = imp.replace(",", ".").toDoubleOrNull() ?: 0.0
    val c = cuota.replace(",", ".").toDoubleOrNull() ?: 0.0
    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA,
        title = { Text("Nueva apuesta de ${if (amigo) "Amigo" else "Usuario"}") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (amigo) Sub("Si no pones jugadores, copia los de la apuesta de Usuario de hoy.")
                OutlinedTextField(desc, { desc = it }, label = { Text("Apuesta") }, singleLine = true)
                OutlinedTextField(imp, { imp = it }, label = { Text("Importe €") }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                OutlinedTextField(cuota, { cuota = it }, label = { Text("Cuota") }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
            }
        },
        confirmButton = { Button(onClick = { vm.anadirMano(desc.ifBlank { "Apuesta" }, i, c, amigo); onCerrar() }, enabled = i > 0 && c > 1) { Text("Guardar") } },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar") } })
}


@Composable
private fun CuentasAmigo(vm: AppVM, onPago: () -> Unit) {
    val recibido = vm.movimientos.filter { it.importe > 0 }.sumOf { it.importe }
    val dado = -vm.movimientos.filter { it.importe < 0 }.sumOf { it.importe }
    Caja {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("🤝 Pagos con Amigo", Modifier.weight(1f), color = TEXTO, fontWeight = FontWeight.Bold)
            TextButton(onClick = onPago) { Text("Apuntar") }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Column { Sub("Has recibido"); Text(eur(recibido, false), color = VERDE, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp) }
            Column { Sub("Le has dado"); Text(eur(dado, false), color = ROJO, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp) }
        }
        Sub("Lo que recibes cuenta como ganancia tuya ese día y lo que le das, como pérdida (para Amigo, al revés).")
        vm.movimientos.takeLast(4).reversed().forEach {
            Sub("${it.fecha.substring(8, 10)}/${it.fecha.substring(5, 7)} · ${it.concepto} · ${eur(it.importe)}")
        }
    }
}

@Composable
private fun DialogoPago(vm: AppVM, onCerrar: () -> Unit) {
    var imp by remember { mutableStateOf("") }
    var conc by remember { mutableStateOf("") }
    var meDio by remember { mutableStateOf(true) }
    val i = imp.replace(",", ".").toDoubleOrNull() ?: 0.0
    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA, title = { Text("Pago con Amigo") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(meDio, { meDio = true }, { Text("Amigo me dio") }, colors = chipColores())
                    FilterChip(!meDio, { meDio = false }, { Text("Le di a Amigo") }, colors = chipColores())
                }
                OutlinedTextField(imp, { imp = it }, label = { Text("€") }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                OutlinedTextField(conc, { conc = it }, label = { Text("Concepto (opcional)") }, singleLine = true)
            }
        },
        confirmButton = { Button(onClick = { vm.anadirMovimiento(if (meDio) i else -i, conc.ifBlank { if (meDio) "Amigo me dio" else "Le di a Amigo" }); onCerrar() }, enabled = i > 0) { Text("Guardar") } },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar") } })
}

/** Poner a mano la ganancia o pérdida de un día (se suma a lo que ya haya). 0 = quitarla. */
@Composable
private fun DialogoDia(vm: AppVM, dia: String, amigo: Boolean, previo: Apuesta?, onCerrar: () -> Unit) {
    var gana by remember { mutableStateOf((previo?.parteUsuario ?: 0.0) >= 0) }
    var imp by remember { mutableStateOf(previo?.let { "%.2f".format(java.util.Locale.US, kotlin.math.abs(it.parteUsuario)) } ?: "") }
    var nota by remember { mutableStateOf(previo?.notas ?: "") }
    val i = imp.replace(",", ".").toDoubleOrNull() ?: 0.0
    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA,
        title = { Text("${dia.substring(8, 10)}/${dia.substring(5, 7)} · ${if (amigo) "Amigo" else "Usuario"}") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(gana, { gana = true }, { Text("✅ Ganancia") }, colors = chipColores())
                    FilterChip(!gana, { gana = false }, { Text("❌ Pérdida") }, colors = chipColores())
                }
                OutlinedTextField(imp, { imp = it }, label = { Text("€") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                OutlinedTextField(nota, { nota = it }, label = { Text("Nota (opcional)") }, singleLine = true)
                Sub("Se suma a las apuestas que ya tengas ese día. Para quitarlo, pon 0.")
            }
        },
        confirmButton = { Button(onClick = { vm.ponerResultadoDia(dia, amigo, if (gana) i else -i, nota.trim()); onCerrar() },
            enabled = i > 0 || previo != null) { Text("Guardar") } },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar") } })
}

/** Finalizar (con cuota final) o editar cualquier apuesta. */
@Composable
private fun DialogoEditar(vm: AppVM, a: Apuesta, onCerrar: () -> Unit) {
    var estado by remember { mutableStateOf(if (a.estado == "pendiente") "ganada" else a.estado) }
    var cuota by remember { mutableStateOf("%.2f".format(java.util.Locale.US, a.cuota)) }
    var imp by remember { mutableStateOf("%.2f".format(java.util.Locale.US, a.importe)) }
    var fecha by remember { mutableStateOf(a.fecha) }
    var desc by remember { mutableStateOf(a.descripcion) }
    var borrar by remember { mutableStateOf(false) }
    var parte by remember { mutableStateOf(if (a.parteUsuario > 0) "%.2f".format(java.util.Locale.US, a.parteUsuario) else "") }
    val c = cuota.replace(",", ".").toDoubleOrNull() ?: 0.0
    val i = imp.replace(",", ".").toDoubleOrNull() ?: 0.0
    val fechaOk = runCatching { LocalDate.parse(fecha) }.isSuccess
    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA,
        title = { Text(if (a.estado == "pendiente") "Finalizar apuesta" else "Editar apuesta") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (a.notas.isNotBlank()) Sub(a.notas)
                Text("¿Cómo acabó?", color = TEXTO, fontWeight = FontWeight.Bold)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("ganada" to "✅ Ganada", "perdida" to "❌ Perdida", "nula" to "➖ Nula", "pendiente" to "⏳").forEach { (v, t) ->
                        FilterChip(estado == v, { estado = v }, { Text(t, fontSize = 12.sp) }, colors = chipColores())
                    }
                }
                Text("¿Te cambió la cuota final?", color = TEXTO, fontWeight = FontWeight.Bold)
                Sub("Si algún jugador no jugó, tu casa recalcula la cuota. Pon la que te dio al final.")
                OutlinedTextField(cuota, { cuota = it }, label = { Text("Cuota final") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                OutlinedTextField(imp, { imp = it }, label = { Text("Importe €") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                if (estado == "ganada" && c > 1 && i > 0) Sub("Cobras ${eur(i * c, false)} · ganancia ${eur(i * (c - 1))}", VERDE)
                OutlinedTextField(fecha, { fecha = it }, label = { Text("Día (AAAA-MM-DD)") }, singleLine = true, isError = !fechaOk)
                OutlinedTextField(desc, { desc = it }, label = { Text("Apuesta") }, singleLine = true)
                TextButton(onClick = { borrar = true }) { Text("🗑 Borrar esta apuesta", color = ROJO) }
            }
        },
        confirmButton = {
            Button(onClick = { vm.editarApuesta(a.id, fecha, desc, i, c, estado, parte.replace(",", ".").toDoubleOrNull() ?: 0.0); onCerrar() }, enabled = c > 1 && i > 0 && fechaOk) {
                Text(if (a.estado == "pendiente") "✅ Finalizar" else "Guardar")
            }
        },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar") } })
    if (borrar) AlertDialog(onDismissRequest = { borrar = false }, containerColor = CAJA, title = { Text("¿Borrar la apuesta?") },
        text = { Text("Se quita del calendario y de tus cuentas.", color = TEXTO) },
        confirmButton = { Button(onClick = { vm.borrar(a.id); borrar = false; onCerrar() }) { Text("Borrar") } },
        dismissButton = { TextButton(onClick = { borrar = false }) { Text("Cancelar") } })
}


@Composable
private fun ResumenSemana(vm: AppVM) {
    var pasada by rememberSaveable { mutableStateOf(false) }
    val hoy = LocalDate.now()
    val lunes = hoy.minusDays((hoy.dayOfWeek.value - 1).toLong()).let { if (pasada) it.minusDays(7) else it }
    val s = remember(vm.apuestas, vm.movimientos, pasada) { vm.datos.semana(lunes) }
    Caja {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("📅 ${if (pasada) "Semana pasada" else "Esta semana"}", Modifier.weight(1f), color = TEXTO, fontWeight = FontWeight.Bold)
            Sub("${"%02d/%02d".format(lunes.dayOfMonth, lunes.monthValue)} – ${"%02d/%02d".format(lunes.plusDays(6).dayOfMonth, lunes.plusDays(6).monthValue)}")
            TextButton(onClick = { pasada = !pasada }) { Text(if (pasada) "Esta" else "Anterior", fontSize = 12.sp) }
        }
        Text(eur(s.netoUsuario), color = if (s.netoUsuario > 0) VERDE else if (s.netoUsuario < 0) ROJO else TEXTO,
            fontWeight = FontWeight.ExtraBold, fontSize = 22.sp)
        Sub(vm.datos.textoSemana(s).lines().drop(1).joinToString("\n").ifBlank { "${s.ganadas} ganadas · ${s.perdidas} perdidas" }, TEXTO)
    }
}
