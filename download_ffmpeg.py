import os
import urllib.request
import zipfile
import shutil

url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
zip_path = "ffmpeg.zip"
extract_dir = "ffmpeg_extracted"

print("Downloading FFmpeg...")
urllib.request.urlretrieve(url, zip_path)

print("Extracting...")
with zipfile.ZipFile(zip_path, 'r') as zip_ref:
    zip_ref.extractall(extract_dir)

print("Moving binaries...")
# The zip contains a folder like 'ffmpeg-master-latest-win64-gpl/bin/'
for root, dirs, files in os.walk(extract_dir):
    for file in files:
        if file in ("ffmpeg.exe", "ffprobe.exe"):
            shutil.move(os.path.join(root, file), os.path.join(".", file))

print("Cleaning up...")
os.remove(zip_path)
shutil.rmtree(extract_dir)

print("Done! ffmpeg.exe and ffprobe.exe are now in the project directory.")
