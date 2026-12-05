package com.usuario.proplab.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Un solo sitio para todos los ajustes: avisos, compartir con el ordenador, límite y clave. */
@Composable
fun DialogoAjustes(vm: AppVM, onCerrar: () -> Unit) {
    val a = vm.ajustes
    var tarde by remember { mutableStateOf(a.avisoTarde) }
    var directo by remember { mutableStateOf(a.avisoDirecto) }
    var manana by remember { mutableStateOf(a.avisoManana) }
    var lim by remember { mutableStateOf(num(a.limiteMensual)) }
    var racha by remember { mutableStateOf(a.avisoRacha.toString()) }
    var semana by remember { mutableStateOf(num(a.avisoSemana)) }
    var clave by remember { mutableStateOf(a.oddsKey) }
    var wifiIp by remember { mutableStateOf(a.wifiIp) }
    var wifiCod by remember { mutableStateOf(a.wifiCodigo) }
    var nubeUrl by remember { mutableStateOf(a.nubeUrl) }
    var plKey by remember { mutableStateOf(a.proplineKey) }
    var dinoKey by remember { mutableStateOf(a.dinoKey) }
    var nubeClave by remember { mutableStateOf(a.nubeClave) }
    var cuentaUsuario by remember { mutableStateOf(a.amigoCuenta == "usuario") }
    var pct by remember { mutableStateOf(num(a.amigoPct)) }
    val elegir = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> if (uri != null) vm.vincular(uri) }

    AlertDialog(onDismissRequest = onCerrar, containerColor = CAJA, title = { Text("Ajustes") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Seccion("🔔 Avisos")
                Interruptor("Mis apuestas en directo", "Solo tus partidos. Si pierdes, deja de vigilar esa apuesta", directo) { directo = it }
                Interruptor("Resultado por la mañana", "Ganada o perdida, tuya y de Amigo", manana) { manana = it }

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("🔑 Cuotas gratis de reserva")
                Sub("Primero se usa PropLine (1.000 al día, se recargan a la 01:00); si falla, The Odds API (500 al mes) " +
                    "y luego dino.markets (1.000 al mes).")
                OutlinedTextField(plKey, { plKey = it }, Modifier.fillMaxWidth(), singleLine = true,
                    label = { Text("Clave de PropLine", fontSize = 12.sp) },
                    visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation())
                OutlinedTextField(dinoKey, { dinoKey = it }, Modifier.fillMaxWidth(), singleLine = true,
                    label = { Text("Clave de dino.markets", fontSize = 12.sp) },
                    visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation())

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("☁️ Nube (sin que el ordenador esté encendido)")
                Sub(if (a.nubeUrl.isNotBlank()) "Activada: apuestas y pagos se guardan en tu buzón de Google y el ordenador los recoge al abrir la web."
                    else "Se activa en la web del ordenador (barra lateral → «Sincronizar por la nube»). Después, sincroniza una vez " +
                        "por wifi y se copia sola aquí, o pega la dirección y la clave.")
                Campo(nubeUrl, "Dirección (https://script.google.com/…/exec)", KeyboardType.Uri) { nubeUrl = it }
                Campo(nubeClave, "Clave", KeyboardType.Text) { nubeClave = it }
                OutlinedButton(onClick = { vm.guardarNube(nubeUrl, nubeClave); vm.sincronizarNubeAhora() },
                    enabled = nubeUrl.isNotBlank() && nubeClave.isNotBlank()) { Text("Sincronizar ahora") }

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("📶 Sincronizar por wifi con el ordenador")
                Sub("Con el ordenador encendido, la web abierta y los dos en la misma wifi. La dirección y el código salen " +
                    "en la barra lateral de la web. Pasa apuestas y pagos con Amigo en los dos sentidos.")
                Campo(wifiIp, "Dirección del ordenador (p. ej. 192.168.1.20)") { wifiIp = it }
                Campo(wifiCod, "Código de 6 cifras", KeyboardType.Number) { wifiCod = it }
                OutlinedButton(onClick = { vm.guardarWifi(wifiIp, wifiCod); vm.sincronizarWifiAhora() },
                    enabled = wifiIp.isNotBlank() && wifiCod.isNotBlank()) { Text("Sincronizar ahora") }

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("💻 Compartir apuestas con el ordenador (OneDrive)")
                if (a.syncUri.isBlank()) Sub("Vincular → tu carpeta de nube → nba → datos → apuestas_sync.json")
                else Sub("Vinculado ✓ · se sincroniza solo", VERDE)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { elegir.launch(arrayOf("*/*")) }) { Text(if (a.syncUri.isBlank()) "Vincular" else "Cambiar") }
                    if (a.syncUri.isNotBlank()) OutlinedButton(onClick = { vm.sincronizarAhora() }) { Text("Sincronizar ya") }
                }

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("💶 Límite y rachas (Usuario)")
                Campo(lim, "Límite mensual € (0 = sin límite)") { lim = it }
                Campo(racha, "Avisar tras X perdidas seguidas (0 = nunca)", KeyboardType.Number) { racha = it }
                Campo(semana, "Avisar si pierdo más de X € en 7 días") { semana = it }

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("🧾 Gasto real de las últimas descargas")
                Sub("La clave es la misma que la del ordenador: lo que gaste el ordenador también baja tu contador.")
                val gastos = remember { vm.datos.gastos().takeLast(8).reversed() }
                if (gastos.isEmpty()) Sub("Todavía no hay descargas desde el móvil.")
                gastos.forEach { g ->
                    val t = runCatching { java.time.Instant.parse(g.fecha).atZone(MADRID) }.getOrNull()
                    Sub("${t?.let { "%02d/%02d %02d:%02d".format(it.dayOfMonth, it.monthValue, it.hour, it.minute) } ?: ""} · " +
                        "${g.partidos} partidos × ${g.mercados} = ${g.coste} consultas" +
                        if (g.saltados > 0) " (${g.saltados} saltados)" else "", TEXTO)
                }

                HorizontalDivider(color = BORDE, modifier = Modifier.padding(vertical = 6.dp))
                Seccion("🔑 Clave de The Odds API")
                OutlinedTextField(clave, { clave = it }, Modifier.fillMaxWidth(), singleLine = true,
                    placeholder = { Text("Vacía = la que viene con la app") })
            }
        },
        confirmButton = {
            Button(onClick = {
                vm.guardarNotificaciones(tarde, directo, manana)
                vm.guardarWifi(wifiIp, wifiCod)
                if (nubeUrl != a.nubeUrl || nubeClave != a.nubeClave) vm.guardarNube(nubeUrl, nubeClave)
                if (plKey != a.proplineKey || dinoKey != a.dinoKey) vm.guardarReservas(plKey, dinoKey)
                vm.guardarAvisos(lim.replace(",", ".").toDoubleOrNull() ?: 0.0, racha.toIntOrNull() ?: 0,
                    semana.replace(",", ".").toDoubleOrNull() ?: 0.0)
                if (clave != a.oddsKey) vm.guardarClave(clave)
                onCerrar()
            }) { Text("Guardar") }
        },
        dismissButton = { TextButton(onClick = onCerrar) { Text("Cancelar") } })
}

@Composable
private fun Seccion(t: String) {
    Spacer(Modifier.height(4.dp))
    Text(t, color = TEXTO, fontWeight = FontWeight.Bold, fontSize = 15.sp)
}

@Composable
private fun Interruptor(titulo: String, sub: String, valor: Boolean, cambiar: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(titulo, color = TEXTO, fontSize = 14.sp)
            Sub(sub)
        }
        Switch(valor, cambiar, colors = SwitchDefaults.colors(checkedThumbColor = FONDO, checkedTrackColor = VERDE))
    }
}

@Composable
private fun Campo(v: String, etiqueta: String, tipo: KeyboardType = KeyboardType.Decimal, cambiar: (String) -> Unit) {
    OutlinedTextField(v, cambiar, Modifier.fillMaxWidth(), singleLine = true, label = { Text(etiqueta, fontSize = 12.sp) },
        keyboardOptions = KeyboardOptions(keyboardType = tipo))
}
