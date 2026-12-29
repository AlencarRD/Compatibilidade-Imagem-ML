@echo off
rem Instala tudo dentro desta pasta. So precisa rodar uma vez (usa internet).
cd /d "%~dp0"
set "UV_PYTHON_INSTALL_DIR=%~dp0.python"
set "UV_CACHE_DIR=%~dp0.cache"
python -m pip install uv || goto erro
python -m uv python install 3.12 --no-bin --no-registry || goto erro
python -m uv venv .venv --python 3.12 --managed-python || goto erro
python -m uv pip install --python .venv\Scripts\python.exe -r requirements.txt || goto erro
exit /b 0
:erro
echo.
echo A instalacao falhou. Tire uma foto desta tela e mande para quem cuida do programa.
pause
exit /b 1
