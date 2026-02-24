@echo off
REM Build script for Finance Dashboard
REM Creates a standalone executable using PyInstaller with a clean venv

setlocal enabledelayedexpansion

echo ========================================
echo Finance Dashboard Build Script
echo ========================================
echo.

REM Configuration
set VENV_DIR=build_venv
set REQUIREMENTS=requirements-build.txt
set SPEC_FILE=src\FinanceDashboard.spec

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Clean previous builds
echo Cleaning previous builds...
if exist "build" rmdir /s /q "build"
if exist "dist\FinanceDashboard.exe" del /q "dist\FinanceDashboard.exe"

REM Create or recreate virtual environment
echo.
echo Setting up clean virtual environment...
if exist "%VENV_DIR%" (
    echo Removing existing venv...
    rmdir /s /q "%VENV_DIR%"
)

echo Creating new virtual environment...
python -m venv "%VENV_DIR%"
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

REM Activate virtual environment
echo Activating virtual environment...
call "%VENV_DIR%\Scripts\activate.bat"
if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)

REM Upgrade pip in venv
echo.
echo Upgrading pip...
python -m pip install --upgrade pip --quiet

REM Install only build requirements
echo.
echo Installing build dependencies...
echo (This may take a few minutes on first run)
echo.
pip install -r "%REQUIREMENTS%" --quiet
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    call deactivate
    pause
    exit /b 1
)

REM Run PyInstaller with the spec file
echo.
echo Building executable...
echo.
python -m PyInstaller --clean "%SPEC_FILE%"

if errorlevel 1 (
    echo.
    echo ========================================
    echo BUILD FAILED
    echo ========================================
    call deactivate
    pause
    exit /b 1
)

REM Deactivate virtual environment
call deactivate

echo.
echo ========================================
echo BUILD SUCCESSFUL
echo ========================================
echo.
echo Executable created at: dist\FinanceDashboard.exe
echo.

REM Check if executable was created
if exist "dist\FinanceDashboard.exe" (
    echo File size:
    for %%A in ("dist\FinanceDashboard.exe") do (
        set size=%%~zA
        set /a sizeMB=!size! / 1048576
        echo !size! bytes ^(!sizeMB! MB^)
    )
)

echo.
echo Note: The build_venv folder can be deleted to save space.
echo       It will be recreated on next build.
echo.
pause
