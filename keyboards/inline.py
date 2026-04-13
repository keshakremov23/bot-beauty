"""Inline-клавиатуры для бота."""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from datetime import date, timedelta
from typing import List, Dict, Any, Optional

from config import config


def get_main_menu_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Главное меню."""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="📅 Записаться", callback_data="book_appointment")
    builder.button(text="❌ Моя запись", callback_data="my_appointment")
    builder.button(text="💰 Прайсы", callback_data="show_prices")
    builder.button(text="🖼️ Портфолио", callback_data="show_portfolio")
    
    if is_admin:
        builder.button(text="⚙️ Админ-панель", callback_data="admin_panel")
    
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def get_subscription_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для проверки подписки."""
    builder = InlineKeyboardBuilder()
    builder.button(text="📢 Подписаться", url=config.CHANNEL_LINK)
    builder.button(text="✅ Проверить подписку", callback_data="check_subscription")
    return builder.as_markup()


def get_calendar_keyboard(available_days: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Календарь с доступными датами."""
    builder = InlineKeyboardBuilder()
    
    # Добавляем даты
    for day in available_days:
        work_date = date.fromisoformat(day["work_date"])
        date_str = work_date.strftime("%d.%m.%Y (%a)")
        builder.button(
            text=date_str,
            callback_data=f"date_{day['id']}"
        )
    
    # Кнопка назад
    builder.button(text="◀️ Назад", callback_data="back_to_menu")
    
    builder.adjust(1)
    return builder.as_markup()


def get_time_slots_keyboard(slots: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Клавиатура с временными слотами."""
    builder = InlineKeyboardBuilder()
    
    for slot in slots:
        time_str = slot["slot_time"]
        builder.button(text=time_str, callback_data=f"time_{slot['id']}")
    
    builder.button(text="◀️ Назад", callback_data="back_to_dates")
    
    # Размещаем по 3 в ряд
    buttons_count = len(slots)
    rows = [3] * (buttons_count // 3)
    if buttons_count % 3 > 0:
        rows.append(buttons_count % 3)
    rows.append(1)  # Кнопка назад
    
    builder.adjust(*rows)
    return builder.as_markup()


def get_confirmation_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура подтверждения записи."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data="confirm_booking")
    builder.button(text="❌ Отменить", callback_data="cancel_booking")
    builder.adjust(2)
    return builder.as_markup()


def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для отмены записи."""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить запись", callback_data="cancel_my_appointment")
    builder.button(text="◀️ Назад", callback_data="back_to_menu")
    return builder.as_markup()


def get_back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Кнопка возврата в меню."""
    builder = InlineKeyboardBuilder()
    builder.button(text="◀️ В главное меню", callback_data="back_to_menu")
    return builder.as_markup()


def get_prices_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура прайс-листа."""
    builder = InlineKeyboardBuilder()
    builder.button(text="◀️ Назад", callback_data="back_to_menu")
    return builder.as_markup()


def get_portfolio_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура портфолио."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🌸 Смотреть портфолио", url="https://ru.pinterest.com/crystalwithluv/_created/")
    builder.button(text="◀️ Назад", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()


# ========== Админ клавиатуры ==========

def get_admin_keyboard() -> InlineKeyboardMarkup:
    """Админ-панель."""
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить рабочий день", callback_data="admin_add_day")
    builder.button(text="➕ Добавить время", callback_data="admin_add_time")
    builder.button(text="➖ Удалить время", callback_data="admin_remove_time")
    builder.button(text="👥 Отменить запись", callback_data="admin_cancel_appointment")
    builder.button(text="🔒 Закрыть день", callback_data="admin_close_day")
    builder.button(text="📊 Посмотреть расписание", callback_data="admin_view_schedule")
    builder.button(text="◀️ Назад", callback_data="back_to_menu")
    builder.adjust(2, 2, 2, 1)
    return builder.as_markup()


def get_admin_dates_keyboard(available_days: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Выбор даты для админа."""
    builder = InlineKeyboardBuilder()
    
    for day in available_days:
        work_date = date.fromisoformat(day["work_date"])
        date_str = work_date.strftime("%d.%m.%Y (%a)")
        builder.button(text=date_str, callback_data=f"admin_date_{day['id']}")
    
    builder.button(text="◀️ Назад", callback_data="admin_panel")
    builder.adjust(1)
    return builder.as_markup()


def get_admin_slots_keyboard(slots: List[Dict[str, Any]], action: str) -> InlineKeyboardMarkup:
    """Выбор слота для админа."""
    builder = InlineKeyboardBuilder()
    
    for slot in slots:
        time_str = slot["slot_time"]
        status = "🟢" if not slot["is_booked"] else "🔴"
        builder.button(
            text=f"{status} {time_str}",
            callback_data=f"admin_{action}_slot_{slot['id']}"
        )
    
    builder.button(text="◀️ Назад", callback_data="admin_panel")
    builder.adjust(2)
    return builder.as_markup()


def get_admin_cancel_appointments_keyboard(appointments: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Выбор записи для отмены (админ)."""
    builder = InlineKeyboardBuilder()
    
    for app in appointments:
        work_date = date.fromisoformat(app["work_date"])
        date_str = work_date.strftime("%d.%m.%Y")
        time_str = app["slot_time"]
        builder.button(
            text=f"{date_str} {time_str} - {app['first_name'] or 'Клиент'}",
            callback_data=f"admin_cancel_app_{app['id']}"
        )
    
    builder.button(text="◀️ Назад", callback_data="admin_panel")
    builder.adjust(1)
    return builder.as_markup()
