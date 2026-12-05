package com.usuario.proplab

import android.content.Context
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File

/** Guarda y lee todo en archivos JSON dentro del propio móvil (carpeta privada de la app). */
class Almacen(context: Context) {
    private val dir = File(context.filesDir, "datos").apply { mkdirs() }
    val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private fun f(nombre: String) = File(dir, "$nombre.json")

    inline fun <reified T> leer(nombre: String, defecto: T): T = try {
        val file = archivo(nombre)
        if (file.exists()) json.decodeFromString<T>(file.readText()) else defecto
    } catch (e: Exception) { defecto }

    inline fun <reified T> guardar(nombre: String, valor: T) {
        val file = archivo(nombre)
        val tmp = File(file.parentFile, file.name + ".tmp")
        tmp.writeText(json.encodeToString(valor))
        tmp.renameTo(file)
        if (tmp.exists()) { file.delete(); tmp.renameTo(file) }
    }

    fun archivo(nombre: String) = f(nombre)
    fun fecha(nombre: String): Long = f(nombre).lastModified()

    // atajos
    var ajustes: Ajustes
        get() = leer("ajustes", Ajustes())
        set(v) = guardar("ajustes", v)

    var apuestas: List<Apuesta>
        get() = leer("apuestas", emptyList())
        set(v) = guardar("apuestas", v)

    companion object {
        @Volatile private var inst: Almacen? = null
        fun de(context: Context) = inst ?: synchronized(this) { inst ?: Almacen(context.applicationContext).also { inst = it } }
    }
}
