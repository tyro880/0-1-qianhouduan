import os
import math
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QListWidget, QListWidgetItem, QLineEdit,
    QFrame, QButtonGroup, QRadioButton, QSlider,
    QSpacerItem, QSizePolicy, QMessageBox, QAbstractItemView,
    QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt, pyqtSignal, QMimeData, QPoint, QTimer, QPropertyAnimation, QSize
from PyQt6.QtGui import (
    QFont, QDrag, QColor, QPalette, QCursor,
    QPainter, QPen, QBrush, QPaintEvent, QLinearGradient
)

from modules.timer import PomodoroTimer, TimerState, TimerMode
from modules.floating_window import FloatingWindow
from modules.audio_player import AudioPlayer, WhiteNoiseType
from modules.database import Database
from modules.statistics_window import StatisticsWindow
from modules.settings_window import SettingsWindow


class CircularProgress(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(220, 220)
        self.setMaximumSize(280, 280)
        self._progress = 0.0
        self._color = QColor("#FF6B6B")
        self._bg_color = QColor("#3D3D4F")
        self._text = "25:00"
        self._sub_text = ""

    def set_progress(self, progress: float):
        self._progress = max(0.0, min(1.0, progress))
        self.update()

    def set_color(self, color: QColor):
        self._color = color
        self.update()

    def set_text(self, text: str):
        self._text = text
        self.update()

    def set_sub_text(self, text: str):
        self._sub_text = text
        self.update()

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        width = self.width()
        height = self.height()
        center_x = width // 2
        center_y = height // 2
        
        radius = min(width, height) // 2 - 20
        pen_width = 10
        
        pen = QPen(self._bg_color, pen_width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(center_x - radius, center_y - radius, 
                        radius * 2, radius * 2, 0, 360 * 16)
        
        if self._progress > 0:
            gradient = QLinearGradient(0, 0, width, height)
            gradient.setColorAt(0, self._color)
            gradient.setColorAt(1, self._color.lighter(120))
            
            pen = QPen(gradient, pen_width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            
            start_angle = 90 * 16
            span_angle = -int(self._progress * 360 * 16)
            painter.drawArc(center_x - radius, center_y - radius,
                            radius * 2, radius * 2, start_angle, span_angle)
        
        painter.setPen(QColor("#FFFFFF"))
        
        font = QFont("Microsoft YaHei", 42, QFont.Weight.Bold)
        painter.setFont(font)
        text_rect = self.rect()
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self._text)
        
        if self._sub_text:
            font = QFont("Microsoft YaHei", 14)
            painter.setFont(font)
            painter.setPen(QColor("#AAAAAA"))
            sub_text_rect = self.rect().adjusted(0, 60, 0, 0)
            painter.drawText(sub_text_rect, Qt.AlignmentFlag.AlignCenter, self._sub_text)


class DragListWidget(QListWidget):
    order_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._drag_item = None
        self.setSpacing(5)

    def startDrag(self, actions):
        item = self.currentItem()
        if item:
            self._drag_item = item
            drag = QDrag(self)
            mime_data = QMimeData()
            mime_data.setText(item.text())
            drag.setMimeData(mime_data)
            drag.exec(actions)

    def dropEvent(self, event):
        if event.source() == self:
            target_item = self.itemAt(event.position().toPoint())
            if target_item and self._drag_item:
                target_row = self.row(target_item)
                drag_row = self.row(self._drag_item)
                
                if target_row != drag_row:
                    item = self.takeItem(drag_row)
                    self.insertItem(target_row, item)
                    self.setCurrentItem(item)
                    self.order_changed.emit()
            
            event.accept()
        else:
            event.ignore()

    def mimeTypes(self):
        return ['text/plain']

    def supportedDropActions(self):
        return Qt.DropAction.MoveAction


class TaskWidget(QWidget):
    task_checked = pyqtSignal(int, bool)
    task_deleted = pyqtSignal(int)
    task_selected = pyqtSignal(int)

    def __init__(self, task_id: int, title: str, completed: bool, parent=None):
        super().__init__(parent)
        self._task_id = task_id
        self._title = title
        self._completed = completed
        self._is_selected = False
        self._init_ui()

    def _init_ui(self):
        self.setMinimumHeight(50)
        self.setMaximumHeight(50)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 8, 15, 8)
        layout.setSpacing(12)

        self._check_btn = QPushButton()
        self._check_btn.setFixedSize(24, 24)
        self._check_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_check_button()
        self._check_btn.clicked.connect(self._on_check_clicked)
        layout.addWidget(self._check_btn)

        self._title_label = QLabel(self._title)
        self._title_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._update_title_style()
        layout.addWidget(self._title_label)

        self._delete_btn = QPushButton("✕")
        self._delete_btn.setFixedSize(24, 24)
        self._delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._delete_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                color: #888888;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #FF6B6B;
                background-color: rgba(255, 107, 107, 0.1);
                border-radius: 12px;
            }
        """)
        self._delete_btn.clicked.connect(self._on_delete_clicked)
        layout.addWidget(self._delete_btn)

        self._update_background()

    def _update_check_button(self):
        if self._completed:
            self._check_btn.setText("✓")
            self._check_btn.setStyleSheet("""
                QPushButton {
                    background-color: #4ECDC4;
                    border: none;
                    border-radius: 12px;
                    color: white;
                    font-size: 14px;
                    font-weight: bold;
                }
            """)
        else:
            self._check_btn.setText("")
            self._check_btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: 2px solid #666666;
                    border-radius: 12px;
                }
                QPushButton:hover {
                    border-color: #4ECDC4;
                    background-color: rgba(78, 205, 196, 0.1);
                }
            """)

    def _update_title_style(self):
        if self._completed:
            self._title_label.setStyleSheet("color: #666666; text-decoration: line-through; font-size: 13px;")
        else:
            self._title_label.setStyleSheet("color: #FFFFFF; font-size: 13px;")

    def _update_background(self):
        if self._is_selected:
            self.setStyleSheet("""
                QWidget {
                    background-color: rgba(78, 205, 196, 0.15);
                    border-radius: 8px;
                    border: 1px solid rgba(78, 205, 196, 0.3);
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget {
                    background-color: rgba(45, 45, 63, 0.5);
                    border-radius: 8px;
                    border: 1px solid transparent;
                }
                QWidget:hover {
                    background-color: rgba(45, 45, 63, 0.8);
                    border: 1px solid rgba(255, 255, 255, 0.1);
                }
            """)

    def _on_check_clicked(self):
        self._completed = not self._completed
        self._update_check_button()
        self._update_title_style()
        self.task_checked.emit(self._task_id, self._completed)

    def _on_delete_clicked(self):
        self.task_deleted.emit(self._task_id)

    def set_selected(self, selected: bool):
        self._is_selected = selected
        self._update_background()

    @property
    def task_id(self) -> int:
        return self._task_id

    @property
    def completed(self) -> bool:
        return self._completed

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.task_selected.emit(self._task_id)
        super().mousePressEvent(event)


class MainPanel(QWidget):
    minimize_requested = pyqtSignal()
    show_floating_requested = pyqtSignal()

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self._db = db
        self._settings = db.get_settings()
        self._selected_task_id = None
        self._pomodoro_count = 0
        
        self._timer = PomodoroTimer(self._settings)
        self._audio_player = AudioPlayer()
        self._floating_window = None
        self._stats_window = None
        self._settings_window = None
        
        self._init_ui()
        self._connect_signals()
        self._load_tasks()
        self._update_time_display()

    def _init_ui(self):
        self.setWindowTitle("番茄钟")
        self.setMinimumSize(420, 700)
        self.setStyleSheet("""
            QWidget {
                background-color: #1E1E2E;
                color: #FFFFFF;
            }
            QPushButton {
                background-color: #2D2D3F;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                color: #FFFFFF;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #3D3D4F;
            }
            QPushButton:pressed {
                background-color: #4D4D5F;
            }
            QLineEdit {
                background-color: #2D2D3F;
                border: 1px solid #3D3D4F;
                border-radius: 8px;
                padding: 10px 15px;
                color: #FFFFFF;
                font-size: 14px;
            }
            QLineEdit:focus {
                border-color: #4ECDC4;
            }
            QRadioButton {
                color: #FFFFFF;
                font-size: 13px;
            }
            QRadioButton::indicator {
                width: 18px;
                height: 18px;
                border-radius: 9px;
                border: 2px solid #666666;
            }
            QRadioButton::indicator:checked {
                border-color: #4ECDC4;
                background-color: #4ECDC4;
            }
            QSlider::groove:horizontal {
                height: 8px;
                background-color: #3D3D4F;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                width: 18px;
                height: 18px;
                background-color: #4ECDC4;
                border-radius: 9px;
                margin: -5px 0;
            }
            QSlider::handle:horizontal:hover {
                background-color: #5EDDD4;
            }
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                background-color: transparent;
                border: none;
                margin: 2px 0;
            }
            QScrollBar:vertical {
                background-color: #2D2D3F;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background-color: #4D4D5F;
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)

        mode_group = QButtonGroup(self)
        
        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(8)

        self._pomodoro_radio = QRadioButton("🍅 番茄 (25分钟)")
        self._pomodoro_radio.setChecked(True)
        mode_group.addButton(self._pomodoro_radio)
        mode_layout.addWidget(self._pomodoro_radio)

        self._short_break_radio = QRadioButton("☕ 短休息 (5分钟)")
        mode_group.addButton(self._short_break_radio)
        mode_layout.addWidget(self._short_break_radio)

        self._long_break_radio = QRadioButton("🌿 长休息 (15分钟)")
        mode_group.addButton(self._long_break_radio)
        mode_layout.addWidget(self._long_break_radio)

        mode_layout.addStretch()
        main_layout.addLayout(mode_layout)

        time_frame = QFrame()
        time_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 20px;
                padding: 20px;
            }
        """)
        time_layout = QVBoxLayout(time_frame)
        time_layout.setSpacing(0)
        time_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._progress_bar = CircularProgress()
        time_layout.addWidget(self._progress_bar, 0, Qt.AlignmentFlag.AlignHCenter)

        main_layout.addWidget(time_frame)

        control_spacer = QSpacerItem(20, 30, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        main_layout.addItem(control_spacer)

        control_layout = QVBoxLayout()
        control_layout.setSpacing(15)
        control_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        start_pause_layout = QHBoxLayout()
        start_pause_layout.setSpacing(15)
        start_pause_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._start_btn = QPushButton("开始专注")
        self._start_btn.setMinimumWidth(120)
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF6B6B;
                font-weight: bold;
                font-size: 15px;
                padding: 14px 40px;
                border-radius: 12px;
            }
            QPushButton:hover {
                background-color: #FF8080;
            }
        """)
        self._start_btn.clicked.connect(self._on_start_clicked)
        start_pause_layout.addWidget(self._start_btn)

        self._pause_btn = QPushButton("暂停")
        self._pause_btn.setMinimumWidth(100)
        self._pause_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-weight: bold;
                font-size: 15px;
                padding: 14px 30px;
                border-radius: 12px;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._pause_btn.clicked.connect(self._on_pause_clicked)
        self._pause_btn.hide()
        start_pause_layout.addWidget(self._pause_btn)

        self._resume_btn = QPushButton("继续")
        self._resume_btn.setMinimumWidth(100)
        self._resume_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-weight: bold;
                font-size: 15px;
                padding: 14px 30px;
                border-radius: 12px;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._resume_btn.clicked.connect(self._on_resume_clicked)
        self._resume_btn.hide()
        start_pause_layout.addWidget(self._resume_btn)

        control_layout.addLayout(start_pause_layout)

        skip_layout = QHBoxLayout()
        skip_layout.setSpacing(15)
        skip_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._skip_btn = QPushButton("跳过")
        self._skip_btn.setMinimumWidth(80)
        self._skip_btn.setStyleSheet("""
            QPushButton {
                background-color: #3D3D4F;
                font-size: 14px;
                padding: 14px 25px;
                border-radius: 12px;
            }
            QPushButton:hover {
                background-color: #4D4D5F;
            }
        """)
        self._skip_btn.clicked.connect(self._on_skip_clicked)
        self._skip_btn.hide()
        skip_layout.addWidget(self._skip_btn)

        control_layout.addLayout(skip_layout)

        main_layout.addLayout(control_layout)

        section_spacer = QSpacerItem(20, 15, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        main_layout.addItem(section_spacer)

        task_frame = QFrame()
        task_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 15px;
                padding: 15px;
            }
        """)
        task_layout = QVBoxLayout(task_frame)
        task_layout.setContentsMargins(15, 15, 15, 15)
        task_layout.setSpacing(10)

        task_header_layout = QHBoxLayout()
        task_label = QLabel("📋 待办任务")
        task_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        task_header_layout.addWidget(task_label)
        task_header_layout.addStretch()
        task_layout.addLayout(task_header_layout)

        add_task_layout = QHBoxLayout()
        add_task_layout.setSpacing(10)

        self._task_input = QLineEdit()
        self._task_input.setPlaceholderText("添加新任务，按回车确认...")
        self._task_input.setMinimumHeight(45)
        self._task_input.returnPressed.connect(self._on_add_task)
        add_task_layout.addWidget(self._task_input)

        self._add_task_btn = QPushButton("+")
        self._add_task_btn.setFixedSize(45, 45)
        self._add_task_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-size: 24px;
                font-weight: bold;
                border-radius: 12px;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._add_task_btn.clicked.connect(self._on_add_task)
        add_task_layout.addWidget(self._add_task_btn)

        task_layout.addLayout(add_task_layout)

        list_container = QFrame()
        list_container.setStyleSheet("""
            QFrame {
                background-color: rgba(0, 0, 0, 0.1);
                border-radius: 10px;
            }
        """)
        list_container.setMinimumHeight(120)
        list_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        list_layout = QVBoxLayout(list_container)
        list_layout.setContentsMargins(5, 5, 5, 5)

        self._task_list = DragListWidget()
        self._task_list.setMinimumHeight(120)
        self._task_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._task_list.order_changed.connect(self._on_task_order_changed)
        list_layout.addWidget(self._task_list)

        task_layout.addWidget(list_container, 1)
        main_layout.addWidget(task_frame)

        audio_frame = QFrame()
        audio_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 15px;
                padding: 15px;
            }
        """)
        audio_layout = QVBoxLayout(audio_frame)
        audio_layout.setContentsMargins(15, 15, 15, 15)
        audio_layout.setSpacing(10)

        audio_header_layout = QHBoxLayout()
        audio_label = QLabel("🎵 白噪音")
        audio_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        audio_header_layout.addWidget(audio_label)
        audio_header_layout.addStretch()
        audio_layout.addLayout(audio_header_layout)

        self._audio_buttons = {}
        self._audio_sliders = {}
        self._volume_labels = {}

        NOISE_ICONS = {
            WhiteNoiseType.RAIN: "🌧️",
            WhiteNoiseType.CAFE: "☕",
            WhiteNoiseType.FOREST: "🌲",
            WhiteNoiseType.WAVE: "🌊",
        }

        for noise_type in WhiteNoiseType.ALL:
            noise_layout = QHBoxLayout()
            noise_layout.setSpacing(8)

            icon = NOISE_ICONS.get(noise_type, "▶")
            btn = QPushButton(icon)
            btn.setCheckable(True)
            btn.setFixedSize(35, 35)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #3D3D4F;
                    font-size: 18px;
                    border-radius: 10px;
                }
                QPushButton:checked {
                    background-color: #4ECDC4;
                }
                QPushButton:hover {
                    background-color: #4D4D5F;
                }
                QPushButton:checked:hover {
                    background-color: #5EDDD4;
                }
            """)
            btn.clicked.connect(lambda checked, nt=noise_type: self._on_audio_toggle(nt, checked))
            noise_layout.addWidget(btn)

            name_label = QLabel(WhiteNoiseType.NAMES[noise_type])
            name_label.setStyleSheet("""
                font-size: 14px;
                color: #FFFFFF;
                font-weight: bold;
                background-color: rgba(78, 205, 196, 0.15);
                padding: 6px 12px;
                border-radius: 6px;
            """)
            name_label.setMinimumWidth(60)
            name_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            noise_layout.addWidget(name_label)

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(50)
            slider.setMinimumWidth(80)
            slider.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            slider.valueChanged.connect(lambda value, nt=noise_type: self._on_volume_changed(nt, value))
            noise_layout.addWidget(slider, 1)

            volume_value_label = QLabel("50%")
            volume_value_label.setStyleSheet("""
                font-size: 13px;
                color: #4ECDC4;
                font-weight: bold;
                background-color: rgba(78, 205, 196, 0.15);
                padding: 6px 10px;
                border-radius: 6px;
            """)
            volume_value_label.setMinimumWidth(45)
            volume_value_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
            noise_layout.addWidget(volume_value_label)

            audio_layout.addLayout(noise_layout)
            self._audio_buttons[noise_type] = btn
            self._audio_sliders[noise_type] = slider
            self._volume_labels[noise_type] = volume_value_label

        main_layout.addWidget(audio_frame)

        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(10)

        self._stats_btn = QPushButton("📊 统计")
        self._stats_btn.setMinimumWidth(100)
        self._stats_btn.clicked.connect(self._on_stats_clicked)
        bottom_layout.addWidget(self._stats_btn)

        self._settings_btn = QPushButton("⚙️ 设置")
        self._settings_btn.setMinimumWidth(100)
        self._settings_btn.clicked.connect(self._on_settings_clicked)
        bottom_layout.addWidget(self._settings_btn)

        bottom_layout.addStretch()

        main_layout.addLayout(bottom_layout)

    def _connect_signals(self):
        self._timer.time_updated.connect(self._on_time_updated)
        self._timer.state_changed.connect(self._on_state_changed)
        self._timer.mode_changed.connect(self._on_mode_changed)
        self._timer.completed.connect(self._on_timer_completed)

        self._pomodoro_radio.toggled.connect(self._on_mode_radio_changed)
        self._short_break_radio.toggled.connect(self._on_mode_radio_changed)
        self._long_break_radio.toggled.connect(self._on_mode_radio_changed)

    def _load_tasks(self):
        self._task_list.clear()
        tasks = self._db.get_tasks()
        for task in tasks:
            self._add_task_widget(task['id'], task['title'], task['completed'] == 1)

    def _add_task_widget(self, task_id: int, title: str, completed: bool):
        item = QListWidgetItem(self._task_list)
        widget = TaskWidget(task_id, title, completed)
        widget.task_checked.connect(self._on_task_checked)
        widget.task_deleted.connect(self._on_task_deleted)
        widget.task_selected.connect(self._on_task_selected)
        
        item.setSizeHint(widget.sizeHint())
        self._task_list.setItemWidget(item, widget)

    def _on_add_task(self):
        title = self._task_input.text().strip()
        if not title:
            return
        
        task_id = self._db.add_task(title)
        self._add_task_widget(task_id, title, False)
        self._task_input.clear()

    def _on_task_checked(self, task_id: int, completed: bool):
        self._db.update_task(task_id, completed=completed)

    def _on_task_deleted(self, task_id: int):
        self._db.delete_task(task_id)
        for i in range(self._task_list.count()):
            item = self._task_list.item(i)
            widget = self._task_list.itemWidget(item)
            if widget and widget.task_id == task_id:
                self._task_list.takeItem(i)
                break
        
        if self._selected_task_id == task_id:
            self._selected_task_id = None
            self._timer.set_task(None)

    def _on_task_selected(self, task_id: int):
        self._selected_task_id = task_id
        self._timer.set_task(task_id)
        
        for i in range(self._task_list.count()):
            item = self._task_list.item(i)
            widget = self._task_list.itemWidget(item)
            if widget:
                widget.set_selected(widget.task_id == task_id)

    def _on_task_order_changed(self):
        task_order = []
        for i in range(self._task_list.count()):
            item = self._task_list.item(i)
            widget = self._task_list.itemWidget(item)
            if widget:
                task_order.append(widget.task_id)
        
        if task_order:
            self._db.reorder_tasks(task_order)

    def _on_mode_radio_changed(self):
        if self._pomodoro_radio.isChecked():
            self._timer.set_mode(TimerMode.POMODORO)
        elif self._short_break_radio.isChecked():
            self._timer.set_mode(TimerMode.SHORT_BREAK)
        else:
            self._timer.set_mode(TimerMode.LONG_BREAK)

    def _on_time_updated(self, minutes: int, seconds: int):
        time_text = f"{minutes:02d}:{seconds:02d}"
        self._progress_bar.set_text(time_text)
        self._update_progress()

    def _update_progress(self):
        progress = self._timer.progress
        self._progress_bar.set_progress(progress)

    def _on_state_changed(self, state: TimerState):
        self._update_control_buttons(state)

    def _on_mode_changed(self, mode: TimerMode):
        self._update_time_display()
        if mode == TimerMode.POMODORO:
            self._progress_bar.set_color(QColor("#FF6B6B"))
            self._start_btn.setText("开始专注")
        elif mode == TimerMode.SHORT_BREAK:
            self._progress_bar.set_color(QColor("#4ECDC4"))
            self._start_btn.setText("开始休息")
        else:
            self._progress_bar.set_color(QColor("#45B7D1"))
            self._start_btn.setText("开始休息")
        
        self._update_sub_text()

    def _update_time_display(self):
        remaining = self._timer.remaining_seconds
        minutes = remaining // 60
        seconds = remaining % 60
        time_text = f"{minutes:02d}:{seconds:02d}"
        self._progress_bar.set_text(time_text)
        self._update_progress()
        self._update_sub_text()

    def _update_sub_text(self):
        mode = self._timer.mode
        state = self._timer.state
        
        if state == TimerState.IDLE:
            if mode == TimerMode.POMODORO:
                self._progress_bar.set_sub_text("准备开始")
            elif mode == TimerMode.SHORT_BREAK:
                self._progress_bar.set_sub_text("短休息")
            else:
                self._progress_bar.set_sub_text("长休息")
        elif state == TimerState.RUNNING:
            if mode == TimerMode.POMODORO:
                self._progress_bar.set_sub_text("专注中...")
            else:
                self._progress_bar.set_sub_text("休息中...")
        elif state == TimerState.PAUSED:
            self._progress_bar.set_sub_text("已暂停")

    def _update_control_buttons(self, state: TimerState):
        if state == TimerState.IDLE:
            self._start_btn.show()
            self._pause_btn.hide()
            self._resume_btn.hide()
            self._skip_btn.hide()
            self._update_sub_text()
        elif state == TimerState.RUNNING:
            self._start_btn.hide()
            self._pause_btn.show()
            self._resume_btn.hide()
            self._skip_btn.show()
            self._update_sub_text()
        elif state == TimerState.PAUSED:
            self._start_btn.hide()
            self._pause_btn.hide()
            self._resume_btn.show()
            self._skip_btn.show()
            self._update_sub_text()

    def _on_start_clicked(self):
        self._timer.start()
        self._start_auto_play_audio()
        self._show_floating_window()
        self.showMinimized()

    def _on_pause_clicked(self):
        self._timer.pause()
        self._audio_player.stop_all()
        self._update_audio_buttons()

    def _on_resume_clicked(self):
        self._timer.resume()
        self._start_auto_play_audio()

    def _on_skip_clicked(self):
        self._timer.skip()
        self._audio_player.stop_all()
        self._update_audio_buttons()

    def _on_timer_completed(self, mode: TimerMode, task_id: int):
        if mode == TimerMode.POMODORO:
            duration = self._settings.get('pomodoro_duration', 25) * 60
            self._db.add_session('pomodoro', duration, task_id)
            self._pomodoro_count = self._timer.pomodoro_count
        
        next_mode = self._timer.suggest_next_mode()
        if next_mode == TimerMode.POMODORO:
            self._pomodoro_radio.setChecked(True)
        elif next_mode == TimerMode.SHORT_BREAK:
            self._short_break_radio.setChecked(True)
        else:
            self._long_break_radio.setChecked(True)
        
        self._audio_player.stop_all()
        self._update_audio_buttons()
        
        if self._floating_window:
            self._floating_window.shake()
        
        self._show_notification()

    def _start_auto_play_audio(self):
        for noise_type, btn in self._audio_buttons.items():
            if btn.isChecked():
                self._audio_player.play(noise_type)

    def _update_audio_buttons(self):
        for noise_type, btn in self._audio_buttons.items():
            btn.setChecked(self._audio_player.is_playing(noise_type))

    def _on_audio_toggle(self, noise_type: str, checked: bool):
        if checked:
            self._audio_player.play(noise_type)
        else:
            self._audio_player.pause(noise_type)

    def _on_volume_changed(self, noise_type: str, value: int):
        self._audio_player.set_volume(noise_type, value)
        if noise_type in self._volume_labels:
            self._volume_labels[noise_type].setText(f"{value}%")

    def _show_floating_window(self):
        if not self._floating_window:
            self._floating_window = FloatingWindow(self._timer, self._settings)
            self._floating_window.expand_clicked.connect(self._on_floating_expand)
            self._floating_window.pause_clicked.connect(self._on_floating_pause)
            self._floating_window.resume_clicked.connect(self._on_floating_resume)
            self._floating_window.skip_clicked.connect(self._on_floating_skip)
        
        self._floating_window.show()

    def _on_floating_expand(self):
        if self._floating_window:
            self._floating_window.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_floating_pause(self):
        self._timer.pause()
        self._audio_player.stop_all()
        self._update_audio_buttons()

    def _on_floating_resume(self):
        self._timer.resume()
        self._start_auto_play_audio()

    def _on_floating_skip(self):
        self._timer.skip()
        self._audio_player.stop_all()
        self._update_audio_buttons()

    def _on_stats_clicked(self):
        if not self._stats_window:
            self._stats_window = StatisticsWindow(self._db)
        self._stats_window.show()
        self._stats_window.raise_()
        self._stats_window.activateWindow()

    def _on_settings_clicked(self):
        if not self._settings_window:
            self._settings_window = SettingsWindow(self._db, self._settings)
            self._settings_window.settings_saved.connect(self._on_settings_saved)
        self._settings_window.show()
        self._settings_window.raise_()
        self._settings_window.activateWindow()

    def _on_settings_saved(self, settings: dict):
        self._settings = settings
        self._timer.update_settings(settings)
        if self._floating_window:
            self._floating_window.update_settings(settings)
        self._update_time_display()

    def _show_notification(self):
        try:
            from plyer import notification
            mode_name = "番茄钟" if self._timer.mode == TimerMode.POMODORO else "休息"
            notification.notify(
                title="番茄钟提醒",
                message=f"{mode_name}已完成！",
                app_name="番茄钟",
                timeout=5
            )
        except ImportError:
            pass

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    @property
    def timer(self) -> PomodoroTimer:
        return self._timer

    @property
    def floating_window(self) -> FloatingWindow:
        return self._floating_window
