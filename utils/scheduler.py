"""Планировщик напоминаний на базе APScheduler."""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from datetime import datetime, timedelta
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
import pytz

from database import db
from config import config


class ReminderScheduler:
    """Менеджер для планирования напоминаний."""
    
    def __init__(self, bot: Bot):
        self.bot = bot
        self.scheduler = AsyncIOScheduler(timezone=pytz.UTC)
        self.scheduler.start()
    
    async def schedule_reminder(self, appointment_id: int, appointment_datetime: datetime) -> bool:
        """
        Планирует напоминание за 24 часа до записи.
        
        Args:
            appointment_id: ID записи
            appointment_datetime: Дата и время записи
            
        Returns:
            True если напоминание запланировано, False если не нужно
        """
        reminder_time = appointment_datetime - timedelta(hours=24)
        now = datetime.now(pytz.UTC)
        
        # Если до записи менее 24 часов - не создаём напоминание
        if reminder_time <= now:
            return False
        
        # Создаём задачу
        job = self.scheduler.add_job(
            self._send_reminder,
            trigger=DateTrigger(run_date=reminder_time),
            args=[appointment_id],
            id=f"reminder_{appointment_id}",
            replace_existing=True
        )
        
        # Сохраняем в БД
        db.save_reminder(appointment_id, reminder_time, job.id)
        
        return True
    
    async def _send_reminder(self, appointment_id: int):
        """Отправляет напоминание клиенту."""
        appointment = db.get_appointment_by_id(appointment_id)
        if not appointment:
            return
        
        user_id = appointment["user_id"]
        time_str = appointment["slot_time"]
        
        text = (
            f"<b>Напоминаем, что вы записаны на наращивание ресниц завтра в {time_str}.</b>\n\n"
            f"Ждём вас ❤️"
        )
        
        try:
            await self.bot.send_message(user_id, text, parse_mode="HTML")
            # Удаляем запись о напоминании
            db.remove_reminder(appointment_id)
        except Exception as e:
            print(f"Ошибка отправки напоминания: {e}")
    
    def cancel_reminder(self, appointment_id: int):
        """
        Отменяет запланированное напоминание.
        
        Args:
            appointment_id: ID записи
        """
        job_id = f"reminder_{appointment_id}"
        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass
        
        # Удаляем из БД
        db.remove_reminder(appointment_id)
    
    async def restore_reminders(self):
        """
        Восстанавливает напоминания из базы данных при старте бота.
        """
        pending_reminders = db.get_pending_reminders()
        now = datetime.now(pytz.UTC)
        
        for reminder in pending_reminders:
            reminder_time = datetime.fromisoformat(reminder["reminder_time"])
            
            # Если напоминание в прошлом - пропускаем
            if reminder_time <= now:
                db.remove_reminder(reminder["appointment_id"])
                continue
            
            # Планируем задачу
            job_id = f"reminder_{reminder['appointment_id']}"
            try:
                self.scheduler.add_job(
                    self._send_reminder,
                    trigger=DateTrigger(run_date=reminder_time),
                    args=[reminder["appointment_id"]],
                    id=job_id,
                    replace_existing=True
                )
                print(f"Восстановлено напоминание для записи #{reminder['appointment_id']}")
            except Exception as e:
                print(f"Ошибка восстановления напоминания: {e}")
