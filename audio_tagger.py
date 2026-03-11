"""
audio_tagger.py — MP3 ID3 Tag Writer using Mutagen
Adds title, artist, album, and cover art to downloaded MP3 files.
"""
import os
import requests
from mutagen.id3 import ID3, TIT2, TPE1, TALB, APIC, ID3NoHeaderError


def tag_mp3(file_path: str, title: str = "", artist: str = "", album: str = "", thumbnail_url: str = ""):
    """
    Write ID3 tags to an MP3 file.

    Args:
        file_path:      Absolute path to the .mp3 file.
        title:          Song / video title.
        artist:         Artist or channel name.
        album:          Album name (optional, falls back to artist).
        thumbnail_url:  URL of the thumbnail image to embed as cover art.
    """
    if not os.path.exists(file_path):
        return

    try:
        try:
            tags = ID3(file_path)
        except ID3NoHeaderError:
            tags = ID3()

        if title:
            tags["TIT2"] = TIT2(encoding=3, text=title)
        if artist:
            tags["TPE1"] = TPE1(encoding=3, text=artist)
        if album:
            tags["TALB"] = TALB(encoding=3, text=album)
        elif artist:
            tags["TALB"] = TALB(encoding=3, text=artist)

        # Embed cover art if thumbnail URL is provided
        if thumbnail_url:
            try:
                resp = requests.get(thumbnail_url, timeout=10)
                if resp.status_code == 200:
                    content_type = resp.headers.get("Content-Type", "").lower()
                    if "png" in content_type:
                        mime = "image/png"
                    else:
                        mime = "image/jpeg" # fallback for most MP3 players
                        
                    tags["APIC"] = APIC(
                        encoding=3,
                        mime=mime,
                        type=3,          # 3 = Front cover
                        desc="Cover",
                        data=resp.content
                    )
            except Exception:
                pass  # Skip cover art silently if it fails

        tags.save(file_path, v2_version=3)

    except Exception as e:
        print(f"[audio_tagger] Could not tag {file_path}: {e}")
