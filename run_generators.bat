@echo off
cd /d "d:\A_powerfull_downloder\Powerful_Downloader"
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
)
echo Running create_icon.py...
python create_icon.py > icon_log.txt 2>&1
echo Running download_ffmpeg.py...
python download_ffmpeg.py > ffmpeg_log.txt 2>&1
echo Done.
