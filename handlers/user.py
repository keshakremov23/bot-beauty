"""Обработчики для клиентов."""

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from datetime import date, datetime, time as dt_time
import pytz

from config import config
from database import db
from handlers.states import BookingStates
from keyboards import (
    get_main_menu_keyboard,
    get_calendar_keyboard,
    get_time_slots_keyboard,
    get_confirmation_keyboard,
    get_cancel_keyboard,
    get_back_to_menu_keyboard,
    get_subscription_keyboard,
    get_prices_keyboard,
    get_portfolio_keyboard,
)
from utils import is_user_subscribed, format_appointment_info, ReminderScheduler

user_router = Router()


# ========== Старт и главное меню ==========

@user_router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start."""
    await state.clear()
    
    is_admin = message.from_user.id == config.ADMIN_ID
    
    welcome_text = (
        f"👋 <b>Привет, {message.from_user.first_name}!</b>\n\n"
        f"Добро пожаловать в бот для записи на маникюр.\n\n"
        f"📅 Здесь вы можете записаться на удобное время\n"
        f"💰 Узнать актуальные цены\n"
        f"🖼️ Посмотреть портфолио\n\n"
        f"Выберите действие:"
    )
    
    await message.answer(
        welcome_text,
        parse_mode="HTML",
        reply_markup=get_main_menu_keyboard(is_admin)
    )


@user_router.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню."""
    await state.clear()
    is_admin = callback.from_user.id == config.ADMIN_ID
    
    await callback.message.edit_text(
        "<b>Главное меню</b>\n\nВыберите действие:",
        parse_mode="HTML",
        reply_markup=get_main_menu_keyboard(is_admin)
    )


# ========== Проверка подписки ==========

@user_router.callback_query(F.data == "check_subscription")
async def check_subscription(callback: CallbackQuery, bot: Bot):
    """Проверка подписки на канал."""
    is_subscribed = await is_user_subscribed(bot, callback.from_user.id)
    is_admin = callback.from_user.id == config.ADMIN_ID
    
    if is_subscribed:
        await callback.message.edit_text(
            "✅ <b>Подписка подтверждена!</b>\n\nТеперь вы можете записаться.",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(is_admin)
        )
    else:
        await callback.answer(
            "❌ Вы всё ещё не подписаны на канал!",
            show_alert=True
        )


async def require_subscription(callback: CallbackQuery, bot: Bot) -> bool:
    """Проверяет подписку, отправляет сообщение если не подписан."""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"Checking subscription for user {callback.from_user.id}")
    is_subscribed = await is_user_subscribed(bot, callback.from_user.id)
    logger.info(f"Subscription check result: {is_subscribed}")
    
    if not is_subscribed:
        await callback.message.edit_text(
            "📢 <b>Для записи необходимо подписаться на канал</b>\n\n"
            "Подпишитесь на наш канал, чтобы быть в курсе новостей и акций:",
            parse_mode="HTML",
            reply_markup=get_subscription_keyboard()
        )
        return False
    return True


# ========== Прайсы ==========

@user_router.callback_query(F.data == "show_prices")
async def show_prices(callback: CallbackQuery):
    """Показать прайс-лист."""
    prices_text = (
        "<b>💰 Прайс-лист</b>\n\n"
        "<b>Френч</b> — 1000₽\n"
        "<b>Квадрат</b> — 500₽\n"
    )
    
    await callback.message.edit_text(
        prices_text,
        parse_mode="HTML",
        reply_markup=get_prices_keyboard()
    )


# ========== Портфолио ==========

@user_router.callback_query(F.data == "show_portfolio")
async def show_portfolio(callback: CallbackQuery):
    """Показать портфолио."""
    portfolio_text = (
        "<b>🖼️ Моё портфолио</b>\n\n"
        "Здесь вы можете посмотреть примеры моих работ.\n"
        "Переходите по ссылке ниже 👇"
    )
    
    await callback.message.edit_text(
        portfolio_text,
        parse_mode="HTML",
        reply_markup=get_portfolio_keyboard()
    )


# ========== Процесс записи ==========

@user_router.callback_query(F.data == "book_appointment")
async def start_booking(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """Начало процесса бронирования."""
    # Проверка подписки
    if not await require_subscription(callback, bot):
        return
    
    # Проверка на существующую запись
    existing = db.get_user_active_appointment(callback.from_user.id)
    if existing:
        await callback.answer(
            "❌ У вас уже есть активная запись! Отмените её сначала.",
            show_alert=True
        )
        return
    
    # Получаем доступные даты
    today = date.today()
    available_days = db.get_active_work_days(today, config.BOOKING_DAYS_AHEAD)
    
    if not available_days:
        await callback.message.edit_text(
            "😔 <b>К сожалению, сейчас нет доступных дат для записи.</b>\n\n"
            "Попробуйте позже или свяжитесь с администратором.",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.set_state(BookingStates.selecting_date)
    
    await callback.message.edit_text(
        "<b>📅 Выберите удобную дату:</b>",
        parse_mode="HTML",
        reply_markup=get_calendar_keyboard(available_days)
    )


@user_router.callback_query(F.data == "back_to_dates", BookingStates.selecting_time)
async def back_to_dates(callback: CallbackQuery, state: FSMContext):
    """Возврат к выбору даты."""
    await state.set_state(BookingStates.selecting_date)
    
    today = date.today()
    available_days = db.get_active_work_days(today, config.BOOKING_DAYS_AHEAD)
    
    await callback.message.edit_text(
        "<b>📅 Выберите удобную дату:</b>",
        parse_mode="HTML",
        reply_markup=get_calendar_keyboard(available_days)
    )


@user_router.callback_query(F.data.startswith("date_"), BookingStates.selecting_date)
async def select_date(callback: CallbackQuery, state: FSMContext):
    """Выбор даты."""
    work_day_id = int(callback.data.split("_")[1])
    
    # Сохраняем ID дня
    await state.update_data(work_day_id=work_day_id)
    
    # Получаем доступное время
    slots = db.get_available_slots(work_day_id)
    
    if not slots:
        await callback.answer(
            "❌ На эту дату нет свободного времени!",
            show_alert=True
        )
        return
    
    await state.set_state(BookingStates.selecting_time)
    
    # Получаем информацию о дате
    work_day = db.get_work_day_by_id(work_day_id)
    work_date = date.fromisoformat(work_day["work_date"])
    date_str = work_date.strftime("%d.%m.%Y")
    
    await callback.message.edit_text(
        f"<b>📅 Выбрана дата:</b> {date_str}\n\n"
        f"<b>⏰ Выберите время:</b>",
        parse_mode="HTML",
        reply_markup=get_time_slots_keyboard(slots)
    )


@user_router.callback_query(F.data.startswith("time_"), BookingStates.selecting_time)
async def select_time(callback: CallbackQuery, state: FSMContext):
    """Выбор времени."""
    slot_id = int(callback.data.split("_")[1])
    
    # Сохраняем ID слота
    await state.update_data(slot_id=slot_id)
    
    await state.set_state(BookingStates.entering_name)
    
    await callback.message.edit_text(
        "<b>👤 Введите ваше имя:</b>",
        parse_mode="HTML",
        reply_markup=get_back_to_menu_keyboard()
    )


@user_router.message(BookingStates.entering_name)
async def enter_name(message: Message, state: FSMContext):
    """Ввод имени."""
    name = message.text.strip()
    
    if len(name) < 2 or len(name) > 50:
        await message.answer(
            "❌ <b>Имя должно быть от 2 до 50 символов.</b>\n\n"
            "Попробуйте ещё раз:",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.update_data(name=name)
    await state.set_state(BookingStates.entering_phone)
    
    await message.answer(
        "<b>📱 Введите ваш номер телефона:</b>\n\n"
        "Например: +7 900 123-45-67",
        parse_mode="HTML",
        reply_markup=get_back_to_menu_keyboard()
    )


@user_router.message(BookingStates.entering_phone)
async def enter_phone(message: Message, state: FSMContext):
    """Ввод телефона и подтверждение."""
    phone = message.text.strip()
    
    # Простая проверка телефона
    phone_clean = phone.replace(" ", "").replace("-", "").replace("+", "")
    if not phone_clean.isdigit() or len(phone_clean) < 10:
        await message.answer(
            "❌ <b>Введите корректный номер телефона.</b>\n\n"
            "Например: +7 900 123-45-67",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        return
    
    await state.update_data(phone=phone)
    
    # Получаем все данные
    data = await state.get_data()
    work_day_id = data["work_day_id"]
    slot_id = data["slot_id"]
    name = data["name"]
    
    # Получаем информацию о дате и времени
    work_day = db.get_work_day_by_id(work_day_id)
    slot = db.get_slot(slot_id)
    
    work_date = date.fromisoformat(work_day["work_date"])
    date_str = work_date.strftime("%d.%m.%Y (%A)")
    time_str = slot["slot_time"]
    
    # Показываем подтверждение
    confirmation_text = (
        f"<b>Проверьте данные записи:</b>\n\n"
        f"<b>📅 Дата:</b> {date_str}\n"
        f"<b>⏰ Время:</b> {time_str}\n"
        f"<b>👤 Имя:</b> {name}\n"
        f"<b>📱 Телефон:</b> {phone}\n\n"
        f"Всё верно?"
    )
    
    await state.set_state(BookingStates.confirming)
    
    await message.answer(
        confirmation_text,
        parse_mode="HTML",
        reply_markup=get_confirmation_keyboard()
    )


@user_router.callback_query(F.data == "confirm_booking", BookingStates.confirming)
async def confirm_booking(callback: CallbackQuery, state: FSMContext, bot: Bot, scheduler: ReminderScheduler):
    """Подтверждение записи."""
    data = await state.get_data()
    user = callback.from_user
    
    work_day_id = data["work_day_id"]
    slot_id = data["slot_id"]
    name = data["name"]
    phone = data["phone"]
    
    # Проверяем, не занят ли слот
    slot = db.get_slot(slot_id)
    if slot["is_booked"]:
        await callback.message.edit_text(
            "❌ <b>К сожалению, это время уже занято.</b>\n\n"
            "Попробуйте выбрать другое время.",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        await state.clear()
        return
    
    # Блокируем слот
    db.block_slot(slot_id)
    
    # Создаём запись
    appointment_id = db.create_appointment(
        user_id=user.id,
        username=user.username,
        first_name=name,
        phone=phone,
        work_day_id=work_day_id,
        slot_id=slot_id
    )
    
    if not appointment_id:
        db.unblock_slot(slot_id)
        await callback.message.edit_text(
            "❌ <b>Ошибка при создании записи.</b>\n\n"
            "Попробуйте позже или свяжитесь с администратором.",
            parse_mode="HTML",
            reply_markup=get_back_to_menu_keyboard()
        )
        await state.clear()
        return
    
    # Получаем информацию о записи
    work_day = db.get_work_day_by_id(work_day_id)
    slot = db.get_slot(slot_id)
    work_date = date.fromisoformat(work_day["work_date"])
    date_str = work_date.strftime("%d.%m.%Y (%A)")
    time_str = slot["slot_time"]
    
    # Планируем напоминание
    # Создаём datetime из date и time
    hour, minute = map(int, time_str.split(":"))
    appointment_datetime = datetime.combine(work_date, dt_time(hour, minute))
    # Делаем timezone-aware
    appointment_datetime = pytz.UTC.localize(appointment_datetime)
    
    reminder_scheduled = await scheduler.schedule_reminder(appointment_id, appointment_datetime)
    
    # Отправляем подтверждение клиенту
    success_text = (
        f"✅ <b>Запись успешно создана!</b>\n\n"
        f"<b>📅 Дата:</b> {date_str}\n"
        f"<b>⏰ Время:</b> {time_str}\n"
        f"<b>👤 Имя:</b> {name}\n"
        f"<b>📱 Телефон:</b> {phone}\n\n"
    )
    
    if reminder_scheduled:
        success_text += "<i>🔔 За 24 часа до визита придёт напоминание.</i>"
    else:
        success_text += "<i>🔔 Напоминание не требуется (менее 24 часов).</i>"
    
    is_admin = user.id == config.ADMIN_ID
    await callback.message.edit_text(
        success_text,
        parse_mode="HTML",
        reply_markup=get_main_menu_keyboard(is_admin)
    )
    
    await state.clear()
    
    # Отправляем уведомление админу
    admin_text = (
        f"🎉 <b>Новая запись!</b>\n\n"
        f"<b>👤 Клиент:</b> {name}\n"
        f"<b>📱 Телефон:</b> {phone}\n"
        f"<b>🔹 Username:</b> @{user.username if user.username else 'нет'}\n"
        f"<b>🔹 ID:</b> {user.id}\n"
        f"<b>📅 Дата:</b> {date_str}\n"
        f"<b>⏰ Время:</b> {time_str}"
    )
    
    try:
        await bot.send_message(config.ADMIN_ID, admin_text, parse_mode="HTML")
    except Exception as e:
        print(f"Ошибка отправки уведомления админу: {e}")
    
    # Отправляем расписание в канал
    await send_schedule_to_channel(bot, work_date)


async def send_schedule_to_channel(bot: Bot, work_date: date):
    """Отправляет расписание в канал для расписания."""
    try:
        appointments = db.get_appointments_by_date(work_date)
        
        from utils.helpers import format_schedule_for_channel
        schedule_text = format_schedule_for_channel(appointments, work_date)
        
        await bot.send_message(config.SCHEDULE_CHANNEL_ID, schedule_text, parse_mode="HTML")
    except Exception as e:
        print(f"Ошибка отправки в канал расписания: {e}")


@user_router.callback_query(F.data == "cancel_booking", BookingStates.confirming)
async def cancel_booking(callback: CallbackQuery, state: FSMContext):
    """Отмена бронирования на этапе подтверждения."""
    is_admin = callback.from_user.id == config.ADMIN_ID
    
    await callback.message.edit_text(
        "❌ <b>Запись отменена.</b>",
        parse_mode="HTML",
        reply_markup=get_main_menu_keyboard(is_admin)
    )
    await state.clear()


# ========== Моя запись ==========

@user_router.callback_query(F.data == "my_appointment")
async def show_my_appointment(callback: CallbackQuery, state: FSMContext):
    """Показать запись пользователя."""
    await state.clear()
    
    appointment = db.get_user_active_appointment(callback.from_user.id)
    is_admin = callback.from_user.id == config.ADMIN_ID
    
    if not appointment:
        await callback.message.edit_text(
            "📭 <b>У вас нет активных записей.</b>\n\n"
            "Запишитесь на удобное время!",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(is_admin)
        )
        return
    
    info = format_appointment_info(appointment)
    
    await callback.message.edit_text(
        f"<b>📋 Ваша запись:</b>\n{info}",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


@user_router.callback_query(F.data == "cancel_my_appointment")
async def cancel_my_appointment(callback: CallbackQuery, state: FSMContext, scheduler: ReminderScheduler):
    """Отмена записи пользователем."""
    appointment = db.get_user_active_appointment(callback.from_user.id)
    is_admin = callback.from_user.id == config.ADMIN_ID
    
    if not appointment:
        await callback.answer("Запись не найдена!", show_alert=True)
        return
    
    appointment_id = appointment["id"]
    
    # Отменяем напоминание
    scheduler.cancel_reminder(appointment_id)
    
    # Отменяем запись
    if db.cancel_appointment(appointment_id):
        # Отправляем уведомление админу
        from utils.helpers import format_admin_appointment_info
        admin_text = (
            f"⚠️ <b>Запись отменена клиентом!</b>\n\n"
            f"{format_admin_appointment_info(appointment)}"
        )
        
        try:
            # Получаем бота из контекста через callback
            bot = callback.bot
            await bot.send_message(config.ADMIN_ID, admin_text, parse_mode="HTML")
        except Exception as e:
            print(f"Ошибка отправки уведомления: {e}")
        
        await callback.message.edit_text(
            "✅ <b>Ваша запись успешно отменена.</b>\n\n"
            "Слот снова доступен для записи.",
            parse_mode="HTML",
            reply_markup=get_main_menu_keyboard(is_admin)
        )
    else:
        await callback.answer("Ошибка при отмене записи!", show_alert=True)
