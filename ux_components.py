import os
import re
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QProgressBar, QMenu, QScrollArea, QGraphicsDropShadowEffect)
from PyQt6.QtCore import Qt, QTimer, QSize, QPoint, pyqtSignal, QPropertyAnimation, QEvent
from PyQt6.QtGui import QIcon, QCursor, QColor, QFont, QPainter, QBrush, QPen

# Helper for basic glassmorphism
def apply_glass_style(widget):
    widget.setStyleSheet("""
        background-color: rgba(26, 29, 35, 0.9);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        color: white;
    """)

# ---------------------------------------------------------
# 1. MiniProgressRow
# ---------------------------------------------------------
class MiniProgressRow(QWidget):
    cancel_requested = pyqtSignal(int)
    
    def __init__(self, dl_id, filename, parent=None):
        super().__init__(parent)
        self.dl_id = dl_id
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.setStyleSheet("background-color: rgba(40, 44, 52, 0.8); border-radius: 8px;")
        
        top_layout = QHBoxLayout()
        self.name_label = QLabel(filename[:40])
        self.name_label.setStyleSheet("font-weight: bold; border: none; background: transparent;")
        
        self.cancel_btn = QPushButton("✖")
        self.cancel_btn.setFixedSize(20, 20)
        self.cancel_btn.setStyleSheet("background: transparent; color: #ff5252; border: none; font-weight: bold;")
        self.cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(self.dl_id))
        
        top_layout.addWidget(self.name_label, stretch=1)
        top_layout.addWidget(self.cancel_btn)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar { border: none; background: #333; border-radius: 4px; }
            QProgressBar::chunk { background: #0078D7; border-radius: 4px; }
        """)
        
        self.status_label = QLabel("Starting...")
        self.status_label.setStyleSheet("font-size: 11px; color: #aaa; border: none; background: transparent;")
        
        layout.addLayout(top_layout)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status_label)

    def update_progress(self, pct, spd_text):
        self.progress_bar.setValue(pct)
        self.status_label.setText(spd_text)
        if pct >= 100:
            self.progress_bar.setStyleSheet("""
                QProgressBar { border: none; background: #333; border-radius: 4px; }
                QProgressBar::chunk { background: #00E676; border-radius: 4px; }
            """)
            self.status_label.setText("Completed")

# ---------------------------------------------------------
# 2. SmartSuggestionBar
# ---------------------------------------------------------
class SmartSuggestionBar(QWidget):
    action_requested = pyqtSignal(str, str) # title, resolution/type
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.chips = []
        
    def show_suggestions(self, url):
        self.clear()
        if not url: return
        
        if any(x in url.lower() for x in ["youtube.com", "youtu.be", "facebook.com", "instagram.com"]):
            self.add_chip("🎵 MP3", "Audio Only (MP3)", "#FF0000")
            self.add_chip("🎬 1080p", "1080p", "#0078D7")
            self.add_chip("🎬 720p", "720p", "#0078D7")
        elif "http" in url:
            self.add_chip("📄 Download File", "Best", "#00E676")
            
    def add_chip(self, label, action_val, color):
        btn = QPushButton(label)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {color}; color: white; border-radius: 12px;
                padding: 4px 10px; font-size: 11px; font-weight: bold; border: none;
            }}
            QPushButton:hover {{ background-color: #333; border: 1px solid {color}; }}
        """)
        btn.clicked.connect(lambda: self.action_requested.emit(label, action_val))
        self.layout.addWidget(btn)
        self.chips.append(btn)
        
    def clear(self):
        for chip in self.chips:
            chip.deleteLater()
        self.chips.clear()

# ---------------------------------------------------------
# 3. CompactPanel (Popup) & StickyDock
# ---------------------------------------------------------
class BasePanel(QWidget):
    close_requested = pyqtSignal()
    download_started = pyqtSignal(str, str, str) # url, type, res
    open_main_requested = pyqtSignal()
    
    def __init__(self, parent=None, is_sticky=False):
        super().__init__(parent)
        self.is_sticky = is_sticky
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        main_layout = QVBoxLayout(self)
        self.bg_frame = QWidget()
        apply_glass_style(self.bg_frame)
        
        # Add shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 150))
        shadow.setOffset(0, 4)
        self.bg_frame.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(self.bg_frame)
        
        # Header
        header_layout = QHBoxLayout()
        title = QLabel("Powerful Downloader" if is_sticky else "⬇ Powerful DL")
        title.setStyleSheet("font-weight: bold; font-size: 14px; border:none; background:transparent;")
        self.min_btn = QPushButton("─" if not is_sticky else "⏏")
        self.min_btn.setFixedSize(24, 24)
        self.min_btn.setStyleSheet("background: rgba(255,255,255,0.1); border-radius:12px; border:none;")
        self.min_btn.clicked.connect(self.close_requested.emit)
        
        header_layout.addWidget(title, stretch=1)
        header_layout.addWidget(self.min_btn)
        layout.addLayout(header_layout)
        
        # URL Input
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste URL here...")
        self.url_input.setStyleSheet("background: rgba(0,0,0,0.3); border: 1px solid #555; border-radius: 6px; padding: 6px; color: white;")
        self.url_input.textChanged.connect(self.on_url_typed)
        layout.addWidget(self.url_input)
        
        # Suggestions
        self.sugg_bar = SmartSuggestionBar()
        self.sugg_bar.action_requested.connect(self.on_suggestion_click)
        layout.addWidget(self.sugg_bar)
        
        # Active Downloads Header
        active_lbl = QLabel("📥 Active Downloads")
        active_lbl.setStyleSheet("font-size: 12px; color: #aaa; margin-top: 10px; border:none; background:transparent;")
        layout.addWidget(active_lbl)
        
        # Scroll Area for Downloads
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        self.dl_container = QWidget()
        self.dl_container.setStyleSheet("background: transparent;")
        self.dl_layout = QVBoxLayout(self.dl_container)
        self.dl_layout.setContentsMargins(0,0,0,0)
        self.dl_layout.addStretch()
        self.scroll.setWidget(self.dl_container)
        
        layout.addWidget(self.scroll)
        
        # Footer
        footer = QHBoxLayout()
        self.open_main_btn = QPushButton("⚙ Open Main App")
        self.open_main_btn.setStyleSheet("background: rgba(255,255,255,0.1); border:none; border-radius:6px; padding:6px;")
        self.open_main_btn.clicked.connect(self.open_main_requested.emit)
        footer.addWidget(self.open_main_btn)
        layout.addLayout(footer)
        
        main_layout.addWidget(self.bg_frame)
        self.resize(320 if not is_sticky else 280, 450 if not is_sticky else 600)
        
        # Drag Logic vars
        self.dragging = False
        self.drag_start = QPoint()

    def on_url_typed(self, text):
        self.sugg_bar.show_suggestions(text)

    def on_suggestion_click(self, label, action_val):
        url = self.url_input.text().strip()
        if not url: return
        
        dl_type = "Normal File"
        res = "Best"
        if "Audio Only" in action_val:
            dl_type = "Audio Only (MP3)"
        elif "p" in action_val:
            dl_type = "Video (YouTube/Social)"
            res = action_val
            
        self.download_started.emit(url, dl_type, res)
        self.url_input.clear()

    # --- Draggable Window Logic ---
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.drag_start = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.dragging:
            new_pos = event.globalPosition().toPoint() - self.drag_start
            self.move(new_pos)

    def mouseReleaseEvent(self, event):
        self.dragging = False

# ---------------------------------------------------------
# 4. FloatingBubble
# ---------------------------------------------------------
class FloatingBubble(QWidget):
    clicked = pyqtSignal()
    double_clicked = pyqtSignal()
    dragged_to_edge = pyqtSignal() # True for stuck to edge
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(70, 70)
        
        self.dragging = False
        self.drag_start = QPoint()
        self._badge_count = 0
        
        # Right click menu
        self.menu = QMenu()
        self.act_panel = self.menu.addAction("Switch to Panel View")
        self.act_main = self.menu.addAction("Open Main Window")
        self.menu.addSeparator()
        self.act_quit = self.menu.addAction("Quit App")

    def set_badge(self, count):
        self._badge_count = count
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Draw Bubble Background
        painter.setBrush(QBrush(QColor(0, 120, 215, 220))) # Blue Base
        painter.setPen(QPen(QColor(255, 255, 255, 80), 2))
        painter.drawEllipse(5, 5, 60, 60)
        
        # Draw Icon (Just simple text icon for now)
        painter.setPen(Qt.GlobalColor.white)
        painter.setFont(QFont("Arial", 20, QFont.Weight.Bold))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "⬇")
        
        # Draw Badge
        if self._badge_count > 0:
            painter.setBrush(QBrush(QColor(255, 82, 82))) # Red Badge
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(45, 5, 20, 20)
            
            painter.setPen(Qt.GlobalColor.white)
            painter.setFont(QFont("Arial", 9, QFont.Weight.Bold))
            painter.drawText(45, 5, 20, 20, Qt.AlignmentFlag.AlignCenter, str(self._badge_count))

    def contextMenuEvent(self, event):
        self.menu.exec(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.drag_start = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.move(event.globalPosition().toPoint() - self.drag_start)

    def mouseReleaseEvent(self, event):
        if self.dragging:
            self.dragging = False
            # Check edge snap
            screen_geo = self.screen().availableGeometry()
            pos = self.pos()
            if pos.x() > screen_geo.width() - 100:
                self.dragged_to_edge.emit() # Snap Right

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()

    def mouseReleaseEvent(self, event):
        # Override to detect single click vs drag
        if self.dragging:
            self.dragging = False
            # Check edge snap
            screen_geo = self.screen().availableGeometry()
            pos = self.pos()
            
            # If moved very little, treat as click
            if hasattr(self, 'drag_start'):
                # Simple heuristic: if we dragged, it's not a click
                self.clicked.emit()
            
            if pos.x() > screen_geo.width() - 100:
                self.dragged_to_edge.emit()
