"""Работа с SQLite базой данных."""

import sqlite3
import asyncio
from datetime import datetime, date, time
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

from config import config


class Database:
    """Класс для работы с базой данных SQLite."""
    
    def __init__(self, db_name: str = config.DB_NAME):
        self.db_name = db_name
        self._init_db()
    
    @contextmanager
    def _get_connection(self):
        """Контекстный менеджер для соединения с БД."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def _init_db(self):
        """Инициализация структуры базы данных."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Таблица рабочих дней
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS work_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_date DATE NOT NULL UNIQUE,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Таблица временных слотов
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS time_slots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_day_id INTEGER NOT NULL,
                    slot_time TIME NOT NULL,
                    is_booked BOOLEAN DEFAULT 0,
                    is_blocked BOOLEAN DEFAULT 0,
                    FOREIGN KEY (work_day_id) REFERENCES work_days(id),
                    UNIQUE(work_day_id, slot_time)
                )
            """)
            
            # Таблица записей клиентов
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    first_name TEXT,
                    phone TEXT NOT NULL,
                    work_day_id INTEGER NOT NULL,
                    slot_id INTEGER NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    reminder_job_id TEXT,
                    FOREIGN KEY (work_day_id) REFERENCES work_days(id),
                    FOREIGN KEY (slot_id) REFERENCES time_slots(id)
                )
            """)
            
            # Таблица для хранения запланированных напоминаний
            # (для восстановления после перезапуска)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    appointment_id INTEGER NOT NULL,
                    reminder_time TIMESTAMP NOT NULL,
                    job_id TEXT NOT NULL,
                    FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
                )
            """)
            
            conn.commit()
    
    # ========== Рабочие дни ==========
    
    def add_work_day(self, work_date: date) -> bool:
        """Добавить рабочий день."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT OR IGNORE INTO work_days (work_date) VALUES (?)",
                    (work_date.isoformat(),)
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    def get_work_day(self, work_date: date) -> Optional[Dict[str, Any]]:
        """Получить информацию о рабочем дне."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM work_days WHERE work_date = ? AND is_active = 1",
                (work_date.isoformat(),)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def get_work_day_by_id(self, work_day_id: int) -> Optional[Dict[str, Any]]:
        """Получить рабочий день по ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM work_days WHERE id = ?",
                (work_day_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def get_active_work_days(self, start_date: date, days: int = 30) -> List[Dict[str, Any]]:
        """Получить список активных рабочих дней."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            end_date = date.fromordinal(start_date.toordinal() + days)
            cursor.execute(
                """SELECT * FROM work_days 
                   WHERE work_date >= ? AND work_date <= ? AND is_active = 1
                   ORDER BY work_date""",
                (start_date.isoformat(), end_date.isoformat())
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def close_work_day(self, work_date: date) -> bool:
        """Полностью закрыть рабочий день."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE work_days SET is_active = 0 WHERE work_date = ?",
                    (work_date.isoformat(),)
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    def reopen_work_day(self, work_date: date) -> bool:
        """Восстановить закрытый рабочий день."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE work_days SET is_active = 1 WHERE work_date = ?",
                    (work_date.isoformat(),)
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    # ========== Временные слоты ==========
    
    def add_time_slot(self, work_day_id: int, slot_time: time) -> bool:
        """Добавить временной слот к рабочему дню."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT OR IGNORE INTO time_slots (work_day_id, slot_time) VALUES (?, ?)",
                    (work_day_id, slot_time.strftime("%H:%M"))
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    def remove_time_slot(self, slot_id: int) -> bool:
        """Удалить временной слот."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Проверяем, не занят ли слот
                cursor.execute(
                    "SELECT is_booked FROM time_slots WHERE id = ?",
                    (slot_id,)
                )
                row = cursor.fetchone()
                if row and row["is_booked"]:
                    return False  # Нельзя удалить занятый слот
                
                cursor.execute("DELETE FROM time_slots WHERE id = ?", (slot_id,))
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    def get_available_slots(self, work_day_id: int) -> List[Dict[str, Any]]:
        """Получить доступные слоты для рабочего дня."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT * FROM time_slots 
                   WHERE work_day_id = ? AND is_booked = 0 AND is_blocked = 0
                   ORDER BY slot_time""",
                (work_day_id,)
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def get_all_slots(self, work_day_id: int) -> List[Dict[str, Any]]:
        """Получить все слоты для рабочего дня."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM time_slots WHERE work_day_id = ? ORDER BY slot_time",
                (work_day_id,)
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def get_slot(self, slot_id: int) -> Optional[Dict[str, Any]]:
        """Получить информацию о слоте."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM time_slots WHERE id = ?", (slot_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def block_slot(self, slot_id: int) -> bool:
        """Заблокировать слот (бронирование)."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE time_slots SET is_booked = 1 WHERE id = ?",
                    (slot_id,)
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    def unblock_slot(self, slot_id: int) -> bool:
        """Разблокировать слот (отмена бронирования)."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE time_slots SET is_booked = 0 WHERE id = ?",
                    (slot_id,)
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    def block_time_slot(self, slot_id: int) -> bool:
        """Заблокировать слот административно."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE time_slots SET is_blocked = 1 WHERE id = ?",
                    (slot_id,)
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error:
            return False
    
    # ========== Записи клиентов ==========
    
    def create_appointment(
        self,
        user_id: int,
        username: Optional[str],
        first_name: Optional[str],
        phone: str,
        work_day_id: int,
        slot_id: int
    ) -> Optional[int]:
        """Создать запись клиента."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """INSERT INTO appointments 
                       (user_id, username, first_name, phone, work_day_id, slot_id)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (user_id, username, first_name, phone, work_day_id, slot_id)
                )
                conn.commit()
                return cursor.lastrowid
        except sqlite3.Error:
            return None
    
    def get_user_active_appointment(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Получить активную запись пользователя."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT a.*, w.work_date, t.slot_time 
                   FROM appointments a
                   JOIN work_days w ON a.work_day_id = w.id
                   JOIN time_slots t ON a.slot_id = t.id
                   WHERE a.user_id = ? AND w.work_date >= date('now')
                   ORDER BY w.work_date, t.slot_time
                   LIMIT 1""",
                (user_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def get_appointment_by_id(self, appointment_id: int) -> Optional[Dict[str, Any]]:
        """Получить запись по ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT a.*, w.work_date, t.slot_time 
                   FROM appointments a
                   JOIN work_days w ON a.work_day_id = w.id
                   JOIN time_slots t ON a.slot_id = t.id
                   WHERE a.id = ?""",
                (appointment_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def cancel_appointment(self, appointment_id: int) -> bool:
        """Отменить запись клиента."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Получаем slot_id для разблокировки
                cursor.execute(
                    "SELECT slot_id FROM appointments WHERE id = ?",
                    (appointment_id,)
                )
                row = cursor.fetchone()
                if not row:
                    return False
                
                slot_id = row["slot_id"]
                
                # Удаляем напоминание
                cursor.execute(
                    "DELETE FROM scheduled_reminders WHERE appointment_id = ?",
                    (appointment_id,)
                )
                
                # Удаляем запись
                cursor.execute("DELETE FROM appointments WHERE id = ?", (appointment_id,))
                
                # Разблокируем слот
                cursor.execute(
                    "UPDATE time_slots SET is_booked = 0 WHERE id = ?",
                    (slot_id,)
                )
                
                conn.commit()
                return True
        except sqlite3.Error:
            return False
    
    def get_appointments_by_date(self, work_date: date) -> List[Dict[str, Any]]:
        """Получить все записи на определённую дату."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT a.*, w.work_date, t.slot_time 
                   FROM appointments a
                   JOIN work_days w ON a.work_day_id = w.id
                   JOIN time_slots t ON a.slot_id = t.id
                   WHERE w.work_date = ?
                   ORDER BY t.slot_time""",
                (work_date.isoformat(),)
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def get_all_future_appointments(self) -> List[Dict[str, Any]]:
        """Получить все будущие записи."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT a.*, w.work_date, t.slot_time 
                   FROM appointments a
                   JOIN work_days w ON a.work_day_id = w.id
                   JOIN time_slots t ON a.slot_id = t.id
                   WHERE w.work_date >= date('now')
                   ORDER BY w.work_date, t.slot_time"""
            )
            return [dict(row) for row in cursor.fetchall()]
    
    # ========== Напоминания ==========
    
    def save_reminder(self, appointment_id: int, reminder_time: datetime, job_id: str):
        """Сохранить запланированное напоминание."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """INSERT INTO scheduled_reminders (appointment_id, reminder_time, job_id)
                       VALUES (?, ?, ?)""",
                    (appointment_id, reminder_time.isoformat(), job_id)
                )
                conn.commit()
        except sqlite3.Error:
            pass
    
    def get_pending_reminders(self) -> List[Dict[str, Any]]:
        """Получить все ожидающие напоминания."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT sr.*, a.user_id, w.work_date, t.slot_time
                   FROM scheduled_reminders sr
                   JOIN appointments a ON sr.appointment_id = a.id
                   JOIN work_days w ON a.work_day_id = w.id
                   JOIN time_slots t ON a.slot_id = t.id
                   WHERE sr.reminder_time > datetime('now')"""
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def remove_reminder(self, appointment_id: int):
        """Удалить напоминание для записи."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "DELETE FROM scheduled_reminders WHERE appointment_id = ?",
                    (appointment_id,)
                )
                conn.commit()
        except sqlite3.Error:
            pass
    
    def get_reminder_by_appointment(self, appointment_id: int) -> Optional[Dict[str, Any]]:
        """Получить напоминание по ID записи."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM scheduled_reminders WHERE appointment_id = ?",
                (appointment_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None


# Глобальный экземпляр базы данных
db = Database()
