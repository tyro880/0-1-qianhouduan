import sys
from PyQt6.QtWidgets import (
    QSystemTrayIcon, QMenu, QApplication, QMessageBox
)
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtCore import Qt, QTimer

from modules.main_panel import MainPanel
from modules.timer import TimerState
from modules.database import Database


class SystemTray(QSystemTrayIcon):
    def __init__(self, main_panel: MainPanel, db: Database, parent=None):
        super().__init__(parent)
        self._main_panel = main_panel
        self._db = db
        self._timer = main_panel.timer
        
        self._init_icon()
        self._init_menu()
        self._connect_signals()
        
        self._update_tooltip()

    def _init_icon(self):
        self._create_tray_icon()
        
        self._blink_timer = QTimer()
        self._blink_timer.timeout.connect(self._on_blink)
        self._blink_state = False

    def _create_tray_icon(self):
        try:
            from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont
            
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.transparent)
            
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            painter.setBrush(QColor("#FF6B6B"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(2, 2, 28, 28)
            
            painter.setPen(QColor("#FFFFFF"))
            font = QFont("Microsoft YaHei", 14, QFont.Weight.Bold)
            painter.setFont(font)
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "🍅")
            
            painter.end()
            
            self._icon = QIcon(pixmap)
            self._active_icon = self._icon
            
            self.setIcon(self._icon)
        except Exception as e:
            print(f"Failed to create tray icon: {e}")

    def _init_menu(self):
        self._menu = QMenu()
        self._menu.setStyleSheet("""
            QMenu {
                background-color: #2D2D3F;
                border: 1px solid #3D3D4F;
                border-radius: 8px;
                padding: 5px;
            }
            QMenu::item {
                background-color: transparent;
                padding: 8px 25px;
                color: #FFFFFF;
                font-size: 13px;
            }
            QMenu::item:selected {
                background-color: #4ECDC4;
                border-radius: 5px;
            }
            QMenu::separator {
                height: 1px;
                background-color: #3D3D4F;
                margin: 5px 10px;
            }
        """)

        self._show_action = QAction("显示主窗口", self)
        self._show_action.triggered.connect(self._on_show_main)
        self._menu.addAction(self._show_action)

        self._show_floating_action = QAction("显示悬浮窗", self)
        self._show_floating_action.triggered.connect(self._on_show_floating)
        self._menu.addAction(self._show_floating_action)

        self._menu.addSeparator()

        self._start_pause_action = QAction("开始专注", self)
        self._start_pause_action.triggered.connect(self._on_start_pause)
        self._menu.addAction(self._start_pause_action)

        self._skip_action = QAction("跳过", self)
        self._skip_action.triggered.connect(self._on_skip)
        self._menu.addAction(self._skip_action)

        self._menu.addSeparator()

        self._stats_action = QAction("数据统计", self)
        self._stats_action.triggered.connect(self._on_show_stats)
        self._menu.addAction(self._stats_action)

        self._settings_action = QAction("设置", self)
        self._settings_action.triggered.connect(self._on_show_settings)
        self._menu.addAction(self._settings_action)

        self._menu.addSeparator()

        self._exit_action = QAction("退出", self)
        self._exit_action.triggered.connect(self._on_exit)
        self._menu.addAction(self._exit_action)

        self.setContextMenu(self._menu)

    def _connect_signals(self):
        self.activated.connect(self._on_tray_activated)
        self._timer.state_changed.connect(self._on_timer_state_changed)
        self._timer.time_updated.connect(self._update_tooltip)
        self._timer.mode_changed.connect(self._update_tooltip)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self._main_panel.isVisible():
                self._main_panel.hide()
            else:
                self._main_panel.show()
                self._main_panel.raise_()
                self._main_panel.activateWindow()

    def _on_show_main(self):
        self._main_panel.show()
        self._main_panel.raise_()
        self._main_panel.activateWindow()

    def _on_show_floating(self):
        if self._main_panel.floating_window:
            self._main_panel.floating_window.show()
        else:
            self._main_panel._show_floating_window()

    def _on_start_pause(self):
        state = self._timer.state
        if state == TimerState.IDLE:
            self._timer.start()
            self._main_panel._start_auto_play_audio()
            self._main_panel._show_floating_window()
        elif state == TimerState.RUNNING:
            self._timer.pause()
            self._main_panel._audio_player.stop_all()
        elif state == TimerState.PAUSED:
            self._timer.resume()
            self._main_panel._start_auto_play_audio()

    def _on_skip(self):
        self._timer.skip()
        self._main_panel._audio_player.stop_all()

    def _on_show_stats(self):
        self._main_panel._on_stats_clicked()

    def _on_show_settings(self):
        self._main_panel._on_settings_clicked()

    def _on_exit(self):
        reply = QMessageBox.question(
            None,
            "确认退出",
            "确定要退出番茄钟吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self._main_panel._audio_player.stop_all()
            if self._main_panel.floating_window:
                self._main_panel.floating_window.close()
            self._db.close()
            QApplication.quit()

    def _on_timer_state_changed(self, state: TimerState):
        self._update_menu_actions(state)
        self._update_tooltip()
        
        if state == TimerState.RUNNING:
            self._blink_timer.start(500)
        else:
            self._blink_timer.stop()
            self.setIcon(self._icon)

    def _on_blink(self):
        self._blink_state = not self._blink_state
        if self._blink_state:
            self.setIcon(self._active_icon)
        else:
            self.setIcon(self._icon)

    def _update_menu_actions(self, state: TimerState):
        if state == TimerState.IDLE:
            self._start_pause_action.setText("开始专注")
            self._start_pause_action.setEnabled(True)
            self._skip_action.setEnabled(False)
        elif state == TimerState.RUNNING:
            self._start_pause_action.setText("暂停")
            self._start_pause_action.setEnabled(True)
            self._skip_action.setEnabled(True)
        elif state == TimerState.PAUSED:
            self._start_pause_action.setText("继续")
            self._start_pause_action.setEnabled(True)
            self._skip_action.setEnabled(True)
        elif state == TimerState.COMPLETED:
            self._start_pause_action.setText("开始专注")
            self._start_pause_action.setEnabled(True)
            self._skip_action.setEnabled(False)

    def _update_tooltip(self):
        minutes = self._timer.remaining_seconds // 60
        seconds = self._timer.remaining_seconds % 60
        
        mode_name = ""
        if self._timer.mode.value == "pomodoro":
            mode_name = "🍅 番茄"
        elif self._timer.mode.value == "short_break":
            mode_name = "☕ 短休息"
        else:
            mode_name = "🌿 长休息"
        
        state_name = ""
        state = self._timer.state
        if state == TimerState.IDLE:
            state_name = " (未开始)"
        elif state == TimerState.RUNNING:
            state_name = " (运行中)"
        elif state == TimerState.PAUSED:
            state_name = " (已暂停)"
        
        tooltip = f"{mode_name}{state_name}\n{minutes:02d}:{seconds:02d}"
        self.setToolTip(tooltip)
