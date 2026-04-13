"""Вспомогательные функции."""

import logging
from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from datetime import date, time
from typing import Dict, Any, Optional

from config import config

logger = logging.getLogger(__name__)


async def is_user_subscribed(bot: Bot, user_id: int) -> bool:
    """
    Проверяет, подписан ли пользователь на канал.
    
    Args:
        bot: Экземпляр бота
        user_id: ID пользователя
        
    Returns:
        True если подписан, False если нет
    """
    try:
        member = await bot.get_chat_member(config.CHANNEL_ID, user_id)
        logger.info(f"User {user_id} status in channel: {member.status}")
        return member.status in [
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR
        ]
    except Exception as e:
        logger.error(f"Error checking subscription for user {user_id}: {e}")
        return False


def format_appointment_info(appointment: Dict[str, Any]) -> str:
    """
    Форматирует информацию о записи для отображения.
    
    Args:
        appointment: Данные о записи
        
    Returns:
        HTML-форматированная строка
    """
    work_date = date.fromisoformat(appointment["work_date"])
    date_str = work_date.strftime("%d.%m.%Y (%A)")
    time_str = appointment["slot_time"]
    
    return f"""
<b>📅 Дата:</b> {date_str}
<b>⏰ Время:</b> {time_str}
<b>👤 Имя:</b> {appointment.get('first_name', 'Не указано')}
<b>📱 Телефон:</b> {appointment.get('phone', 'Не указан')}
"""


def format_admin_appointment_info(appointment: Dict[str, Any]) -> str:
    """
    Форматирует информацию о записи для администратора.
    
    Args:
        appointment: Данные о записи
        
    Returns:
        HTML-форматированная строка
    """
    work_date = date.fromisoformat(appointment["work_date"])
    date_str = work_date.strftime("%d.%m.%Y (%A)")
    time_str = appointment["slot_time"]
    username = appointment.get('username')
    username_str = f"@{username}" if username else "нет username"
    
    return f"""
<b>👤 Клиент:</b> {appointment.get('first_name', 'Не указано')}
<b>📱 Телефон:</b> {appointment.get('phone', 'Не указан')}
<b>🔹 Username:</b> {username_str}
<b>🔹 ID:</b> {appointment['user_id']}
<b>📅 Дата:</b> {date_str}
<b>⏰ Время:</b> {time_str}
"""


def format_schedule_for_channel(
    appointments: list,
    work_date: date
) -> str:
    """
    Формирует расписание для публикации в канал.
    
    Args:
        appointments: Список записей
        work_date: Дата
        
    Returns:
        HTML-форматированная строка
    """
    date_str = work_date.strftime("%d.%m.%Y (%A)")
    
    if not appointments:
        return f"📅 <b>Расписание на {date_str}</b>\n\n<i>Нет записей</i>"
    
    result = f"📅 <b>Расписание на {date_str}</b>\n\n"
    
    for i, app in enumerate(appointments, 1):
        time_str = app["slot_time"]
        name = app.get('first_name', 'Не указано')
        phone = app.get('phone', 'Не указан')
        result += f"{i}. <b>{time_str}</b> - {name} ({phone})\n"
    
    return result
