from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QSpinBox, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from modules.database import Database


class SettingsWindow(QWidget):
    settings_saved = pyqtSignal(dict)

    def __init__(self, db: Database, current_settings: dict = None, parent=None):
        super().__init__(parent)
        self._db = db
        self._current_settings = current_settings or {}
        self._init_ui()
        self._load_settings()

    def _init_ui(self):
        self.setWindowTitle("设置")
        self.setMinimumSize(400, 400)
        self.setStyleSheet("""
            QWidget {
                background-color: #1E1E2E;
                color: #FFFFFF;
            }
            QLabel {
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
            QSpinBox {
                background-color: #2D2D3F;
                border: 1px solid #3D3D4F;
                border-radius: 6px;
                padding: 5px 10px;
                color: #FFFFFF;
                font-size: 14px;
            }
            QSpinBox:focus {
                border-color: #4ECDC4;
            }
            QSlider::groove:horizontal {
                height: 8px;
                background-color: #3D3D4F;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                width: 20px;
                height: 20px;
                background-color: #4ECDC4;
                border-radius: 10px;
                margin: -6px 0;
            }
            QSlider::handle:horizontal:hover {
                background-color: #5EDDD4;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        title_label = QLabel("⚙️ 设置")
        title_label.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
        layout.addWidget(title_label)

        duration_frame = QFrame()
        duration_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 12px;
                padding: 15px;
            }
        """)
        duration_layout = QVBoxLayout(duration_frame)
        duration_layout.setSpacing(15)

        duration_title = QLabel("⏱️ 时长设置 (分钟)")
        duration_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        duration_layout.addWidget(duration_title)

        pomodoro_layout = QHBoxLayout()
        pomodoro_label = QLabel("🍅 番茄时长:")
        pomodoro_label.setStyleSheet("font-size: 13px;")
        pomodoro_layout.addWidget(pomodoro_label)

        self._pomodoro_spin = QSpinBox()
        self._pomodoro_spin.setRange(1, 60)
        self._pomodoro_spin.setValue(25)
        pomodoro_layout.addWidget(self._pomodoro_spin)
        pomodoro_layout.addStretch()

        duration_layout.addLayout(pomodoro_layout)

        short_break_layout = QHBoxLayout()
        short_break_label = QLabel("☕ 短休息时长:")
        short_break_label.setStyleSheet("font-size: 13px;")
        short_break_layout.addWidget(short_break_label)

        self._short_break_spin = QSpinBox()
        self._short_break_spin.setRange(1, 30)
        self._short_break_spin.setValue(5)
        short_break_layout.addWidget(self._short_break_spin)
        short_break_layout.addStretch()

        duration_layout.addLayout(short_break_layout)

        long_break_layout = QHBoxLayout()
        long_break_label = QLabel("🌿 长休息时长:")
        long_break_label.setStyleSheet("font-size: 13px;")
        long_break_layout.addWidget(long_break_label)

        self._long_break_spin = QSpinBox()
        self._long_break_spin.setRange(1, 60)
        self._long_break_spin.setValue(15)
        long_break_layout.addWidget(self._long_break_spin)
        long_break_layout.addStretch()

        duration_layout.addLayout(long_break_layout)

        layout.addWidget(duration_frame)

        opacity_frame = QFrame()
        opacity_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 12px;
                padding: 15px;
            }
        """)
        opacity_layout = QVBoxLayout(opacity_frame)
        opacity_layout.setSpacing(15)

        opacity_title = QLabel("👁️ 悬浮窗透明度")
        opacity_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        opacity_layout.addWidget(opacity_title)

        opacity_slider_layout = QHBoxLayout()
        
        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(30, 100)
        self._opacity_slider.setValue(85)
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)
        opacity_slider_layout.addWidget(self._opacity_slider)

        self._opacity_value_label = QLabel("85%")
        self._opacity_value_label.setStyleSheet("font-size: 13px; color: #4ECDC4; font-weight: bold;")
        self._opacity_value_label.setMinimumWidth(50)
        opacity_slider_layout.addWidget(self._opacity_value_label)

        opacity_layout.addLayout(opacity_slider_layout)

        hint_label = QLabel("提示: 鼠标悬停在悬浮窗上时会完全显示")
        hint_label.setStyleSheet("font-size: 11px; color: #666666;")
        opacity_layout.addWidget(hint_label)

        layout.addWidget(opacity_frame)

        layout.addStretch()

        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        self._reset_btn = QPushButton("恢复默认")
        self._reset_btn.clicked.connect(self._on_reset_clicked)
        button_layout.addWidget(self._reset_btn)

        button_layout.addStretch()

        self._save_btn = QPushButton("保存设置")
        self._save_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #5EDDD4;
            }
        """)
        self._save_btn.clicked.connect(self._on_save_clicked)
        button_layout.addWidget(self._save_btn)

        layout.addLayout(button_layout)

    def _load_settings(self):
        settings = self._current_settings
        if settings:
            self._pomodoro_spin.setValue(settings.get('pomodoro_duration', 25))
            self._short_break_spin.setValue(settings.get('short_break_duration', 5))
            self._long_break_spin.setValue(settings.get('long_break_duration', 15))
            opacity = int(settings.get('opacity', 0.85) * 100)
            self._opacity_slider.setValue(opacity)
            self._opacity_value_label.setText(f"{opacity}%")

    def _on_opacity_changed(self, value: int):
        self._opacity_value_label.setText(f"{value}%")

    def _on_reset_clicked(self):
        self._pomodoro_spin.setValue(25)
        self._short_break_spin.setValue(5)
        self._long_break_spin.setValue(15)
        self._opacity_slider.setValue(85)
        self._opacity_value_label.setText("85%")

    def _on_save_clicked(self):
        settings = {
            'pomodoro_duration': self._pomodoro_spin.value(),
            'short_break_duration': self._short_break_spin.value(),
            'long_break_duration': self._long_break_spin.value(),
            'opacity': self._opacity_slider.value() / 100.0
        }
        
        self._db.save_settings(settings)
        self._current_settings = settings
        self.settings_saved.emit(settings)
        
        QMessageBox.information(self, "提示", "设置已保存！")
        self.close()
