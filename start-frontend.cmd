@echo off
cd /d "%~dp0frontend"
if not exist "node_modules" (
  echo Устанавливаем зависимости...
  call npm.cmd install
)
echo Запуск интерфейса на http://localhost:5174 ...
call npm.cmd run dev
