@echo off
cd /d "d:\A_powerfull_downloder\Powerful_Downloader"
echo Starting Power Downloader...
python main.py 2>&1
if %errorlevel% neq 0 (
    echo.
    echo *** APP CRASHED with error code %errorlevel% ***
    pause
)
