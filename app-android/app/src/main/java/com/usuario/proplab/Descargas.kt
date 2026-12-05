package com.usuario.proplab

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.concurrent.TimeUnit

const val TEMPORADA = "2026-27"
val TEMPORADAS_ANTERIORES = listOf("2024-25", "2025-26")

/** Descargas: estadísticas de la NBA (stats.nba.com), marcador en directo (cdn.nba.com) y cuotas (The Odds API). */
object Red {
    val cliente: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).build()
    private val json = Json { ignoreUnknownKeys = true }

    private fun get(url: String, cabeceras: Map<String, String> = emptyMap()): Pair<String, okhttp3.Headers> {
        val b = Request.Builder().url(url)
        cabeceras.forEach { (k, v) -> b.header(k, v) }
        cliente.newCall(b.build()).execute().use { r ->
            if (!r.isSuccessful) throw RuntimeException("HTTP ${r.code} en ${url.substringBefore('?')}")
            return r.body!!.string() to r.headers
        }
    }

    /** Jugadores «Out» (o sancionados) hoy según ESPN, con el nombre normalizado. Gratis: no gasta consultas. */
    fun lesionados(): List<String> {
        val (txt, _) = get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries",
            mapOf("User-Agent" to "Mozilla/5.0"))
        val raiz = json.parseToJsonElement(txt).jsonObject
        return (raiz["injuries"]?.jsonArray ?: return emptyList()).flatMap { t ->
            (t.jsonObject["injuries"]?.jsonArray ?: emptyList()).mapNotNull { i ->
                val o = i.jsonObject
                val st = o["status"]?.jsonPrimitive?.content
                if (st == "Out" || st == "Suspension")
                    o["athlete"]?.jsonObject?.get("displayName")?.jsonPrimitive?.content?.let { Motor.norm(it) } else null
            }
        }.distinct()
    }

    // ------------------------------------------------------------------ stats.nba.com
    // stats.nba.com deja colgadas las peticiones sin estas cabeceras (sobre todo Sec-Fetch-Dest y Cache-Control)
    private val CAB_NBA = mapOf(
        "User-Agent" to "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
        "Accept" to "application/json, text/plain, */*",
        "Accept-Language" to "en-US,en;q=0.5",
        "Referer" to "https://www.nba.com/",
        "Pragma" to "no-cache",
        "Cache-Control" to "no-cache",
        "Sec-Ch-Ua" to "\"Not:A-Brand\";v=\"99\", \"Google Chrome\";v=\"145\", \"Chromium\";v=\"145\"",
        "Sec-Ch-Ua-Mobile" to "?0",
        "Sec-Fetch-Dest" to "empty",
    )

    /** Devuelve la primera tabla (resultSets[0]) como lista de mapas columna -> valor. */
    private suspend fun nbaStats(endpoint: String, params: Map<String, String>): List<Map<String, JsonElement>> =
        withContext(Dispatchers.IO) {
            val url = "https://stats.nba.com/stats/$endpoint".toHttpUrl().newBuilder().apply {
                params.forEach { (k, v) -> addQueryParameter(k, v) }
            }.build().toString()
            var ultimo: Exception? = null
            repeat(2) { intento ->
                try {
                    val (txt, _) = get(url, CAB_NBA)
                    val raiz = json.parseToJsonElement(txt).jsonObject
                    val rs = (raiz["resultSets"] ?: raiz["resultSet"])!!
                    val tabla = (if (rs is JsonArray) rs[0] else rs).jsonObject
                    val cab = tabla["headers"]!!.jsonArray.map { it.jsonPrimitive.content }
                    return@withContext tabla["rowSet"]!!.jsonArray.map { fila ->
                        cab.zip(fila.jsonArray).toMap()
                    }
                } catch (e: Exception) {
                    ultimo = e
                    delay(3000L * (intento + 1))
                }
            }
            throw ultimo ?: RuntimeException("No se pudo descargar $endpoint")
        }

    private fun JsonElement?.s() = (this as? JsonPrimitive)?.contentOrNull ?: ""
    private fun JsonElement?.d() = (this as? JsonPrimitive)?.doubleOrNull ?: 0.0
    private fun JsonElement?.i() = d().toInt()
    private fun JsonElement?.l() = d().toLong()

    suspend fun partidosJugadores(temporada: String): List<PartidoJugador> =
        nbaStats("leaguegamelog", mapOf("Counter" to "0", "Direction" to "DESC", "LeagueID" to "00",
            "PlayerOrTeam" to "P", "Season" to temporada, "SeasonType" to "Regular Season", "Sorter" to "DATE"))
            .map {
                PartidoJugador(it["PLAYER_ID"].l(), it["PLAYER_NAME"].s(), it["TEAM_ABBREVIATION"].s(),
                    it["GAME_DATE"].s(), it["MATCHUP"].s(), it["WL"].s(), it["MIN"].d(), it["PTS"].i(),
                    it["REB"].i(), it["AST"].i(), it["FG3M"].i(), it["STL"].i(), it["BLK"].i())
            }

    suspend fun partidosEquipos(): List<PartidoEquipo> =
        nbaStats("leaguegamelog", mapOf("Counter" to "0", "Direction" to "DESC", "LeagueID" to "00",
            "PlayerOrTeam" to "T", "Season" to TEMPORADA, "SeasonType" to "Regular Season", "Sorter" to "DATE"))
            .map { PartidoEquipo(it["TEAM_ABBREVIATION"].s(), it["TEAM_NAME"].s(), it["GAME_DATE"].s()) }

    private fun paramsDash(medida: String) = mapOf(
        "MeasureType" to medida, "PerMode" to "PerGame", "Season" to TEMPORADA, "SeasonType" to "Regular Season",
        "LeagueID" to "00", "LastNGames" to "0", "Month" to "0", "OpponentTeamID" to "0", "PaceAdjust" to "N",
        "Period" to "0", "PlusMinus" to "N", "Rank" to "N", "TwoWay" to "0", "Conference" to "", "DateFrom" to "",
        "DateTo" to "", "Division" to "", "GameScope" to "", "GameSegment" to "", "Location" to "", "Outcome" to "",
        "PORound" to "0", "PlayerExperience" to "", "PlayerPosition" to "", "SeasonSegment" to "", "ShotClockRange" to "",
        "StarterBench" to "", "TeamID" to "0", "VsConference" to "", "VsDivision" to "", "GameSegment" to "",
    )

    suspend fun equipos(abrevPorNombre: Map<String, String>): List<Equipo> {
        val adv = nbaStats("leaguedashteamstats", paramsDash("Advanced")).associateBy { it["TEAM_ID"].l() }
        val opp = nbaStats("leaguedashteamstats", paramsDash("Opponent"))
        return opp.map {
            val id = it["TEAM_ID"].l()
            Equipo(id, abrevPorNombre[it["TEAM_NAME"].s()] ?: "?", it["TEAM_NAME"].s(), adv[id]?.get("PACE").d(),
                it["OPP_PTS"].d(), it["OPP_REB"].d(), it["OPP_AST"].d(), it["OPP_FG3M"].d(),
                it["OPP_STL"].d(), it["OPP_BLK"].d())
        }
    }

    suspend fun jugadores(): List<Jugador> {
        val pos = try {
            nbaStats("playerindex", mapOf("LeagueID" to "00", "Season" to TEMPORADA, "Historical" to "0", "Active" to "",
                "AllStar" to "", "College" to "", "Country" to "", "DraftPick" to "", "DraftRound" to "",
                "DraftYear" to "", "Height" to "", "TeamID" to "0", "Weight" to "", "Position" to ""))
                .associate { it["PERSON_ID"].l() to it["POSITION"].s() }
        } catch (e: Exception) { emptyMap() }
        val p = paramsDash("Base")
        return nbaStats("leaguedashplayerstats", p).map {
            val id = it["PLAYER_ID"].l()
            Jugador(id, it["PLAYER_NAME"].s(), it["TEAM_ABBREVIATION"].s(), pos[id] ?: "")
        }
    }

    // ------------------------------------------------------------------ marcador en directo (cdn.nba.com)
    data class Directo(val fecha: String, val partidos: Map<String, PartidoVivo>, val jugadores: Map<Long, Map<String, Int>>)
    data class PartidoVivo(val estado: Int, val texto: String, val rival: String, val inicioUtc: String)

    /** Marcador de hoy; solo baja las estadísticas de los partidos de los equipos de [interes] (tus apuestas). */
    // cdn.nba.com rechaza (403) las peticiones sin pinta de navegador: hacen falta User-Agent y Referer
    private val CAB_CDN = mapOf(
        "User-Agent" to "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:158.0) Gecko/20100101 Firefox/158.0",
        "Referer" to "https://www.nba.com/",
        "Accept" to "application/json, text/plain, */*",
        "Accept-Language" to "es-ES,es;q=0.9,en;q=0.8",
        "Cache-Control" to "max-age=0",
    )

    suspend fun directo(interes: Set<String>? = null): Directo = withContext(Dispatchers.IO) {
        val (txt, _) = get("https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json", CAB_CDN)
        val sb = json.parseToJsonElement(txt).jsonObject["scoreboard"]!!.jsonObject
        val partidos = mutableMapOf<String, PartidoVivo>()
        val jugadores = mutableMapOf<Long, Map<String, Int>>()
        for (g in sb["games"]!!.jsonArray) {
            val o = g.jsonObject
            val h = o["homeTeam"]!!.jsonObject["teamTricode"].s()
            val a = o["awayTeam"]!!.jsonObject["teamTricode"].s()
            val estado = o["gameStatus"].i()
            val texto = o["gameStatusText"].s().trim()
            val ini = o["gameTimeUTC"].s()
            partidos[h] = PartidoVivo(estado, texto, a, ini)
            partidos[a] = PartidoVivo(estado, texto, h, ini)
            if (estado >= 2 && (interes == null || h in interes || a in interes)) {
                try {
                    val (b, _) = get("https://cdn.nba.com/static/json/liveData/boxscore/boxscore_${o["gameId"].s()}.json", CAB_CDN)
                    val game = json.parseToJsonElement(b).jsonObject["game"]!!.jsonObject
                    for (lado in listOf("homeTeam", "awayTeam")) {
                        for (p in game[lado]!!.jsonObject["players"]!!.jsonArray) {
                            val po = p.jsonObject
                            val st = po["statistics"]!!.jsonObject
                            jugadores[po["personId"].l()] = mapOf(
                                "PTS" to st["points"].i(), "REB" to st["reboundsTotal"].i(), "AST" to st["assists"].i(),
                                "FG3M" to st["threePointersMade"].i(), "STL" to st["steals"].i(), "BLK" to st["blocks"].i(),
                                "JUGADO" to (if (po["played"].s() == "1" || po["oncourt"].s() == "1") 1 else 0))
                        }
                    }
                } catch (_: Exception) { }
            }
        }
        Directo(sb["gameDate"].s(), partidos, jugadores)
    }

    // ------------------------------------------------------------------ parte de lesiones (ESPN, gratis)
    suspend fun lesiones(): Map<String, Lesion> = withContext(Dispatchers.IO) {
        val (txt, _) = get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries",
            mapOf("User-Agent" to "Mozilla/5.0"))
        val salida = mutableMapOf<String, Lesion>()
        for (eq in json.parseToJsonElement(txt).jsonObject["injuries"]?.jsonArray ?: JsonArray(emptyList())) {
            for (i in eq.jsonObject["injuries"]?.jsonArray ?: JsonArray(emptyList())) {
                val o = i.jsonObject
                val nombre = o["athlete"]?.jsonObject?.get("displayName").s()
                if (nombre.isBlank()) continue
                val status = o["status"].s()
                val txtC = o["shortComment"].s()
                val c = txtC.lowercase()
                val estado = when {
                    status == "Out" || status == "Suspension" || " is out " in c || "ruled out" in c || "will not play" in c -> "fuera"
                    "doubtful" in c -> "muy dudoso"
                    "probable" in c -> "probable"
                    else -> "dudoso"
                }
                salida[Motor.norm(nombre)] = Lesion(estado, txtC)
            }
        }
        salida
    }

    // ------------------------------------------------------------------ The Odds API
    private const val ODDS = "https://api.the-odds-api.com/v4/sports/basketball_nba"
    private const val CASAS = "pinnacle,fanduel,draftkings,betmgm,betrivers,betonlineag,bovada,mybookieag,betfair_ex_eu,williamhill_us"
    private val NOMBRES = mapOf("player_points" to "PTS", "player_rebounds" to "REB", "player_assists" to "AST",
        "player_threes" to "FG3M", "player_points_rebounds_assists" to "PRA", "player_points_rebounds" to "PTS+REB",
        "player_points_assists" to "PTS+AST", "player_rebounds_assists" to "REB+AST")
    /** Nombres de casa como los espera el motor (Pinnacle/FanDuel/DraftKings son la referencia). */
    private val TITULOS = mapOf("pinnacle" to "Pinnacle", "fanduel" to "FanDuel", "draftkings" to "DraftKings")

    /** Cuota americana (-120, +150) a decimal; las decimales se quedan igual. */
    private fun decimal(p: Double) = if (kotlin.math.abs(p) >= 100) (if (p > 0) 1 + p / 100 else 1 + 100 / kotlin.math.abs(p)) else p

    /** Solo casas de apuestas normales (fuera apps de fantasy y mercados de predicción). */
    private val CASAS_OK = setOf("pinnacle", "fanduel", "draftkings", "betmgm", "betrivers", "bovada", "fanatics", "hardrock",
        "unibet", "thescorebet", "betonlineag", "mybookieag", "williamhill_us", "caesars", "espnbet", "lowvig", "betus")

    private fun normNombre(n: String) = java.text.Normalizer.normalize(n, java.text.Normalizer.Form.NFD)
        .replace(Regex("\\p{M}+"), "").lowercase().replace(Regex("[.'-]"), "")
        .replace(Regex("\\b(jr|sr|ii|iii|iv)\\b"), "").split(" ").filter { it.isNotBlank() }.joinToString(" ")

    /** Una forma de nombre por jugador y, de cada casa/jugador/estadística, solo la línea principal (Más y Menos más igualados). */
    private fun limpiar(filas: List<CuotaProp>): List<CuotaProp> {
        val forma = HashMap<String, String>()
        val unif = filas.map { it.copy(jugador = forma.getOrPut(normNombre(it.jugador)) { it.jugador }) }
        return unif.groupBy { listOf(it.eventoId, it.casa, it.jugador, it.mercado) }.values.flatMap { g ->
            val pares = g.groupBy { it.linea }.filterValues { l -> l.any { it.lado == "Mas" } && l.any { it.lado == "Menos" } }
            val mejor = pares.minByOrNull { (_, l) -> kotlin.math.abs(l.first { it.lado == "Mas" }.cuota - l.first { it.lado == "Menos" }.cuota) }
            mejor?.value?.let { l -> listOf(l.first { it.lado == "Mas" }, l.first { it.lado == "Menos" }) } ?: emptyList()
        }
    }

    private fun restantes(h: okhttp3.Headers): String = h["x-daily-remaining"] ?:
        h.names().firstOrNull { "remaining" in it.lowercase() }?.let { h[it] } ?: "?"

    /** PropLine: 1 petición con todos los partidos (1.000 gratis al día). [equipos] = (local, visitante) elegidos. */
    /** Casas que se piden a PropLine (menos casas = respuesta mucho más pequeña; en el móvil no puede pesar 80 MB). */
    private const val CASAS_PROPLINE = "pinnacle,fanduel,draftkings,fanatics,betrivers"

    /** PropLine: 1 petición por estadística con todos los partidos (1.000 gratis al día). La respuesta se lee
     *  poco a poco, sin cargarla entera en memoria. [equipos] = (local, visitante) elegidos. */
    suspend fun cuotasPropline(clave: String, horas: Long, mercados: List<String>, equipos: Set<Pair<String, String>>?): Pair<Descarga, String> =
        withContext(Dispatchers.IO) {
            val ahora = Instant.now(); val hasta = ahora.plusSeconds(horas * 3600)
            val marca = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneOffset.UTC).format(ahora)
            val filas = mutableListOf<CuotaProp>()
            val partidos = HashSet<String>()
            var quedan = "?"
            val cli = cliente.newBuilder().readTimeout(90, TimeUnit.SECONDS).build()
            for (mercado in mercados) {
                val pet = Request.Builder().url("https://api.prop-line.com/v1/sports/basketball_nba/odds?markets=$mercado" +
                    "&bookmakers=$CASAS_PROPLINE&oddsFormat=decimal").header("X-API-Key", clave).build()
                cli.newCall(pet).execute().use { r ->
                    if (r.code == 401 || r.code == 403) throw RuntimeException("PropLine no acepta la clave")
                    if (!r.isSuccessful) throw RuntimeException("PropLine respondió ${r.code}")
                    quedan = restantes(r.headers)
                    leerPropline(android.util.JsonReader(r.body!!.charStream()), marca, ahora, hasta, equipos, filas, partidos)
                }
            }
            Descarga(limpiar(filas), null, 0, partidos.size) to quedan
        }

    /** Ganador (moneyline) de todos los partidos NBA con PropLine: 1 petición. Devuelve (partidos, peticiones que quedan). */
    suspend fun ganadoresPropline(clave: String): Pair<List<com.usuario.proplab.ui.GanadorNba>, String> = withContext(Dispatchers.IO) {
        val pet = Request.Builder().url("https://api.prop-line.com/v1/sports/basketball_nba/odds?markets=h2h" +
            "&bookmakers=$CASAS_PROPLINE&oddsFormat=decimal").header("X-API-Key", clave).build()
        cliente.newCall(pet).execute().use { r ->
            if (!r.isSuccessful) throw RuntimeException("PropLine respondió ${r.code}")
            val quedan = restantes(r.headers)
            val marca = Instant.now().toString()
            fun dec(p: Double) = if (kotlin.math.abs(p) >= 100) (if (p > 0) 1 + p / 100 else 1 + 100 / kotlin.math.abs(p)) else p
            val lista = Json.parseToJsonElement(r.body!!.string()).jsonArray.mapNotNull { e ->
                val o = e.jsonObject
                val local = o["home_team"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                val visit = o["away_team"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                val inicio = o["commence_time"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                val ps = (o["bookmakers"] as? JsonArray ?: JsonArray(emptyList())).mapNotNull { b ->
                    val m = (b.jsonObject["markets"] as? JsonArray)?.firstOrNull {
                        it.jsonObject["key"]?.jsonPrimitive?.contentOrNull == "h2h" } ?: return@mapNotNull null
                    val sal = (m.jsonObject["outcomes"] as? JsonArray ?: return@mapNotNull null).associate {
                        it.jsonObject["name"]?.jsonPrimitive?.contentOrNull to it.jsonObject["price"]?.jsonPrimitive?.doubleOrNull
                    }
                    val ql = sal[local]?.let { dec(it) }; val qv = sal[visit]?.let { dec(it) }
                    if (ql != null && qv != null && ql > 1 && qv > 1) (1 / ql) / (1 / ql + 1 / qv) else null
                }
                if (ps.isEmpty()) null else com.usuario.proplab.ui.GanadorNba(local, visit, inicio, ps.average(), ps.size, marca)
            }
            lista to quedan
        }
    }

    private class Salida(val casa: String, val mercado: String, val jugador: String, val nombre: String,
                         val punto: Double, val precio: Double)

    /** Lee la respuesta de PropLine campo a campo y se queda solo con lo que usa el motor. */
    private fun leerPropline(rd: android.util.JsonReader, marca: String, ahora: Instant, hasta: Instant,
                             equipos: Set<Pair<String, String>>?, filas: MutableList<CuotaProp>, partidos: MutableSet<String>) {
        fun texto(): String = if (rd.peek() == android.util.JsonToken.NULL) { rd.nextNull(); "" } else rd.nextString()
        fun numero(): Double? = when (rd.peek()) {
            android.util.JsonToken.NULL -> { rd.nextNull(); null }
            android.util.JsonToken.NUMBER, android.util.JsonToken.STRING -> rd.nextString().toDoubleOrNull()
            else -> { rd.skipValue(); null }
        }
        rd.beginArray()
        while (rd.hasNext()) {
            var id = ""; var inicio = ""; var local = ""; var visit = ""
            val salidas = mutableListOf<Salida>()
            rd.beginObject()
            while (rd.hasNext()) {
                when (rd.nextName()) {
                    "id" -> id = texto()
                    "commence_time" -> inicio = texto()
                    "home_team" -> local = texto()
                    "away_team" -> visit = texto()
                    "bookmakers" -> {
                        rd.beginArray()
                        while (rd.hasNext()) {
                            var key = ""; var titulo = ""
                            val propias = mutableListOf<Salida>()
                            rd.beginObject()
                            while (rd.hasNext()) {
                                when (rd.nextName()) {
                                    "key" -> key = texto()
                                    "title" -> titulo = texto()
                                    "markets" -> {
                                        rd.beginArray()
                                        while (rd.hasNext()) {
                                            var mk = ""
                                            val outs = mutableListOf<Salida>()
                                            rd.beginObject()
                                            while (rd.hasNext()) {
                                                when (rd.nextName()) {
                                                    "key" -> mk = texto()
                                                    "outcomes" -> {
                                                        rd.beginArray()
                                                        while (rd.hasNext()) {
                                                            var nom = ""; var jug = ""; var punto: Double? = null; var precio: Double? = null
                                                            rd.beginObject()
                                                            while (rd.hasNext()) {
                                                                when (rd.nextName()) {
                                                                    "name" -> nom = texto()
                                                                    "description" -> jug = texto()
                                                                    "point" -> punto = numero()
                                                                    "price" -> precio = numero()
                                                                    else -> rd.skipValue()
                                                                }
                                                            }
                                                            rd.endObject()
                                                            if (punto != null && precio != null && jug.isNotBlank() && (nom == "Over" || nom == "Under"))
                                                                outs += Salida("", "", jug, nom, punto, precio)
                                                        }
                                                        rd.endArray()
                                                    }
                                                    else -> rd.skipValue()
                                                }
                                            }
                                            rd.endObject()
                                            outs.forEach { propias += Salida("", mk, it.jugador, it.nombre, it.punto, it.precio) }
                                        }
                                        rd.endArray()
                                    }
                                    else -> rd.skipValue()
                                }
                            }
                            rd.endObject()
                            if (key.lowercase() in CASAS_OK) {
                                val casa = TITULOS[key.lowercase()] ?: titulo.ifBlank { key }
                                propias.forEach { salidas += Salida(casa, it.mercado, it.jugador, it.nombre, it.punto, it.precio) }
                            }
                        }
                        rd.endArray()
                    }
                    else -> rd.skipValue()
                }
            }
            rd.endObject()
            val t = runCatching { Instant.parse(inicio) }.getOrNull() ?: continue
            if (!t.isAfter(ahora) || t.isAfter(hasta)) continue
            if (equipos != null && (local to visit) !in equipos) continue
            if (salidas.isNotEmpty()) partidos += id
            for (o in salidas) {
                filas += CuotaProp(marca, id, inicio, local, visit, o.casa, NOMBRES[o.mercado] ?: o.mercado, o.jugador,
                    if (o.nombre == "Over") "Mas" else "Menos", o.punto, decimal(o.precio))
            }
        }
        rd.endArray()
    }

    /** dino.markets: 1 petición con hasta 100 partidos (1.000 gratis al mes). */
    suspend fun cuotasDino(clave: String, horas: Long, mercados: List<String>, equipos: Set<Pair<String, String>>?): Pair<Descarga, String> =
        withContext(Dispatchers.IO) {
            val ahora = Instant.now(); val hasta = ahora.plusSeconds(horas * 3600)
            val (txt, h) = get("https://api.dino.markets/v2/odds?league=nba&limit=100&markets=${mercados.joinToString(",")}",
                mapOf("Authorization" to "Bearer $clave"))
            val marca = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneOffset.UTC).format(ahora)
            val filas = mutableListOf<CuotaProp>(); var partidos = 0
            for (ev in json.parseToJsonElement(txt).jsonObject["events"]?.jsonArray ?: JsonArray(emptyList())) {
                val e = ev.jsonObject
                val inicio = e["start_time"].s()
                val t = runCatching { Instant.parse(inicio) }.getOrNull() ?: continue
                if (!t.isAfter(ahora) || t.isAfter(hasta)) continue
                val local = e["home"]?.jsonObject?.get("name").s(); val visit = e["away"]?.jsonObject?.get("name").s()
                if (equipos != null && (local to visit) !in equipos) continue
                val n0 = filas.size
                for (b in e["books"]?.jsonArray ?: JsonArray(emptyList())) {
                    val bo = b.jsonObject
                    if (bo["key"].s().lowercase() !in CASAS_OK) continue
                    val casa = TITULOS[bo["key"].s().lowercase()] ?: bo["name"].s().ifBlank { bo["key"].s() }
                    for (m in bo["markets"]?.jsonArray ?: JsonArray(emptyList())) {
                        val mo = m.jsonObject
                        val jug = (mo["player"] as? kotlinx.serialization.json.JsonObject)?.get("name").s()
                        if (jug.isBlank() || (mo["period"].s().ifBlank { "game" }) != "game") continue
                        for (o in mo["outcomes"]?.jsonArray ?: JsonArray(emptyList())) {
                            val oo = o.jsonObject
                            val nom = oo["name"].s()
                            val punto = (oo["point"] as? JsonPrimitive)?.doubleOrNull ?: (mo["line"] as? JsonPrimitive)?.doubleOrNull ?: continue
                            if (nom !in listOf("Over", "Under")) continue
                            filas += CuotaProp(marca, e["id"].s(), inicio, local, visit, casa, NOMBRES[mo["key"].s()] ?: mo["key"].s(),
                                jug, if (nom == "Over") "Mas" else "Menos", punto, decimal(oo["price"].d()))
                        }
                    }
                }
                if (filas.size > n0) partidos++
            }
            Descarga(limpiar(filas), null, 0, partidos) to restantes(h)
        }

    data class Consultas(val quedan: Int, val usadas: Int)

    private fun consultas(h: okhttp3.Headers): Consultas? {
        val q = h["x-requests-remaining"]?.toDoubleOrNull() ?: return null
        val u = h["x-requests-used"]?.toDoubleOrNull() ?: 0.0
        return Consultas(q.toInt(), u.toInt())
    }

    /** Consultas que quedan del plan (esta llamada no gasta ninguna). */
    suspend fun consultasRestantes(clave: String): Consultas? = withContext(Dispatchers.IO) {
        val (_, h) = get("https://api.the-odds-api.com/v4/sports?apiKey=$clave")
        consultas(h)
    }

    /** Partidos que empiezan en las próximas [horas] (id). Esta llamada NO gasta consultas. */
    data class Evento(val id: String, val local: String, val visitante: String, val inicio: String)

    /** Partidos de las próximas [horas] (gratis: /events no gasta consultas). */
    suspend fun eventosProximos(clave: String, horas: Long): List<Evento> = withContext(Dispatchers.IO) {
        val ahora = Instant.now()
        val hasta = ahora.plusSeconds(horas * 3600)
        val (evTxt, _) = get("$ODDS/events?apiKey=$clave")
        json.parseToJsonElement(evTxt).jsonArray.map { it.jsonObject }.filter {
            val t = Instant.parse(it["commence_time"].s())
            t.isAfter(ahora) && !t.isAfter(hasta)
        }.map { Evento(it["id"].s(), it["home_team"].s(), it["away_team"].s(), it["commence_time"].s()) }
            .sortedBy { it.inicio }
    }

    data class Descarga(val cuotas: List<CuotaProp>, val consultas: Consultas?, val coste: Int, val partidos: Int)

    /** Cuotas de jugadores de los partidos de las próximas [horas], saltándose los de [saltar].
     *  Gasta 1 consulta por partido y mercado; devuelve también el coste real que dice la API. */
    suspend fun cuotasJugadores(clave: String, horas: Long, mercados: List<String>, saltar: Set<String> = emptySet(),
                                solo: Set<String>? = null): Descarga =
        withContext(Dispatchers.IO) {
            val ahora = Instant.now()
            val hasta = ahora.plusSeconds(horas * 3600)
            val (evTxt, _) = get("$ODDS/events?apiKey=$clave")
            val eventos = json.parseToJsonElement(evTxt).jsonArray.map { it.jsonObject }.filter {
                val t = Instant.parse(it["commence_time"].s())
                t.isAfter(ahora) && !t.isAfter(hasta) && it["id"].s() !in saltar && (solo == null || it["id"].s() in solo)
            }
            var coste = 0
            val marca = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneOffset.UTC).format(ahora)
            val filas = mutableListOf<CuotaProp>()
            var cons: Consultas? = null
            for (e in eventos) {
                val url = "$ODDS/events/${e["id"].s()}/odds?apiKey=$clave&bookmakers=$CASAS" +
                    "&markets=${mercados.joinToString(",")}&oddsFormat=decimal"
                val (txt, h) = try { get(url) } catch (_: Exception) { continue }
                cons = consultas(h) ?: cons
                coste += h["x-requests-last"]?.toDoubleOrNull()?.toInt() ?: mercados.size
                val ev = json.parseToJsonElement(txt).jsonObject
                for (b in ev["bookmakers"]?.jsonArray ?: JsonArray(emptyList())) {
                    val bo = b.jsonObject
                    for (m in bo["markets"]!!.jsonArray) {
                        val mo = m.jsonObject
                        for (o in mo["outcomes"]!!.jsonArray) {
                            val oo = o.jsonObject
                            val punto = (oo["point"] as? JsonPrimitive)?.doubleOrNull ?: continue
                            filas += CuotaProp(marca, e["id"].s(), e["commence_time"].s(), e["home_team"].s(),
                                e["away_team"].s(), bo["title"].s(), NOMBRES[mo["key"].s()] ?: mo["key"].s(),
                                oo["description"].s(), if (oo["name"].s() == "Over") "Mas" else "Menos", punto,
                                oo["price"].d())
                        }
                    }
                }
            }
            Descarga(filas, cons, coste, eventos.size)
        }
}
