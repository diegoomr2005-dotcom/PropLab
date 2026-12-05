package com.usuario.proplab

import java.time.Instant
import java.time.ZoneId

/** Estado en directo de una selección (lo usan la pantalla y los avisos). */
data class EstadoVivo(val tipo: String, val texto: String, val valor: Double?, val holgado: Boolean = false)
// tipo: espera / pasado / juego / ok / ko

fun estadoSel(s: Seleccion, d: Red.Directo?): EstadoVivo {
    val hora = if (s.inicioUtc.isNotBlank())
        Instant.parse(s.inicioUtc).atZone(ZoneId.of("Europe/Madrid")).let { "%02d:%02d".format(it.hour, it.minute) } else ""
    if (d == null || s.fechaUs > d.fecha) return EstadoVivo("espera", "⏳ Empieza ${if (hora.isNotBlank()) "a las $hora" else "más tarde"}", null)
    if (s.fechaUs < d.fecha) return EstadoVivo("pasado", "Terminado: se resuelve con las estadísticas", null)
    val p = d.partidos[s.equipo] ?: return EstadoVivo("espera", "No encuentro su partido", null)
    if (p.estado == 1) return EstadoVivo("espera", "⏳ Empieza a las $hora", null)
    val j = d.jugadores[s.playerId] ?: emptyMap()
    val v = componentes(s.mercado).sumOf { j[it] ?: 0 }.toDouble()
    val fin = p.estado == 3
    // no jugó (inactivo o sin minutos al acabar): la selección se anula y la cuota final cambia
    if (fin && (j.isEmpty() || j["JUGADO"] == 0)) return EstadoVivo("nula", "🚫 No jugó: selección anulada", null)
    val reloj = if (fin) "Final" else p.texto
    fun n(x: Double) = if (x % 1.0 == 0.0) x.toInt().toString() else "%.1f".format(x)
    return if (s.lado == "Mas") when {
        v > s.linea -> EstadoVivo("ok", "✅ Cumplida · $reloj", v)
        fin -> EstadoVivo("ko", "❌ Se quedó en ${n(v)}", v)
        else -> EstadoVivo("juego", "🔴 $reloj · le faltan ${n(s.linea - v + 0.5)}", v)
    } else when {
        v > s.linea -> EstadoVivo("ko", "❌ Pasó la línea · $reloj", v)
        fin -> EstadoVivo("ok", "✅ Cumplida · Final", v)
        else -> EstadoVivo("juego", "🔴 $reloj · margen ${n(s.linea - v)}", v, holgado = s.linea - v >= 3)
    }
}
