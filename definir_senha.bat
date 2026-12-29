@echo off
cd /d "%~dp0"
echo Escreva a senha na janela que vai abrir (uma linha so), salve e feche.
if not exist senha.txt type nul > senha.txt
notepad senha.txt
echo.
echo Agora abra o arquivo abrir_pagina.bat para a senha valer.
pause
