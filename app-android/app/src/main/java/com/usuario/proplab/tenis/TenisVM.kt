package com.usuario.proplab.tenis

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.usuario.proplab.Almacen
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

@Serializable
data class DescargaTenis(val fecha: String = "", val lineas: List<LineaT> = emptyList())

/** Estado de la pestaña 🎾 Tenis: la última descarga se guarda en el móvil (tenis.json). */
class TenisVM(app: Application) : AndroidViewModel(app) {
    private val al = Almacen.de(app)
    var descarga by mutableStateOf(al.leer("tenis", DescargaTenis())); private set
    var ocupado by mutableStateOf<String?>(null); private set
    var mensaje by mutableStateOf<String?>(null)

    init { runCatching { TenisLab.cargar(app) } }  // ajustes pequeños: hacen falta para agrupar por competición

    fun quedanPropline(): Int {
        val a = al.ajustes
        return if (a.proplineDia == LocalDate.now(ZoneOffset.UTC).toString()) a.proplineQuedan ?: 1000 else 1000
    }

    fun hayClave() = al.ajustes.proplineKey.isNotBlank()

    fun bajar(challenger: Boolean) {
        val clave = al.ajustes.proplineKey.trim()
        if (clave.isBlank()) { mensaje = "Pon la clave de PropLine en ⚙️ (pestaña Prop Lab)"; return }
        ocupado = "Bajando cuotas de tenis…"
        viewModelScope.launch(Dispatchers.IO) {
            try {
                TenisLab.cargar(getApplication())
                val giras = setOf("ATP", "WTA") + if (challenger) setOf("Challenger") else emptySet()
                val (cuotas, quedan) = TenisLab.descargar(clave, giras)
                quedan.toIntOrNull()?.let {
                    al.ajustes = al.ajustes.copy(proplineQuedan = it, proplineDia = LocalDate.now(ZoneOffset.UTC).toString())
                }
                withContext(Dispatchers.Main) { ocupado = "Calculando ${cuotas.map { it.id }.distinct().size} partidos…" }
                val lineas = withContext(Dispatchers.Default) { TenisLab.analizar(cuotas) }
                val d = DescargaTenis(Instant.now().toString(), lineas)
                al.guardar("tenis", d)
                withContext(Dispatchers.Main) {
                    descarga = d
                    mensaje = if (lineas.isEmpty()) "No hay partidos de tenis en las próximas 36 h"
                        else "🎾 ${lineas.map { it.clave }.distinct().size} partidos · quedan $quedan peticiones hoy"
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) { mensaje = "No se pudieron bajar las cuotas: ${e.message}" }
            } finally {
                withContext(Dispatchers.Main) { ocupado = null }
            }
        }
    }
}
