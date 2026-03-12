import sys
import os
import yt_dlp
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl, QTimer, QSize
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                             QSlider, QStyle, QSizePolicy)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings


class PlaylistFetcherThread(QThread):
    """Fetches list of videos from a playlist URL."""
    playlist_ready = pyqtSignal(list, str) # List of dicts, playlist title
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            ydl_opts = {
                'extract_flat': 'in_playlist',
                'quiet': True,
                'no_warnings': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

                if 'entries' in info:
                    playlist_title = info.get('title', 'Unknown Playlist')
                    entries = list(info['entries'])
                    self.playlist_ready.emit(entries, playlist_title)
                else:
                    # It's a single video! Treat it as a 1-item playlist
                    title = info.get('title', 'Single Video')
                    vid_url = info.get('url', self.url)
                    vid_id = info.get('id', '')
                    if not vid_url.startswith('http'):
                        vid_url = f"https://www.youtube.com/watch?v={vid_id}"

                    single_entry = {
                        'title': title,
                        'url': vid_url,
                        'id': vid_id
                    }
                    self.playlist_ready.emit([single_entry], title)
        except Exception as e:
            self.error.emit(str(e))


class StreamUrlFetcherThread(QThread):
    """Fetches the direct WEBM streaming URL and available resolutions."""
    stream_url_ready = pyqtSignal(str, str, list, bool) # video_url, title, res_list, is_audio_only
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            # We want an open-source WEBM format because PyQt6-WebEngine
            # does not compile with proprietary H264/MP4 codecs by default.
            ydl_opts = {
                'format': 'bestvideo[ext=webm]+bestaudio[ext=webm]/best[ext=webm]/bestaudio/best',
                'quiet': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

                stream_url = info.get('url')
                resolutions = []
                is_audio_only = False

                if 'formats' in info:
                    # Extract available resolutions for the UI dropdown
                    for f in info['formats']:
                        res = f.get('format_note') or f.get('height')
                        if res and (isinstance(res, int) or 'p' in str(res)):
                            r_str = f"{res}p" if isinstance(res, int) else str(res)
                            if r_str not in resolutions:
                                resolutions.append(r_str)

                    # Handling format extraction to get the single direct playable URL
                    if not stream_url:
                        for f in reversed(info['formats']):
                            # First try for a good webm video with audio
                            if f.get('ext') == 'webm' and f.get('vcodec') != 'none' and f.get('acodec') != 'none':
                                stream_url = f.get('url')
                                break
                        if not stream_url: # fallback to any video
                             for f in reversed(info['formats']):
                                if (f.get('ext') == 'webm' or f.get('ext') == 'mp4') and f.get('vcodec') != 'none':
                                    stream_url = f.get('url')
                                    break
                        if not stream_url: # fallback to audio only
                            for f in reversed(info['formats']):
                                if f.get('acodec') != 'none' and f.get('vcodec') == 'none':
                                    stream_url = f.get('url')
                                    is_audio_only = True
                                    break

                # If the chosen stream has no vcodec, it's audio only
                if stream_url:
                    for f in info.get('formats', []):
                        if f.get('url') == stream_url and f.get('vcodec') == 'none':
                            is_audio_only = True

                title = info.get('title', 'Unknown Video')
                resolutions.reverse() # Higher resolutions first

                if not resolutions and is_audio_only:
                    resolutions = ["Audio Only"]

                if stream_url:
                    self.stream_url_ready.emit(stream_url, title, resolutions, is_audio_only)
                else:
                    self.error.emit("Could not extract playable stream URL.")
        except Exception as e:
            self.error.emit(str(e))


class AdFreeVideoPlayer(QWidget):
    """
    A custom video player widget that uses QWebEngineView but only loads the raw
    direct MP4 video stream inside a clean, minimal HTML template. NO ADS.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        self.web_view = QWebEngineView()
        # Optimize web engine
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)

        # Transparent/Black background
        self.web_view.setStyleSheet("background-color: black;")
        self.layout.addWidget(self.web_view)

        # Build custom UI (for aesthetics, currently web_view has default HTML5 controls)
        # We will use HTML5 native video controls because they are clean and work perfectly in WebEngine.

        self.is_playing = False

    def load_stream(self, stream_url, title="", is_audio_only=False):
        # We create a simple HTML string that embeds the video stream and auto-plays it.
        # This completely Bypasses YouTube website. No Ads whatsoever.
        # Using professional Plyr.js layer over it.

        media_tag = f"""
            <video id="player" controls autoplay name="media">
                <source src="{stream_url}" type="video/webm">
                <source src="{stream_url}" type="video/mp4">
            </video>
        """

        if is_audio_only:
            # If it's an audio file, wrap it in an audio tag for a compact music player UI
            media_tag = f"""
            <div style="width: 80%; max-width: 600px; background: #1a1a1a; padding: 20px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.5); text-align: center;">
                <h3 style="color: #fff; margin-bottom: 20px; font-weight: 500;">ðŸŽµ {title}</h3>
                <audio id="player" controls autoplay name="media">
                    <source src="{stream_url}" type="audio/mp3">
                    <source src="{stream_url}" type="audio/m4a">
                    <source src="{stream_url}" type="audio/webm">
                </audio>
            </div>
            """

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body, html {{
                    margin: 0; padding: 0; width: 100%; height: 100%;
                    background-color: black;
                    display: flex; justify-content: center; align-items: center;
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    overflow: hidden;
                }}
                /* Make plyr fill perfectly container */
                :root {{ --plyr-color-main: #3498db; }}
                .plyr {{ width: 100%; height: 100%; outline: none; border: none; }}
            </style>
            <!-- Plyr CSS -->
            <link rel="stylesheet" href="https://cdn.plyr.io/3.7.8/plyr.css" />
        </head>
        <body>
            {media_tag}
            <!-- Plyr JS -->
            <script src="https://cdn.plyr.io/3.7.8/plyr.polyfilled.js"></script>
            <script>
                const player = new Plyr('#player', {{
                    autoplay: true,
                    volume: 0.5,
                    controls: ['play-large', 'play', 'progress', 'current-time', 'mute', 'volume', 'captions', 'settings', 'pip', 'airplay', 'fullscreen']
                }});
                player.play();
            </script>
        </body>
        </html>
        """
        self.web_view.setHtml(html_content, QUrl("http://localhost"))
        self.is_playing = True

    def stop_playback(self):
        self.web_view.setHtml("<html><body style='background:black;'></body></html>")
        self.is_playing = False
