import sys
import codecs
if sys.platform == 'win32':
    # Force UTF-8 output but safely handle both str and bytes
    class SafeStreamWriter:
        def __init__(self, stream):
            self.stream = stream
            self.encoding = 'utf-8'
        def write(self, data):
            if isinstance(data, str):
                self.stream.buffer.write(data.encode('utf-8', 'replace'))
            elif isinstance(data, bytes):
                self.stream.buffer.write(data)
            self.stream.flush()
        def flush(self):
            self.stream.flush()
        def __getattr__(self, attr):
            return getattr(self.stream, attr)

    if sys.stdout is not None:
        sys.stdout = SafeStreamWriter(sys.stdout)
    if sys.stderr is not None:
        sys.stderr = SafeStreamWriter(sys.stderr)

import os
import re
import time
import winreg
import yt_dlp
import traceback
import multiprocessing
from plyer import notification
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QProgressBar, QComboBox, QFileDialog, QMessageBox,
                             QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView, QTextEdit,
                             QSystemTrayIcon, QMenu, QSpinBox, QCheckBox, QStyle,
                             QGroupBox, QFormLayout, QGridLayout, QScrollArea, QTimeEdit, QDialog,
                             QSplitter, QListWidget, QListWidgetItem, QAbstractItemView)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QUrl, QSettings, QTime, QDateTime, QPropertyAnimation, QRect, QSize
from PyQt6.QtGui import QDesktopServices, QAction, QIcon
from core_engine import FastDownloader
import database
import audio_tagger
from ux_components import FloatingBubble, BasePanel, MiniProgressRow
from playlist_player import PlaylistFetcherThread, StreamUrlFetcherThread, AdFreeVideoPlayer
from video_analyzer import VideoAnalyzerWidget

def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class ToastWidget(QWidget):
    def __init__(self, url, parent=None):
        super().__init__(parent)
        self.url = url
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.ToolTip)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        layout = QVBoxLayout(self)
        frame = QWidget(self)
        frame.setObjectName("ToastFrame")
        frame.setStyleSheet("""
            #ToastFrame {
                background-color: #2D323C;
                border-radius: 12px;
                border: 2px solid #00E676;
            }
            QLabel { color: #FFFFFF; font-weight: bold; }
            QPushButton {
                background-color: #00E676; color: black;
                border-radius: 6px; padding: 6px; font-weight: bold;
            }
            QPushButton:hover { background-color: #00C853; }
        """)
        
        flayout = QVBoxLayout(frame)
        self.lbl = QLabel("🎬 YouTube Link Detected!")
        flayout.addWidget(self.lbl)
        
        btn_layout = QHBoxLayout()
        self.btn_vid = QPushButton("Download 1080p")
        self.btn_aud = QPushButton("Download MP3")
        self.btn_close = QPushButton("X")
        self.btn_close.setFixedWidth(30)
        self.btn_close.setStyleSheet("background-color: #FF5252; color: white;")
        
        btn_layout.addWidget(self.btn_vid)
        btn_layout.addWidget(self.btn_aud)
        btn_layout.addWidget(self.btn_close)
        flayout.addLayout(btn_layout)
        layout.addWidget(frame)

class ScheduleDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Schedule Download")
        self.setFixedSize(300, 150)
        layout = QVBoxLayout(self)
        
        layout.addWidget(QLabel("Select time to start download:"))
        self.time_edit = QTimeEdit(self)
        self.time_edit.setTime(QTime.currentTime().addSecs(60))
        layout.addWidget(self.time_edit)
        
        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("Schedule")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel.clicked.connect(self.reject)
        
        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

class FormatFetcherThread(QThread):
    formats_ready = pyqtSignal(list)
    video_info = pyqtSignal(str, str, str)   # title, uploader, thumbnail_url
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            ydl_opts = {
                'noplaylist': True, 
                'quiet': True,
                'ffmpeg_location': resource_path('.')
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
                formats = info.get('formats', [])
                
                resolutions = set()
                for f in formats:
                    height = f.get('height')
                    if height and isinstance(height, int) and height >= 144:
                        resolutions.add(f"{height}p")
                
                res_list = sorted(list(resolutions), key=lambda x: int(x[:-1]), reverse=True)
                if not res_list:
                    res_list = ["Best"]
                else:
                    res_list.insert(0, "Best")

                # Emit video metadata
                title     = info.get('title', '')
                uploader  = info.get('uploader', info.get('channel', ''))
                thumb_url = info.get('thumbnail', '')
                self.video_info.emit(title, uploader, thumb_url)
                self.formats_ready.emit(res_list)
        except Exception as e:
            self.error.emit(str(e))


class ThumbnailLoaderThread(QThread):
    """Downloads a thumbnail image from a URL and emits it as QPixmap."""
    thumbnail_ready = pyqtSignal(object)   # QPixmap

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            import requests as _req
            from PyQt6.QtGui import QPixmap
            resp = _req.get(self.url, timeout=10)
            if resp.status_code == 200:
                pix = QPixmap()
                # loadFromData accepts raw bytes directly in PyQt6
                if pix.loadFromData(resp.content):
                    self.thumbnail_ready.emit(pix)
        except Exception:
            pass


class DownloadThread(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(str, str)
    error = pyqtSignal(str)
    status = pyqtSignal(str)
    paused = pyqtSignal(str)

    def __init__(self, url, save_path, download_type, resolution, max_connections=8,
                 speed_limit_mb=0, auto_retry=3, proxy=""):
        super().__init__()
        self.url = url
        self.save_path = save_path
        self.download_type = download_type
        self.resolution = resolution
        self.max_connections = max_connections
        # Convert MB/s to bytes/s (0 = unlimited)
        self.speed_limit_bytes = int(speed_limit_mb * 1024 * 1024) if speed_limit_mb > 0 else 0
        self.auto_retry = auto_retry
        self.proxy = proxy.strip() if proxy else ""
        self.downloader = None
        self._is_cancelled = False
        self.final_filename = "Unknown"
        # Metadata captured from yt-dlp for MP3 tagging
        self._meta_title = ""
        self._meta_artist = ""
        self._meta_thumbnail = ""

    def run(self):
        try:
            if self.download_type == "Normal File":
                self.status.emit("Starting file download...")
                self.downloader = FastDownloader(
                    url=self.url, 
                    num_connections=self.max_connections,
                    save_path=self.save_path,
                    progress_callback=self._progress_hook_normal,
                    finished_callback=self._finished_hook_normal,
                    error_callback=self._error_hook_normal,
                    speed_limit_bytes=self.speed_limit_bytes,
                    proxy=self.proxy if self.proxy else None
                )
                self.downloader.download()
                if self._is_cancelled:
                    self.paused.emit("Download Paused")
            else:
                self.status.emit("Starting media download...")
                # Build common yt-dlp options (retry, speed, proxy)
                common_opts = {
                    'noplaylist': True,
                    'retries': self.auto_retry,
                    'progress_hooks': [self._progress_hook_yt],
                    'outtmpl': os.path.join(self.save_path, '%(title)s.%(ext)s'),
                    'ffmpeg_location': resource_path('.')
                }
                if self.speed_limit_bytes > 0:
                    common_opts['ratelimit'] = self.speed_limit_bytes
                if self.proxy:
                    common_opts['proxy'] = self.proxy

                if self.download_type == "Audio Only (MP3)":
                    ydl_opts = {
                        **common_opts,
                        'format': 'bestaudio/best',
                        'postprocessors': [{
                            'key': 'FFmpegExtractAudio',
                            'preferredcodec': 'mp3',
                            'preferredquality': '192',
                        }],
                    }
                else:
                    res_val = self.resolution.replace("p", "")
                    format_str = f'bestvideo[ext=mp4][height<={res_val}]+bestaudio[ext=m4a]/bestvideo[height<={res_val}]+bestaudio/best' if self.resolution != 'Best' else 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best'
                    ydl_opts = {
                        **common_opts,
                        'format': format_str,
                        'merge_output_format': 'mp4'
                    }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    if self._is_cancelled:
                        self.paused.emit("Download Paused")
                        return
                    info_dict = ydl.extract_info(self.url, download=True)
                    if info_dict is None:
                        raise Exception("Failed to fetch video information. Ensure URL is public and valid.")
                    self.final_filename = ydl.prepare_filename(info_dict)
                    # Capture metadata for MP3 tagging
                    self._meta_title = info_dict.get('title', '')
                    self._meta_artist = info_dict.get('uploader', info_dict.get('channel', ''))
                    self._meta_thumbnail = info_dict.get('thumbnail', '')

                if not self._is_cancelled:
                    if self.download_type == "Audio Only (MP3)":
                        # Find the actual .mp3 file (yt-dlp changes extension after postprocessing)
                        mp3_path = os.path.splitext(self.final_filename)[0] + ".mp3"
                        if os.path.exists(mp3_path):
                            audio_tagger.tag_mp3(
                                file_path=mp3_path,
                                title=self._meta_title,
                                artist=self._meta_artist,
                                thumbnail_url=self._meta_thumbnail
                            )
                            self.finished.emit("Audio Download Complete", os.path.basename(mp3_path))
                        else:
                            self.error.emit(f"MP3 file not found after processing: {os.path.basename(mp3_path)}")
                    else:
                        self.finished.emit("Video Download Complete", os.path.basename(self.final_filename))
        except Exception as e:
            if not self._is_cancelled:
                self.error.emit(str(e))
            else:
                self.paused.emit("Download Paused")

    def _progress_hook_normal(self, downloaded, total):
        self.progress.emit(downloaded, total)

    def _finished_hook_normal(self, file_name):
        self.final_filename = os.path.basename(file_name)
        self.finished.emit(f"Saved: {self.final_filename}", self.final_filename)

    def _error_hook_normal(self, err_msg):
        if not self._is_cancelled:
            self.error.emit(err_msg)

    def _progress_hook_yt(self, d):
        if self._is_cancelled:
            raise Exception("Download paused by user.")
            
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            downloaded = d.get('downloaded_bytes', 0)
            self.progress.emit(downloaded, total)
        elif d['status'] == 'finished':
            self.status.emit("Merging/Processing...")

    def cancel(self):
        self._is_cancelled = True
        if self.downloader:
            self.downloader.cancel()

class DownloaderApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Powerful Downloader")
        self.resize(850, 600)
        self.setGeometry(100, 100, 850, 650)
        self.setWindowIcon(QIcon(resource_path("icon.ico")))

        self.setMinimumSize(450, 450) # Allows making the window smaller left-to-right

        # Load Settings
        self.settings = QSettings("PowerDownloader", "ProApp")
        self.default_save_path = self.settings.value("save_path", os.path.expanduser("~/Downloads"))
        if not os.path.exists(self.default_save_path):
            self.default_save_path = os.path.expanduser("~/Downloads")
        self.default_max_conn = int(self.settings.value("max_conn", 8))
        self.minimize_to_tray = self.settings.value("minimize_tray", "true") == "true"
        self.show_notifications = self.settings.value("notifications", "true") == "true"
        self.run_on_startup = self.settings.value("startup", "false") == "true"
        self.theme = self.settings.value("theme", "Light")
        self.speed_limit = int(self.settings.value("speed_limit", 0))
        self.default_format = self.settings.value("default_format", "Video (YouTube/Social)")
        self.default_res = self.settings.value("default_res", "Best")
        self.auto_retry = int(self.settings.value("auto_retry", 3))
        self.proxy = self.settings.value("proxy", "")
        self.clear_history_exit = self.settings.value("clear_history", "false") == "true"

        # --- Smart Clipboard & Scheduler State ---
        self._last_clipboard = ""
        self._active_toast = None
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        self.schedule_timer = QTimer(self)
        self.schedule_timer.timeout.connect(self.check_scheduled_downloads)
        self.schedule_timer.start(60000) # Check every 60 seconds

        self.apply_theme()

        # UI Redesign components
        self.bubble = FloatingBubble()
        self.popup_panel = BasePanel(is_sticky=False)
        self.sticky_dock = BasePanel(is_sticky=True)
        
        self.bubble.clicked.connect(self.toggle_popup_panel)
        self.bubble.double_clicked.connect(self.show_main_window)
        self.bubble.act_panel.triggered.connect(self.show_main_window)
        self.bubble.act_main.triggered.connect(self.show_main_window)
        self.bubble.act_quit.triggered.connect(self.quit_app)
        self.bubble.dragged_to_edge.connect(self.dock_to_edge)
        
        self.popup_panel.close_requested.connect(self.close_panels_show_bubble)
        self.popup_panel.open_main_requested.connect(self.show_main_window)
        self.popup_panel.download_started.connect(self.start_download_from_panel)
        
        self.sticky_dock.close_requested.connect(self.close_panels_show_bubble)
        self.sticky_dock.open_main_requested.connect(self.show_main_window)
        self.sticky_dock.download_started.connect(self.start_download_from_panel)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.setup_download_tab()
        self.setup_batch_tab()
        self.setup_history_tab()
        self.setup_queue_tab()
        
        # Setup Video Analyzer Tab
        self.analyzer_tab = VideoAnalyzerWidget()
        self.tabs.addTab(self.analyzer_tab, "📊 Video Analyzer")
        
        self.setup_settings_tab()

        self.thread = None
        self.fetch_thread = None
        self.thumbnail_thread = None
        self.current_download_id = None
        self.current_mb_total = 0.0
        # Speed / ETA tracking
        self._last_progress_time = 0.0
        self._last_downloaded_bytes = 0
        # Parallel queue: {queue_id: {'thread':..., 'widget_row':..., ...}}
        self._queue_items = {}
        self._queue_id_counter = 0

        # Batch state
        self.batch_queue = []
        self.is_batch_running = False

        self.url_timer = QTimer()
        self.url_timer.setSingleShot(True)
        self.url_timer.timeout.connect(self.analyze_current_url)
        self.url_input.textChanged.connect(self.on_url_changed)

        QTimer.singleShot(500, self.check_clipboard)
        
        self.tabs.currentChanged.connect(self.on_tab_changed)

        # Setup System Tray
        self.setup_system_tray()

    def show_main_window(self):
        self.settings.setValue("prefer_bubble", "false")
        self.bubble.hide()
        self.popup_panel.hide()
        self.sticky_dock.hide()
        self.showNormal()

    def toggle_popup_panel(self):
        if self.popup_panel.isVisible():
            self.popup_panel.hide()
            self.bubble.show()
        else:
            self.bubble.hide()
            pos = self.bubble.pos()
            self.popup_panel.move(max(0, pos.x() - 250), max(0, pos.y() - 380))
            self.popup_panel.show()

    def dock_to_edge(self):
        self.bubble.hide()
        self.popup_panel.hide()
        screen_geo = self.screen().availableGeometry()
        self.sticky_dock.setGeometry(screen_geo.width() - 280, 0, 280, screen_geo.height())
        self.sticky_dock.show()

    def close_panels_show_bubble(self):
        self.popup_panel.hide()
        self.sticky_dock.hide()
        
        # Position bubble reasonably
        screen_geo = self.screen().availableGeometry()
        self.bubble.move(screen_geo.width() - 80, screen_geo.height() - 100)
        self.bubble.show()

    def start_download_from_panel(self, url, dl_type, res):
        self.tabs.setCurrentWidget(self.queue_tab)
        self.queue_url_input.setText(url)
        self.queue_type_combo.setCurrentText(dl_type)
        res_idx = self.queue_res_combo.findText(res)
        if res_idx >= 0:
            self.queue_res_combo.setCurrentIndex(res_idx)
        self.add_to_queue()

    def update_bubble_badge(self):
        active = sum(1 for it in self._queue_items.values() if it["thread"].isRunning())
        self.bubble.set_badge(active)

    def setup_system_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        # Use a standard icon for the tray
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ArrowDown)
        self.tray_icon.setIcon(icon)

        show_action = QAction("Show App", self)
        quit_action = QAction("Quit", self)
        show_action.triggered.connect(self.showNormal)
        quit_action.triggered.connect(self.quit_app)

        tray_menu = QMenu()
        tray_menu.addAction(show_action)
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.tray_icon_activated)
        self.tray_icon.show()

    def quit_app(self):
        if self.clear_history_exit:
            database.clear_history()
        QApplication.instance().quit()

    def tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()

    def closeEvent(self, event):
        if self.minimize_to_tray:
            event.ignore()
            self.hide()
            if self.show_notifications:
                self.tray_icon.showMessage(
                    "Running in Background",
                    "The Downloader is still running in the system tray.",
                    QSystemTrayIcon.MessageIcon.Information,
                    2000
                )
        else:
            self.quit_app()
            event.accept()

    def send_notification(self, title, message):
        if self.show_notifications:
            try:
                notification.notify(
                    title=title,
                    message=message,
                    app_name="Power Downloader",
                    timeout=5
                )
            except Exception as e:
                print(f"Notification error: {e}")

    def setup_download_tab(self):
        self.download_tab = QWidget()
        layout = QVBoxLayout(self.download_tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # --- URL Row ---
        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste a download URL or YouTube / Social Media link...")
        url_layout.addWidget(QLabel("URL:"))
        url_layout.addWidget(self.url_input)
        layout.addLayout(url_layout)

        # --- Video Info Panel (hidden until a video URL is detected) ---
        self.video_info_box = QGroupBox()
        self.video_info_box.setObjectName("videoInfoBox")
        info_layout = QHBoxLayout(self.video_info_box)
        info_layout.setContentsMargins(10, 8, 10, 8)
        info_layout.setSpacing(14)

        # Thumbnail label (fixed 160 x 90)
        self.thumbnail_label = QLabel()
        self.thumbnail_label.setFixedSize(160, 90)
        self.thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail_label.setStyleSheet(
            "background:#000; border-radius:6px; color:#888; font-size:11px;"
        )
        self.thumbnail_label.setText("Loading...")
        info_layout.addWidget(self.thumbnail_label)

        # Text labels (title / channel)
        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        self.info_title_label = QLabel("")
        self.info_title_label.setWordWrap(True)
        self.info_title_label.setStyleSheet("font-weight:bold; font-size:13px;")
        self.info_channel_label = QLabel("")
        self.info_channel_label.setStyleSheet("font-size:12px; color:#888;")
        text_col.addWidget(self.info_title_label)
        text_col.addWidget(self.info_channel_label)
        text_col.addStretch()
        info_layout.addLayout(text_col, stretch=1)

        self.video_info_box.setVisible(False)
        layout.addWidget(self.video_info_box)

        # --- Type / Resolution Row ---
        options_layout = QHBoxLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Normal File", "Video (YouTube/Social)", "Audio Only (MP3)"])
        self.type_combo.currentTextChanged.connect(self.toggle_resolution)
        
        self.res_combo = QComboBox()
        self.res_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        self.res_combo.setEnabled(False)

        options_layout.addWidget(QLabel("Type:"))
        options_layout.addWidget(self.type_combo)
        options_layout.addWidget(QLabel("Resolution:"))
        options_layout.addWidget(self.res_combo)
        layout.addLayout(options_layout)

        # --- Save Path Row ---
        path_layout = QHBoxLayout()
        self.path_input = QLineEdit(self.default_save_path)
        self.browse_btn = QPushButton("Browse")
        self.browse_btn.clicked.connect(self.browse_path)
        path_layout.addWidget(QLabel("Save To:"))
        path_layout.addWidget(self.path_input)
        path_layout.addWidget(self.browse_btn)
        layout.addLayout(path_layout)

        # --- Status / Progress ---
        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        self.download_btn = QPushButton("⬇️  Start / Resume")
        self.download_btn.clicked.connect(self.start_download)

        self.schedule_btn = QPushButton("🕙  Schedule")
        self.schedule_btn.setObjectName("scheduleBtn")
        self.schedule_btn.clicked.connect(self.schedule_download)
        
        self.pause_btn = QPushButton("⏸  Pause")
        self.pause_btn.setObjectName("pauseBtn")
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self.pause_download)

        btn_layout.addWidget(self.download_btn)
        btn_layout.addWidget(self.schedule_btn)
        btn_layout.addWidget(self.pause_btn)
        layout.addLayout(btn_layout)
        layout.addStretch()

        self.tabs.addTab(self.download_tab, "📥 Downloader")

    def setup_batch_tab(self):
        self.batch_tab = QWidget()
        from PyQt6.QtWidgets import QSplitter, QListWidget, QListWidgetItem, QAbstractItemView
        from PyQt6.QtCore import QSize
        from PyQt6.QtGui import QIcon

        layout = QVBoxLayout(self.batch_tab)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # --- Top Control Bar ---
        top_bar = QHBoxLayout()
        self.batch_url_input = QLineEdit()
        self.batch_url_input.setPlaceholderText("Paste Playlist URL here to view and play...")
        self.fetch_playlist_btn = QPushButton("Load Playlist")
        self.fetch_playlist_btn.clicked.connect(self.load_playlist)
        
        top_bar.addWidget(QLabel("Playlist URL:"))
        top_bar.addWidget(self.batch_url_input, stretch=1)
        top_bar.addWidget(self.fetch_playlist_btn)
        layout.addLayout(top_bar)

        # Download batch options
        options_layout = QHBoxLayout()
        self.batch_type_combo = QComboBox()
        self.batch_type_combo.addItems(["Normal File", "Video (YouTube/Social)", "Audio Only (MP3)"])
        self.batch_type_combo.currentTextChanged.connect(self.toggle_batch_resolution)
        options_layout.addWidget(QLabel("Download Type:"))
        options_layout.addWidget(self.batch_type_combo)

        self.batch_res_combo = QComboBox()
        self.batch_res_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        self.batch_res_combo.setEnabled(False)
        options_layout.addWidget(QLabel("Resolution:"))
        options_layout.addWidget(self.batch_res_combo)

        self.download_single_btn = QPushButton("Download Selected Video")
        self.download_single_btn.clicked.connect(self.download_selected_from_playlist)
        self.download_single_btn.setEnabled(False)

        self.start_batch_btn = QPushButton("Download Full Playlist")
        self.start_batch_btn.clicked.connect(self.start_batch)
        self.stop_batch_btn = QPushButton("Stop")
        self.stop_batch_btn.setEnabled(False)
        self.stop_batch_btn.setObjectName("pauseBtn")
        self.stop_batch_btn.clicked.connect(self.stop_batch)
        
        options_layout.addWidget(self.download_single_btn)
        options_layout.addWidget(self.start_batch_btn)
        options_layout.addWidget(self.stop_batch_btn)
        layout.addLayout(options_layout)

        # Status
        self.batch_status_label = QLabel("Playlist Status: Waiting")
        layout.addWidget(self.batch_status_label)
        
        self.batch_progress_bar = QProgressBar()
        self.batch_progress_bar.setValue(0)
        self.batch_progress_bar.hide()
        layout.addWidget(self.batch_progress_bar)

        # --- Splitter (Left: List, Right: Player) ---
        self.playlist_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Left Panel: Video List
        self.playlist_list = QListWidget()
        self.playlist_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.playlist_list.itemDoubleClicked.connect(self.play_selected_video)
        # Store metadata in items to access url later
        
        # Right Panel: Video Player
        self.video_player = AdFreeVideoPlayer()
        
        self.playlist_splitter.addWidget(self.playlist_list)
        self.playlist_splitter.addWidget(self.video_player)
        
        # Default widths
        self.playlist_splitter.setSizes([250, 500])
        
        layout.addWidget(self.playlist_splitter, stretch=1)

        self.tabs.addTab(self.batch_tab, "📦 Batch/Playlist")

    def load_playlist(self):
        url = self.batch_url_input.text().strip()
        if not url:
            self.batch_status_label.setText("Please enter a valid playlist URL.")
            return
            
        self.playlist_list.clear() # Clear existing
        self.batch_status_label.setText("Fetching playlist entries...")
        self.fetch_playlist_btn.setEnabled(False)
        
        self.playlist_fetcher = PlaylistFetcherThread(url)
        self.playlist_fetcher.playlist_ready.connect(self.on_playlist_fetched)
        self.playlist_fetcher.error.connect(self.on_playlist_error)
        self.playlist_fetcher.start()

    def on_playlist_fetched(self, entries, title):
        self.fetch_playlist_btn.setEnabled(True)
        self.batch_status_label.setText(f"Loaded: {title} ({len(entries)} videos)")
        self.playlist_entries = entries # Save locally
        
        from PyQt6.QtWidgets import QListWidgetItem
        for i, entry in enumerate(entries):
            vid_title = entry.get('title', f"Video {i+1}")
            # YT-DLP extract_flat often returns just the id or a path. We ensure it's a full URL.
            vid_url = entry.get('url', '')
            if not vid_url.startswith('http'):
                vid_id = entry.get('id', '')
                if vid_id:
                    vid_url = f"https://www.youtube.com/watch?v={vid_id}"

            item = QListWidgetItem(f"{i+1}. {vid_title}")
            # PyQt6 requires setting UserRole data this way
            item.setData(Qt.ItemDataRole.UserRole, vid_url)
            self.playlist_list.addItem(item)
            
        self.playlist_list.show()
        
        # If it's a single video, we can auto-select and auto-play it for convenience, but we keep the list shown
        if len(entries) == 1:
            self.start_batch_btn.setEnabled(False) # No need for full playlist download
            item = self.playlist_list.item(0)
            self.playlist_list.setCurrentItem(item)
            self.play_selected_video(item)
            
    def on_playlist_error(self, err):
        self.fetch_playlist_btn.setEnabled(True)
        self.batch_status_label.setText(f"Error fetching playlist: {err}")

    def play_selected_video(self, item):
        vid_url = item.data(Qt.ItemDataRole.UserRole)
        vid_title = item.text()
        
        if not vid_url:
            self.batch_status_label.setText("No URL associated with this item.")
            return
            
        self.download_single_btn.setEnabled(True)
        self.batch_type_combo.setCurrentText("Video (YouTube/Social)")
        
        # Start fetching stream URL
        self.batch_status_label.setText(f"Loading Player & Analyzing Formats for: {vid_title}...")
        if hasattr(self, 'stream_fetcher') and self.stream_fetcher.isRunning():
            self.stream_fetcher.terminate()
            
        self.stream_fetcher = StreamUrlFetcherThread(vid_url)
        self.stream_fetcher.stream_url_ready.connect(self.on_stream_url_ready)
        self.stream_fetcher.error.connect(self.on_stream_url_error)
        self.stream_fetcher.start()

    def on_stream_url_ready(self, stream_url, title, resolutions, is_audio_only):
        self.batch_status_label.setText(f"Playing: {title}")
        self.video_player.load_stream(stream_url, title, is_audio_only)
        
        self.batch_res_combo.clear()
        self.batch_res_combo.addItem("Best")
        if resolutions:
            seen = set()
            valid_res = [x for x in resolutions if not (x in seen or seen.add(x))]
            self.batch_res_combo.addItems(valid_res)
        self.batch_res_combo.setEnabled(True)

    def download_selected_from_playlist(self):
        items = self.playlist_list.selectedItems()
        if not items:
            QMessageBox.warning(self, "Error", "Please select a video from the list first.")
            return
            
        vid_url = items[0].data(Qt.ItemDataRole.UserRole)
        if not vid_url:
            return
            
        self.batch_queue = [vid_url]
        self.is_batch_running = True
        self.start_batch_btn.setEnabled(False)
        self.download_single_btn.setEnabled(False)
        self.stop_batch_btn.setEnabled(True)
        self.batch_url_input.setEnabled(False)
        self.fetch_playlist_btn.setEnabled(False)
        self.process_next_batch_item()
        
    def on_stream_url_error(self, err):
        self.batch_status_label.setText(f"Error buffering video: {err}")

    def toggle_batch_resolution(self, text):
        self.batch_res_combo.setEnabled(text == "Video (YouTube/Social)")

    def setup_history_tab(self):
        self.history_tab = QWidget()
        layout = QVBoxLayout(self.history_tab)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(8)

        # --- Search / Filter Row ---
        filter_layout = QHBoxLayout()
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("🔍  Search by filename or URL...")
        self.history_search.textChanged.connect(self.filter_history)
        self.history_status_filter = QComboBox()
        self.history_status_filter.addItems(["All", "Completed", "Downloading", "Failed", "Paused"])
        self.history_status_filter.currentTextChanged.connect(self.filter_history)
        filter_layout.addWidget(self.history_search, stretch=3)
        filter_layout.addWidget(QLabel("Status:"))
        filter_layout.addWidget(self.history_status_filter)
        layout.addLayout(filter_layout)

        # --- Table ---
        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(["ID", "File Name", "Status", "Size (MB)", "Date", "URL"])
        header = self.history_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.setAlternatingRowColors(True)
        layout.addWidget(self.history_table)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.clicked.connect(self.load_history)
        self.open_folder_btn = QPushButton("📂 Open Folder")
        self.open_folder_btn.clicked.connect(self.open_download_folder)
        self.redownload_btn = QPushButton("⬇️ Re-Download")
        self.redownload_btn.clicked.connect(self.redownload_selected)
        self.delete_history_btn = QPushButton("🗑️ Delete Selected")
        self.delete_history_btn.setObjectName("pauseBtn")
        self.delete_history_btn.clicked.connect(self.delete_history_item)
        
        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addWidget(self.open_folder_btn)
        btn_layout.addWidget(self.redownload_btn)
        btn_layout.addWidget(self.delete_history_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.tabs.addTab(self.history_tab, "🗂️ History")

    def filter_history(self):
        """Live filter the history table by search text and status combo."""
        search = self.history_search.text().lower()
        status_filter = self.history_status_filter.currentText()
        for row in range(self.history_table.rowCount()):
            fname = (self.history_table.item(row, 1).text() if self.history_table.item(row, 1) else "").lower()
            url   = (self.history_table.item(row, 5).text() if self.history_table.item(row, 5) else "").lower()
            status = (self.history_table.item(row, 2).text() if self.history_table.item(row, 2) else "")
            text_match   = (not search) or (search in fname) or (search in url)
            status_match = (status_filter == "All") or (status == status_filter)
            self.history_table.setRowHidden(row, not (text_match and status_match))

    # ---------------------------------------------------------------
    #  ⚡ PARALLEL ACTIVE DOWNLOADS QUEUE TAB
    # ---------------------------------------------------------------
    def setup_queue_tab(self):
        self.queue_tab = QWidget()
        outer_layout = QVBoxLayout(self.queue_tab)
        outer_layout.setContentsMargins(15, 15, 15, 10)
        outer_layout.setSpacing(10)

        # Header row: URL input + Add button
        add_row = QHBoxLayout()
        self.queue_url_input = QLineEdit()
        self.queue_url_input.setPlaceholderText("Paste URL to add to parallel queue...")
        add_row.addWidget(self.queue_url_input)
        self.queue_type_combo = QComboBox()
        self.queue_type_combo.addItems(["Normal File", "Video (YouTube/Social)", "Audio Only (MP3)"])
        add_row.addWidget(self.queue_type_combo)
        self.queue_res_combo = QComboBox()
        self.queue_res_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        add_row.addWidget(self.queue_res_combo)
        add_queue_btn = QPushButton("➕  Add & Start")
        add_queue_btn.clicked.connect(self.add_to_queue)
        add_row.addWidget(add_queue_btn)
        outer_layout.addLayout(add_row)

        outer_layout.addWidget(QLabel("Active Downloads:"))

        # Scrollable area for dynamic download rows
        self.queue_scroll = QScrollArea()
        self.queue_scroll.setWidgetResizable(True)
        self.queue_inner = QWidget()
        self.queue_inner_layout = QVBoxLayout(self.queue_inner)
        self.queue_inner_layout.setSpacing(6)
        self.queue_inner_layout.addStretch()
        self.queue_scroll.setWidget(self.queue_inner)
        outer_layout.addWidget(self.queue_scroll)

        self.tabs.addTab(self.queue_tab, "⚡ Queue")

    def add_to_queue(self):
        """Start a new parallel download and add a live progress row to the Queue tab."""
        url = self.queue_url_input.text().strip()
        if not url or not re.match(r'^https?://', url, re.IGNORECASE):
            QMessageBox.warning(self, "Invalid URL", "Enter a valid http/https URL.")
            return

        qid = self._queue_id_counter
        self._queue_id_counter += 1
        d_type = self.queue_type_combo.currentText()
        res    = self.queue_res_combo.currentText()
        short_name = os.path.basename(url.split("?")[0]) or url[:40]

        # --- Build one queue row widget ---
        row_widget = QWidget()
        row_widget.setObjectName("queueRow")
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(10, 6, 10, 6)
        row_layout.setSpacing(8)

        name_label = QLabel(short_name[:50])
        name_label.setMinimumWidth(180)
        name_label.setWordWrap(False)
        prog_bar = QProgressBar()
        prog_bar.setValue(0)
        prog_bar.setMinimumWidth(140)
        status_lbl = QLabel("⏳ Starting…")
        status_lbl.setMinimumWidth(160)
        cancel_btn = QPushButton("✖ Cancel")
        cancel_btn.setObjectName("pauseBtn")
        cancel_btn.setFixedWidth(80)

        row_layout.addWidget(name_label)
        row_layout.addWidget(prog_bar, stretch=1)
        row_layout.addWidget(status_lbl)
        row_layout.addWidget(cancel_btn)

        # Insert before the trailing stretch
        insert_pos = self.queue_inner_layout.count() - 1
        self.queue_inner_layout.insertWidget(insert_pos, row_widget)

        # --- Create and start the thread ---
        dl_id = database.add_download(short_name, url, self.default_save_path, "Downloading")
        thread = DownloadThread(url, self.default_save_path, d_type, res,
                                self.default_max_conn, self.speed_limit,
                                self.auto_retry, self.proxy)

        mini1 = MiniProgressRow(dl_id, short_name)
        mini2 = MiniProgressRow(dl_id, short_name)
        self.popup_panel.dl_layout.insertWidget(self.popup_panel.dl_layout.count() - 1, mini1)
        self.sticky_dock.dl_layout.insertWidget(self.sticky_dock.dl_layout.count() - 1, mini2)

        item = {"thread": thread, "row": row_widget, "prog": prog_bar,
                "status": status_lbl, "dl_id": dl_id, "last_time": 0.0, "last_bytes": 0,
                "scheduled_time": getattr(self, "_is_scheduling_target_time", None),
                "mini1": mini1, "mini2": mini2}
        self._queue_items[qid] = item

        # Wire signals using closures
        mini1.cancel_requested.connect(lambda d: on_cancel(_qid=qid))
        mini2.cancel_requested.connect(lambda d: on_cancel(_qid=qid))
        
        self.update_bubble_badge()

        def on_progress(downloaded, total, _qid=qid):
            it = self._queue_items.get(_qid)
            if not it: return
            now = time.time()
            if total > 0:
                pct = int(downloaded / total * 100)
                it["prog"].setMaximum(100)
                it["prog"].setValue(pct)
                elapsed = now - it["last_time"] if it["last_time"] else 0
                if elapsed >= 0.5 and it["last_bytes"] > 0:
                    spd = (downloaded - it["last_bytes"]) / elapsed / (1024*1024)
                    it["status"].setText(f"⚡ {spd:.1f} MB/s  {pct}%")
                    it["last_time"] = now
                    it["last_bytes"] = downloaded
                    if "mini1" in it:
                        it["mini1"].update_progress(pct, f"{spd:.1f} MB/s")
                        it["mini2"].update_progress(pct, f"{spd:.1f} MB/s")
                elif it["last_time"] == 0:
                    it["last_time"] = now
                    it["last_bytes"] = downloaded
            else:
                it["prog"].setMaximum(0)

        def on_finished(msg, fname, _qid=qid):
            it = self._queue_items.get(_qid)
            if not it: return
            it["prog"].setMaximum(100)
            it["prog"].setValue(100)
            it["status"].setText("✅ Done")
            if "mini1" in it:
                it["mini1"].update_progress(100, "Completed")
                it["mini2"].update_progress(100, "Completed")
            database.update_status(it["dl_id"], "Completed", 0.0)
            self.send_notification("Download Complete!", f"✅ {fname}")
            self.update_bubble_badge()

        def on_error(err, _qid=qid):
            it = self._queue_items.get(_qid)
            if not it: return
            it["status"].setText("❌ Error")
            if "mini1" in it:
                it["mini1"].update_progress(0, "Error")
                it["mini2"].update_progress(0, "Error")
            database.update_status(it["dl_id"], "Failed", 0.0)
            self.update_bubble_badge()

        def on_cancel(_qid=qid):
            it = self._queue_items.get(_qid)
            if not it: return
            if it["thread"].isRunning():
                it["thread"].cancel()
            
            # Remove row widget from layout
            row_widget_to_remove = it.get("row")
            if row_widget_to_remove:
                self.queue_inner_layout.removeWidget(row_widget_to_remove)
                row_widget_to_remove.deleteLater()
            
            if "mini1" in it:
                it["mini1"].setParent(None)
                it["mini1"].deleteLater()
                it["mini2"].setParent(None)
                it["mini2"].deleteLater()
            
            # Update DB and remove from dict
            database.update_status(it["dl_id"], "Cancelled", 0.0)
            if _qid in self._queue_items:
                del self._queue_items[_qid]
            self.update_bubble_badge()

        thread.progress.connect(on_progress)
        thread.finished.connect(on_finished)
        thread.error.connect(on_error)
        cancel_btn.clicked.connect(on_cancel)
        
        target_time = getattr(self, "_is_scheduling_target_time", None)
        if target_time:
            status_lbl.setText(f"🕙 {target_time.toString('hh:mm AP')}")
        else:
            thread.start()

        # Clear URL input after adding
        self.queue_url_input.clear()

    # --- Phase 5: Smart Clipboard Monitor ---
    def _on_clipboard_changed(self):
        text = QApplication.clipboard().text().strip()
        # Avoid duplicate triggering or empty text
        if text == self._last_clipboard or not text:
            return
        self._last_clipboard = text

        # Regex detect common video links
        pattern = r"(https?://(?:www\.)?(youtube\.com|youtu\.be|facebook\.com|fb\.watch|vimeo\.com|instagram\.com|twitter\.com|x\.com)[^\s]+)"
        if re.search(pattern, text):
            self.show_toast(text)

    def show_toast(self, url):
        # Close previous toast if any
        if self._active_toast:
            self._active_toast.close()

        self._active_toast = ToastWidget(url, parent=None)
        
        # Position toast at bottom right of screen
        screen_geo = QApplication.primaryScreen().availableGeometry()
        w, h = 300, 100
        x = screen_geo.width() - w - 20
        y = screen_geo.height() - h - 20
        self._active_toast.setGeometry(x, y, w, h)
        
        # Connect buttons
        def dl_vid():
            self._active_toast.close()
            # Send to queue tab
            self.tabs.setCurrentWidget(self.queue_tab)
            self.queue_url_input.setText(url)
            self.queue_type_combo.setCurrentText("Video (YouTube/Social)")
            self.add_to_queue()

        def dl_aud():
            self._active_toast.close()
            self.tabs.setCurrentWidget(self.queue_tab)
            self.queue_url_input.setText(url)
            self.queue_type_combo.setCurrentText("Audio Only (MP3)")
            self.add_to_queue()

        self._active_toast.btn_vid.clicked.connect(dl_vid)
        self._active_toast.btn_aud.clicked.connect(dl_aud)
        self._active_toast.btn_close.clicked.connect(self._active_toast.close)

        # Fade in animation
        self.toast_anim = QPropertyAnimation(self._active_toast, b"windowOpacity")
        self.toast_anim.setDuration(500)
        self.toast_anim.setStartValue(0.0)
        self.toast_anim.setEndValue(1.0)
        self._active_toast.show()
        self.toast_anim.start()

        # Auto-dismiss timer (8 seconds)
        auto_dismiss_timer = QTimer(self._active_toast)
        auto_dismiss_timer.timeout.connect(self._active_toast.close)
        auto_dismiss_timer.setSingleShot(True)
        auto_dismiss_timer.start(8000)

    # --- Phase 5: Download Scheduler ---
    def schedule_download(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Please enter a URL to schedule.")
            return
            
        dlg = ScheduleDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            target_time = dlg.time_edit.time()
            
            # Use queue mechanism to hold scheduled jobs
            self.tabs.setCurrentWidget(self.queue_tab)
            self.queue_url_input.setText(url)
            self.queue_type_combo.setCurrentText(self.type_combo.currentText())
            self.queue_res_combo.setCurrentText(self.res_combo.currentText())
            
            # Since add_to_queue fires thread instantly, we must intercept it
            # To intercept cleanly, we will set a flag on the app, and add_to_queue will check it
            self._is_scheduling_target_time = target_time
            self.add_to_queue()
            self._is_scheduling_target_time = None
            
            QMessageBox.information(self, "Scheduled", f"Download scheduled for {target_time.toString()} in the Queue Tab.")

    def check_scheduled_downloads(self):
        curr_time = QTime.currentTime()
        # Create a list of the dictionary values to avoid iteration error if it changes
        for item in list(self._queue_items.values()):
            if item.get("scheduled_time"):
                if curr_time >= item["scheduled_time"]:
                    # Time to start!
                    item["scheduled_time"] = None
                    item["status"].setText("⏳ Loading format...")
                    item["thread"].start()

    def apply_theme(self):
        if self.theme == "Dark":
            self.setStyleSheet("""
                QMainWindow { background-color: #121212; }
                QTabWidget::pane { border: 1px solid #333; background: #1e1e1e; border-radius: 8px; margin-top: -1px; }
                QTabBar::tab { background: #252525; padding: 12px 25px; font-weight: 500; color: #aaa; border-top-left-radius: 8px; border-top-right-radius: 8px; border: 1px solid #333; border-bottom: none; margin-right: 2px; }
                QTabBar::tab:selected { background: #1e1e1e; color: #fff; border-bottom: 3px solid #0078D7; }
                QTabBar::tab:hover { background: #333; color: #fff; }
                
                QLabel { font-size: 13px; color: #ccc; }
                QLineEdit, QComboBox, QTextEdit, QSpinBox { padding: 10px; border: 1px solid #333; border-radius: 6px; background: #252525; color: #eee; font-size: 13px;}
                QLineEdit:focus, QComboBox:focus { border: 1px solid #0078D7; background: #2a2a2a; }
                
                QPushButton { background-color: #0078D7; color: white; padding: 12px 20px; border-radius: 6px; font-weight: bold; border: none; font-size: 13px;}
                QPushButton:hover { background-color: #0086F0; }
                QPushButton:pressed { background-color: #005A9E; }
                QPushButton:disabled { background-color: #333; color: #666; }
                
                QPushButton#pauseBtn { background-color: #E81123; }
                QPushButton#pauseBtn:hover { background-color: #FF1A2E; }
                
                QProgressBar { border: 1px solid #333; border-radius: 10px; text-align: center; color: transparent; background: #252525; height: 12px; }
                QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0078D7, stop:1 #00BCF2); border-radius: 10px; }
                
                QTableWidget { background-color: #1e1e1e; border: 1px solid #333; color: #eee; gridline-color: #333; border-radius: 8px; font-size: 13px;}
                QHeaderView::section { background-color: #252525; padding: 10px; border: none; border-bottom: 1px solid #333; color: #aaa; font-weight: bold; }
                
                QCheckBox { color: #ccc; font-size: 13px; spacing: 8px; }
                QGroupBox { border: 1px solid #333; border-radius: 8px; margin-top: 20px; color: #fff; font-weight: bold; padding: 15px; }
            """)
        else:
            self.setStyleSheet("""
                QMainWindow { background-color: #f7f9fc; }
                QTabWidget::pane { border: 1px solid #ddd; background: white; border-radius: 8px; margin-top: -1px; }
                QTabBar::tab { background: #eef2f7; padding: 12px 25px; font-weight: 500; color: #666; border-top-left-radius: 8px; border-top-right-radius: 8px; border: 1px solid #ddd; border-bottom: none; margin-right: 2px; }
                QTabBar::tab:selected { background: white; color: #0078D7; border-bottom: 3px solid #0078D7; }
                
                QLabel { font-size: 13px; color: #444; }
                QLineEdit, QComboBox, QTextEdit, QSpinBox { padding: 10px; border: 1px solid #ddd; border-radius: 6px; background: white; color: #333; font-size: 13px;}
                QLineEdit:focus, QComboBox:focus { border: 1px solid #0078D7; background: #fafafa; }
                
                QPushButton { background-color: #0078D7; color: white; padding: 12px 20px; border-radius: 6px; font-weight: bold; border: none; font-size: 13px;}
                QPushButton:hover { background-color: #005A9E; }
                QPushButton:disabled { background-color: #c0d9ed; color: #fff; }
                
                QPushButton#pauseBtn { background-color: #f0ad4e; }
                QPushButton#pauseBtn:hover { background-color: #ec971f; }
                
                QProgressBar { border: 1px solid #ddd; border-radius: 10px; text-align: center; color: transparent; background: #eee; height: 12px; }
                QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0078D7, stop:1 #00BCF2); border-radius: 10px; }
                
                QTableWidget { background-color: white; border: 1px solid #ddd; color: #333; gridline-color: #eee; border-radius: 8px; }
                QHeaderView::section { background-color: #f8f9fa; padding: 10px; border: none; border-bottom: 1px solid #ddd; color: #666; font-weight: bold; }
                
                QCheckBox { color: #444; font-size: 13px; spacing: 8px; }
            """)

    def set_run_on_startup(self, enable):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            if enable:
                app_path = f'"{sys.executable}" "{os.path.abspath(__file__)}"' if not getattr(sys, 'frozen', False) else f'"{sys.executable}"'
                winreg.SetValueEx(key, "PowerDownloader", 0, winreg.REG_SZ, app_path)
            else:
                try:
                    winreg.DeleteValue(key, "PowerDownloader")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception as e:
            print(f"Failed to set startup registry key: {e}")

    def setup_settings_tab(self):
        self.settings_tab = QWidget()
        layout = QVBoxLayout(self.settings_tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        row1 = QHBoxLayout()
        self.set_path_input = QLineEdit(self.default_save_path)
        self.set_browse_btn = QPushButton("Browse")
        self.set_browse_btn.clicked.connect(self.browse_settings_path)
        row1.addWidget(QLabel("Default Folder:"))
        row1.addWidget(self.set_path_input)
        row1.addWidget(self.set_browse_btn)
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Light", "Dark"])
        self.theme_combo.setCurrentText(self.theme)
        row1.addWidget(QLabel("Theme:"))
        row1.addWidget(self.theme_combo)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.conn_spinbox = QSpinBox()
        self.conn_spinbox.setRange(1, 32)
        self.conn_spinbox.setValue(self.default_max_conn)
        row2.addWidget(QLabel("Max Parallel Conns:"))
        row2.addWidget(self.conn_spinbox)
        
        self.speed_limit_spin = QSpinBox()
        self.speed_limit_spin.setRange(0, 1000)
        self.speed_limit_spin.setSuffix(" MB/s (0=Unlimited)")
        self.speed_limit_spin.setValue(self.speed_limit)
        row2.addWidget(QLabel("Speed Limit:"))
        row2.addWidget(self.speed_limit_spin)
        
        self.retry_spin = QSpinBox()
        self.retry_spin.setRange(0, 10)
        self.retry_spin.setValue(self.auto_retry)
        row2.addWidget(QLabel("Auto-Retry:"))
        row2.addWidget(self.retry_spin)
        layout.addLayout(row2)

        row3 = QHBoxLayout()
        self.def_format_combo = QComboBox()
        self.def_format_combo.addItems(["Normal File", "Video (YouTube/Social)", "Audio Only (MP3)"])
        self.def_format_combo.setCurrentText(self.default_format)
        row3.addWidget(QLabel("Def Type:"))
        row3.addWidget(self.def_format_combo)
        
        self.def_res_combo = QComboBox()
        self.def_res_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        self.def_res_combo.setCurrentText(self.default_res)
        row3.addWidget(QLabel("Def Res:"))
        row3.addWidget(self.def_res_combo)

        self.proxy_input = QLineEdit(self.proxy)
        self.proxy_input.setPlaceholderText("http://user:pass@ip:port")
        row3.addWidget(QLabel("Proxy:"))
        row3.addWidget(self.proxy_input)
        layout.addLayout(row3)

        self.tray_checkbox = QCheckBox("Keep running in background when window is closed (System Tray)")
        self.tray_checkbox.setChecked(self.minimize_to_tray)
        layout.addWidget(self.tray_checkbox)

        self.startup_checkbox = QCheckBox("Start with Windows (in Background)")
        self.startup_checkbox.setChecked(self.run_on_startup)
        layout.addWidget(self.startup_checkbox)

        self.notif_checkbox = QCheckBox("Show Desktop Notifications when download completes")
        self.notif_checkbox.setChecked(self.show_notifications)
        layout.addWidget(self.notif_checkbox)

        self.clear_history_checkbox = QCheckBox("Clear Download History on exit")
        self.clear_history_checkbox.setChecked(self.clear_history_exit)
        layout.addWidget(self.clear_history_checkbox)

        self.save_settings_btn = QPushButton("Save Settings")
        self.save_settings_btn.clicked.connect(self.save_settings)
        layout.addWidget(self.save_settings_btn)

        layout.addStretch()
        self.tabs.addTab(self.settings_tab, "⚙️ Settings")

    def browse_settings_path(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Default Directory")
        if folder:
            self.set_path_input.setText(folder)

    def save_settings(self):
        self.default_save_path = self.set_path_input.text().strip()
        self.default_max_conn = self.conn_spinbox.value()
        self.speed_limit = self.speed_limit_spin.value()
        self.auto_retry = self.retry_spin.value()
        self.default_format = self.def_format_combo.currentText()
        self.default_res = self.def_res_combo.currentText()
        self.proxy = self.proxy_input.text().strip()

        old_theme = self.theme
        self.theme = self.theme_combo.currentText()
        if old_theme != self.theme:
            self.apply_theme()

        self.minimize_to_tray = self.tray_checkbox.isChecked()
        self.show_notifications = self.notif_checkbox.isChecked()
        self.clear_history_exit = self.clear_history_checkbox.isChecked()
        
        old_startup = self.run_on_startup
        self.run_on_startup = self.startup_checkbox.isChecked()
        if old_startup != self.run_on_startup:
            self.set_run_on_startup(self.run_on_startup)

        self.settings.setValue("save_path", self.default_save_path)
        self.settings.setValue("max_conn", self.default_max_conn)
        self.settings.setValue("speed_limit", self.speed_limit)
        self.settings.setValue("auto_retry", self.auto_retry)
        self.settings.setValue("default_format", self.default_format)
        self.settings.setValue("default_res", self.default_res)
        self.settings.setValue("proxy", self.proxy)
        self.settings.setValue("theme", self.theme)
        
        self.settings.setValue("minimize_tray", "true" if self.minimize_to_tray else "false")
        self.settings.setValue("notifications", "true" if self.show_notifications else "false")
        self.settings.setValue("startup", "true" if self.run_on_startup else "false")
        self.settings.setValue("clear_history", "true" if self.clear_history_exit else "false")
        
        self.path_input.setText(self.default_save_path)
        self.type_combo.setCurrentText(self.default_format)
        self.res_combo.setCurrentText(self.default_res)
        
        QMessageBox.information(self, "Settings Saved", "Your preferences have been saved successfully.")

    def on_tab_changed(self, index):
        if index == 2:
            self.load_history()

    # --- Batch Functions ---
    def start_batch(self):
        if not hasattr(self, 'playlist_entries') or not self.playlist_entries:
            QMessageBox.warning(self, "Error", "Please load a playlist first.")
            return
            
        self.batch_queue = []
        for entry in self.playlist_entries:
            vid_url = entry.get('url', '')
            if not vid_url.startswith('http'):
                vid_id = entry.get('id', '')
                if vid_id:
                    vid_url = f"https://www.youtube.com/watch?v={vid_id}"
            if vid_url:
                self.batch_queue.append(vid_url)
                
        if not self.batch_queue:
            QMessageBox.warning(self, "Error", "No valid videos found in the playlist.")
            return
            
        self.is_batch_running = True
        self.start_batch_btn.setEnabled(False)
        self.stop_batch_btn.setEnabled(True)
        self.batch_url_input.setEnabled(False)
        self.fetch_playlist_btn.setEnabled(False)
        self.process_next_batch_item()

    def process_next_batch_item(self):
        if not self.is_batch_running:
            return
            
        if not self.batch_queue:
            self.is_batch_running = False
            self.batch_status_label.setText("All Batch Downloads Completed!")
            self.start_batch_btn.setEnabled(True)
            self.stop_batch_btn.setEnabled(False)
            self.batch_url_input.setEnabled(True)
            self.fetch_playlist_btn.setEnabled(True)
            self.batch_progress_bar.setValue(100)
            self.send_notification("Batch Download Complete", "All files in the playlist have been downloaded.")
            return

        current_url = self.batch_queue.pop(0)
        save_path = self.default_save_path
        d_type = self.batch_type_combo.currentText()
        batch_res = self.batch_res_combo.currentText() if d_type == "Video (YouTube/Social)" else "Best"
        
        self.batch_status_label.setText(f"Downloading: {current_url[:40]}... ({len(self.batch_queue)} remaining)")
        self.batch_progress_bar.setValue(0)
        
        file_name_guess = "Batch Video/Audio" if "YouTube" in d_type or "MP3" in d_type else os.path.basename(current_url) or "Batch File"
        self.current_download_id = database.add_download(file_name_guess, current_url, save_path, "Downloading")

        self.thread = DownloadThread(current_url, save_path, d_type, batch_res,
                                     self.default_max_conn, self.speed_limit,
                                     self.auto_retry, self.proxy)
        self.thread.progress.connect(self.update_batch_progress)
        self.thread.finished.connect(self.batch_item_finished)
        self.thread.error.connect(self.batch_item_error)
        self.thread.start()

    def update_batch_progress(self, downloaded, total):
        if total > 0:
            percent = int((downloaded / total) * 100)
            self.batch_progress_bar.setValue(percent)

    def batch_item_finished(self, msg, final_filename):
        if self.current_download_id:
            database.update_status(self.current_download_id, "Completed", 0.0)
            database.update_filename(self.current_download_id, final_filename)
        self.process_next_batch_item()

    def batch_item_error(self, err):
        if self.current_download_id:
            database.update_status(self.current_download_id, "Failed", 0.0)
        self.process_next_batch_item()

    def stop_batch(self):
        self.is_batch_running = False
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
        self.batch_status_label.setText("Batch Stopped.")
        self.start_batch_btn.setEnabled(True)
        self.stop_batch_btn.setEnabled(False)
        self.batch_url_input.setEnabled(True)

    # --- End Batch Functions ---

    def load_history(self):
        self.history_table.setRowCount(0)
        records = database.get_all_downloads()
        for row_idx, row_data in enumerate(records):
            self.history_table.insertRow(row_idx)
            self.history_table.setItem(row_idx, 0, QTableWidgetItem(str(row_data[0])))
            self.history_table.setItem(row_idx, 1, QTableWidgetItem(row_data[1]))
            
            status_item = QTableWidgetItem(row_data[2])
            if row_data[2] == "Completed":
                status_item.setForeground(Qt.GlobalColor.darkGreen)
            elif row_data[2] in ("Failed", "Cancelled", "Paused"):
                status_item.setForeground(Qt.GlobalColor.darkRed)
            self.history_table.setItem(row_idx, 2, status_item)
            
            size_mb = row_data[4] if row_data[4] else 0.0
            self.history_table.setItem(row_idx, 3, QTableWidgetItem(f"{size_mb:.2f}"))
            self.history_table.setItem(row_idx, 4, QTableWidgetItem(row_data[3]))
            # Column 5 — URL (index 6 in get_all_downloads tuple)
            url_val = row_data[6] if len(row_data) > 6 else ""
            self.history_table.setItem(row_idx, 5, QTableWidgetItem(url_val))

    def open_download_folder(self):
        selected_rows = self.history_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.information(self, "Info", "Please select a download from the history.")
            return
        
        row = selected_rows[0].row()
        db_id = int(self.history_table.item(row, 0).text())
        records = database.get_all_downloads()
        
        for record in records:
            if record[0] == db_id:
                folder_path = record[5]
                if os.path.exists(folder_path):
                    QDesktopServices.openUrl(QUrl.fromLocalFile(folder_path))
                else:
                    QMessageBox.warning(self, "Error", "Folder does not exist anymore.")
                break

    def delete_history_item(self):
        selected_rows = self.history_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.information(self, "Info", "Please select a record to delete.")
            return
        row = selected_rows[0].row()
        db_id = int(self.history_table.item(row, 0).text())
        reply = QMessageBox.question(
            self, "Confirm Delete",
            "Are you sure you want to remove this record from history?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            database.delete_download(db_id)
            self.history_table.removeRow(row)

    def redownload_selected(self):
        selected_rows = self.history_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.information(self, "Info", "Please select a download to re-download.")
            return
        row = selected_rows[0].row()
        url_item = self.history_table.item(row, 5)
        if not url_item or not url_item.text().strip():
            QMessageBox.warning(self, "No URL", "URL not available for this record.")
            return
        url = url_item.text().strip()
        # Load URL into Downloader tab and switch to it
        self.url_input.setText(url)
        self.tabs.setCurrentIndex(0)

    def check_clipboard(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()
        if text.startswith("http://") or text.startswith("https://"):
            current_text = self.url_input.text().strip()
            # Only auto-paste if the input is empty to avoid overwriting user typing
            if not current_text:
                self.url_input.setText(text)

    def on_url_changed(self, text):
        # Hide info panel immediately when URL changes
        self.video_info_box.setVisible(False)
        self.thumbnail_label.clear()
        self.url_timer.start(800)

    def analyze_current_url(self):
        url = self.url_input.text().strip()
        if not url: return

        video_platforms = ["youtube.com", "youtu.be", "facebook.com", "vimeo.com", "instagram.com", "tiktok.com"]
        if any(platform in url for platform in video_platforms):
            if self.type_combo.currentText() != "Video (YouTube/Social)" and self.type_combo.currentText() != "Audio Only (MP3)":
                self.type_combo.setCurrentText("Video (YouTube/Social)")

            # Show info panel in loading state
            self.thumbnail_label.setText("🔄 Loading...")
            self.info_title_label.setText("Fetching video info...")
            self.info_channel_label.setText("")
            self.video_info_box.setVisible(True)

            self.status_label.setText("Fetching video formats & info...")
            self.res_combo.clear()
            self.res_combo.addItem("Fetching...")
            self.res_combo.setEnabled(False)
            
            if self.fetch_thread and self.fetch_thread.isRunning():
                self.fetch_thread.terminate()
                self.fetch_thread.wait()

            self.fetch_thread = FormatFetcherThread(url)
            self.fetch_thread.formats_ready.connect(self.update_formats)
            self.fetch_thread.video_info.connect(self.show_video_info)
            self.fetch_thread.error.connect(self.format_error)
            self.fetch_thread.start()
        else:
            self.video_info_box.setVisible(False)
            self.type_combo.setCurrentText("Normal File")
            self.status_label.setText("Ready")

    def show_video_info(self, title, uploader, thumb_url):
        """Populate the Video Info Panel with fetched metadata."""
        # Truncate title to 90 chars for display
        display_title = title[:90] + ("…" if len(title) > 90 else "")
        self.info_title_label.setText(display_title)
        self.info_channel_label.setText(f"📺  {uploader}" if uploader else "")
        self.video_info_box.setVisible(True)

        if thumb_url:
            self.thumbnail_thread = ThumbnailLoaderThread(thumb_url)
            self.thumbnail_thread.thumbnail_ready.connect(self.show_thumbnail)
            self.thumbnail_thread.start()

    def show_thumbnail(self, pixmap):
        """Display the downloaded thumbnail scaled inside the thumbnail_label."""
        scaled = pixmap.scaled(
            160, 90,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.thumbnail_label.setPixmap(scaled)
        self.thumbnail_label.setText("")

    def update_formats(self, res_list):
        self.res_combo.clear()
        self.res_combo.addItems(res_list)
        self.res_combo.setEnabled(True)
        self.status_label.setText("Ready")

    def format_error(self, err):
        self.res_combo.clear()
        self.res_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        self.res_combo.setEnabled(True)
        self.status_label.setText("Ready (Could not fetch formats)")
        self.video_info_box.setVisible(False)

    def toggle_resolution(self, text):
        self.res_combo.setEnabled(text == "Video (YouTube/Social)")

    def browse_path(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Directory")
        if folder:
            self.path_input.setText(folder)

    def start_download(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Please enter a valid URL.")
            return
        # URL validation
        if not re.match(r'^https?://', url, re.IGNORECASE):
            QMessageBox.warning(self, "Invalid URL",
                                "Please enter a valid URL starting with http:// or https://")
            return

        save_path = self.path_input.text().strip()
        d_type = self.type_combo.currentText()
        res = self.res_combo.currentText()

        self.download_btn.setEnabled(False)
        self.pause_btn.setEnabled(True)
        self.status_label.setText("Starting / Resuming...")
        # Reset speed/ETA tracking for fresh download
        self._last_progress_time = 0.0
        self._last_downloaded_bytes = 0

        file_name_guess = "Video/Audio" if "YouTube" in d_type or "MP3" in d_type else os.path.basename(url) or "Unknown File"
        self.current_download_id = database.add_download(file_name_guess, url, save_path, "Downloading")

        self.thread = DownloadThread(url, save_path, d_type, res, self.default_max_conn,
                                     self.speed_limit, self.auto_retry, self.proxy)
        self.thread.progress.connect(self.update_progress)
        self.thread.status.connect(self.update_status)
        self.thread.finished.connect(self.download_finished)
        self.thread.error.connect(self.download_error)
        self.thread.paused.connect(self.download_paused)
        self.thread.start()

    def update_progress(self, downloaded, total):
        now = time.time()
        if total > 0:
            percent = int((downloaded / total) * 100)
            self.progress_bar.setValue(percent)
            mb_down = downloaded / (1024 * 1024)
            self.current_mb_total = total / (1024 * 1024)

            # Calculate speed and ETA
            elapsed = now - self._last_progress_time if self._last_progress_time else 0
            speed_str = ""
            eta_str = ""
            if elapsed >= 0.5 and self._last_downloaded_bytes > 0:
                bytes_delta = downloaded - self._last_downloaded_bytes
                speed_bps = bytes_delta / elapsed if elapsed > 0 else 0
                if speed_bps > 0:
                    speed_mb = speed_bps / (1024 * 1024)
                    remaining_bytes = total - downloaded
                    eta_sec = remaining_bytes / speed_bps
                    if eta_sec < 60:
                        eta_str = f" | ⏱ {int(eta_sec)}s left"
                    elif eta_sec < 3600:
                        eta_str = f" | ⏱ {int(eta_sec//60)}m {int(eta_sec%60)}s left"
                    else:
                        eta_str = f" | ⏱ {int(eta_sec//3600)}h left"
                    speed_str = f" | ⚡ {speed_mb:.1f} MB/s"
                self._last_progress_time = now
                self._last_downloaded_bytes = downloaded
            elif self._last_progress_time == 0:
                self._last_progress_time = now
                self._last_downloaded_bytes = downloaded

            self.status_label.setText(
                f"Downloading: {mb_down:.1f} MB / {self.current_mb_total:.1f} MB ({percent}%){speed_str}{eta_str}"
            )
        else:
            self.progress_bar.setMinimum(0)
            self.progress_bar.setMaximum(0)
            mb_down = downloaded / (1024 * 1024)
            self.status_label.setText(f"Downloading: {mb_down:.1f} MB / Unknown Size")

    def update_status(self, msg):
        self.status_label.setText(msg)

    def download_finished(self, msg, final_filename):
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(100)
        self.status_label.setText(msg)
        
        if self.current_download_id:
            database.update_status(self.current_download_id, "Completed", getattr(self, 'current_mb_total', 0.0))
            database.update_filename(self.current_download_id, final_filename)

        self.send_notification("Download Complete!", f"Finished downloading: {final_filename}")
        self.reset_ui()

    def download_error(self, err):
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.status_label.setText("Error occurred!")
        if self.current_download_id:
            database.update_status(self.current_download_id, "Failed", getattr(self, 'current_mb_total', 0.0))
        QMessageBox.critical(self, "Error", f"An error occurred:\n{err}")
        self.reset_ui()
        
    def download_paused(self, msg):
        self.progress_bar.setMaximum(100)
        self.status_label.setText("Download Paused. Click Start to Resume.")
        if self.current_download_id:
            database.update_status(self.current_download_id, "Paused", getattr(self, 'current_mb_total', 0.0))
        self.reset_ui()

    def pause_download(self):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
            self.status_label.setText("Pausing...")
            self.pause_btn.setEnabled(False)

    def reset_ui(self):
        self.download_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.current_download_id = None

def global_exception_handler(exctype, value, traceback_obj):
    err_msg = "".join(traceback.format_exception(exctype, value, traceback_obj))
    with open("crash_log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] CRASH:\n{err_msg}\n")
    # For critical errors shown to user, use a detached message box or print
    print("FATAL ERROR: ", err_msg)

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.excepthook = global_exception_handler
    database.init_db()
    app = QApplication(sys.argv)
    window = DownloaderApp()
    if window.settings.value("prefer_bubble", "true") == "true":
        window.bubble.show()
    else:
        window.show()
    sys.exit(app.exec())
