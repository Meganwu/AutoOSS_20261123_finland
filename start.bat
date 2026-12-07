@echo off
rem Start AutoOSS. Double-click this file, or run it from a terminal.
rem Extra arguments are passed on, e.g.:  start.bat --port 8080
cd /d "%~dp0"

rem Use the "autooss" conda environment if conda is available.
where conda >nul 2>nul
if %errorlevel%==0 (
    call conda activate autooss
    if errorlevel 1 (
        echo The conda environment "autooss" was not found. Run install.bat first.
        pause
        exit /b 1
    )
)

python run_autooss.py %*
if errorlevel 1 pause
