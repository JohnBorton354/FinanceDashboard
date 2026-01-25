@echo off
REM Build script for Finance Dashboard
REM Creates a standalone executable using PyInstaller

echo ========================================
echo Finance Dashboard Build Script
echo ========================================
echo.

REM Check if PyInstaller is installed
pip show PyInstaller >nul 2>&1
if errorlevel 1 (
    echo PyInstaller not found. Installing...
    python -m pip install PyInstaller
    if errorlevel 1 (
        echo Failed to install PyInstaller
        pause
        exit /b 1
    )
)

REM Clean previous builds
echo Cleaning previous builds...
if exist "build" rmdir /s /q "build"
if exist "dist\FinanceDashboard.exe" del /q "dist\FinanceDashboard.exe"

REM Run PyInstaller with the spec file
echo.
echo Building executable...
echo.
python -m PyInstaller --clean FinanceDashboard.spec

if errorlevel 1 (
    echo.
    echo ========================================
    echo BUILD FAILED
    echo ========================================
    pause
    exit /b 1
)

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
    for %%A in ("dist\FinanceDashboard.exe") do echo %%~zA bytes
)

echo.
pause
