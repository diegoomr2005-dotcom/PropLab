@echo off
rem Cada manana: historico ATP/WTA (tennis-data), superficies de Challenger y WTA 125 (Wikipedia, 1 vez por semana),
rem seguimiento y aprendizaje (resultados de PropLine, 1 peticion, + ESPN).
rem No baja cuotas: eso solo cuando el usuario pulsa. Apunta todo en tenis\actualizar.log
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% ===== >> actualizar.log
py historico.py bajar >> actualizar.log 2>&1
py superficies.py >> actualizar.log 2>&1
py seguimiento.py >> actualizar.log 2>&1
rem deja al dia los ajustes de la pestana Tenis del movil (entran en la app al compilar app-android\compilar.bat)
py exportar_movil.py >> actualizar.log 2>&1

rem hoja de aciertos (NBA, tenis y ganadores) y subida a la nube para la pestana Aciertos del movil

cd /d "%~dp0..\nba"

py aciertos.py >> "%~dp0actualizar.log" 2>&1

py nube.py >> "%~dp0actualizar.log" 2>&1

