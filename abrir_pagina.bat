@echo off
rem Liga (ou reinicia) a pagina usada pelos outros computadores.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" call instalar.bat
if not exist ".venv\Scripts\pythonw.exe" exit /b 1
call parar_pagina.bat
start "" ".venv\Scripts\pythonw.exe" servidor.py
timeout /t 5 >nul
if exist endereco.txt type endereco.txt
pause
