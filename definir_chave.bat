@echo off
cd /d "%~dp0"
echo Cole a chave (token) do site fipe.api.br na janela que vai abrir,
echo em uma linha so. Salve e feche. Nao mostre essa chave para ninguem.
if not exist fipe_chave.txt type nul > fipe_chave.txt
notepad fipe_chave.txt
echo.
echo Pronto. A pagina passa a usar a chave na proxima tentativa de download.
echo Para tentar agora, abra o arquivo abrir_pagina.bat.
pause
