@echo off
start "Losebet backend" cmd /k "%~dp0start-backend.cmd"
start "Losebet frontend" cmd /k "%~dp0start-frontend.cmd"
echo Открываем http://localhost:5174 ...
timeout /t 4 /nobreak >nul
start "" http://localhost:5174
