@echo off
rem Faz a pagina ligar sozinha, sem janela, quando voce entra no Windows.
cd /d "%~dp0"
powershell -NoProfile -Command "$a = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Startup')) 'Pagina de compatibilidades.lnk')); $a.TargetPath = Join-Path $PWD '.venv\Scripts\pythonw.exe'; $a.Arguments = 'servidor.py'; $a.WorkingDirectory = $PWD.Path; $a.Save()"
if errorlevel 1 (echo Nao consegui criar o atalho.) else (echo Pronto. Para desfazer, abra nao_iniciar_com_windows.bat)
pause
