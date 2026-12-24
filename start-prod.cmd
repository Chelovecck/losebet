@echo off
cd /d "%~dp0backend"
if not exist "..\frontend\dist\index.html" (
  echo Frontend is not built. Run: cd frontend ^&^& npm install ^&^& npm run build
  pause
  exit /b 1
)
echo Starting Losebet on http://127.0.0.1:8001 ...
start "" http://127.0.0.1:8001
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8001
