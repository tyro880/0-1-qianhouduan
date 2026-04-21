import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QListWidget, QListWidgetItem, QLineEdit,
    QFrame, QButtonGroup, QRadioButton, QSlider,
    QSpacerItem, QSizePolicy, QMessageBox, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal, QMimeData, QPoint, QTimer
from PyQt6.QtGui import QFont, QDrag, QColor, QPalette, QCursor

from modules.timer import PomodoroTimer, TimerState, TimerMode
from modules.floating_window import FloatingWindow
from modules.audio_player import AudioPlayer, WhiteNoiseType
from modules.database import Database
from modules.statistics_window import StatisticsWindow
from modules.settings_window import SettingsWindow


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
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        self._check_btn = QPushButton()
        self._check_btn.setFixedSize(20, 20)
        self._check_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_check_button()
        self._check_btn.clicked.connect(self._on_check_clicked)
        layout.addWidget(self._check_btn)

        self._title_label = QLabel(self._title)
        self._title_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._update_title_style()
        layout.addWidget(self._title_label)

        self._delete_btn = QPushButton("✕")
        self._delete_btn.setFixedSize(20, 20)
        self._delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._delete_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                color: #888888;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #FF6B6B;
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
                    border-radius: 10px;
                    color: white;
                    font-size: 12px;
                    font-weight: bold;
                }
            """)
        else:
            self._check_btn.setText("")
            self._check_btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: 2px solid #666666;
                    border-radius: 10px;
                }
                QPushButton:hover {
                    border-color: #4ECDC4;
                }
            """)

    def _update_title_style(self):
        if self._completed:
            self._title_label.setStyleSheet("color: #666666; text-decoration: line-through;")
        else:
            self._title_label.setStyleSheet("color: #FFFFFF;")

    def _update_background(self):
        if self._is_selected:
            self.setStyleSheet("""
                QWidget {
                    background-color: rgba(78, 205, 196, 0.2);
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget {
                    background-color: transparent;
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
        self.setMinimumSize(400, 600)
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
                padding: 8px 12px;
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
                width: 16px;
                height: 16px;
                border-radius: 8px;
                border: 2px solid #666666;
            }
            QRadioButton::indicator:checked {
                border-color: #4ECDC4;
                background-color: #4ECDC4;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background-color: #3D3D4F;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 16px;
                height: 16px;
                background-color: #4ECDC4;
                border-radius: 8px;
                margin: -5px 0;
            }
            QListWidget {
                background-color: transparent;
                border: none;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        mode_group = QButtonGroup(self)
        
        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(10)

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

        layout.addLayout(mode_layout)

        time_frame = QFrame()
        time_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 15px;
                padding: 20px;
            }
        """)
        time_layout = QVBoxLayout(time_frame)
        time_layout.setSpacing(10)
        time_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._time_display = QLabel("25:00")
        self._time_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        time_font = QFont("Microsoft YaHei", 64, QFont.Weight.Bold)
        self._time_display.setFont(time_font)
        self._time_display.setStyleSheet("color: #FF6B6B;")
        time_layout.addWidget(self._time_display)

        control_layout = QHBoxLayout()
        control_layout.setSpacing(10)

        self._start_btn = QPushButton("开始专注")
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF6B6B;
                font-weight: bold;
                font-size: 16px;
                padding: 12px 30px;
            }
            QPushButton:hover {
                background-color: #FF8080;
            }
        """)
        self._start_btn.clicked.connect(self._on_start_clicked)
        control_layout.addWidget(self._start_btn)

        self._pause_btn = QPushButton("暂停")
        self._pause_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-weight: bold;
                font-size: 16px;
                padding: 12px 30px;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._pause_btn.clicked.connect(self._on_pause_clicked)
        self._pause_btn.hide()
        control_layout.addWidget(self._pause_btn)

        self._resume_btn = QPushButton("继续")
        self._resume_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-weight: bold;
                font-size: 16px;
                padding: 12px 30px;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._resume_btn.clicked.connect(self._on_resume_clicked)
        self._resume_btn.hide()
        control_layout.addWidget(self._resume_btn)

        self._skip_btn = QPushButton("跳过")
        self._skip_btn.clicked.connect(self._on_skip_clicked)
        self._skip_btn.hide()
        control_layout.addWidget(self._skip_btn)

        time_layout.addLayout(control_layout)
        layout.addWidget(time_frame)

        task_label = QLabel("📋 待办任务")
        task_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        layout.addWidget(task_label)

        add_task_layout = QHBoxLayout()
        add_task_layout.setSpacing(10)

        self._task_input = QLineEdit()
        self._task_input.setPlaceholderText("添加新任务...")
        self._task_input.returnPressed.connect(self._on_add_task)
        add_task_layout.addWidget(self._task_input)

        self._add_task_btn = QPushButton("+")
        self._add_task_btn.setFixedSize(40, 40)
        self._add_task_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-size: 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._add_task_btn.clicked.connect(self._on_add_task)
        add_task_layout.addWidget(self._add_task_btn)

        layout.addLayout(add_task_layout)

        self._task_list = DragListWidget()
        self._task_list.setMinimumHeight(150)
        self._task_list.order_changed.connect(self._on_task_order_changed)
        layout.addWidget(self._task_list)

        audio_frame = QFrame()
        audio_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 12px;
                padding: 15px;
            }
        """)
        audio_layout = QVBoxLayout(audio_frame)
        audio_layout.setSpacing(10)

        audio_label = QLabel("🎵 白噪音")
        audio_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #AAAAAA;")
        audio_layout.addWidget(audio_label)

        self._audio_buttons = {}
        self._audio_sliders = {}

        for noise_type in WhiteNoiseType.ALL:
            noise_layout = QHBoxLayout()
            noise_layout.setSpacing(10)

            btn = QPushButton(WhiteNoiseType.NAMES[noise_type])
            btn.setCheckable(True)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #3D3D4F;
                    padding: 8px 15px;
                    font-size: 12px;
                    min-width: 80px;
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

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(50)
            slider.setFixedWidth(100)
            slider.valueChanged.connect(lambda value, nt=noise_type: self._on_volume_changed(nt, value))
            noise_layout.addWidget(slider)

            volume_label = QLabel(f"{WhiteNoiseType.NAMES[noise_type]}")
            volume_label.setStyleSheet("font-size: 11px; color: #888888;")
            volume_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            volume_label.setFixedWidth(60)
            noise_layout.addWidget(volume_label)

            audio_layout.addLayout(noise_layout)
            self._audio_buttons[noise_type] = btn
            self._audio_sliders[noise_type] = slider

        layout.addWidget(audio_frame)

        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(10)

        self._stats_btn = QPushButton("📊 统计")
        self._stats_btn.clicked.connect(self._on_stats_clicked)
        bottom_layout.addWidget(self._stats_btn)

        self._settings_btn = QPushButton("⚙️ 设置")
        self._settings_btn.clicked.connect(self._on_settings_clicked)
        bottom_layout.addWidget(self._settings_btn)

        layout.addLayout(bottom_layout)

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
        self._time_display.setText(f"{minutes:02d}:{seconds:02d}")

    def _on_state_changed(self, state: TimerState):
        self._update_control_buttons(state)

    def _on_mode_changed(self, mode: TimerMode):
        self._update_time_display()
        if mode == TimerMode.POMODORO:
            self._time_display.setStyleSheet("color: #FF6B6B;")
        elif mode == TimerMode.SHORT_BREAK:
            self._time_display.setStyleSheet("color: #4ECDC4;")
        else:
            self._time_display.setStyleSheet("color: #45B7D1;")

    def _update_time_display(self):
        remaining = self._timer.remaining_seconds
        minutes = remaining // 60
        seconds = remaining % 60
        self._time_display.setText(f"{minutes:02d}:{seconds:02d}")

    def _update_control_buttons(self, state: TimerState):
        if state == TimerState.IDLE:
            self._start_btn.show()
            self._pause_btn.hide()
            self._resume_btn.hide()
            self._skip_btn.hide()
            self._start_btn.setText("开始专注" if self._timer.mode == TimerMode.POMODORO else "开始休息")
        elif state == TimerState.RUNNING:
            self._start_btn.hide()
            self._pause_btn.show()
            self._resume_btn.hide()
            self._skip_btn.show()
        elif state == TimerState.PAUSED:
            self._start_btn.hide()
            self._pause_btn.hide()
            self._resume_btn.show()
            self._skip_btn.show()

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
