@echo off
chcp 65001 >nul
cd /d "%~dp0"
where docker >nul 2>nul
if errorlevel 1 goto nodocker
docker compose up --build -d
if errorlevel 1 goto err
timeout /t 3 /nobreak >nul
start "" http://localhost:8001
echo Losebet запущен: http://localhost:8001
echo Остановить: stop-docker.cmd
pause
exit /b 0

:nodocker
echo Docker не найден. Установите Docker Desktop и перезапустите start-docker.cmd.
pause
exit /b 1

:err
echo Не удалось запустить контейнеры. Проверьте, что Docker Desktop запущен.
pause
exit /b 1
