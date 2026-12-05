@echo off
rem Abre la interfaz NBA en el navegador (cerrar esta ventana para pararla)
cd /d "%~dp0"
py -m streamlit run app.py --server.address 0.0.0.0 --client.toolbarMode minimal --theme.base dark --theme.primaryColor "#2ee59d"
