@echo off
rem Actualiza las estadisticas NBA de la temporada y apunta el resultado en nba\actualizar.log
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% ===== >> actualizar.log
py descargar_temporada.py >> actualizar.log 2>&1
py sync_apuestas.py >> actualizar.log 2>&1
py apuestas_auto.py >> actualizar.log 2>&1
py nube.py >> actualizar.log 2>&1
py seguimiento.py regla >> actualizar.log 2>&1
