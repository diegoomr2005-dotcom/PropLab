package com.usuario.proplab

import kotlinx.serialization.Serializable

/** Un partido de un jugador (temporada actual o anteriores). */
@Serializable
data class PartidoJugador(
    val playerId: Long, val nombre: String, val equipo: String, val fecha: String, val matchup: String,
    val wl: String = "", val min: Double = 0.0, val pts: Int = 0, val reb: Int = 0, val ast: Int = 0,
    val fg3m: Int = 0, val stl: Int = 0, val blk: Int = 0,
) {
    fun valor(mercado: String): Double = componentes(mercado).sumOf {
        when (it) { "PTS" -> pts; "REB" -> reb; "AST" -> ast; "FG3M" -> fg3m; "STL" -> stl; "BLK" -> blk; else -> 0 }
    }.toDouble()
}

/** Un partido de un equipo (para saber si jugó ayer y si el jugador se perdió partidos). */
@Serializable
data class PartidoEquipo(val equipo: String, val nombreEquipo: String, val fecha: String)

/** Lo que permite cada equipo por partido y su ritmo. */
@Serializable
data class Equipo(
    val id: Long, val abrev: String, val nombre: String, val ritmo: Double,
    val oppPts: Double, val oppReb: Double, val oppAst: Double, val oppFg3m: Double, val oppStl: Double, val oppBlk: Double,
) {
    fun permite(mercado: String) = componentes(mercado).sumOf {
        when (it) { "PTS" -> oppPts; "REB" -> oppReb; "AST" -> oppAst; "FG3M" -> oppFg3m; "STL" -> oppStl; "BLK" -> oppBlk; else -> 0.0 }
    }
}

@Serializable
data class Jugador(val id: Long, val nombre: String, val equipo: String, val posicion: String = "")

/** Una cuota de jugador de una casa. */
@Serializable
data class CuotaProp(
    val descargado: String, val eventoId: String, val inicioUtc: String, val local: String, val visitante: String,
    val casa: String, val mercado: String, val jugador: String, val lado: String, val linea: Double, val cuota: Double,
)

/** Una tarjeta del Prop Lab. */
@Serializable
data class Propuesta(
    val eventoId: String, val inicioUtc: String, val fechaUs: String, val jugador: String, val jugadorCasa: String,
    val playerId: Long, val posicion: String, val equipo: String, val rival: String, val rivalNombre: String,
    val esLocal: Boolean, val mercado: String, val lado: String, val linea: Double, val cuota: Double, val casa: String,
    val casaRef: String? = null, val justa: Double? = null, val aciertos10: Int, val n10: Int, val aciertos15: Int,
    val n15: Int, val media15: Double, val barras: List<Boolean>, val rangoRival: Int? = null, val ritmo: Double,
    val proy: Double, val margen: Double, val chkValor: Boolean, val chkRival: Boolean, val chkRitmo: Boolean,
    val chkProy: Boolean, val chkMargen: Boolean, val chkH2h: Boolean, val chkSede: Boolean, val chkB2b: Boolean,
    val b2b: Boolean, val b2bRival: Boolean, val sedeN: Int, val sedeOk: Int, val h2hN: Int, val h2hOk: Int,
    val h2hMedia: Double? = null, val aviso: String = "", val nota: String,
    /** Lo aprendido de los resultados: esta combinación estadística × lado acierta más que la media. */
    val chkHist: Boolean = false,
    /** Puntos de la nota (2·valor + 2·margen grande + margen + sede + proyección − b2b). */
    val puntos: Int = 0,
) {
    val clave get() = "$eventoId|$jugador|$mercado"
}

/** Propuesta guardada para el seguimiento. */
@Serializable
data class PropuestaGuardada(
    val guardado: String, val eventoId: String, val fechaUs: String, val jugador: String, val playerId: Long,
    val mercado: String, val lado: String, val linea: Double, val cuota: Double, val nota: String,
)

@Serializable
data class Seleccion(
    val playerId: Long, val jugador: String, val fechaUs: String, val equipo: String = "", val rival: String = "",
    val inicioUtc: String = "", val mercado: String, val lado: String, val linea: Double,
)

@Serializable
data class Apuesta(
    val id: Int, val fecha: String, val descripcion: String, val importe: Double, val cuota: Double,
    val estado: String = "pendiente", val notas: String = "", val selecciones: List<Seleccion> = emptyList(),
    val uid: String = "", val modificado: Long = 0, val borrado: Boolean = false,
    /** En las apuestas de Amigo ganadas: lo que te quedas tú del premio. */
    val parteUsuario: Double = 0.0,
) {
    /** Identificador para sincronizar: las antiguas usan uno fijo, igual que en el ordenador. */
    val uidReal: String
        get() = uid.ifBlank {
            "legacy|$fecha|${String.format(java.util.Locale.US, "%.2f", importe)}|" +
                "${String.format(java.util.Locale.US, "%.2f", cuota)}|$descripcion"
        }

    val esAmigo get() = descripcion.trim().lowercase().startsWith("amigo")
    val resultado: Double
        get() = when (estado) {
            "ganada" -> importe * (cuota - 1) - parteUsuario   // en las de Amigo, menos lo que te quedas tú
            "perdida" -> -importe
            "extra" -> parteUsuario   // tu parte de un premio de Amigo (cuenta como ganancia tuya)
            "ajuste" -> parteUsuario  // ganancia o pérdida del día puesta a mano (con signo)
            else -> 0.0
        }
}

@Serializable
data class Ajustes(
    val oddsKey: String = "", val limiteMensual: Double = 0.0, val avisoRacha: Int = 3, val avisoSemana: Double = 20.0,
    val ultimaTemporada: String = "", val consultasQuedan: Int? = null, val consultasUsadas: Int? = null,
    val historicoDescargado: Boolean = false, val syncUri: String = "",
    val avisoTarde: Boolean = true, val avisoDirecto: Boolean = true, val avisoManana: Boolean = true,
    /** Cómo se hacen las apuestas de Amigo: "amigo" = en su cuenta, "usuario" = en la de Usuario. */
    val amigoCuenta: String = "amigo", val amigoPct: Double = 0.0,
    /** Sincronización por wifi con el ordenador: su IP en casa y el código que enseña la web. */
    val wifiIp: String = "", val wifiCodigo: String = "",
    /** Sincronización por la nube (buzón en Google): no hace falta que el ordenador esté encendido. */
    val nubeUrl: String = "", val nubeClave: String = "",
    /** Fuentes gratis de reserva cuando se acaban las consultas de The Odds API. */
    val proplineKey: String = "", val dinoKey: String = "",
    /** Peticiones de PropLine que quedan hoy y el día (UTC) en que se apuntó: se recargan a medianoche UTC. */
    val proplineQuedan: Int? = null, val proplineDia: String = "",
)

/** Parte de lesiones de un jugador: estado = fuera / muy dudoso / dudoso / probable. */
@Serializable
data class Lesion(val estado: String, val texto: String)

/** Lo que costó de verdad una descarga de cuotas (según la cabecera x-requests-last de The Odds API). */
@Serializable
data class Gasto(val fecha: String, val partidos: Int, val saltados: Int, val mercados: Int, val coste: Int,
                 val fuente: String = "The Odds API")

/** Pago entre Usuario y Amigo: importe > 0 = Amigo pagó a Usuario; < 0 = Usuario pagó a Amigo. */
@Serializable
data class Movimiento(val fecha: String, val concepto: String, val importe: Double)

fun componentes(mercado: String): List<String> = when (mercado) {
    "PRA" -> listOf("PTS", "REB", "AST")
    "PTS+AST" -> listOf("PTS", "AST")
    "PTS+REB" -> listOf("PTS", "REB")
    "REB+AST" -> listOf("REB", "AST")
    else -> listOf(mercado)
}

val NOMBRE_STAT = mapOf("PTS" to "puntos", "REB" to "rebotes", "AST" to "asistencias", "FG3M" to "triples",
    "STL" to "robos", "BLK" to "tapones")
