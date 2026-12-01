@echo off
REM Sobe o Shopping das Impressoras localmente (Windows). Uso: run.bat [porta]
cd /d "%~dp0"
set PORT=%1
if "%PORT%"=="" set PORT=8000
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul || (echo Instale o Python 3.11+ em https://www.python.org/downloads/ marcando "Add to PATH" & pause & exit /b 1)
if not exist .venv (
  echo ^>^> Criando ambiente virtual
  %PY% -m venv .venv
)
call .venv\Scripts\activate.bat
echo ^>^> Instalando dependencias
python -m pip install -q --upgrade pip
pip install -q -r requirements-local.txt
if not exist .env copy .env.example.local .env >nul
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do if not "%%b"=="" set "%%a=%%b"
python manage.py migrate -v0
if not exist .seeded (
  echo ^>^> Criando dados de demonstracao
  python manage.py seed_demo && type nul > .seeded
)
echo.
echo   Loja:   http://localhost:%PORT%
echo   Painel: http://localhost:%PORT%/painel  (admin / admin123)
echo.
python manage.py runserver 0.0.0.0:%PORT%
