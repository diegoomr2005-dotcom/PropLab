# Prop Lab · NBA y tenis

**Simulador de estadísticas deportivas (NBA y tenis) construido sobre las cuotas reales de las casas de apuestas.** Su objetivo es que cualquiera pueda comprobar, con números y no con promesas, cuánto se aleja la intuición de la realidad y por qué, a la larga, la ventaja casi siempre es de la casa.

Cada propuesta se registra y se contrasta después con el resultado real: lo que acierta, lo que falla y lo que se habría ganado o perdido. Tiene dos partes:

- **Web en el ordenador** (Python + Streamlit), con estas pestañas: Prop Lab (propuestas por jugador con nota), Calculadora, Seguimiento (cuánto acierta el modelo), 🏆 Ganadores, 📊 Aciertos, Mis apuestas (calendario y saldo), Clasificación, Líderes, Jugador y Equipos. El tenis tiene su propia web.
- **App Android** (Kotlin + Jetpack Compose). Hace lo mismo en el móvil, incluida la pestaña 🎾 Tenis, y descarga y calcula todo ella sola.

> ⚠️ **Aviso**: esto son **datos y cálculos, no recomendaciones de apuesta**. Solo para mayores de 18 años. No apuestes dinero que no puedas permitirte perder. Si el juego deja de ser un entretenimiento, pide ayuda (en España: [jugarbien.es](https://www.jugarbien.es)). El proyecto no apuesta nada por ti ni automatiza apuestas.

## Cómo funciona el modelo (resumen)

Para cada jugador y estadística (puntos, rebotes, asistencias, triples, combinadas…) compara la línea de las casas con su forma reciente, la sede, el rival y la cuota «justa» de Pinnacle (sin margen). Con eso da una nota por puntos:

`nota = 2·valor + 2·margen>30% + margen + sede + proyección − partidos seguidos`

- **Muy buena**: 5 puntos o más.
- **Buena**: 4 puntos.

Cada mañana, `seguimiento.py regla` mira cuánto acertaron las propuestas de la noche anterior y ajusta qué combinaciones de estadística y lado (Más/Menos) bajan de nota. Las ideas nuevas («pistas») se miden en espera y solo se aplican cuando hay datos suficientes (≥10 noches y ≥150 propuestas). La regla está en `nba/props_lab.py` (web) y en `Motor.kt` (móvil).

## Instalación (Windows)

1. Python 3.13 o superior, y después:
   ```
   py -m pip install -r requirements.txt
   ```
2. Claves gratuitas de cuotas (hace falta al menos una):
   - [PropLine](https://propline.io): 1.000 peticiones al día. Es la fuente principal.
   - [The Odds API](https://the-odds-api.com): 500 consultas al mes.
   - dino.markets (opcional, de reserva).

   Copia `nba/.env.example` a `nba/.env` (y `tenis/.env.example` a `tenis/.env`) y pon tus claves. **El `.env` no se sube nunca**: ya está en `.gitignore`.
3. Descarga la temporada y abre la web:
   ```
   cd nba
   py descargar_temporada.py
   py -m streamlit run app.py
   ```
   Para el tenis: `cd tenis`, después `py historico.py bajar`, `py historico.py tabla` (tarda 2–3 min, solo la primera vez) y `py -m streamlit run app.py`.
4. (Opcional) Para que se actualice cada mañana, crea una tarea en el Programador de tareas de Windows que ejecute `nba/actualizar.bat` y `tenis/actualizar.bat`. **Las cuotas nunca se bajan solas**: solo cuando pulsas «Bajar cuotas», para no gastar consultas.

Los datos se guardan en `nba/datos/` y `tenis/datos/`. Esas carpetas se crean al usarlo y no se suben al repositorio.

## App Android

Necesitas Android Studio (SDK y JDK 21). La app está en `app-android/`:

1. Crea `app-android/local.properties` con:
   ```
   sdk.dir=C\:\\Users\\<tú>\\AppData\\Local\\Android\\Sdk
   odds.key=<tu clave de The Odds API, opcional>
   ```
   Las claves de PropLine y dino.markets se ponen después en ⚙️ Ajustes, dentro de la app.
2. Ábrela con Android Studio y compila, o usa `app-android\compilar.bat` (con `JAVA_HOME` apuntando al JDK 21 y `gradle` en el PATH). El APK sale en `nba/PropLabNBA.apk`.
3. Firma propia (opcional): si existe `app-android/firma/proplab.jks` (contraseña en `local.properties` como `firma.clave=…`), se usa esa firma. Si no, la de depuración de siempre.

Sincronización opcional entre ordenador y móvil:
- **Nube**: tu propio Google Apps Script. Las instrucciones están en la barra lateral de la web y en `nba/nube.py`.
- **Wifi**: `nba/servidor_sync.py`, en el puerto 8765.

La web se abre con `--server.address 0.0.0.0` para que el móvil la vea por la wifi. Si no quieres eso, quítalo de `abrir_interfaz.bat`.

## Estructura

```
nba/           web NBA (Streamlit), descargas, modelo (props_lab.py), seguimiento y aciertos
tenis/         web de tenis, modelo (lab.py, modelo.py) y descargas
app-android/   app Android (Kotlin + Compose), paquete com.usuario.proplab
```

## Fuentes de datos

[nba_api](https://github.com/swar/nba_api) (estadísticas NBA), ESPN (resultados), [tennis-data.co.uk](http://www.tennis-data.co.uk) (histórico de tenis), Wikipedia (superficies de los torneos), PropLine, The Odds API y dino.markets (cuotas). Respeta las condiciones de uso de cada una.

## Licencia

MIT: ver [LICENSE](LICENSE).
