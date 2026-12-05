@echo off
rem Abre el Prop Lab de tenis en el navegador (cerrar esta ventana para pararlo)
cd /d "%~dp0"
py -m streamlit run app.py --server.address 0.0.0.0
