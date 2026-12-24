@echo off
setlocal
title Model Inventory V2

REM ==========================================
REM PROJECT CONFIGURATION
REM ==========================================
set "PROJECT_ROOT=%~dp0"
set "VENV_DIR=%PROJECT_ROOT%.venv"
set "VENV_PYTHON=%VENV_DIR%\Scripts\python.exe"
set "REQUIREMENTS=%PROJECT_ROOT%ModelInventory\requirements.txt"
set "APP_FILE=%PROJECT_ROOT%ModelInventory\v2\app\model_inventory_v2.py"

cd /d "%PROJECT_ROOT%"

echo ==========================================
echo       MODEL INVENTORY V2
echo ==========================================
echo.

REM ==========================================
REM CHECK REQUIRED FILES
REM ==========================================
if not exist "%REQUIREMENTS%" (
    echo [ERROR] Cannot find requirements.txt
    echo "%REQUIREMENTS%"
    pause
    exit /b 1
)

if not exist "%APP_FILE%" (
    echo [ERROR] Cannot find V2 application
    echo "%APP_FILE%"
    pause
    exit /b 1
)

REM ==========================================
REM CREATE VIRTUAL ENVIRONMENT IF NEEDED
REM ==========================================
if not exist "%VENV_PYTHON%" (
    echo [INFO] Virtual environment not found.
    echo [INFO] Creating Python 3.12 virtual environment...
    echo.

    where py >nul 2>nul
    if not errorlevel 1 (
        py -3.12 -m venv "%VENV_DIR%"
        if errorlevel 1 goto PYTHON_ERROR
    ) else (
        where python >nul 2>nul
        if errorlevel 1 goto PYTHON_ERROR

        python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)"
        if errorlevel 1 goto PYTHON_ERROR

        python -m venv "%VENV_DIR%"
        if errorlevel 1 goto PYTHON_ERROR
    )
)

REM ==========================================
REM VERIFY VIRTUAL ENVIRONMENT
REM ==========================================
if not exist "%VENV_PYTHON%" (
    echo [ERROR] Virtual environment creation failed.
    pause
    exit /b 1
)

"%VENV_PYTHON%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)"
if errorlevel 1 (
    echo [ERROR] The virtual environment must use Python 3.12.
    pause
    exit /b 1
)

REM ==========================================
REM INSTALL REQUIRED LIBRARIES
REM ==========================================
echo.
echo [INFO] Checking and installing required libraries...
echo.

"%VENV_PYTHON%" -m pip install --disable-pip-version-check -r "%REQUIREMENTS%"

if errorlevel 1 (
    echo.
    echo [ERROR] Failed to install required libraries.
    echo Please check your Internet connection.
    pause
    exit /b 1
)

REM ==========================================
if not defined MODEL_INVENTORY_DB_PATH set "MODEL_INVENTORY_DB_PATH=%PROJECT_ROOT%ModelInventory\v2\data\model_inventory_prod.db"
"%VENV_PYTHON%" "%PROJECT_ROOT%ModelInventory\v2\scripts\setup_db.py" --clean --db "%MODEL_INVENTORY_DB_PATH%"
if errorlevel 1 (
    pause
    exit /b 1
)

REM LAUNCH APPLICATION
REM ==========================================
echo.
echo ==========================================
echo [INFO] Starting Model Inventory V2...
echo ==========================================
echo.
echo Keep this window open while using the application.
echo To stop the application, press Ctrl+C.
echo.

"%VENV_PYTHON%" -m streamlit run "%APP_FILE%"

echo.
echo Application has stopped.
pause
exit /b 0

REM ==========================================
REM PYTHON ERROR
REM ==========================================
:PYTHON_ERROR
echo.
echo [ERROR] Python 3.12 is not available.
echo Please install Python 3.12 and try again.
echo.
pause
exit /b 1