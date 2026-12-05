package com.usuario.proplab

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.time.Duration
import java.time.Instant
import java.time.LocalDateTime
import java.time.LocalTime
import java.util.concurrent.TimeUnit

private fun intentarSync(d: Datos) = try { d.sincronizar() } catch (_: Exception) { null }

/** 10:00: estadísticas de anoche, resolver apuestas y avisar del resultado. */
class TareaManana(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result = try {
        val d = Datos(applicationContext)
        intentarSync(d)
        val cambios = d.actualizarEstadisticas()
        d.refrescarConsultas()
        intentarSync(d)
        // los lunes, resumen de la semana pasada
        val hoy = java.time.LocalDate.now()
        if (hoy.dayOfWeek == java.time.DayOfWeek.MONDAY && d.al.ajustes.avisoManana) {
            val s = d.semana(hoy.minusDays(7))
            Avisos.mostrar(applicationContext, 3, "📅 Tu semana pasada", d.textoSemana(s))
        }
        if (cambios.isNotEmpty() && d.al.ajustes.avisoManana) Avisos.mostrar(applicationContext, 1, "☀️ Resultado de anoche", cambios.joinToString("\n"))
        Result.success()
    } catch (e: Exception) { Result.retry() }
}

/** Antigua tarea de las 19:00: ya no descarga nada (gastaba consultas). Se deja vacía por si quedara alguna
 *  ejecución pendiente en móviles con versiones antiguas: termina sin hacer nada y sin reintentos. */
class TareaTarde(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result = Result.success()
}

/** Durante los partidos: solo mira los partidos de tus apuestas pendientes y deja de vigilar una apuesta al perderla. */
class TareaDirecto(ctx: Context, p: WorkerParameters) : CoroutineWorker(ctx, p) {
    override suspend fun doWork(): Result {
        val d = Datos(applicationContext)
        if (!d.al.ajustes.avisoDirecto) return Result.success()
        val equipos = d.equiposVigilados()
        if (equipos.isEmpty()) return Result.success()           // nada que vigilar: no gasta batería ni datos
        val vivo = try { Red.directo(equipos) } catch (_: Exception) { return Result.success() }
        val (sucesos, hayJuego) = d.vigilar(vivo)
        sucesos.filterNot { it.deAmigo }.forEach { Avisos.mostrar(applicationContext, it.clave.hashCode(), it.titulo, it.texto) }
        if (sucesos.any { it.clave.endsWith("|fin") }) intentarSync(d)
        if (hayJuego) Tareas.directoPronto(applicationContext)   // mientras juegan, volver a mirar en 5 minutos
        return Result.success()
    }
}

object Tareas {
    private val red = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

    private fun retraso(hora: LocalTime): Long {
        val ahora = LocalDateTime.now()
        var objetivo = ahora.toLocalDate().atTime(hora)
        if (!objetivo.isAfter(ahora)) objetivo = objetivo.plusDays(1)
        return Duration.between(ahora, objetivo).toMinutes()
    }

    fun programar(ctx: Context) {
        val wm = WorkManager.getInstance(ctx)
        wm.enqueueUniquePeriodicWork("manana", ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<TareaManana>(24, TimeUnit.HOURS)
                .setInitialDelay(retraso(LocalTime.of(10, 0)), TimeUnit.MINUTES).setConstraints(red).build())
        // la descarga automática de cuotas de las 19:00 se quitó (gastaba consultas): ahora solo con el botón
        wm.cancelUniqueWork("tarde")
        // vigía cada 15 minutos (lo mínimo que deja Android); durante los partidos se acelera a 5 minutos
        wm.enqueueUniquePeriodicWork("directo", ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<TareaDirecto>(15, TimeUnit.MINUTES).setConstraints(red).build())
    }

    fun directoPronto(ctx: Context) {
        WorkManager.getInstance(ctx).enqueueUniqueWork("directo_rapido", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<TareaDirecto>().setInitialDelay(5, TimeUnit.MINUTES).setConstraints(red).build())
    }
}
