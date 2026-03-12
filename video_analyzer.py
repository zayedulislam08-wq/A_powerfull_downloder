import sys
import os
import json
import re
import yt_dlp
import requests
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QRunnable, pyqtSlot, QThreadPool, QObject
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                             QTextEdit, QLineEdit, QMessageBox, QApplication, QSplitter)

class WorkerSignals(QObject):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

class TranscriptWorker(QRunnable):
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.signals = WorkerSignals()

    @pyqtSlot()
    def run(self):
        try:
            ydl_opts = {
                'skip_download': True,
                'writesubtitles': True,
                'writeautomaticsub': True,
                'subtitleslangs': ['en', 'bn'], # Try English or Bengali
                'subtitlesformat': 'vtt',
                'quiet': True,
                'no_warnings': True
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
                subs = info.get('subtitles', {})
                auto_subs = info.get('automatic_captions', {})
                
                target_sub_url = None
                
                # Find best sub
                for lang in ['bn', 'en']:
                    if lang in subs:
                        target_sub_url = next((f['url'] for f in subs[lang] if f['ext'] == 'vtt'), None)
                        if target_sub_url: break
                
                if not target_sub_url:
                    for lang in ['bn', 'en', 'en-orig']:
                        if lang in auto_subs:
                            target_sub_url = next((f['url'] for f in auto_subs[lang] if f['ext'] == 'vtt'), None)
                            if target_sub_url: break
                            
                if target_sub_url:
                    response = requests.get(target_sub_url)
                    if response.status_code == 200:
                        self.signals.finished.emit(response.text)
                    else:
                        self.signals.error.emit("Failed to download subtitle file.")
                else:
                    self.signals.error.emit("No transcription or subtitles found for this video.")
        except Exception as e:
            self.signals.error.emit(str(e))

class VideoAnalyzerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        # Header: URL Input + Analyze Button
        header_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Enter YouTube URL to Analyze...")
        self.analyze_btn = QPushButton("🔍 Extract Transcription")
        self.analyze_btn.clicked.connect(self.start_analysis)
        header_layout.addWidget(self.url_input)
        header_layout.addWidget(self.analyze_btn)
        layout.addLayout(header_layout)

        # Status Label
        self.status_label = QLabel("Enter a URL to begin analysis.")
        layout.addWidget(self.status_label)

        # Main Area: Transcript Output
        self.transcript_view = QTextEdit()
        self.transcript_view.setReadOnly(True)
        self.transcript_view.setPlaceholderText("Transcription will appear here...")
        layout.addWidget(self.transcript_view)

        # Bottom Buttons
        btn_layout = QHBoxLayout()
        self.copy_btn = QPushButton("📝 Copy Transcription")
        self.copy_btn.clicked.connect(self.copy_to_clipboard)
        self.copy_btn.setEnabled(False)
        self.clear_btn = QPushButton("🗑️ Clear")
        self.clear_btn.clicked.connect(self.clear_ui)
        btn_layout.addWidget(self.copy_btn)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def start_analysis(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Please enter a valid video URL.")
            return

        self.status_label.setText("Fetching transcription... Please wait ⏳")
        self.analyze_btn.setEnabled(False)
        self.copy_btn.setEnabled(False)
        self.transcript_view.clear()

        worker = TranscriptWorker(url)
        worker.signals.finished.connect(self.on_transcript_ready)
        worker.signals.error.connect(self.on_error)
        QThreadPool.globalInstance().start(worker)

    def on_transcript_ready(self, text):
        # VTT Cleanup Logic
        lines = text.split('\n')
        clean_text = []
        for line in lines:
            if not '-->' in line and not line.startswith('WEBVTT') and not line.startswith('Kind:') and not line.startswith('Language:') and line.strip():
                # remove timestamp tags like <00:00:01.000>
                line = re.sub(r'<[^>]+>', '', line)
                if line.strip() and (not clean_text or clean_text[-1] != line.strip()):
                    clean_text.append(line.strip())
        
        final_text = ' '.join(clean_text)
        
        self.transcript_view.setText(final_text)
        self.status_label.setText("✅ Transcription fetched successfully!")
        self.analyze_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)

    def on_error(self, err):
        self.status_label.setText(f"❌ Error: {err}")
        self.transcript_view.setText(f"Could not load transcription for this video.\nError details: {err}")
        self.analyze_btn.setEnabled(True)

    def copy_to_clipboard(self):
        text = self.transcript_view.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.status_label.setText("✅ Copied to clipboard!")

    def clear_ui(self):
        self.url_input.clear()
        self.transcript_view.clear()
        self.status_label.setText("Cleared.")
        self.copy_btn.setEnabled(False)
