@echo off
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
  echo Не найдено виртуальное окружение backend\.venv
  echo Создайте его: python -m venv .venv ^&^& .venv\Scripts\python -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo Запуск Django API на http://127.0.0.1:8001 ...
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8001
