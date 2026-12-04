@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -m venv .venv
    if errorlevel 1 goto erro
)
.venv\Scripts\python.exe -c "import django, unfold" >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install -r requirements-lock.txt
    if errorlevel 1 goto erro
)
.venv\Scripts\python.exe scripts\init_env.py
if errorlevel 1 goto erro
.venv\Scripts\python.exe manage.py migrate
if errorlevel 1 goto erro
.venv\Scripts\python.exe manage.py setup_local
if errorlevel 1 goto erro
echo.
echo Abra http://127.0.0.1:8000 no navegador.
echo Para encerrar, pressione Ctrl+C nesta janela.
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
goto fim
:erro
echo.
echo Nao foi possivel iniciar. Confira a mensagem acima e o README.md.
pause
:fim
endlocal
