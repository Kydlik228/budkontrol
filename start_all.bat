@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "backend\.env" (
    copy "backend\.env.example" "backend\.env" >nul
    echo.
    echo [!] Створено файл backend\.env — впишіть BOT_TOKEN від @BotFather і запустіть start_all.bat ще раз.
    echo.
    pause
    exit /b 1
)

poetry -P backend install

pushd frontend
call npm install
call npm run build
popd

poetry -P backend run python run_all.py

echo.
pause
