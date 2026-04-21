import math
from PyQt6.QtWidgets import (
    QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QSizePolicy, QApplication
)
from PyQt6.QtCore import Qt, QPoint, QTimer, QPropertyAnimation, pyqtSignal, QSize
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPaintEvent,
    QMouseEvent, QFont, QLinearGradient, QCursor
)

from modules.timer import PomodoroTimer, TimerState, TimerMode


class CircularProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(60, 60)
        self.setMaximumSize(60, 60)
        self._progress = 0.0
        self._color = QColor("#FF6B6B")
        self._bg_color = QColor("#333333")
        self._text = ""

    def set_progress(self, progress: float):
        self._progress = max(0.0, min(1.0, progress))
        self.update()

    def set_color(self, color: QColor):
        self._color = color
        self.update()

    def set_text(self, text: str):
        self._text = text
        self.update()

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        width = self.width()
        height = self.height()
        size = min(width, height)
        margin = 5
        arc_size = size - margin * 2
        
        pen = QPen(self._bg_color, 4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(margin, margin, arc_size, arc_size, 0, 360 * 16)
        
        if self._progress > 0:
            gradient = QLinearGradient(0, 0, width, height)
            gradient.setColorAt(0, self._color)
            gradient.setColorAt(1, self._color.lighter(120))
            
            pen = QPen(gradient, 4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            
            start_angle = 90 * 16
            span_angle = -int(self._progress * 360 * 16)
            painter.drawArc(margin, margin, arc_size, arc_size, start_angle, span_angle)
        
        if self._text:
            painter.setPen(QColor("#FFFFFF"))
            font = QFont("Microsoft YaHei", 10, QFont.Weight.Bold)
            painter.setFont(font)
            rect = self.rect()
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._text)


class FloatingWindow(QWidget):
    expand_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    resume_clicked = pyqtSignal()
    skip_clicked = pyqtSignal()

    def __init__(self, timer: PomodoroTimer, settings: dict = None):
        super().__init__()
        self._timer = timer
        self._settings = settings or {}
        self._is_dragging = False
        self._drag_position = QPoint()
        self._opacity = self._settings.get('opacity', 0.85)
        self._hover_opacity = 1.0
        self._current_opacity = self._opacity
        self._shake_animation = None
        self._original_position = None
        
        self._init_ui()
        self._connect_signals()
        
        self._update_time_display(self._timer.remaining_seconds // 60, 
                                   self._timer.remaining_seconds % 60)
        self._update_progress()
        self._update_mode_display()
        self._update_button_visibility()

    def _init_ui(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(200, 80)
        
        self.setWindowOpacity(self._opacity)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(5)
        
        top_layout = QHBoxLayout()
        top_layout.setSpacing(10)
        
        self._progress_bar = CircularProgressBar()
        top_layout.addWidget(self._progress_bar)
        
        self._time_label = QLabel("25:00")
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        time_font = QFont("Microsoft YaHei", 20, QFont.Weight.Bold)
        self._time_label.setFont(time_font)
        self._time_label.setStyleSheet("color: #FFFFFF;")
        self._time_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top_layout.addWidget(self._time_label)
        
        layout.addLayout(top_layout)
        
        self._mode_label = QLabel("🍅 番茄工作")
        self._mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mode_font = QFont("Microsoft YaHei", 9)
        self._mode_label.setFont(mode_font)
        self._mode_label.setStyleSheet("color: #AAAAAA;")
        layout.addWidget(self._mode_label)
        
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        
        self._pause_btn = QPushButton("⏸️")
        self._pause_btn.setFixedSize(28, 28)
        self._pause_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.1);
                border: none;
                border-radius: 14px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.2);
            }
        """)
        self._pause_btn.clicked.connect(self._on_pause_clicked)
        button_layout.addWidget(self._pause_btn)
        
        self._skip_btn = QPushButton("⏭️")
        self._skip_btn.setFixedSize(28, 28)
        self._skip_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.1);
                border: none;
                border-radius: 14px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.2);
            }
        """)
        self._skip_btn.clicked.connect(self._on_skip_clicked)
        button_layout.addWidget(self._skip_btn)
        
        self._expand_btn = QPushButton("📐")
        self._expand_btn.setFixedSize(28, 28)
        self._expand_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.1);
                border: none;
                border-radius: 14px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.2);
            }
        """)
        self._expand_btn.clicked.connect(self._on_expand_clicked)
        button_layout.addWidget(self._expand_btn)
        
        layout.addLayout(button_layout)
        
        self._update_button_visibility()

    def _connect_signals(self):
        self._timer.time_updated.connect(self._update_time_display)
        self._timer.state_changed.connect(self._on_state_changed)
        self._timer.mode_changed.connect(self._update_mode_display)
        self._timer.time_updated.connect(self._update_progress)

    def _update_time_display(self, minutes: int, seconds: int):
        self._time_label.setText(f"{minutes:02d}:{seconds:02d}")

    def _update_progress(self):
        progress = self._timer.progress
        self._progress_bar.set_progress(progress)
        remaining = self._timer.remaining_seconds
        minutes = remaining // 60
        seconds = remaining % 60
        self._progress_bar.set_text(f"{minutes:02d}")

    def _update_mode_display(self):
        mode = self._timer.mode
        if mode == TimerMode.POMODORO:
            self._mode_label.setText("🍅 番茄工作")
            self._progress_bar.set_color(QColor("#FF6B6B"))
        elif mode == TimerMode.SHORT_BREAK:
            self._mode_label.setText("☕ 短休息")
            self._progress_bar.set_color(QColor("#4ECDC4"))
        else:
            self._mode_label.setText("🌿 长休息")
            self._progress_bar.set_color(QColor("#45B7D1"))

    def _on_state_changed(self, state: TimerState):
        self._update_button_visibility()

    def _update_button_visibility(self):
        state = self._timer.state
        if state == TimerState.RUNNING:
            self._pause_btn.setText("⏸️")
        elif state == TimerState.PAUSED:
            self._pause_btn.setText("▶️")
        else:
            self._pause_btn.setText("▶️")

    def _on_pause_clicked(self):
        state = self._timer.state
        if state == TimerState.RUNNING:
            self.pause_clicked.emit()
        elif state == TimerState.PAUSED:
            self.resume_clicked.emit()
        else:
            self.resume_clicked.emit()

    def _on_skip_clicked(self):
        self.skip_clicked.emit()

    def _on_expand_clicked(self):
        self.expand_clicked.emit()

    def update_settings(self, settings: dict):
        self._settings.update(settings)
        self._opacity = self._settings.get('opacity', 0.85)
        if not self._is_dragging and not self.underMouse():
            self.setWindowOpacity(self._opacity)

    def enterEvent(self, event):
        self.setWindowOpacity(self._hover_opacity)
        self._current_opacity = self._hover_opacity

    def leaveEvent(self, event):
        if not self._is_dragging:
            self.setWindowOpacity(self._opacity)
            self._current_opacity = self._opacity

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = True
            self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_dragging:
            new_pos = event.globalPosition().toPoint() - self._drag_position
            self._snap_to_edge(new_pos)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = False
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def _snap_to_edge(self, position: QPoint):
        screen = QApplication.primaryScreen()
        screen_geometry = screen.availableGeometry()
        window_geometry = self.frameGeometry()
        
        snap_distance = 15
        
        new_x = position.x()
        new_y = position.y()
        
        if new_x < snap_distance:
            new_x = 0
        elif new_x + window_geometry.width() > screen_geometry.width() - snap_distance:
            new_x = screen_geometry.width() - window_geometry.width()
        
        if new_y < snap_distance:
            new_y = 0
        elif new_y + window_geometry.height() > screen_geometry.height() - snap_distance:
            new_y = screen_geometry.height() - window_geometry.height()
        
        self.move(new_x, new_y)

    def shake(self):
        self._original_position = self.pos()
        
        self._shake_timer = QTimer()
        self._shake_timer.timeout.connect(self._do_shake)
        self._shake_count = 0
        self._shake_timer.start(50)

    def _do_shake(self):
        if self._shake_count >= 10:
            self._shake_timer.stop()
            if self._original_position:
                self.move(self._original_position)
            return
        
        offset = 5 if self._shake_count % 2 == 0 else -5
        if self._original_position:
            self.move(self._original_position.x() + offset, self._original_position.y())
        
        self._shake_count += 1

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        rect = self.rect()
        radius = 15
        
        brush = QBrush(QColor(40, 40, 40, 220))
        painter.setBrush(brush)
        painter.setPen(Qt.PenStyle.NoPen)
        
        painter.drawRoundedRect(rect, radius, radius)
