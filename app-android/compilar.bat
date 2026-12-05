@echo off
rem Compila la app y deja el APK en la carpeta nba (para instalarlo desde el movil)
cd /d "%~dp0"
if "%JAVA_HOME%"=="" echo Pon JAVA_HOME (JDK 21) antes de compilar
call gradle assembleDebug --console=plain > compilar.log 2>&1
if errorlevel 1 (
  echo ERROR al compilar: mira compilar.log
  exit /b 1
)
copy /y "app\build\outputs\apk\debug\app-debug.apk" "..\nba\PropLabNBA.apk" >nul
echo Listo: nba\PropLabNBA.apk
