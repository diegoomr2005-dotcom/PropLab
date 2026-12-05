package com.usuario.proplab.tenis

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.Request
import java.text.Normalizer
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.concurrent.TimeUnit
import kotlin.math.abs

/** Una cuota de tenis bajada de PropLine (como las filas de tenis/cuotas.py). */
class CuotaT(val id: String, val gira: String, val torneo: String, val inicio: String, var local: String, var visitante: String,
             val casa: String, val mercado: String, val jugador: String, val lado: String, val linea: Double?, val cuota: Double) {
    var clave = ""
}

/** Una línea analizada (como las filas de los CSV de tenis/datos/propuestas). */
@Serializable
data class LineaT(
    val clave: String, val local: String, val visitante: String, val inicio: String, val gira: String, val torneo: String,
    val superficie: String, val mejorDe: Int, val pLocal: Double, val mercado: String, val jugador: String,
    val lado: String, val linea: Double, val pModelo: Double, val pPinnacle: Double?, val mejorCuota: Double,
    val casa: String, val valor: Double, val casas: Int, val nota: String,
    val mediaJuegos: Double = 0.0, val decisivo: Double = 0.0,
)

/** Prop Lab de tenis en el móvil: lo mismo que tenis/cuotas.py + tenis/lab.py del PC. Los ajustes del modelo
 *  (forma del día, superficies y lo aprendido por el seguimiento) vienen del PC en assets/tenis_*.json. */
object TenisLab {
    private const val URL = "https://api.prop-line.com/v1/sports/tennis/odds"
    private const val MERCADOS = "h2h,totals,spreads,player_games_won,total_sets"
    private const val CASAS = "pinnacle,draftkings,fanduel,betmgm,unibet,bet365,betrivers"
    private val GIRA_MODELO = mapOf("ATP" to "ATP", "WTA" to "WTA", "Challenger" to "ATP")
    private val SUP_ES = mapOf("Hard" to "Dura", "Clay" to "Tierra", "Grass" to "Hierba")
    // Nota provisional (igual que lab.NOTA del PC): (modelo − Pinnacle, valor esperado)
    private val NOTA = listOf("Muy buena" to (0.07 to 0.06), "Buena" to (0.04 to 0.03))

    private val json = Json { ignoreUnknownKeys = true }
    private var forma: JsonObject? = null
    private var superficies: List<Triple<String, Regex, String>> = emptyList()
    private var regla: JsonObject? = null

    fun cargar(ctx: Context) {
        if (forma != null) return
        fun asset(n: String) = ctx.assets.open(n).bufferedReader().use { it.readText() }
        cargarTextos(asset("tenis_forma.json"), asset("tenis_superficies.json"), runCatching { asset("tenis_regla.json") }.getOrNull())
    }

    /** Carga los ajustes desde el texto de los JSON (también lo usa la prueba que compara con el PC). */
    fun cargarTextos(formaJson: String, superficiesJson: String, reglaJson: String?) {
        forma = json.parseToJsonElement(formaJson).jsonObject
        superficies = json.parseToJsonElement(superficiesJson).jsonArray.map {
            val par = it.jsonArray
            Triple(par[0].jsonPrimitive.content, Regex("\\b${Regex.escape(par[0].jsonPrimitive.content)}\\b"),
                par[1].jsonPrimitive.content)
        }
        regla = reglaJson?.let { runCatching { json.parseToJsonElement(it).jsonObject }.getOrNull() }
    }

    fun sinTildes(s: String) = Normalizer.normalize(s, Normalizer.Form.NFD).replace(Regex("\\p{Mn}+"), "").lowercase()

    private fun apellido(n: String) = sinTildes(n).replace("-", " ").trim().split(Regex("\\s+")).last()

    fun clavePartido(local: String, visitante: String, inicio: String): String {
        val ap = listOf(apellido(local), apellido(visitante)).sorted()
        return "${inicio.take(10)}|${ap[0]}|${ap[1]}"
    }

    private fun decimal(p: Double) = if (p > 1.0 && p < 50 && p % 1.0 != 0.0) Math.rint(p * 1000) / 1000
        else if (p > 0) Math.rint((1 + p / 100) * 1000) / 1000 else Math.rint((1 + 100 / -p) * 1000) / 1000

    /** Baja las cuotas de tenis (1 petición de PropLine con todos los partidos de las próximas [horas]). */
    suspend fun descargar(clave: String, giras: Set<String>, horas: Long = 36): Pair<List<CuotaT>, String> = withContext(Dispatchers.IO) {
        val cli = OkHttpClient.Builder().connectTimeout(20, TimeUnit.SECONDS).readTimeout(120, TimeUnit.SECONDS).build()
        val pet = Request.Builder().url("$URL?markets=$MERCADOS&bookmakers=$CASAS&oddsFormat=decimal")
            .header("X-API-Key", clave).build()
        val ahora = Instant.now(); val hasta = ahora.plusSeconds(horas * 3600)
        val fmt = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm").withZone(ZoneOffset.UTC)
        val filas = mutableListOf<CuotaT>()
        var quedan = "?"
        cli.newCall(pet).execute().use { r ->
            if (r.code == 401 || r.code == 403) throw RuntimeException("PropLine no acepta la clave")
            if (!r.isSuccessful) throw RuntimeException("PropLine respondió ${r.code}")
            quedan = r.headers["x-daily-remaining"] ?: "?"
            val rd = android.util.JsonReader(r.body!!.charStream())
            fun texto(): String = if (rd.peek() == android.util.JsonToken.NULL) { rd.nextNull(); "" } else rd.nextString()
            fun numero(): Double? = when (rd.peek()) {
                android.util.JsonToken.NULL -> { rd.nextNull(); null }
                android.util.JsonToken.NUMBER, android.util.JsonToken.STRING -> rd.nextString().toDoubleOrNull()
                else -> { rd.skipValue(); null }
            }
            rd.beginArray()
            while (rd.hasNext()) {
                var id = ""; var tour = ""; var torneo = ""; var ini = ""; var local = ""; var visit = ""; var vivo = false
                val salidas = mutableListOf<Array<Any?>>()  // casa, mercado, nombre, descripción, punto, precio
                rd.beginObject()
                while (rd.hasNext()) {
                    when (rd.nextName()) {
                        "id" -> id = texto()
                        "tour" -> tour = texto()
                        "tournament" -> torneo = texto()
                        "commence_time" -> ini = texto()
                        "home_team" -> local = texto()
                        "away_team" -> visit = texto()
                        "live" -> vivo = if (rd.peek() == android.util.JsonToken.BOOLEAN) rd.nextBoolean() else { rd.skipValue(); false }
                        "bookmakers" -> {
                            rd.beginArray()
                            while (rd.hasNext()) {
                                var casa = ""
                                rd.beginObject()
                                while (rd.hasNext()) when (rd.nextName()) {
                                    "key" -> casa = texto()
                                    "markets" -> {
                                        rd.beginArray()
                                        while (rd.hasNext()) {
                                            var mercado = ""
                                            rd.beginObject()
                                            while (rd.hasNext()) when (rd.nextName()) {
                                                "key" -> mercado = texto()
                                                "outcomes" -> {
                                                    rd.beginArray()
                                                    while (rd.hasNext()) {
                                                        var nombre = ""; var desc = ""; var punto: Double? = null; var precio: Double? = null
                                                        rd.beginObject()
                                                        while (rd.hasNext()) when (rd.nextName()) {
                                                            "name" -> nombre = texto()
                                                            "description" -> desc = texto()
                                                            "point" -> punto = numero()
                                                            "price" -> precio = numero()
                                                            else -> rd.skipValue()
                                                        }
                                                        rd.endObject()
                                                        if (precio != null) salidas.add(arrayOf(casa, mercado, nombre, desc, punto, precio))
                                                    }
                                                    rd.endArray()
                                                }
                                                else -> rd.skipValue()
                                            }
                                            rd.endObject()
                                        }
                                        rd.endArray()
                                    }
                                    else -> rd.skipValue()
                                }
                                rd.endObject()
                            }
                            rd.endArray()
                        }
                        else -> rd.skipValue()
                    }
                }
                rd.endObject()
                if (tour !in giras || vivo || salidas.isEmpty()) continue
                val t = runCatching { Instant.parse(if (ini.endsWith("Z") || ini.contains("+")) ini else ini + "Z") }.getOrNull() ?: continue
                if (!(t.isAfter(ahora) && !t.isAfter(hasta))) continue
                if ("doubles" in torneo.lowercase() || "/" in local) continue
                val inicio = fmt.format(t)
                for (s in salidas) {
                    val nombre = s[2] as String
                    val lado = when (nombre) { "Over" -> "Más"; "Under" -> "Menos"; else -> nombre }
                    filas.add(CuotaT(id, tour, torneo, inicio, local, visit, s[0] as String, s[1] as String, s[3] as String,
                        lado, s[4] as Double?, decimal(s[5] as Double)))
                }
            }
            rd.endArray()
        }
        filas to quedan
    }

    /** Ciudad del torneo (la más larga de la lista que aparece en el nombre) o null. */
    fun ciudad(torneo: String): String? { val t = sinTildes(torneo); return superficies.firstOrNull { it.second.containsMatchIn(t) }?.first }

    /** Nombre único de la competición (gira + ciudad), como lab.competicion del PC: «WTA Angers», «Challenger Temuco». */
    fun competicion(torneo: String, gira: String): String = ciudad(torneo)?.let { c ->
        "$gira " + c.split(" ").joinToString(" ") { w -> w.replaceFirstChar { it.uppercase() } } }
        ?: torneo.replace(" Men Singles", "").replace(" Women Singles", "").substringBefore(",").trim()

    fun superficie(torneo: String): Pair<String, Boolean> {
        val t = sinTildes(torneo)
        for ((_, re, sup) in superficies) if (re.containsMatchIn(t)) return sup to true
        if ("clay" in t || "tierra" in t) return "Clay" to true
        return "Hard" to false
    }

    fun mejorDe(torneo: String, gira: String): Int {
        val t = sinTildes(torneo)
        val grande = listOf("australian open", "roland garros", "french open", "wimbledon", "us open").any { it in t }
        return if (grande && gira == "ATP" && "qualif" !in t) 5 else 3
    }

    private val cacheDist = HashMap<String, TenisModelo.Resumen>()

    fun distribucion(pLocal: Double, gira: String, sup: String, bo: Int): TenisModelo.Resumen = synchronized(cacheDist) {
        cacheDist.getOrPut("$pLocal|$gira|$sup|$bo") {
            val f = forma!!["$gira|$bo"]!!.jsonObject
            val nivel = f["base"]!!.jsonObject[sup]!!.jsonPrimitive.double
            val sigma = f["sigma"]!!.jsonPrimitive.double
            val d = TenisModelo.ajustarForma(pLocal, nivel, sigma, bo)
            TenisModelo.resumen(TenisModelo.partidoForma(nivel, d, sigma, bo))
        }
    }

    private fun sinMargen(a: Double, b: Double): Double { val ia = 1 / a; val ib = 1 / b; return ia / (ia + ib) }

    private fun probModelo(r: TenisModelo.Resumen, mercado: String, lado: String, linea: Double, jugador: String, local: String): Double {
        val (dist, sentido) = when (mercado) {
            "totals" -> r.total to (if (lado == "Más") 1 else -1)
            "total_sets" -> r.sets to (if (lado == "Más") 1 else -1)
            "player_games_won" -> (if (jugador == local) r.juegosA else r.juegosB) to (if (lado == "Más") 1 else -1)
            "spreads" -> {
                val h = if (lado == local) r.handicap else r.handicap.mapKeys { -it.key }
                val gana = h.entries.sumOf { (k, v) -> if (k + linea > 0) v else 0.0 }
                val empate = h.entries.sumOf { (k, v) -> if (k + linea == 0.0) v else 0.0 }
                return if (empate < 1) gana / (1 - empate) else Double.NaN
            }
            else -> return Double.NaN
        }
        val gana = dist.entries.sumOf { (k, v) -> if ((k - linea) * sentido > 0) v else 0.0 }
        val empate = dist.entries.sumOf { (k, v) -> if (k.toDouble() == linea) v else 0.0 }
        return if (empate < 1) gana / (1 - empate) else Double.NaN
    }

    private fun r3(x: Double) = Math.rint(x * 1000) / 1000

    /** Grupo de una línea para lo aprendido (seguimiento.grupo del PC). */
    private fun grupo(mercado: String, lado: String, linea: Double) =
        if (mercado == "spreads") "$mercado|${if (linea < 0) "favorito" else "no favorito"}" else "$mercado|$lado"

    private fun aprendido(mercado: String, lado: String, linea: Double, pMod: Double, pPin: Double?): Double {
        val rg = regla ?: return pMod
        var p = pMod
        rg["mezcla"]?.jsonObject?.get(mercado)?.jsonObject?.let { v ->
            if (v["estado"]?.jsonPrimitive?.content == "activa" && pPin != null) {
                val w = v["peso_modelo"]!!.jsonPrimitive.double
                p = w * p + (1 - w) * pPin
            }
        }
        rg["grupos"]?.jsonObject?.get(grupo(mercado, lado, linea))?.jsonObject?.let { v ->
            p += v["ajuste"]?.jsonPrimitive?.double ?: 0.0
        }
        return r3(p.coerceIn(0.01, 0.99))
    }

    private fun nota(pMod: Double, pPin: Double?, valor: Double): String {
        if (pPin == null) return "Normal"
        for ((n, u) in NOTA) if (pMod - pPin >= u.first && valor >= u.second) return n
        return "Normal"
    }

    /** Analiza las cuotas: para cada línea principal, prob. del modelo, de Pinnacle, mejor cuota, valor y nota. */
    fun analizar(c0: List<CuotaT>): List<LineaT> {
        c0.forEach { it.clave = clavePartido(it.local, it.visitante, it.inicio) }
        val primero = LinkedHashMap<String, Pair<String, String>>()
        c0.forEach { primero.putIfAbsent(it.clave, it.local to it.visitante) }
        c0.forEach { val p = primero[it.clave]!!; it.local = p.first; it.visitante = p.second }
        val c = c0.distinctBy { listOf(it.clave, it.casa, it.mercado, it.jugador, it.lado, it.linea) }
        val out = mutableListOf<LineaT>()
        for ((pid, g) in c.groupBy { it.clave }) {
            val x = g.first()
            val gira = GIRA_MODELO[x.gira] ?: continue
            val h = g.filter { it.mercado == "h2h" }
            val pin = h.filter { it.casa == "pinnacle" }
            val fuente = if (pin.size >= 2) pin else h
            val cl = fuente.filter { it.lado == x.local }.map { it.cuota }.average()
            val cv = fuente.filter { it.lado == x.visitante }.map { it.cuota }.average()
            if (!(cl > 1 && cv > 1)) continue
            val pLocal = r3(sinMargen(cl, cv))
            val (sup, seguro) = superficie(x.torneo)
            val bo = mejorDe(x.torneo, gira)
            val r = distribucion(pLocal, gira, sup, bo)
            for ((mj, gm) in g.filter { it.mercado != "h2h" }.groupBy { it.mercado to it.jugador }.toSortedMap(compareBy({ it.first }, { it.second }))) {
                val (mercado, jugador) = mj
                val esSpread = mercado == "spreads"
                val lineaDe: (CuotaT) -> Double? = { if (esSpread) it.linea?.let(::abs) else it.linea }
                val gp = gm.filter { it.casa == "pinnacle" }
                val pares = mutableListOf<Pair<Double, Double>>()
                for ((lin, gl) in (if (gp.isNotEmpty()) gp else gm).filter { lineaDe(it) != null }.groupBy { lineaDe(it)!! }) {
                    val lados = gl.groupBy { it.lado }.mapValues { e -> e.value.map { it.cuota }.average() }
                    if (lados.size == 2) { val v = lados.values.toList(); pares.add(abs(v[0] - v[1]) to lin) }
                }
                if (pares.isEmpty()) continue
                val lineaP = pares.minWith(compareBy({ it.first }, { it.second })).second
                for (lado in gm.map { it.lado }.distinct()) {
                    val sel = gm.filter { it.lado == lado && lineaDe(it) == lineaP }
                    if (sel.isEmpty()) continue
                    val linea = sel.first().linea!!
                    val otro = gm.filter { it.lado != lado && (if (esSpread) it.linea?.let(::abs) == abs(linea) else it.linea == linea) }
                    val pinA = sel.firstOrNull { it.casa == "pinnacle" }?.cuota
                    val pinB = otro.firstOrNull { it.casa == "pinnacle" }?.cuota
                    val pPin = if (pinA != null && pinB != null) r3(sinMargen(pinA, pinB)) else null
                    val mejor = sel.maxBy { it.cuota }
                    val bruto = probModelo(r, mercado, lado, linea, jugador, x.local)
                    if (bruto.isNaN()) continue
                    val pMod = aprendido(mercado, lado, linea, r3(bruto), pPin)
                    val valor = r3(pMod * mejor.cuota - 1)
                    out.add(LineaT(pid, x.local, x.visitante, x.inicio, x.gira, x.torneo,
                        SUP_ES[sup]!! + if (seguro) "" else " (?)", bo, pLocal, mercado, jugador, lado, linea, pMod, pPin,
                        mejor.cuota, mejor.casa, valor, sel.map { it.casa }.distinct().size, nota(pMod, pPin, valor),
                        r.mediaTotal, r.sets[bo] ?: 0.0))
                }
            }
        }
        return out
    }
}
