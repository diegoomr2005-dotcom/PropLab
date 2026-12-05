package com.usuario.proplab.ui

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.usuario.proplab.Apuesta
import com.usuario.proplab.Datos
import com.usuario.proplab.Propuesta
import com.usuario.proplab.Red
import com.usuario.proplab.Seleccion
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class AppVM(app: Application) : AndroidViewModel(app) {
    val datos = Datos(app)

    var propuestas by mutableStateOf<List<Propuesta>>(emptyList()); private set
    var apuestas by mutableStateOf<List<Apuesta>>(emptyList()); private set
    var seguimiento by mutableStateOf<List<Datos.Evaluada>>(emptyList()); private set
    var aciertos by mutableStateOf<HojaAciertos?>(null); private set
    var ganadoresNba by mutableStateOf<List<GanadorNba>>(emptyList()); private set
    var ocupado by mutableStateOf<String?>(null); private set
    var mensaje by mutableStateOf<String?>(null)
    var directo by mutableStateOf<Red.Directo?>(null); private set

    var lesiones by mutableStateOf<Map<String, com.usuario.proplab.Lesion>>(emptyMap()); private set
    fun lesionDe(p: Propuesta) = lesiones[com.usuario.proplab.Motor.norm(p.jugador)]

    /** Propuestas marcadas para «Mi apuesta» y líneas propias (la de tu casa) por tarjeta. */
    val marcadas = mutableStateListOf<String>()
    val lineasPropias = mutableStateMapOf<String, Double>()

    var ajustes by mutableStateOf(datos.al.ajustes); private set
    private suspend fun recargarAjustes() = withContext(Dispatchers.Main) { ajustes = datos.al.ajustes }

    init {
        viewModelScope.launch(Dispatchers.IO) {
            datos.importarSiHaceFalta()
            val n = datos.importarDelOrdenador()
            recargar()
            if (n > 0) withContext(Dispatchers.Main) { mensaje = "💻 $n apuesta(s) traídas del ordenador" }
            // si las estadísticas tienen más de 12 horas (o no hay), se descargan solas al abrir la app
            val ultima = runCatching { java.time.Instant.parse(datos.al.ajustes.ultimaTemporada) }.getOrNull()
            if (!datos.hayEstadisticas() || ultima == null ||
                java.time.Duration.between(ultima, java.time.Instant.now()).toHours() >= 12) {
                withContext(Dispatchers.Main) { actualizarEstadisticas() }
            }
            try { datos.refrescarConsultas() } catch (_: Exception) { }
            recargarAjustes()
        }
    }


    private suspend fun recargar() {
        val llegadas = try { datos.sincronizar() } catch (e: Exception) {
            withContext(Dispatchers.Main) { mensaje = e.message }; null }
        // por wifi con el ordenador (si está configurado y en casa); si no responde, sin avisar
        val porWifi = try { datos.sincronizarWifi() } catch (_: Exception) { null }
        // por la nube (no hace falta que el ordenador esté encendido)
        val porNube = try { datos.sincronizarNube() } catch (_: Exception) { null }
        val cambios = datos.resolverApuestas()
        try { if (cambios.isNotEmpty()) datos.sincronizar() } catch (_: Exception) { }
        val p = datos.propuestas()
        val a = datos.visibles()
        val s = datos.seguimiento()
        val aci = datos.aciertos()
        val gan = datos.ganadoresNba()
        val les = try { datos.lesiones() } catch (_: Exception) { emptyMap() }
        val saldo = datos.saldoAmigo()
        val movs = datos.movimientos
        withContext(Dispatchers.Main) {
            propuestas = p; apuestas = a; seguimiento = s; aciertos = aci; ganadoresNba = gan; ajustes = datos.al.ajustes; lesiones = les
            saldoAmigo = saldo; movimientos = movs
            if (cambios.isNotEmpty()) mensaje = cambios.joinToString("\n")
            else if ((llegadas ?: 0) + (porWifi ?: 0) + (porNube ?: 0) > 0)
                mensaje = "💻 ${(llegadas ?: 0) + (porWifi ?: 0) + (porNube ?: 0)} cambio(s) llegados del ordenador"
        }
    }

    private fun tarea(texto: String, bloque: suspend () -> String?) {
        if (ocupado != null) return
        ocupado = texto
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { bloque() } catch (e: OutOfMemoryError) { "No se pudo: demasiados datos para el móvil" }
                    catch (e: Exception) { "No se pudo: ${e.message}" }
            recargar()
            withContext(Dispatchers.Main) { ocupado = null; if (r != null) mensaje = r }
        }
    }

    fun actualizarEstadisticas() = tarea("Descargando estadísticas de la NBA…") {
        datos.actualizarEstadisticas(); "Estadísticas al día"
    }

    /** 1 consulta por partido y estadística elegidos (los que ya están al día no se pagan). */
    fun descargarJugadores(mercados: List<String>, partidos: Set<String>) = tarea("Descargando cuotas de jugadores…") {
        val n = datos.descargarProps(24, mercados, partidos)
        val g = datos.gastos().lastOrNull()
        "$n cuotas descargadas" + (if (g?.fuente != null && g.fuente != "The Odds API") " con ${g.fuente} (gratis)"
            else " · gasto real: ${g?.coste ?: "?"} consultas") +
            if ((g?.saltados ?: 0) > 0) " (${g!!.saltados} partidos ya estaban al día)" else ""
    }

    /** Partidos que se pagarían / que se saltan, para enseñar el gasto exacto antes de descargar (no gasta). */
    var proximos by mutableStateOf<List<com.usuario.proplab.Datos.PartidoProx>?>(null); private set
    fun calcularPresupuesto() {
        proximos = null
        viewModelScope.launch(Dispatchers.IO) {
            val l = try { datos.partidosProximos(24) } catch (_: Exception) { emptyList() }
            withContext(Dispatchers.Main) { proximos = l }
        }
    }
    var gastos by mutableStateOf<List<com.usuario.proplab.Gasto>>(emptyList()); private set
    fun cargarGastos() { gastos = datos.gastos() }

    fun editarApuesta(id: Int, fecha: String, desc: String, importe: Double, cuota: Double, estado: String, parte: Double = 0.0) =
        tarea("Guardando…") { datos.editarApuesta(id, fecha, desc, importe, cuota, estado, parte); empujar(); "Apuesta guardada" }

    var saldoAmigo by mutableStateOf(0.0); private set
    var movimientos by mutableStateOf<List<com.usuario.proplab.Movimiento>>(emptyList()); private set

    fun anadirMovimiento(importe: Double, concepto: String) = tarea("Guardando…") {
        datos.movimientos = datos.movimientos + com.usuario.proplab.Movimiento(java.time.LocalDate.now().toString(), concepto, importe)
        empujar()
        "Pago apuntado"
    }

    fun guardarAmigo(cuenta: String, pct: Double) {
        datos.al.ajustes = datos.al.ajustes.copy(amigoCuenta = cuenta, amigoPct = pct)
        ajustes = datos.al.ajustes
        saldoAmigo = datos.saldoAmigo()
    }

    /** Directo: solo los partidos de tus apuestas pendientes; al perder una apuesta deja de vigilarla. */
    fun refrescarDirecto() {
        viewModelScope.launch(Dispatchers.IO) {
            val equipos = datos.equiposVigilados()
            if (equipos.isEmpty()) return@launch
            val d = try { Red.directo(equipos) } catch (_: Exception) { null } ?: return@launch
            val (sucesos, _) = datos.vigilar(d)
            if (sucesos.any { it.clave.endsWith("|fin") }) { try { datos.sincronizar() } catch (_: Exception) { } }
            if (sucesos.isNotEmpty()) recargar()
            withContext(Dispatchers.Main) {
                directo = d
                sucesos.filterNot { it.deAmigo }.takeIf { it.isNotEmpty() }?.let { l -> mensaje = l.joinToString("\n") { "${it.titulo} · ${it.texto}" } }
            }
        }
    }

    fun guardarNotificaciones(tarde: Boolean, directo: Boolean, manana: Boolean) {
        datos.al.ajustes = datos.al.ajustes.copy(avisoTarde = tarde, avisoDirecto = directo, avisoManana = manana)
        ajustes = datos.al.ajustes
    }

    fun guardarClave(k: String) {
        datos.al.ajustes = datos.al.ajustes.copy(oddsKey = k.trim())
        ajustes = datos.al.ajustes
        viewModelScope.launch(Dispatchers.IO) {
            try { datos.refrescarConsultas() } catch (_: Exception) { }
            recargarAjustes()
        }
    }

    fun guardarAvisos(limite: Double, racha: Int, semana: Double) {
        datos.al.ajustes = datos.al.ajustes.copy(limiteMensual = limite, avisoRacha = racha, avisoSemana = semana)
        ajustes = datos.al.ajustes
    }

    fun alternar(p: Propuesta) {
        if (p.clave in marcadas) marcadas.remove(p.clave) else marcadas.add(p.clave)
    }

    fun lineaDe(p: Propuesta) = lineasPropias[p.clave] ?: p.linea

    fun apuntar(importe: Double, cuota: Double, amigo: Boolean) {
        val sel = propuestas.filter { it.clave in marcadas }
        val selecciones = sel.map {
            Seleccion(it.playerId, it.jugador, it.fechaUs, it.equipo, it.rival, it.inicioUtc, it.mercado, it.lado, lineaDe(it))
        }
        val texto = selecciones.joinToString(" | ") {
            "${it.jugador} ${if (it.lado == "Mas") "Más" else "Menos"} ${num(it.linea)} ${it.mercado}"
        }
        val desc = (if (amigo) "Amigo · " else "") + if (sel.size == 1) "Simple: $texto" else "Combinada de ${sel.size} props"
        tarea("Guardando…") {
            datos.anadirApuesta(desc, importe, cuota, selecciones, texto)
            empujar()
            withContext(Dispatchers.Main) { marcadas.clear() }
            "Apuesta guardada como pendiente"
        }
    }

    fun anadirMano(desc: String, importe: Double, cuota: Double, amigo: Boolean) = tarea("Guardando…") {
        val d = if (amigo && !desc.trim().lowercase().startsWith("amigo")) "Amigo · $desc" else desc
        datos.anadirApuesta(d, importe, cuota, emptyList()); empujar(); "Apuesta guardada"
    }

    /** Vincula el archivo apuestas_sync.json de OneDrive para compartir las apuestas con el ordenador. */
    fun vincular(uri: android.net.Uri) {
        val ctx = getApplication<Application>()
        try {
            ctx.contentResolver.takePersistableUriPermission(uri,
                android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION or android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
        } catch (_: Exception) { }
        datos.al.ajustes = datos.al.ajustes.copy(syncUri = uri.toString())
        ajustes = datos.al.ajustes
        tarea("Sincronizando con el ordenador…") { val n = datos.sincronizar(); "Vinculado con el ordenador ✓ (${n ?: 0} cambios)" }
    }

    fun sincronizarAhora() = tarea("Sincronizando con el ordenador…") {
        val n = datos.sincronizar()
        if (n == null) "Primero vincula el archivo de OneDrive" else "Sincronizado ✓ ($n cambios del ordenador)"
    }

    fun cambiarEstado(id: Int, estado: String) = tarea("Guardando…") { datos.cambiarEstado(id, estado); empujar(); null }
    fun borrar(id: Int) = tarea("Borrando…") { datos.borrarApuesta(id); empujar(); "Apuesta borrada" }

    /** Manda al ordenador los cambios hechos en el móvil. */
    private fun empujar() {
        try { datos.sincronizar() } catch (_: Exception) { }
        try { datos.sincronizarWifi() } catch (_: Exception) { }
        try { datos.sincronizarNube() } catch (_: Exception) { }
    }

    fun guardarReservas(propline: String, dino: String) {
        datos.al.ajustes = datos.al.ajustes.copy(proplineKey = propline.trim(), dinoKey = dino.trim())
        ajustes = datos.al.ajustes
    }

    fun guardarNube(url: String, clave: String) {
        datos.al.ajustes = datos.al.ajustes.copy(nubeUrl = url.trim(), nubeClave = clave.trim())
        ajustes = datos.al.ajustes
    }

    fun sincronizarNubeAhora() = tarea("Sincronizando con la nube…") {
        val n = datos.sincronizarNube() ?: return@tarea "Pon la dirección y la clave de la nube"
        "Nube al día ✓ ($n cambios llegados)"
    }

    fun ponerResultadoDia(fecha: String, amigo: Boolean, valor: Double, nota: String) = tarea("Guardando…") {
        datos.ponerResultadoDia(fecha, amigo, valor, nota); empujar()
        if (valor == 0.0) "Resultado del día quitado" else "Resultado del día guardado"
    }

    fun guardarWifi(ip: String, codigo: String) {
        datos.al.ajustes = datos.al.ajustes.copy(wifiIp = ip.trim(), wifiCodigo = codigo.trim())
        ajustes = datos.al.ajustes
    }

    fun sincronizarWifiAhora() = tarea("Sincronizando con el ordenador por wifi…") {
        val n = datos.sincronizarWifi() ?: return@tarea "Pon la dirección y el código del ordenador"
        "Sincronizado con el ordenador ✓ ($n cambios llegados)"
    }
}
