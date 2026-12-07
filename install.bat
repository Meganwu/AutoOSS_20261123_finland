@echo off
rem One-time setup: creates the "autooss" conda environment from environment.yml.
rem Needs Anaconda or Miniconda. Run it from the "Anaconda Prompt" if conda is not found.
cd /d "%~dp0"

where conda >nul 2>nul
if not %errorlevel%==0 (
    echo conda was not found. Install Miniconda, then run this file from the Anaconda Prompt.
    pause
    exit /b 1
)

call conda env create -f environment.yml
if errorlevel 1 (
    echo.
    echo If the environment already exists, update it with:
    echo     conda env update -n autooss -f environment.yml
)
pause
