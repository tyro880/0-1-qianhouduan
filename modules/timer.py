from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from enum import Enum
from typing import Optional


class TimerMode(Enum):
    POMODORO = "pomodoro"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


class TimerState(Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"


class PomodoroTimer(QObject):
    time_updated = pyqtSignal(int, int)
    state_changed = pyqtSignal(TimerState)
    mode_changed = pyqtSignal(TimerMode)
    completed = pyqtSignal(TimerMode, int)
    pomodoro_count_updated = pyqtSignal(int)

    def __init__(self, settings: dict = None):
        super().__init__()
        self.settings = settings or {}
        self._mode = TimerMode.POMODORO
        self._state = TimerState.IDLE
        self._remaining_seconds = self.get_duration(self._mode)
        self._total_seconds = self._remaining_seconds
        self._pomodoro_count = 0
        self._current_task_id = None
        
        self.timer = QTimer()
        self.timer.timeout.connect(self._tick)
        self.timer.setInterval(1000)

    def get_duration(self, mode: TimerMode) -> int:
        if mode == TimerMode.POMODORO:
            return self.settings.get('pomodoro_duration', 25) * 60
        elif mode == TimerMode.SHORT_BREAK:
            return self.settings.get('short_break_duration', 5) * 60
        elif mode == TimerMode.LONG_BREAK:
            return self.settings.get('long_break_duration', 15) * 60
        return 25 * 60

    def set_mode(self, mode: TimerMode):
        if self._state in [TimerState.RUNNING, TimerState.PAUSED]:
            return
        self._mode = mode
        self._remaining_seconds = self.get_duration(mode)
        self._total_seconds = self._remaining_seconds
        self.mode_changed.emit(mode)
        self._emit_time_update()

    def set_task(self, task_id: Optional[int]):
        self._current_task_id = task_id

    def start(self):
        if self._state == TimerState.RUNNING:
            return
        self._state = TimerState.RUNNING
        self.timer.start()
        self.state_changed.emit(self._state)

    def pause(self):
        if self._state != TimerState.RUNNING:
            return
        self._state = TimerState.PAUSED
        self.timer.stop()
        self.state_changed.emit(self._state)

    def resume(self):
        if self._state != TimerState.PAUSED:
            return
        self._state = TimerState.RUNNING
        self.timer.start()
        self.state_changed.emit(self._state)

    def skip(self):
        self.timer.stop()
        self._state = TimerState.IDLE
        self._remaining_seconds = self.get_duration(self._mode)
        self._total_seconds = self._remaining_seconds
        self.state_changed.emit(self._state)
        self._emit_time_update()

    def reset(self):
        self.timer.stop()
        self._state = TimerState.IDLE
        self._remaining_seconds = self.get_duration(self._mode)
        self._total_seconds = self._remaining_seconds
        self.state_changed.emit(self._state)
        self._emit_time_update()

    def _tick(self):
        if self._remaining_seconds > 0:
            self._remaining_seconds -= 1
            self._emit_time_update()
        else:
            self._on_completed()

    def _on_completed(self):
        self.timer.stop()
        self._state = TimerState.COMPLETED
        self.state_changed.emit(self._state)
        
        if self._mode == TimerMode.POMODORO:
            self._pomodoro_count += 1
            self.pomodoro_count_updated.emit(self._pomodoro_count)
        
        self.completed.emit(self._mode, self._current_task_id)
        
        self._state = TimerState.IDLE
        self._remaining_seconds = self.get_duration(self._mode)
        self._total_seconds = self._remaining_seconds
        self._emit_time_update()

    def suggest_next_mode(self) -> TimerMode:
        if self._mode == TimerMode.POMODORO:
            if (self._pomodoro_count + 1) % 4 == 0:
                return TimerMode.LONG_BREAK
            else:
                return TimerMode.SHORT_BREAK
        else:
            return TimerMode.POMODORO

    def _emit_time_update(self):
        minutes = self._remaining_seconds // 60
        seconds = self._remaining_seconds % 60
        self.time_updated.emit(minutes, seconds)

    @property
    def mode(self) -> TimerMode:
        return self._mode

    @property
    def state(self) -> TimerState:
        return self._state

    @property
    def remaining_seconds(self) -> int:
        return self._remaining_seconds

    @property
    def total_seconds(self) -> int:
        return self._total_seconds

    @property
    def progress(self) -> float:
        if self._total_seconds == 0:
            return 0.0
        return 1.0 - (self._remaining_seconds / self._total_seconds)

    @property
    def pomodoro_count(self) -> int:
        return self._pomodoro_count

    @property
    def current_task_id(self) -> Optional[int]:
        return self._current_task_id

    def update_settings(self, settings: dict):
        self.settings.update(settings)
        if self._state == TimerState.IDLE:
            self._remaining_seconds = self.get_duration(self._mode)
            self._total_seconds = self._remaining_seconds
            self._emit_time_update()
