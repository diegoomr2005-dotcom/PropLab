package com.usuario.proplab

import android.content.Context
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

/** Todo lo que la app sabe hacer con los datos: descargar, calcular, seguir y resolver apuestas. */
const val AJUSTE = "✍️ Resultado del día"

class Datos(private val context: Context) {
    val al = Almacen.de(context)

    private fun clave(): String = al.ajustes.oddsKey.ifBlank { BuildConfig.ODDS_KEY }

    // ------------------------------------------------------------------ primera vez: importar datos del ordenador
    fun importarSiHaceFalta() {
        if (al.archivo("importado").exists()) return
        try {
            val txt = context.assets.open("apuestas.json").bufferedReader().readText()
            if (al.apuestas.isEmpty()) al.archivo("apuestas").writeText(txt)
        } catch (_: Exception) { }
        try {
            val txt = context.assets.open("propuestas.json").bufferedReader().readText()
            if (!al.archivo("propuestas").exists()) al.archivo("propuestas").writeText(txt)
        } catch (_: Exception) { }
        try {
            val txt = context.assets.open("ajustes.json").bufferedReader().readText()
            val a = al.json.decodeFromString(Ajustes.serializer(), txt)
            al.ajustes = al.ajustes.copy(limiteMensual = a.limiteMensual, avisoRacha = a.avisoRacha, avisoSemana = a.avisoSemana)
        } catch (_: Exception) { }
        al.archivo("importado").writeText("ok")
    }

    // ------------------------------------------------------------------ estadísticas
    /** Descarga las estadísticas y resuelve las apuestas; devuelve los cambios (para avisar). */
    suspend fun actualizarEstadisticas(): List<String> {
        val pj = Red.partidosJugadores(TEMPORADA)
        val pe = Red.partidosEquipos()
        val abrevPorNombre = pe.associate { it.nombreEquipo to it.equipo }
        val eq = Red.equipos(abrevPorNombre)
        val jug = Red.jugadores()
        al.guardar("pj", pj); al.guardar("pe", pe); al.guardar("equipos", eq); al.guardar("jugadores", jug)
        if (!al.ajustes.historicoDescargado) {
            for (t in TEMPORADAS_ANTERIORES) al.guardar("hist_$t", Red.partidosJugadores(t))
            al.ajustes = al.ajustes.copy(historicoDescargado = true)
        }
        al.ajustes = al.ajustes.copy(ultimaTemporada = Instant.now().toString())
        return resolverApuestas()
    }

    private var cachePj: Pair<Long, List<PartidoJugador>>? = null
    private var cachePorJugador: Map<Long, List<PartidoJugador>> = emptyMap()

    fun pj(): List<PartidoJugador> {
        val m = al.fecha("pj")
        cachePj?.let { if (it.first == m) return it.second }
        val v = al.leer<List<PartidoJugador>>("pj", emptyList())
        cachePj = m to v
        cachePorJugador = v.groupBy { it.playerId }
        return v
    }
    private fun historico(): Map<Long, List<PartidoJugador>> =
        TEMPORADAS_ANTERIORES.flatMap { al.leer<List<PartidoJugador>>("hist_$it", emptyList()) }.groupBy { it.playerId }

    fun hayEstadisticas() = al.archivo("pj").exists()

    // ------------------------------------------------------------------ consultas
    suspend fun refrescarConsultas() {
        val k = clave(); if (k.isBlank()) return
        Red.consultasRestantes(k)?.let { al.ajustes = al.ajustes.copy(consultasQuedan = it.quedan, consultasUsadas = it.usadas) }
    }

    // ------------------------------------------------------------------ cuotas de jugadores
    /** Descarga y devuelve cuántas cuotas se guardaron. */
    suspend fun descargarProps(horas: Long, mercados: List<String>, solo: Set<String>? = null): Int {
        val k = clave()
        require(k.isNotBlank()) { "Falta la clave de The Odds API (Ajustes)" }
        val nombres = mercados.map { MERCADOS[it] ?: it }
        val saltar = recientes(nombres)
        // orden: The Odds API mientras le queden consultas para esto -> PropLine (1.000/día) -> dino.markets (1.000/mes)
        val eventos = Red.eventosProximos(k, horas).filter { (solo == null || it.id in solo) && it.id !in saltar }
        val coste = eventos.size * mercados.size
        val quedan = try { Red.consultasRestantes(k)?.quedan } catch (_: Exception) { null } ?: (al.ajustes.consultasQuedan ?: 0)
        val equipos = eventos.map { it.local to it.visitante }.toSet()
        // orden: PropLine (1.000/día) -> The Odds API si le quedan para esto -> dino.markets (1.000/mes)
        var d: Red.Descarga? = null
        var fuente = "The Odds API"
        val a = al.ajustes
        suspend fun probar(nombre: String, clave: String): Boolean {
            if (clave.isBlank()) return false
            return try {
                val (r, q) = if (nombre == "PropLine") Red.cuotasPropline(clave.trim(), horas, mercados, equipos)
                             else Red.cuotasDino(clave.trim(), horas, mercados, equipos)
                if (nombre == "PropLine") q.toIntOrNull()?.let {
                    al.ajustes = al.ajustes.copy(proplineQuedan = it, proplineDia = java.time.LocalDate.now(java.time.ZoneOffset.UTC).toString())
                }
                if (r.cuotas.isNotEmpty()) { d = r; fuente = nombre; true } else false
            } catch (_: Throwable) { false }
        }
        if (!probar("PropLine", a.proplineKey) && quedan < coste && !probar("dino.markets", a.dinoKey))
            throw RuntimeException("PropLine no respondió y The Odds API solo tiene $quedan (harían falta $coste). " +
                "Revisa la clave de PropLine en ⚙️ o elige menos partidos o estadísticas.")
        val dd = d ?: Red.cuotasJugadores(k, horas, mercados, saltar, solo)
        val nuevas = dd.cuotas
        dd.consultas?.let { al.ajustes = al.ajustes.copy(consultasQuedan = it.quedan, consultasUsadas = it.usadas) }
        al.guardar("gasto", (gastos() + Gasto(Instant.now().toString(), dd.partidos, saltar.size, mercados.size, dd.coste, fuente)).takeLast(30))
        val ahora = Instant.now()
        val ya = nuevas.map { it.eventoId to it.mercado }.toSet()
        val ya2 = nuevas.map { clavePartido(it) to it.mercado }.toSet()
        val viejas = al.leer<List<CuotaProp>>("props", emptyList()).filter {
            Instant.parse(it.inicioUtc).isAfter(ahora) && (it.eventoId to it.mercado) !in ya && (clavePartido(it) to it.mercado) !in ya2
        }
        val todas = viejas + nuevas
        al.guardar("props", todas)
        // ganador de cada partido (PropLine, 1 petición más) para «🏆 Ganadores»; si falla, se queda lo último
        if (a.proplineKey.isNotBlank()) try { bajarGanadores() } catch (_: Throwable) {}
        // lesionados de hoy (ESPN, gratis) para el aviso 🚑 de bajas de compañeros; si falla, se queda lo último
        try { al.guardar("lesionados", Red.lesionados()); cache = null } catch (_: Throwable) {}
        // historial corto (para el movimiento de líneas): últimas 3 descargas
        if (nuevas.isNotEmpty()) {
            val marca = nuevas[0].descargado
            val sug = analizar(nuevas)
            val prev = al.leer<List<PropuestaGuardada>>("propuestas", emptyList())
            al.guardar("propuestas", prev + sug.map {
                PropuestaGuardada(marca, it.eventoId, it.fechaUs, it.jugador, it.playerId, it.mercado, it.lado,
                    it.linea, it.cuota, it.nota)
            })
        }
        cache = null
        return nuevas.size
    }

    suspend fun bajarGanadores() {
        val (lista, q) = Red.ganadoresPropline(al.ajustes.proplineKey.trim())
        q.toIntOrNull()?.let {
            al.ajustes = al.ajustes.copy(proplineQuedan = it, proplineDia = java.time.LocalDate.now(java.time.ZoneOffset.UTC).toString())
        }
        if (lista.isNotEmpty()) al.guardar("ganadores_nba", lista)
    }

    fun ganadoresNba(): List<com.usuario.proplab.ui.GanadorNba> =
        try { al.leer("ganadores_nba", emptyList()) } catch (_: Exception) { emptyList() }

    /** Partidos con TODAS esas estadísticas ya descargadas hace menos de 1 hora (no se vuelven a pagar). */
    fun recientes(nombres: List<String>): Set<String> {
        val limite = Instant.now().minusSeconds(3600)
        val props = al.leer<List<CuotaProp>>("props", emptyList())
        return props.groupBy { it.eventoId }.filter { (_, l) ->
            nombres.all { m -> l.any { it.mercado == m && runCatching {
                java.time.LocalDateTime.parse(it.descargado.replace(" ", "T")).toInstant(java.time.ZoneOffset.UTC).isAfter(limite)
            }.getOrDefault(false) } }
        }.keys
    }

    fun gastos(): List<Gasto> = al.leer("gasto", emptyList())

    // ------------------------------------------------------------------ resumen semanal
    data class Semana(val lunes: LocalDate, val netoUsuario: Double, val ganadas: Int, val perdidas: Int,
                      val mejor: Apuesta?, val peor: Apuesta?, val muyOk: Int, val muyN: Int, val netoAmigo: Double)

    fun semana(lunes: LocalDate): Semana {
        val domingo = lunes.plusDays(6)
        fun dentro(f: String) = runCatching { LocalDate.parse(f) }.getOrNull()?.let { !it.isBefore(lunes) && !it.isAfter(domingo) } == true
        val ap = visibles().filter { dentro(it.fecha) }
        val pagos = movimientos.filter { dentro(it.fecha) }.sumOf { it.importe }
        val mias = ap.filterNot { it.esAmigo }
        val cerradas = mias.filter { it.estado == "ganada" || it.estado == "perdida" }
        val muy = seguimiento().filter { it.p.nota == "MUY BUENA" && dentro(it.p.fechaUs) && it.resultado in listOf("acierto", "fallo") }
        return Semana(lunes, mias.sumOf { it.resultado } + pagos, cerradas.count { it.estado == "ganada" },
            cerradas.count { it.estado == "perdida" }, cerradas.maxByOrNull { it.resultado }?.takeIf { it.resultado > 0 },
            cerradas.minByOrNull { it.resultado }?.takeIf { it.resultado < 0 }, muy.count { it.resultado == "acierto" }, muy.size,
            ap.filter { it.esAmigo }.sumOf { it.resultado } - pagos)
    }

    fun textoSemana(s: Semana): String = buildString {
        append("👤 Usuario: ${dinero(s.netoUsuario)} · ${s.ganadas} ganadas / ${s.perdidas} perdidas")
        s.mejor?.let { append("\n🏆 Mejor: ${it.descripcion.take(35)} (${dinero(it.resultado)})") }
        s.peor?.let { append("\n💥 Peor: ${it.descripcion.take(35)} (${dinero(it.resultado)})") }
        if (s.muyN > 0) append("\n🧪 Muy buenas: ${s.muyOk} de ${s.muyN}")
        if (s.netoAmigo != 0.0) append("\n👥 Amigo: ${dinero(s.netoAmigo)}")
    }

    /** Parte de lesiones: se vuelve a descargar como mucho cada 30 minutos. */
    suspend fun lesiones(): Map<String, Lesion> {
        val viejo = System.currentTimeMillis() - al.fecha("lesiones") > 30 * 60 * 1000
        if (viejo) try { al.guardar("lesiones", Red.lesiones()) } catch (_: Exception) { }
        return al.leer("lesiones", emptyMap())
    }

    /** Cuánto costaría descargar ahora: (partidos que se pagarían, partidos que se saltan). No gasta. */
    /** El mismo partido tiene un código distinto en cada fuente: se reconoce por equipos y fecha de EE. UU. */
    fun clavePartido(c: CuotaProp) = "${c.local.split(" ").last()}|${c.visitante.split(" ").last()}|${runCatching { Motor.fechaUs(c.inicioUtc) }.getOrDefault(c.inicioUtc.take(10))}"

    /** De cada partido y estadística, solo las cuotas de la descarga más reciente (aunque vengan de otra fuente). */
    fun sinRepetir(props: List<CuotaProp>): List<CuotaProp> {
        val ultima = props.groupBy { clavePartido(it) to it.mercado }.mapValues { (_, l) -> l.maxOf { it.descargado } }
        return props.filter { it.descargado == ultima[clavePartido(it) to it.mercado] }
    }

    /** Peticiones de PropLine que quedan hoy (si no se ha usado hoy, 1.000). */
    fun proplineQuedan(): Int {
        val a = al.ajustes
        val hoy = java.time.LocalDate.now(java.time.ZoneOffset.UTC).toString()
        return if (a.proplineDia == hoy) a.proplineQuedan ?: 1000 else 1000
    }

    /** Claves de The Odds API (y de las otras fuentes) -> nombre corto del motor. */
    val MERCADOS = mapOf("player_points" to "PTS", "player_rebounds" to "REB", "player_assists" to "AST",
        "player_points_rebounds" to "PTS+REB", "player_points_assists" to "PTS+AST", "player_rebounds_assists" to "REB+AST",
        "player_points_rebounds_assists" to "PRA")

    /** Un partido próximo y qué estadísticas suyas ya están descargadas hace menos de 1 hora (esas no se pagan). */
    data class PartidoProx(val id: String, val local: String, val visitante: String, val inicio: String, val alDia: Set<String>)

    suspend fun partidosProximos(horas: Long): List<PartidoProx> {
        val k = clave(); if (k.isBlank()) return emptyList()
        val ev = Red.eventosProximos(k, horas)
        val frescos = MERCADOS.values.associateWith { recientes(listOf(it)) }
        return ev.map { e -> PartidoProx(e.id, e.local, e.visitante, e.inicio, frescos.filterValues { e.id in it }.keys) }
    }

    // ------------------------------------------------------------------ análisis (con caché en memoria)
    private var cache: Pair<Long, List<Propuesta>>? = null

    fun propuestas(): List<Propuesta> {
        val marca = al.fecha("props") + al.fecha("pj") + al.fecha("regla")
        cache?.let { if (it.first == marca) return it.second }
        val props = sinRepetir(al.leer<List<CuotaProp>>("props", emptyList()))
        val r = analizar(props)
        cache = marca to r
        return r
    }

    private fun analizar(props: List<CuotaProp>) = Motor.analizar(
        props, al.leer("jugadores", emptyList()), pj(), al.leer("pe", emptyList()), al.leer("equipos", emptyList()),
        historico(), aprendido(), pistas(), al.leer<List<String>>("lesionados", emptyList()).toSet())

    /** Lo que el ordenador aprende cada mañana (llega por la nube o por wifi). */
    fun aprendido(): Map<String, Pair<String, Double>> = try {
        val r = al.leer<kotlinx.serialization.json.JsonObject?>("regla", null)
        val g = r?.get("grupos") as? kotlinx.serialization.json.JsonObject
        g?.mapValues { (_, v) ->
            val o = v as kotlinx.serialization.json.JsonObject
            ((o["efecto"] as kotlinx.serialization.json.JsonPrimitive).content) to
                ((o["acierto"] as kotlinx.serialization.json.JsonPrimitive).content.toDouble())
        } ?: emptyMap()
    } catch (_: Exception) { emptyMap() }

    /** Pistas que el ordenador ha activado con datos (regla → pistas con estado «activa»). */
    fun pistas(): Set<String> = try {
        val r = al.leer<kotlinx.serialization.json.JsonObject?>("regla", null)
        val p = r?.get("pistas") as? kotlinx.serialization.json.JsonObject
        p?.filterValues { v ->
            ((v as kotlinx.serialization.json.JsonObject)["estado"] as? kotlinx.serialization.json.JsonPrimitive)?.content == "activa"
        }?.keys ?: emptySet()
    } catch (_: Exception) { emptySet() }

    /** Hoja de aciertos (NBA, tenis y ganadores) que calcula el ordenador cada mañana (nba/aciertos.py). */
    fun aciertos(): com.usuario.proplab.ui.HojaAciertos? =
        try { al.leer<com.usuario.proplab.ui.HojaAciertos?>("aciertos", null) } catch (_: Exception) { null }

    private fun guardarRegla(o: kotlinx.serialization.json.JsonObject) {
        (o["aciertos"] as? kotlinx.serialization.json.JsonObject)?.takeIf { it.isNotEmpty() }?.let { al.guardar("aciertos", it) }
        (o["regla"] as? kotlinx.serialization.json.JsonObject)?.takeIf { it.isNotEmpty() }?.let {
            if (it != al.leer<kotlinx.serialization.json.JsonObject?>("regla", null)) { al.guardar("regla", it); cache = null }
        }
    }

    fun partidosDe(playerId: Long): List<PartidoJugador> { pj(); return cachePorJugador[playerId] ?: emptyList() }

    // ------------------------------------------------------------------ seguimiento
    data class Evaluada(val p: PropuestaGuardada, val real: Double?, val resultado: String) {
        val ganancia get() = when (resultado) { "acierto" -> p.cuota - 1; "fallo" -> -1.0; else -> 0.0 }
    }

    fun seguimiento(): List<Evaluada> {
        val todas = al.leer<List<PropuestaGuardada>>("propuestas", emptyList())
        val ultimas = todas.sortedBy { it.guardado }.associateBy { Triple(it.eventoId, it.jugador, it.mercado) }.values
        val partidos = pj()
        val jugado = partidos.associateBy { it.playerId to it.fecha }
        val ultimoDia = partidos.maxOfOrNull { it.fecha } ?: ""
        return ultimas.map { p ->
            val j = jugado[p.playerId to p.fechaUs]
            if (j == null) Evaluada(p, null, if (p.fechaUs <= ultimoDia) "no jugó" else "pendiente")
            else {
                val v = j.valor(p.mercado)
                val r = when {
                    v == p.linea -> "nula"
                    (v > p.linea) == (p.lado == "Mas") -> "acierto"
                    else -> "fallo"
                }
                Evaluada(p, v, r)
            }
        }
    }

    // ------------------------------------------------------------------ apuestas
    fun copiarAmigo() {
        val ap = al.apuestas.filterNot { it.borrado }
        var cambio = false
        val nuevas = ap.map { a ->
            if (a.esAmigo && a.selecciones.isEmpty()) {
                val origen = ap.lastOrNull { !it.esAmigo && it.fecha == a.fecha && it.selecciones.isNotEmpty() }
                if (origen != null) { cambio = true; a.copy(selecciones = origen.selecciones, notas = a.notas.ifBlank { origen.notas },
                    modificado = System.currentTimeMillis()) } else a
            } else a
        }
        if (cambio) {
            val porUid = nuevas.associateBy { it.uidReal }
            al.apuestas = al.apuestas.map { porUid[it.uidReal] ?: it }
        }
    }

    /** Resuelve solas las pendientes con selecciones: si falla una, perdida; si aciertan todas, ganada. */
    fun resolverApuestas(): List<String> {
        copiarAmigo()
        val partidos = pj()
        if (partidos.isEmpty()) return emptyList()
        val jugado = partidos.associateBy { it.playerId to it.fecha }
        val ultimoDia = partidos.maxOf { it.fecha }
        val cambios = mutableListOf<String>()
        val nuevas = al.apuestas.map { a ->
            if (a.borrado || a.estado != "pendiente" || a.selecciones.isEmpty()) return@map a
            var perdida = false; var pendientes = 0; val revisar = mutableListOf<String>()
            for (s in a.selecciones) {
                val j = jugado[s.playerId to s.fechaUs]
                if (j == null) { if (s.fechaUs <= ultimoDia) revisar += "${s.jugador} no jugó" else pendientes++; continue }
                val v = j.valor(s.mercado)
                if (v == s.linea) revisar += "${s.jugador} hizo justo ${v.toInt()}"
                else if ((v > s.linea) != (s.lado == "Mas")) perdida = true
            }
            when {
                perdida -> {
                    cambios += "${if (a.esAmigo) "👥 Amigo" else "👤 Usuario"}: ❌ perdida, ${dinero(-a.importe)}"
                    a.copy(estado = "perdida", modificado = System.currentTimeMillis())
                }
                revisar.isNotEmpty() -> {
                    val nota = "⚠ Revisar: " + revisar.joinToString(", ")
                    if (nota in a.notas) a else a.copy(notas = listOf(a.notas, nota).filter { it.isNotBlank() }.joinToString(" | "),
                        modificado = System.currentTimeMillis())
                }
                pendientes == 0 -> {
                    cambios += "${if (a.esAmigo) "👥 Amigo" else "👤 Usuario"}: ✅ ganada, ${dinero(a.importe * (a.cuota - 1))}"
                    a.copy(estado = "ganada", modificado = System.currentTimeMillis())
                }
                else -> a
            }
        }
        al.apuestas = nuevas
        return cambios
    }

    fun quien(a: Apuesta) = if (a.esAmigo) "Amigo" else "Usuario"

    fun anadirApuesta(descripcion: String, importe: Double, cuota: Double, selecciones: List<Seleccion>, notas: String = "",
                      fecha: LocalDate = LocalDate.now()) {
        val ap = al.apuestas
        val id = (ap.maxOfOrNull { it.id } ?: 0) + 1
        al.apuestas = ap + Apuesta(id, fecha.toString(), descripcion, importe, cuota, "pendiente", notas, selecciones,
            uid = java.util.UUID.randomUUID().toString(), modificado = System.currentTimeMillis())
        copiarAmigo()
    }

    fun cambiarEstado(id: Int, estado: String) {
        al.apuestas = al.apuestas.map { if (it.id == id) it.copy(estado = estado, modificado = System.currentTimeMillis()) else it }
    }

    /** Editar o finalizar cualquier apuesta (también de otros días). */
    fun editarApuesta(id: Int, fecha: String, descripcion: String, importe: Double, cuota: Double, estado: String,
                      parteUsuario: Double = 0.0) {
        al.apuestas = al.apuestas.map {
            if (it.id == id) it.copy(fecha = fecha, descripcion = descripcion, importe = importe, cuota = cuota,
                estado = estado, parteUsuario = if (estado == "ganada") parteUsuario else 0.0,
                modificado = System.currentTimeMillis()) else it
        }
    }

    // ------------------------------------------------------------------ cuentas con Amigo
    var movimientos: List<Movimiento>
        get() = al.leer("movimientos_amigo", emptyList())
        set(v) = al.guardar("movimientos_amigo", v)

    /** Cómo cambia el dinero de Amigo que tienes tú con una de sus apuestas (la juegas tú con su dinero). */
    fun movimientoApuesta(a: Apuesta): Double = -a.importe + when (a.estado) {
        "ganada" -> a.importe * a.cuota - a.parteUsuario
        "nula" -> a.importe
        "ajuste" -> a.parteUsuario
        else -> 0.0
    }

    /** Dinero de Amigo que tienes: lo que te dio − sus apuestas + sus premios (menos tu parte) − lo que le devolviste. */
    fun saldoAmigo(): Double = visibles().filter { it.esAmigo }.sumOf { movimientoApuesta(it) } + movimientos.sumOf { it.importe }

    /** Ganancia o pérdida de un día puesta a mano (se suma a las apuestas de ese día). 0 = quitarla. */
    fun ponerResultadoDia(fecha: String, amigo: Boolean, valor: Double, nota: String) {
        val ahora = System.currentTimeMillis()
        val previo = visibles().firstOrNull { it.estado == "ajuste" && it.fecha == fecha && it.esAmigo == amigo }
        al.apuestas = when {
            previo != null && valor == 0.0 ->
                al.apuestas.map { if (it.id == previo.id) it.copy(borrado = true, modificado = ahora) else it }
            previo != null ->
                al.apuestas.map { if (it.id == previo.id) it.copy(parteUsuario = valor, notas = nota, modificado = ahora) else it }
            valor != 0.0 -> {
                val id = (al.apuestas.maxOfOrNull { it.id } ?: 0) + 1
                al.apuestas + Apuesta(id, fecha, if (amigo) "Amigo · $AJUSTE" else AJUSTE, 0.0, 1.0, "ajuste", nota,
                    uid = java.util.UUID.randomUUID().toString(), modificado = ahora, parteUsuario = valor)
            }
            else -> al.apuestas
        }
    }

    fun borrarApuesta(id: Int) {
        al.apuestas = al.apuestas.map { if (it.id == id) it.copy(borrado = true, modificado = System.currentTimeMillis()) else it }
    }

    fun visibles() = al.apuestas.filterNot { it.borrado }

    /** Apuestas que todavía hay que vigilar en directo: pendientes y con jugadores guardados. */
    fun vigiladas() = visibles().filter { it.estado == "pendiente" && it.selecciones.isNotEmpty() }

    /** Equipos de esas apuestas: el directo solo mira sus partidos. */
    fun equiposVigilados() = vigiladas().flatMap { a -> a.selecciones.map { it.equipo } }.filter { it.isNotBlank() }.toSet()

    data class Suceso(val titulo: String, val texto: String, val clave: String, val deAmigo: Boolean)

    /**
     * Mira el directo y:
     *  - si una selección falla, la apuesta queda PERDIDA en el momento y se deja de vigilar;
     *  - si todas se cumplen, queda GANADA;
     *  - avisa (una vez) de cada selección que se cumple.
     * Devuelve los sucesos nuevos y si queda algún partido tuyo en juego.
     */
    fun vigilar(vivo: Red.Directo): Pair<List<Suceso>, Boolean> {
        val vistos = al.leer<Map<String, String>>("avisados", emptyMap()).toMutableMap()
        val sucesos = mutableListOf<Suceso>()
        val cierres = mutableMapOf<String, String>()
        var hayJuego = false
        for (a in vigiladas()) {
            val estados = a.selecciones.map { it to estadoSel(it, vivo) }
            val fallo = estados.firstOrNull { it.second.tipo == "ko" }
            val quien = if (a.esAmigo) "👥 Amigo" else "👤 Usuario"
            if (fallo != null) {
                cierres[a.uidReal] = "perdida"
                sucesos += Suceso("❌ Apuesta perdida", "$quien: ${fallo.first.jugador} falló " +
                    "(${if (fallo.first.lado == "Mas") "Más" else "Menos"} ${fallo.first.linea} ${fallo.first.mercado}). Deja de vigilarse.",
                    "${a.uidReal}|fin", a.esAmigo)
                continue
            }
            val nulas = estados.filter { it.second.tipo == "nula" }
            if (nulas.isNotEmpty() && estados.all { it.second.tipo in listOf("ok", "nula") }) {
                // las demás cumplidas pero alguien no jugó: la cuota cambia, hay que finalizarla a mano
                val clave = "${a.uidReal}|nula"
                if (vistos[clave] != "1") {
                    vistos[clave] = "1"
                    sucesos += Suceso("🚫 ${nulas.joinToString { it.first.jugador }} no jugó",
                        "$quien: las demás selecciones se cumplieron. Pulsa «Finalizar» y pon la cuota final que te dé tu casa.",
                        clave, a.esAmigo)
                }
                continue
            }
            if (estados.all { it.second.tipo == "ok" }) {
                cierres[a.uidReal] = "ganada"
                sucesos += Suceso("✅ ¡Apuesta ganada!", "$quien: ${dinero(a.importe * (a.cuota - 1))}", "${a.uidReal}|fin", a.esAmigo)
                continue
            }
            for ((s, e) in estados) {
                if (e.tipo == "juego") hayJuego = true
                val clave = "${a.uidReal}|${s.playerId}|${s.mercado}"
                if (e.tipo == "ok" && vistos[clave] != "ok") {
                    vistos[clave] = "ok"
                    sucesos += Suceso("✅ ${s.jugador} cumplió", "${if (s.lado == "Mas") "Más" else "Menos"} ${s.linea} ${s.mercado} · " +
                        "${estados.count { it.second.tipo == "ok" }} de ${estados.size} cumplidas", clave, a.esAmigo)
                }
            }
        }
        if (cierres.isNotEmpty()) {
            val ahora = System.currentTimeMillis()
            al.apuestas = al.apuestas.map { a -> cierres[a.uidReal]?.let { a.copy(estado = it, modificado = ahora) } ?: a }
        }
        al.guardar("avisados", vistos)
        return sucesos to hayJuego
    }

    private fun dinero(x: Double): String {
        val s = String.format(java.util.Locale("es", "ES"), "%,.2f", kotlin.math.abs(x))
        return (if (x > 0) "+" else if (x < 0) "−" else "") + "$s €"
    }

    /** Junta apuestas de otro sitio con las del móvil por su uid; gana el cambio más reciente. Devuelve cuántas cambiaron. */
    fun fusionar(remotas: List<Apuesta>): Int {
        val porUid = LinkedHashMap<String, Apuesta>()
        al.apuestas.forEach { porUid[it.uidReal] = it.copy(uid = it.uidReal) }
        var llegadas = 0
        for (r in remotas) {
            val u = r.uidReal
            val actual = porUid[u]
            if (actual == null) { porUid[u] = r.copy(uid = u, id = 0); llegadas++ }
            else if (r.modificado > actual.modificado) { porUid[u] = r.copy(uid = u, id = actual.id); llegadas++ }
        }
        var siguiente = (porUid.values.maxOfOrNull { it.id } ?: 0) + 1
        al.apuestas = porUid.values.map { if (it.id == 0) it.copy(id = siguiente++) else it }.sortedWith(compareBy({ it.fecha }, { it.id }))
        return llegadas
    }

    /** Datos del ordenador metidos en el APK (apuestas y dinero de Amigo): se juntan una vez por versión. */
    fun importarDelOrdenador(): Int {
        val version = try { context.assets.open("datos_version.txt").bufferedReader().readText().trim() } catch (_: Exception) { return 0 }
        if (al.leer("datos_version", "") == version) return 0
        var n = 0
        try {
            val txt = context.assets.open("apuestas.json").bufferedReader().readText()
            n = fusionar(al.json.decodeFromString(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()), txt))
        } catch (_: Exception) { }
        try {
            val txt = context.assets.open("movimientos.json").bufferedReader().readText()
            val nuevos = al.json.decodeFromString(kotlinx.serialization.builtins.ListSerializer(Movimiento.serializer()), txt)
            movimientos = nuevos   // los pagos con Amigo se llevan en el ordenador: se copian tal cual
        } catch (_: Exception) { }
        al.guardar("datos_version", version)
        return n
    }

    // ------------------------------------------------------------------ sincronizar por la nube (Google)
    private fun cuerpoSync(): String = kotlinx.serialization.json.buildJsonObject {
        put("apuestas", al.json.encodeToJsonElement(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()),
            al.apuestas.map { it.copy(uid = it.uidReal) }))
        put("pagos", al.json.encodeToJsonElement(kotlinx.serialization.builtins.ListSerializer(Movimiento.serializer()), movimientos))
        al.leer<kotlinx.serialization.json.JsonObject?>("regla", null)?.let { put("regla", it) }
        al.leer<kotlinx.serialization.json.JsonObject?>("aciertos", null)?.let { put("aciertos", it) }
    }.toString()

    private fun clavePago(m: Movimiento) = "${m.fecha}|${m.concepto}|${"%.2f".format(java.util.Locale.US, m.importe)}"

    /** Baja lo que hay en la nube, lo junta con lo del móvil y vuelve a subir el resultado.
     *  Funciona aunque el ordenador esté apagado. Devuelve cuántas cosas llegaron, o null si no está configurada. */
    @Synchronized
    fun sincronizarNube(): Int? {
        val a = al.ajustes
        if (!a.nubeUrl.trim().startsWith("https://script.google.com/") || a.nubeClave.isBlank()) return null
        val url = a.nubeUrl.trim() + "?clave=" + java.net.URLEncoder.encode(a.nubeClave.trim(), "UTF-8")
        val cliente = Red.cliente.newBuilder().connectTimeout(10, java.util.concurrent.TimeUnit.SECONDS)
            .readTimeout(30, java.util.concurrent.TimeUnit.SECONDS).followRedirects(true).build()
        val txt = cliente.newCall(okhttp3.Request.Builder().url(url).build()).execute().use { r ->
            if (!r.isSuccessful) throw RuntimeException("La nube respondió ${r.code}")
            r.body!!.string()
        }
        val o = try { al.json.parseToJsonElement(txt) as kotlinx.serialization.json.JsonObject }
                catch (_: Exception) { throw RuntimeException("La dirección de la nube no es la de la aplicación web") }
        if (o["error"] != null) throw RuntimeException("La nube no acepta la clave: cópiala de la web del ordenador")
        guardarRegla(o)
        val vacio = kotlinx.serialization.json.JsonArray(emptyList())
        val n = fusionar(al.json.decodeFromJsonElement(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()), o["apuestas"] ?: vacio))
        val remotos = al.json.decodeFromJsonElement(kotlinx.serialization.builtins.ListSerializer(Movimiento.serializer()), o["pagos"] ?: vacio)
        val tengo = movimientos.map { clavePago(it) }.toSet()
        val nuevos = remotos.filter { clavePago(it) !in tengo }
        if (nuevos.isNotEmpty()) movimientos = movimientos + nuevos
        val pet = okhttp3.Request.Builder().url(url)
            .post(okhttp3.RequestBody.create("application/json; charset=utf-8".toMediaTypeOrNull(), cuerpoSync())).build()
        cliente.newCall(pet).execute().use { r -> if (!r.isSuccessful) throw RuntimeException("La nube respondió ${r.code}") }
        return n + nuevos.size
    }

    // ------------------------------------------------------------------ sincronizar con el ordenador por wifi
    /** Manda al ordenador (misma wifi) las apuestas y pagos del móvil y recibe los suyos ya juntados.
     *  Devuelve cuántas cosas llegaron del ordenador, o null si no está configurado. */
    fun sincronizarWifi(): Int? {
        val a = al.ajustes
        if (a.wifiIp.isBlank() || a.wifiCodigo.isBlank()) return null
        val cuerpo = kotlinx.serialization.json.buildJsonObject {
            put("apuestas", al.json.encodeToJsonElement(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()),
                al.apuestas.map { it.copy(uid = it.uidReal) }))
            put("pagos", al.json.encodeToJsonElement(kotlinx.serialization.builtins.ListSerializer(Movimiento.serializer()), movimientos))
        }.toString()
        val cliente = Red.cliente.newBuilder().connectTimeout(4, java.util.concurrent.TimeUnit.SECONDS)
            .readTimeout(20, java.util.concurrent.TimeUnit.SECONDS).build()
        val pet = okhttp3.Request.Builder()
            .url("http://${a.wifiIp.trim()}:8765/sync?codigo=${a.wifiCodigo.trim()}")
            .post(okhttp3.RequestBody.create("application/json; charset=utf-8".toMediaTypeOrNull(), cuerpo)).build()
        val txt = cliente.newCall(pet).execute().use { r ->
            if (r.code == 403) throw RuntimeException("Código incorrecto: míralo en la web del ordenador")
            if (!r.isSuccessful) throw RuntimeException("El ordenador respondió ${r.code}")
            r.body!!.string()
        }
        val o = al.json.parseToJsonElement(txt) as kotlinx.serialization.json.JsonObject
        val ap = al.json.decodeFromJsonElement(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()), o["apuestas"]!!)
        val pagos = al.json.decodeFromJsonElement(kotlinx.serialization.builtins.ListSerializer(Movimiento.serializer()), o["pagos"]!!)
        (o["nube"] as? kotlinx.serialization.json.JsonObject)?.let { nb ->
            val u = (nb["url"] as? kotlinx.serialization.json.JsonPrimitive)?.content.orEmpty()
            val c = (nb["clave"] as? kotlinx.serialization.json.JsonPrimitive)?.content.orEmpty()
            if (u.isNotBlank() && c.isNotBlank() && (u != al.ajustes.nubeUrl || c != al.ajustes.nubeClave))
                al.ajustes = al.ajustes.copy(nubeUrl = u, nubeClave = c)
        }
        guardarRegla(o)
        val n = fusionar(ap)
        val nuevosPagos = pagos.count { it !in movimientos }
        movimientos = pagos
        return n + nuevosPagos
    }

    // ------------------------------------------------------------------ sincronizar con el ordenador (OneDrive)
    /** Junta las apuestas del móvil con el archivo compartido; gana el cambio más reciente.
     *  Devuelve cuántas llegaron o cambiaron desde el ordenador (o null si no hay archivo vinculado). */
    fun sincronizar(): Int? {
        val uriTxt = al.ajustes.syncUri
        if (uriTxt.isBlank()) return null
        val uri = android.net.Uri.parse(uriTxt)
        val cr = context.contentResolver
        val remotas: List<Apuesta> = try {
            cr.openInputStream(uri)?.bufferedReader()?.use { it.readText() }
                ?.takeIf { it.isNotBlank() }?.let { al.json.decodeFromString(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()), it) }
                ?: emptyList()
        } catch (e: Exception) { throw RuntimeException("No se pudo leer el archivo de OneDrive: ${e.message}") }
        val llegadas = fusionar(remotas)
        val todas = al.apuestas
        try {
            cr.openOutputStream(uri, "wt")?.bufferedWriter()?.use {
                it.write(al.json.encodeToString(kotlinx.serialization.builtins.ListSerializer(Apuesta.serializer()), todas))
            }
        } catch (e: Exception) { throw RuntimeException("No se pudo escribir en OneDrive: ${e.message}") }
        return llegadas
    }

    companion object {
        val FMT_UTC: DateTimeFormatter = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneOffset.UTC)
    }
}
