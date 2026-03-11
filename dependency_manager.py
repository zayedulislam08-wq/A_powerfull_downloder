import os
import urllib.request
import zipfile
import shutil
from PyQt6.QtCore import QThread, pyqtSignal

class FFmpegDownloaderThread(QThread):
    """
    Downloads FFmpeg in the background silently.
    If the binaries already exist in AppData, it skips downloading.
    """
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    finished = pyqtSignal(bool, str) # success, message

    def __init__(self):
        super().__init__()
        self.appdata_dir = os.path.join(os.environ.get('APPDATA', ''), 'PowerfulDownloader')
        self.bin_dir = os.path.join(self.appdata_dir, 'bin')
        self.ffmpeg_path = os.path.join(self.bin_dir, 'ffmpeg.exe')
        self.ffprobe_path = os.path.join(self.bin_dir, 'ffprobe.exe')

    def run(self):
        try:
            # Check if already installed
            if os.path.exists(self.ffmpeg_path) and os.path.exists(self.ffprobe_path):
                self.status.emit("FFmpeg is already installed.")
                self.finished.emit(True, "Ready")
                return

            self.status.emit("Starting background download of FFmpeg...")
            os.makedirs(self.bin_dir, exist_ok=True)

            # Using ffbinaries for a smaller ~15MB zip download (perfect for background startup)
            url = "https://github.com/ffbinaries/ffbinaries-prebuilt/releases/download/v4.4.1/ffmpeg-4.4.1-windows-64.zip"
            zip_path = os.path.join(self.appdata_dir, "ffmpeg.zip")

            self.status.emit("Downloading FFmpeg components (this happens only once)...")
            
            def report_progress(block_num, block_size, total_size):
                if total_size > 0:
                    percent = int(block_num * block_size * 100 / total_size)
                    # Cap at 100
                    if percent > 100: percent = 100
                    self.progress.emit(percent)

            urllib.request.urlretrieve(url, zip_path, reporthook=report_progress)

            self.status.emit("Extracting FFmpeg...")
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(self.bin_dir)

            self.status.emit("Cleaning up temporary files...")
            os.remove(zip_path)
            
            # Since ffbinaries doesn't include ffprobe in the same zip, we will download it too
            ffprobe_url = "https://github.com/ffbinaries/ffbinaries-prebuilt/releases/download/v4.4.1/ffprobe-4.4.1-windows-64.zip"
            ffprobe_zip_path = os.path.join(self.appdata_dir, "ffprobe.zip")
            
            self.status.emit("Downloading FFprobe...")
            urllib.request.urlretrieve(ffprobe_url, ffprobe_zip_path)
            
            with zipfile.ZipFile(ffprobe_zip_path, 'r') as zip_ref:
                zip_ref.extractall(self.bin_dir)
                
            os.remove(ffprobe_zip_path)

            self.status.emit("Dependencies ready.")
            self.finished.emit(True, "Successfully prepared dependencies.")

        except Exception as e:
            self.finished.emit(False, f"Failed to download FFmpeg: {str(e)}")

def get_ffmpeg_path():
    """Returns the path to the AppData bin folder where FFmpeg is stored."""
    appdata_dir = os.path.join(os.environ.get('APPDATA', ''), 'PowerfulDownloader')
    bin_dir = os.path.join(appdata_dir, 'bin')
    # If the file exists, return the directory for yt-dlp to use
    if os.path.exists(os.path.join(bin_dir, 'ffmpeg.exe')):
        return bin_dir
    # Fallback to local 'sys._MEIPASS' or current directory if background download isn't finished
    import sys
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return base_path
