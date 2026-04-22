import sqlite3
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional


class Database:
    def __init__(self, db_path: str = None):
        if db_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            db_path = os.path.join(base_dir, "pomodoro.db")
        self.db_path = db_path
        self._conn = None

    def get_connection(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    def init_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_type TEXT NOT NULL,
                duration INTEGER NOT NULL,
                task_id INTEGER,
                completed_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                completed INTEGER DEFAULT 0,
                sort_order INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        conn.commit()

    def get_settings(self) -> Dict:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT key, value FROM settings')
        rows = cursor.fetchall()
        settings = {}
        for row in rows:
            key = row['key']
            value = row['value']
            if key in ['pomodoro_duration', 'short_break_duration', 'long_break_duration']:
                try:
                    value = int(value)
                except (ValueError, TypeError):
                    if key == 'pomodoro_duration':
                        value = 25
                    elif key == 'short_break_duration':
                        value = 5
                    else:
                        value = 15
            elif key == 'opacity':
                try:
                    value = float(value)
                    value = max(0.3, min(1.0, value))
                except (ValueError, TypeError):
                    value = 0.85
            settings[key] = value
        return settings

    def save_settings(self, settings: Dict):
        conn = self.get_connection()
        cursor = conn.cursor()
        for key, value in settings.items():
            cursor.execute('''
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = ?
            ''', (key, str(value), str(value)))
        conn.commit()

    def add_session(self, session_type: str, duration: int, task_id: Optional[int] = None):
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute('''
            INSERT INTO sessions (session_type, duration, task_id, completed_at)
            VALUES (?, ?, ?, ?)
        ''', (session_type, duration, task_id, now))
        conn.commit()
        return cursor.lastrowid

    def get_today_sessions(self) -> List[Dict]:
        conn = self.get_connection()
        cursor = conn.cursor()
        today = datetime.now().date().isoformat()
        cursor.execute('''
            SELECT s.*, t.title as task_title
            FROM sessions s
            LEFT JOIN tasks t ON s.task_id = t.id
            WHERE date(s.completed_at) = ?
            ORDER BY s.completed_at
        ''', (today,))
        return [dict(row) for row in cursor.fetchall()]

    def get_last_7_days_sessions(self) -> List[Dict]:
        conn = self.get_connection()
        cursor = conn.cursor()
        seven_days_ago = (datetime.now() - timedelta(days=6)).date().isoformat()
        cursor.execute('''
            SELECT s.*, t.title as task_title
            FROM sessions s
            LEFT JOIN tasks t ON s.task_id = t.id
            WHERE date(s.completed_at) >= ?
            ORDER BY s.completed_at
        ''', (seven_days_ago,))
        return [dict(row) for row in cursor.fetchall()]

    def get_task_statistics(self) -> List[Dict]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT t.id, t.title, COUNT(s.id) as session_count, SUM(s.duration) as total_duration
            FROM tasks t
            LEFT JOIN sessions s ON t.id = s.task_id AND s.session_type = 'pomodoro'
            WHERE t.completed = 0 OR s.id IS NOT NULL
            GROUP BY t.id, t.title
            HAVING session_count > 0
            ORDER BY total_duration DESC
        ''')
        return [dict(row) for row in cursor.fetchall()]

    def get_tasks(self) -> List[Dict]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM tasks ORDER BY sort_order
        ''')
        return [dict(row) for row in cursor.fetchall()]

    def add_task(self, title: str) -> int:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT MAX(sort_order) as max_order FROM tasks')
        result = cursor.fetchone()
        sort_order = (result['max_order'] or 0) + 1
        now = datetime.now().isoformat()
        cursor.execute('''
            INSERT INTO tasks (title, completed, sort_order, created_at)
            VALUES (?, 0, ?, ?)
        ''', (title, sort_order, now))
        conn.commit()
        return cursor.lastrowid

    def update_task(self, task_id: int, title: str = None, completed: bool = None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if title is not None:
            cursor.execute('UPDATE tasks SET title = ? WHERE id = ?', (title, task_id))
        if completed is not None:
            cursor.execute('UPDATE tasks SET completed = ? WHERE id = ?', (1 if completed else 0, task_id))
        conn.commit()

    def delete_task(self, task_id: int):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()

    def reorder_tasks(self, task_order: List[int]):
        conn = self.get_connection()
        cursor = conn.cursor()
        for index, task_id in enumerate(task_order):
            cursor.execute('UPDATE tasks SET sort_order = ? WHERE id = ?', (index + 1, task_id))
        conn.commit()
