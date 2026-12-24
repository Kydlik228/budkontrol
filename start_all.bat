@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo.
    echo [!] Створено файл .env — впишіть BOT_TOKEN від @BotFather і запустіть start_all.bat ще раз.
    echo.
    pause
    exit /b 1
)

where py >nul 2>nul
if %errorlevel%==0 (
    py run_all.py
    goto :end
)

python run_all.py

:end
echo.
pause
