@echo off
setlocal

REM Run BIDV Model Inventory V2 using the project's local virtual environment.
set "PROJECT_ROOT=%~dp0"
set "VENV_PYTHON=%PROJECT_ROOT%.venv\Scripts\python.exe"
set "APP_FILE=%PROJECT_ROOT%ModelInventory\v2\app\model_inventory_v2.py"

cd /d "%PROJECT_ROOT%"

if not exist "%VENV_PYTHON%" (
    echo [ERROR] Cannot find the project's virtual-environment Python:
    echo "%VENV_PYTHON%"
    echo.
    echo Please check that the .venv folder exists in the project root.
    pause
    exit /b 1
)

if not exist "%APP_FILE%" (
    echo [ERROR] Cannot find the V2 application:
    echo "%APP_FILE%"
    echo.
    pause
    exit /b 1
)

echo Starting BIDV Model Inventory V2...
echo Project: "%PROJECT_ROOT%"
echo App:     "%APP_FILE%"
echo.
echo Keep this window open while using the application.
echo To stop the application, press Ctrl+C in this window.
echo.

"%VENV_PYTHON%" -m streamlit run "%APP_FILE%"

echo.
echo Streamlit has stopped.
pause
endlocal
