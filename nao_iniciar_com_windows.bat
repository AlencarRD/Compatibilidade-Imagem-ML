@echo off
powershell -NoProfile -Command "Remove-Item (Join-Path ([Environment]::GetFolderPath('Startup')) 'Pagina de compatibilidades.lnk') -ErrorAction SilentlyContinue"
echo A pagina nao vai mais ligar sozinha.
pause
