package com.usuario.proplab

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.sp
import com.usuario.proplab.ui.AppVM
import com.usuario.proplab.ui.CAJA
import com.usuario.proplab.ui.FONDO
import com.usuario.proplab.ui.GRIS
import com.usuario.proplab.ui.PantallaApuestas
import com.usuario.proplab.ui.PantallaPropLab
import com.usuario.proplab.ui.PantallaSeguimiento
import com.usuario.proplab.ui.TemaApp
import com.usuario.proplab.ui.VERDE
import com.usuario.proplab.ui.VERDE_OSC

class MainActivity : ComponentActivity() {
    private val vm: AppVM by viewModels()
    private val tvm: com.usuario.proplab.tenis.TenisVM by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Tareas.programar(this)
        setContent {
            TemaApp {
                val permiso = androidx.activity.compose.rememberLauncherForActivityResult(
                    androidx.activity.result.contract.ActivityResultContracts.RequestPermission()) { }
                LaunchedEffect(Unit) {
                    if (android.os.Build.VERSION.SDK_INT >= 33) permiso.launch(android.Manifest.permission.POST_NOTIFICATIONS)
                }
                var pestana by rememberSaveable { mutableIntStateOf(0) }
                val snack = remember { SnackbarHostState() }
                LaunchedEffect(vm.mensaje) { vm.mensaje?.let { snack.showSnackbar(it); vm.mensaje = null } }
                LaunchedEffect(tvm.mensaje) { tvm.mensaje?.let { snack.showSnackbar(it); tvm.mensaje = null } }
                Scaffold(
                    containerColor = FONDO,
                    snackbarHost = { SnackbarHost(snack) },
                    bottomBar = {
                        NavigationBar(containerColor = CAJA) {
                            val colores = NavigationBarItemDefaults.colors(selectedIconColor = VERDE,
                                selectedTextColor = VERDE, indicatorColor = VERDE_OSC, unselectedIconColor = GRIS,
                                unselectedTextColor = GRIS)
                            listOf(Triple("Prop Lab", "🧪", 0), Triple("Seguimiento", "📈", 1),
                                Triple("Mis apuestas", "💶", 2), Triple("Tenis", "🎾", 3), Triple("Aciertos", "📊", 4)).forEach { (t, ic, i) ->
                                NavigationBarItem(selected = pestana == i, onClick = { pestana = i },
                                    icon = { Text(ic, fontSize = 20.sp) }, label = { Text(t) }, colors = colores)
                            }
                        }
                    },
                ) { pad ->
                    Box(Modifier.padding(pad)) {
                        when (pestana) {
                            0 -> PantallaPropLab(vm)
                            1 -> PantallaSeguimiento(vm)
                            2 -> PantallaApuestas(vm)
                            3 -> com.usuario.proplab.tenis.PantallaTenis(tvm, vm.aciertos?.tenis_ganador)
                            else -> com.usuario.proplab.ui.PantallaAciertos(vm)
                        }
                    }
                }
            }
        }
    }
}
