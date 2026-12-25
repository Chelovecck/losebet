@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 goto no_python
where npm.cmd >nul 2>nul
if errorlevel 1 goto no_node

echo [1/4] Виртуальное окружение и зависимости backend...
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto fail
if not exist ".env" copy /y ".env.example" ".env" >nul

echo [2/4] База данных...
set "PSQL="
where psql >nul 2>nul && set "PSQL=psql"
if not defined PSQL if exist "C:\Program Files\PostgreSQL\18\bin\psql.exe" set "PSQL=C:\Program Files\PostgreSQL\18\bin\psql.exe"
if not defined PSQL if exist "C:\Program Files\PostgreSQL\17\bin\psql.exe" set "PSQL=C:\Program Files\PostgreSQL\17\bin\psql.exe"
if not defined PSQL if exist "C:\Program Files\PostgreSQL\16\bin\psql.exe" set "PSQL=C:\Program Files\PostgreSQL\16\bin\psql.exe"
if not defined PSQL goto use_sqlite

set /p "PGPASS=Введите пароль пользователя postgres (по умолчанию postgres): "
if "%PGPASS%"=="" set "PGPASS=postgres"
set "PGPASSWORD=%PGPASS%"
"%PSQL%" -U postgres -h localhost -c "SELECT 1" >nul 2>nul
if errorlevel 1 goto use_sqlite
"%PSQL%" -U postgres -h localhost -tc "SELECT 1 FROM pg_roles WHERE rolname='esports_user'" 2>nul | findstr "1" >nul
if errorlevel 1 "%PSQL%" -U postgres -h localhost -c "CREATE ROLE esports_user LOGIN PASSWORD 'esports_pass' CREATEDB;" >nul 2>nul
"%PSQL%" -U postgres -h localhost -tc "SELECT 1 FROM pg_database WHERE datname='esports_tournaments_db'" 2>nul | findstr "1" >nul
if errorlevel 1 "%PSQL%" -U postgres -h localhost -c "CREATE DATABASE esports_tournaments_db OWNER esports_user ENCODING 'UTF8';" >nul 2>nul
"%PSQL%" -U postgres -h localhost -d esports_tournaments_db -c "SELECT 1" >nul 2>nul
if errorlevel 1 goto use_sqlite
"%PSQL%" -U postgres -h localhost -d esports_tournaments_db -c "GRANT ALL ON SCHEMA public TO esports_user;" >nul 2>nul
goto migrate

:use_sqlite
echo PostgreSQL недоступен — используется SQLite (backend\db.sqlite3).
".venv\Scripts\python.exe" -c "from pathlib import Path; p=Path('.env'); t=p.read_text(encoding='utf-8'); t=t.replace('DB_ENGINE=django.db.backends.postgresql','DB_ENGINE=django.db.backends.sqlite3').replace('DB_NAME=esports_tournaments_db','DB_NAME=db.sqlite3'); p.write_text(t, encoding='utf-8')"

:migrate
echo [3/4] Миграции и демо-данные...
".venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 goto fail
".venv\Scripts\python.exe" manage.py seed_demo >nul

echo [4/4] Сборка клиентской части...
cd /d "%~dp0frontend"
call npm.cmd install --no-audit --no-fund
if errorlevel 1 goto fail
call npm.cmd run build
if errorlevel 1 goto fail

echo.
echo Готово. Запуск: start-prod.cmd (только Django, http://127.0.0.1:8001)
echo или start-all.cmd (Django + Vite, http://localhost:5174).
echo Для запуска в Docker: start-docker.cmd
pause
exit /b 0

:no_python
echo Не найден Python. Установите Python 3.12+ и добавьте его в PATH.
pause
exit /b 1

:no_node
echo Не найден Node.js/npm. Установите Node.js 20+ и добавьте его в PATH.
pause
exit /b 1

:fail
echo Ошибка на одном из шагов установки. Исправьте и запустите setup.cmd снова.
pause
exit /b 1
