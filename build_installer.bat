@echo off
cd /d "d:\A_powerfull_downloder\Powerful_Downloader"

echo ==========================================
echo   Powerful Downloader - Installer Build
echo ==========================================
echo.

set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"

if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
    echo [OK] Virtual Environment Activated.
) else (
    echo [ERROR] venv not found. Installer build expects the project virtual environment.
    pause
    exit /b 1
)

if not exist "%ISCC%" (
    echo [ERROR] Inno Setup is not installed or not found at:
    echo "%ISCC%"
    echo Please install it from https://jrsoftware.org/isdl.php
    pause
    exit /b 1
)

echo Incrementing version...
python increment_version.py
if %errorlevel% neq 0 (
    echo [ERROR] Failed to increment version.
    pause
    exit /b %errorlevel%
)

if not exist "dist\Powerful_Downloader\Powerful_Downloader.exe" (
    echo Dist build not found. Building EXE first...
    pyinstaller --clean -y app.spec
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] EXE build failed!
        pause
        exit /b %errorlevel%
    )
)

echo Compiling setup_script.iss...
"%ISCC%" setup_script.iss

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Inno Setup build failed!
    pause
    exit /b %errorlevel%
)

echo.
echo [SUCCESS] Installer Built Successfully!
echo You can find the setup file inside the "Output" folder.
pause
