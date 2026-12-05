@echo off
rem Descarga las cuotas de PUNTOS de los jugadores de los partidos de esta noche (unas 1 consulta por partido)
rem y guarda las propuestas para el seguimiento. Resultado en nba\actualizar.log
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% (props) ===== >> actualizar.log
py descargar_props.py --horas 14 --mercados player_points >> actualizar.log 2>&1
