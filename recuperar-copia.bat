@echo off
title Copia do historico
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" -X utf8 copia.py recuperar
echo.
pause
