from datetime import datetime, timedelta
from collections import defaultdict

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QScrollArea, QGridLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor

import pyqtgraph as pg
from pyqtgraph import ViewBox

from modules.database import Database


class StatisticsWindow(QWidget):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self._db = db
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        self.setWindowTitle("数据统计")
        self.setMinimumSize(700, 600)
        self.setStyleSheet("""
            QWidget {
                background-color: #1E1E2E;
                color: #FFFFFF;
            }
            QLabel {
                color: #FFFFFF;
            }
        """)

        pg.setConfigOptions(antialias=True)
        pg.setConfigOption('background', '#1E1E2E')
        pg.setConfigOption('foreground', '#AAAAAA')

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)

        stats_layout = QGridLayout()
        stats_layout.setSpacing(15)

        today_count_frame = self._create_stat_card(
            "今日番茄",
            "0",
            "🍅",
            "#FF6B6B"
        )
        stats_layout.addWidget(today_count_frame, 0, 0)

        total_time_frame = self._create_stat_card(
            "今日专注时长",
            "0分钟",
            "⏱️",
            "#4ECDC4"
        )
        stats_layout.addWidget(total_time_frame, 0, 1)

        total_count_frame = self._create_stat_card(
            "历史总番茄",
            "0",
            "📊",
            "#45B7D1"
        )
        stats_layout.addWidget(total_count_frame, 0, 2)

        self._today_count_label = today_count_frame.findChild(QLabel, "value_label")
        self._total_time_label = total_time_frame.findChild(QLabel, "value_label")
        self._total_count_label = total_count_frame.findChild(QLabel, "value_label")

        layout.addLayout(stats_layout)

        charts_layout = QHBoxLayout()
        charts_layout.setSpacing(20)

        pie_frame = QFrame()
        pie_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 15px;
                padding: 15px;
            }
        """)
        pie_layout = QVBoxLayout(pie_frame)
        pie_layout.setContentsMargins(15, 15, 15, 15)
        pie_layout.setSpacing(10)

        pie_title = QLabel("📈 各任务占比")
        pie_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        pie_layout.addWidget(pie_title)

        self._pie_widget = pg.GraphicsLayoutWidget()
        self._pie_widget.setBackground('#2D2D3F')
        pie_layout.addWidget(self._pie_widget, 1)

        self._pie_no_data = QLabel("暂无数据")
        self._pie_no_data.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pie_no_data.setStyleSheet("color: #666666; font-size: 14px;")
        pie_layout.addWidget(self._pie_no_data)

        charts_layout.addWidget(pie_frame, 1)

        bar_frame = QFrame()
        bar_frame.setStyleSheet("""
            QFrame {
                background-color: #2D2D3F;
                border-radius: 15px;
                padding: 15px;
            }
        """)
        bar_layout = QVBoxLayout(bar_frame)
        bar_layout.setContentsMargins(15, 15, 15, 15)
        bar_layout.setSpacing(10)

        bar_title = QLabel("📅 近7天统计")
        bar_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #AAAAAA;")
        bar_layout.addWidget(bar_title)

        self._bar_widget = pg.GraphicsLayoutWidget()
        self._bar_widget.setBackground('#2D2D3F')
        bar_layout.addWidget(self._bar_widget, 1)

        self._bar_no_data = QLabel("暂无数据")
        self._bar_no_data.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._bar_no_data.setStyleSheet("color: #666666; font-size: 14px;")
        bar_layout.addWidget(self._bar_no_data)

        charts_layout.addWidget(bar_frame, 1)

        layout.addLayout(charts_layout, 1)

    def _create_stat_card(self, title: str, value: str, icon: str, color: str) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: #2D2D3F;
                border-radius: 12px;
                border-left: 4px solid {color};
            }}
        """)
        frame.setMinimumHeight(80)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(5)

        title_label = QLabel(f"{icon} {title}")
        title_label.setStyleSheet("color: #AAAAAA; font-size: 12px;")
        layout.addWidget(title_label)

        value_label = QLabel(value)
        value_label.setObjectName("value_label")
        value_label.setStyleSheet(f"color: {color}; font-size: 24px; font-weight: bold;")
        layout.addWidget(value_label)

        return frame

    def _load_data(self):
        today_sessions = self._db.get_today_sessions()
        last_7_days_sessions = self._db.get_last_7_days_sessions()
        task_stats = self._db.get_task_statistics()

        today_pomodoro_count = len([s for s in today_sessions if s['session_type'] == 'pomodoro'])
        today_total_seconds = sum(s['duration'] for s in today_sessions if s['session_type'] == 'pomodoro')
        today_total_minutes = today_total_seconds // 60
        total_count = len([s for s in last_7_days_sessions if s['session_type'] == 'pomodoro'])

        self._today_count_label.setText(str(today_pomodoro_count))
        if today_total_minutes >= 60:
            hours = today_total_minutes // 60
            mins = today_total_minutes % 60
            self._total_time_label.setText(f"{hours}小时{mins}分钟" if mins > 0 else f"{hours}小时")
        else:
            self._total_time_label.setText(f"{today_total_minutes}分钟")
        self._total_count_label.setText(str(total_count))

        self._update_pie_chart(task_stats)
        self._update_bar_chart(last_7_days_sessions)

    def _update_pie_chart(self, task_stats):
        self._pie_widget.clear()
        
        if not task_stats:
            self._pie_no_data.show()
            self._pie_widget.hide()
            return

        self._pie_no_data.hide()
        self._pie_widget.show()

        colors = [
            (255, 107, 107),
            (78, 205, 196),
            (69, 183, 209),
            (255, 217, 61),
            (159, 122, 234),
            (255, 159, 67),
        ]

        values = []
        labels = []
        for stat in task_stats:
            values.append(stat['session_count'])
            labels.append(f"{stat['title']} ({stat['session_count']})")

        plot = self._pie_widget.addPlot(row=0, col=0)
        plot.setAspectLocked(True)
        plot.hideAxis('bottom')
        plot.hideAxis('left')
        plot.setBackground('#2D2D3F')

        total = sum(values)
        if total == 0:
            return

        import math
        
        current_angle = 0
        radius = 1.0
        
        for i, value in enumerate(values):
            color = colors[i % len(colors)]
            start_angle = current_angle
            end_angle = current_angle + (value / total) * 360
            
            start_rad = math.radians(start_angle)
            end_rad = math.radians(end_angle)
            
            num_points = 30
            points_x = [0]
            points_y = [0]
            
            for j in range(num_points + 1):
                angle_rad = start_rad + (end_rad - start_rad) * (j / num_points)
                points_x.append(radius * math.cos(angle_rad))
                points_y.append(radius * math.sin(angle_rad))
            
            points_x.append(0)
            points_y.append(0)
            
            fill = pg.FillBetweenItem(
                pg.PlotDataItem(points_x, points_y),
                pg.PlotDataItem([0], [0]),
                brush=pg.mkBrush(color)
            )
            plot.addItem(fill)
            
            current_angle = end_angle
        
        plot.setXRange(-1.2, 1.2)
        plot.setYRange(-1.2, 1.2)

    def _update_bar_chart(self, sessions):
        self._bar_widget.clear()
        
        if not sessions:
            self._bar_no_data.show()
            self._bar_widget.hide()
            return

        self._bar_no_data.hide()
        self._bar_widget.show()

        daily_counts = defaultdict(int)
        today = datetime.now().date()
        
        for i in range(7):
            date = today - timedelta(days=6 - i)
            daily_counts[date.isoformat()] = 0

        for session in sessions:
            if session['session_type'] == 'pomodoro':
                completed_at = datetime.fromisoformat(session['completed_at']).date().isoformat()
                if completed_at in daily_counts:
                    daily_counts[completed_at] += 1

        dates = []
        counts = []
        for i in range(7):
            date = today - timedelta(days=6 - i)
            date_str = date.isoformat()
            dates.append(date.strftime('%m-%d'))
            counts.append(daily_counts[date_str])

        plot = self._bar_widget.addPlot(row=0, col=0)
        plot.setBackground('#2D2D3F')
        plot.setMenuEnabled(False)
        plot.setMouseEnabled(x=False, y=False)
        plot.hideButtons()

        x = list(range(len(dates)))
        bar_colors = [QColor(78, 205, 196) for _ in range(len(counts))]
        
        bar_width = 0.6
        bg = pg.BarGraphItem(x=x, height=counts, width=bar_width, brushes=bar_colors)
        plot.addItem(bg)

        plot.getAxis('bottom').setTicks([list(zip(x, dates))])
        plot.getAxis('left').setTickSpacing(1, 1)
        
        plot.setYRange(0, max(counts) + 1 if counts else 1)
        plot.setXRange(-0.5, len(dates) - 0.5)

        plot.getAxis('bottom').setPen('#AAAAAA')
        plot.getAxis('left').setPen('#AAAAAA')
        plot.getAxis('bottom').setTextPen('#AAAAAA')
        plot.getAxis('left').setTextPen('#AAAAAA')

    def showEvent(self, event):
        super().showEvent(event)
        self._load_data()
