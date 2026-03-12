@echo off
cd /d "d:\A_powerfull_downloder\Powerful_Downloader"

echo =========================================
echo  Powerful Downloader - PyInstaller Build
echo =========================================
echo.

if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
    echo [OK] Virtual Environment Activated.
) else (
    echo [WARNING] venv not found. Make sure pyinstaller is installed.
)

echo.
echo Installing build dependencies...
pip install -r dependencies.txt
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to install project dependencies!
    pause
    exit /b %errorlevel%
)

echo.
echo Installing PyInstaller if missing...
pip install pyinstaller
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to install PyInstaller!
    pause
    exit /b %errorlevel%
)

echo.
echo Building EXE using app.spec...
pyinstaller --clean -y app.spec

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] PyInstaller build failed!
    pause
    exit /b %errorlevel%
)

echo.
echo [SUCCESS] Build Complete! Executable is in the "dist\Powerful_Downloader" folder.
pause
