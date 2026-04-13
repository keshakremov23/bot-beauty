"""Обработчики для админ-панели."""

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from datetime import date, time as dt_time

from config import config
from database import db
from handlers.states import AdminStates
from keyboards import (
    get_admin_keyboard,
    get_back_to_menu_keyboard,
    get_admin_dates_keyboard,
    get_admin_slots_keyboard,
    get_admin_cancel_appointments_keyboard,
)
from utils.helpers import format_schedule_for_channel

admin_router = Router()


def is_admin_check(user_id: int) -> bool:
    """Проверка, является ли пользователь админом."""
    return user_id == config.ADMIN_ID


@admin_router.callback_query(F.data == "admin_panel")
async def admin_panel(callback: CallbackQuery, state: FSMContext):
    """Главная страница админ-панели."""
    await state.clear()
    
    if not is_admin_check(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён!", show_alert=True)
        return
    
    await callback.message.edit_text(
        "<b>⚙️ Админ-панель</b>\n\n"
        "Выберите действие:",
        parse_mode="HTML",
        reply_markup=get_admin_keyboard()
    )


# ========== Добавление рабочего дня ==========

@admin_router.callback_query(F.data == "admin_add_day")
async def admin_add_day_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления рабочего дня."""
    if not is_admin_check(callback.from_user.id):
        return
    
    await state.set_state(AdminStates.adding_work_day)
    
    await callback.message.edit_text(
        "<b>➕ Добавление рабочего дня</b>\n\n"
        "Введите дату в формате <code>ДД.ММ.ГГГГ</code>\n\n"
        "Например: <code>25.12.2024</code>",
        parse_mode="HTML",
        reply_markup=get_back_to_menu_keyboard()
    )


@admin_router.message(AdminStates.adding_work_day)
async def admin_add_day_process(message: Message, state: FSMContext):
    """Обработка ввода даты."""
    if not is_admin_check(message.from_user.id):
        return
    
    try:
        day, month, year = map(int, message.text.strip().split("."))
        work_date = date(year, month, day)
        
        if work_date < date.today():
            await message.answer(
                "❌ <b>Нельзя добавить прошедшую дату!</b>\n\n"
                "Введите другую дату:",
                parse_mode="HTML",
                reply_markup=get_back_to_menu_keyboard()
            )
            return
        
        if db.add_work_day(work_date):
            await message.answer(
                f"✅ <b>Рабочий день {message.text} добавлен!</b>\n\n"
                "Теперь добавьте к нему временные слоты.",
                parse_mode="HTML",
                reply_markup=get_back_to_menu_keyboard()
            )
        else:
            await message.answer(
                "⚠️ <b>Этот день уже существует!</b>",
                parse_mode="HTML",
                reply_markup=get_back_to_menu_keyboard()
            )
        
        await state.clear()
        
    except ValueError:
        await message.answer(
            "❌ <b>Неверный формат даты!</b>\n\n"
            "Используйте формат: <code>ДД.ММ.ГГГГ</code>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )


# ========== Добавление времени ==========

@admin_router.callback_query(F.data == "admin_add_time")
async def admin_add_time_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления времени."""
    if not is_admin_check(callback.from_user.id):
        return
    
    # Получаем доступные даты
    today = date.today()
    available_days = db.get_active_work_days(today, 365)  # Все даты
    
    if not available_days:
        await callback.message.edit_text(
            "❌ <b>Нет доступных дат.</b>\n\n"
            "Сначала добавьте рабочий день.",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.set_state(AdminStates.adding_time_slot)
    
    await callback.message.edit_text(
        "<b>➕ Добавление времени</b>\n\n"
        "Выберите дату:",
        parse_mode="HTML",
        reply_markup=get_admin_dates_keyboard(available_days)
    )


@admin_router.callback_query(F.data.startswith("admin_date_"), AdminStates.adding_time_slot)
async def admin_add_time_select_date(callback: CallbackQuery, state: FSMContext):
    """Выбор даты для добавления времени."""
    if not is_admin_check(callback.from_user.id):
        return
    
    work_day_id = int(callback.data.split("_")[2])
    await state.update_data(work_day_id=work_day_id)
    
    # Получаем существующие слоты
    slots = db.get_all_slots(work_day_id)
    existing_times = [s["slot_time"] for s in slots]
    
    work_day = db.get_work_day_by_id(work_day_id)
    work_date = date.fromisoformat(work_day["work_date"])
    date_str = work_date.strftime("%d.%m.%Y")
    
    await callback.message.edit_text(
        f"<b>➕ Добавление времени для {date_str}</b>\n\n"
        f"Существующие слоты: {', '.join(existing_times) if existing_times else 'нет'}\n\n"
        f"Введите время в формате <code>ЧЧ:ММ</code>\n"
        f"Можно ввести несколько через запятую:\n"
        f"<code>10:00, 12:00, 14:00</code>",
        parse_mode="HTML",
        reply_markup=get_back_to_menu_keyboard()
    )


@admin_router.message(AdminStates.adding_time_slot)
async def admin_add_time_process(message: Message, state: FSMContext):
    """Обработка ввода времени."""
    if not is_admin_check(message.from_user.id):
        return
    
    data = await state.get_data()
    work_day_id = data.get("work_day_id")
    
    if not work_day_id:
        await message.answer(
            "❌ <b>Ошибка: дата не выбрана.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        await state.clear()
        return
    
    times_input = message.text.strip().split(",")
    added = []
    failed = []
    
    for time_str in times_input:
        time_str = time_str.strip()
        try:
            hour, minute = map(int, time_str.split(":"))
            slot_time = dt_time(hour, minute)
            
            if db.add_time_slot(work_day_id, slot_time):
                added.append(time_str)
            else:
                failed.append(f"{time_str} (уже существует)")
        except ValueError:
            failed.append(f"{time_str} (неверный формат)")
    
    result_text = "<b>Результат:</b>\n"
    if added:
        result_text += f"✅ Добавлено: {', '.join(added)}\n"
    if failed:
        result_text += f"❌ Не добавлено: {', '.join(failed)}\n"
    
    await message.answer(
        result_text,
        parse_mode="HTML",
        reply_markup=get_back_to_menu_keyboard()
    )
    await state.clear()


# ========== Удаление времени ==========

@admin_router.callback_query(F.data == "admin_remove_time")
async def admin_remove_time_start(callback: CallbackQuery, state: FSMContext):
    """Начало удаления времени."""
    if not is_admin_check(callback.from_user.id):
        return
    
    today = date.today()
    available_days = db.get_active_work_days(today, 365)
    
    if not available_days:
        await callback.message.edit_text(
            "❌ <b>Нет доступных дат.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.set_state(AdminStates.removing_time_slot)
    
    await callback.message.edit_text(
        "<b>➖ Удаление времени</b>\n\n"
        "Выберите дату:",
        parse_mode="HTML",
        reply_markup=get_admin_dates_keyboard(available_days)
    )


@admin_router.callback_query(F.data.startswith("admin_date_"), AdminStates.removing_time_slot)
async def admin_remove_time_select_date(callback: CallbackQuery, state: FSMContext):
    """Выбор даты для удаления времени."""
    if not is_admin_check(callback.from_user.id):
        return
    
    work_day_id = int(callback.data.split("_")[2])
    
    slots = db.get_all_slots(work_day_id)
    
    if not slots:
        await callback.message.edit_text(
            "❌ <b>На эту дату нет временных слотов.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        await state.clear()
        return
    
    await state.update_data(work_day_id=work_day_id)
    
    work_day = db.get_work_day_by_id(work_day_id)
    work_date = date.fromisoformat(work_day["work_date"])
    date_str = work_date.strftime("%d.%m.%Y")
    
    await callback.message.edit_text(
        f"<b>➖ Удаление времени для {date_str}</b>\n\n"
        f"🔴 — занято (нельзя удалить)\n"
        f"🟢 — свободно\n\n"
        f"Выберите слот для удаления:",
        parse_mode="HTML",
        reply_markup=get_admin_slots_keyboard(slots, "remove")
    )


@admin_router.callback_query(F.data.startswith("admin_remove_slot_"), AdminStates.removing_time_slot)
async def admin_remove_time_confirm(callback: CallbackQuery, state: FSMContext):
    """Подтверждение удаления времени."""
    if not is_admin_check(callback.from_user.id):
        return
    
    slot_id = int(callback.data.split("_")[3])
    
    if db.remove_time_slot(slot_id):
        await callback.answer("✅ Слот удалён!")
        
        # Обновляем список
        data = await state.get_data()
        work_day_id = data.get("work_day_id")
        slots = db.get_all_slots(work_day_id)
        
        if slots:
            await callback.message.edit_reply_markup(
                reply_markup=get_admin_slots_keyboard(slots, "remove")
            )
        else:
            await callback.message.edit_text(
                "✅ <b>Все слоты удалены.</b>",
                parse_mode="HTML",
                reply_markup=get_back_to_menu_keyboard()
            )
            await state.clear()
    else:
        await callback.answer("❌ Нельзя удалить занятый слот!", show_alert=True)


# ========== Отмена записи ==========

@admin_router.callback_query(F.data == "admin_cancel_appointment")
async def admin_cancel_appointment_start(callback: CallbackQuery, state: FSMContext):
    """Начало отмены записи клиента."""
    if not is_admin_check(callback.from_user.id):
        return
    
    today = date.today()
    # Получаем все будущие записи
    appointments = db.get_all_future_appointments()
    
    if not appointments:
        await callback.message.edit_text(
            "📭 <b>Нет будущих записей.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.set_state(AdminStates.canceling_appointment)
    
    await callback.message.edit_text(
        "<b>👥 Отмена записи клиента</b>\n\n"
        "Выберите запись для отмены:",
        parse_mode="HTML",
        reply_markup=get_admin_cancel_appointments_keyboard(appointments)
    )


@admin_router.callback_query(F.data.startswith("admin_cancel_app_"), AdminStates.canceling_appointment)
async def admin_cancel_appointment_confirm(callback: CallbackQuery, state: FSMContext, bot: Bot, scheduler):
    """Подтверждение отмены записи."""
    if not is_admin_check(callback.from_user.id):
        return
    
    appointment_id = int(callback.data.split("_")[3])
    
    appointment = db.get_appointment_by_id(appointment_id)
    if not appointment:
        await callback.answer("❌ Запись не найдена!", show_alert=True)
        return
    
    # Отменяем напоминание
    scheduler.cancel_reminder(appointment_id)
    
    # Отменяем запись
    if db.cancel_appointment(appointment_id):
        # Уведомляем клиента
        try:
            await bot.send_message(
                appointment["user_id"],
                "⚠️ <b>Ваша запись была отменена администратором.</b>\n\n"
                "Свяжитесь с нами для уточнения деталей.",
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Ошибка уведомления клиента: {e}")
        
        await callback.answer("✅ Запись отменена!")
        
        # Обновляем список
        appointments = db.get_all_future_appointments()
        
        if appointments:
            await callback.message.edit_reply_markup(
                reply_markup=get_admin_cancel_appointments_keyboard(appointments)
            )
        else:
            await callback.message.edit_text(
                "✅ <b>Все записи обработаны.</b>",
                parse_mode="HTML",
                reply_markup=get_back_to_menu_keyboard()
            )
            await state.clear()
    else:
        await callback.answer("❌ Ошибка при отмене!", show_alert=True)


# ========== Закрытие дня ==========

@admin_router.callback_query(F.data == "admin_close_day")
async def admin_close_day_start(callback: CallbackQuery, state: FSMContext):
    """Начало закрытия дня."""
    if not is_admin_check(callback.from_user.id):
        return
    
    today = date.today()
    available_days = db.get_active_work_days(today, 365)
    
    if not available_days:
        await callback.message.edit_text(
            "❌ <b>Нет доступных дат.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.set_state(AdminStates.closing_work_day)
    
    await callback.message.edit_text(
        "<b>🔒 Закрытие рабочего дня</b>\n\n"
        "Выберите день для закрытия:\n"
        "<i>(все записи будут сохранены, но новые будут недоступны)</i>",
        parse_mode="HTML",
        reply_markup=get_admin_dates_keyboard(available_days)
    )


@admin_router.callback_query(F.data.startswith("admin_date_"), AdminStates.closing_work_day)
async def admin_close_day_confirm(callback: CallbackQuery, state: FSMContext):
    """Подтверждение закрытия дня."""
    if not is_admin_check(callback.from_user.id):
        return
    
    work_day_id = int(callback.data.split("_")[2])
    work_day = db.get_work_day_by_id(work_day_id)
    
    if not work_day:
        await callback.answer("❌ День не найден!", show_alert=True)
        return
    
    work_date = date.fromisoformat(work_day["work_date"])
    
    if db.close_work_day(work_date):
        date_str = work_date.strftime("%d.%m.%Y")
        await callback.message.edit_text(
            f"✅ <b>День {date_str} закрыт.</b>\n\n"
            f"Новые записи на этот день недоступны.",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
    else:
        await callback.message.edit_text(
            "❌ <b>Ошибка при закрытии дня.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
    
    await state.clear()


# ========== Просмотр расписания ==========

@admin_router.callback_query(F.data == "admin_view_schedule")
async def admin_view_schedule_start(callback: CallbackQuery, state: FSMContext):
    """Начало просмотра расписания."""
    if not is_admin_check(callback.from_user.id):
        return
    
    today = date.today()
    available_days = db.get_active_work_days(today, 365)
    
    if not available_days:
        await callback.message.edit_text(
            "❌ <b>Нет доступных дат.</b>",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.set_state(AdminStates.viewing_schedule)
    
    await callback.message.edit_text(
        "<b>📊 Просмотр расписания</b>\n\n"
        "Выберите дату:",
        parse_mode="HTML",
        reply_markup=get_admin_dates_keyboard(available_days)
    )


@admin_router.callback_query(F.data.startswith("admin_date_"), AdminStates.viewing_schedule)
async def admin_view_schedule_show(callback: CallbackQuery, state: FSMContext):
    """Показ расписания на дату."""
    if not is_admin_check(callback.from_user.id):
        return
    
    work_day_id = int(callback.data.split("_")[2])
    work_day = db.get_work_day_by_id(work_day_id)
    
    if not work_day:
        await callback.answer("❌ День не найден!", show_alert=True)
        return
    
    work_date = date.fromisoformat(work_day["work_date"])
    appointments = db.get_appointments_by_date(work_date)
    slots = db.get_all_slots(work_day_id)
    
    # Формируем расписание
    date_str = work_date.strftime("%d.%m.%Y (%A)")
    
    schedule_text = f"<b>📊 Расписание на {date_str}</b>\n\n"
    
    if appointments:
        schedule_text += "<b>Записи:</b>\n"
        for i, app in enumerate(appointments, 1):
            time_str = app["slot_time"]
            name = app.get('first_name', 'Не указано')
            phone = app.get('phone', 'Не указан')
            username = app.get('username')
            username_str = f" @{username}" if username else ""
            schedule_text += f"{i}. <b>{time_str}</b> — {name}{username_str}\n   📱 {phone}\n\n"
    else:
        schedule_text += "<i>Нет записей</i>\n\n"
    
    # Добавляем информацию о слотах
    schedule_text += f"<b>Всего слотов:</b> {len(slots)}\n"
    schedule_text += f"<b>Занято:</b> {len([s for s in slots if s['is_booked']])}\n"
    schedule_text += f"<b>Свободно:</b> {len([s for s in slots if not s['is_booked']])}"
    
    await callback.message.edit_text(
        schedule_text,
        parse_mode="HTML",
        reply_markup=get_back_to_menu_keyboard()
    )
    
    await state.clear()
