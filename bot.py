"""
🤖 Telegram-бот для записи на маникюр

Полнофункциональный бот с:
- Онлайн-записью через календарь
- Админ-панелью
- Автонапоминаниями
- Проверкой подписки
- Прайс-листом и портфолио
- Поддержкой прокси

Запуск: python bot.py
"""

import asyncio
import logging
from contextlib import suppress

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNotFound

from config import config
from handlers import user_router, admin_router
from database import db
from utils import ReminderScheduler

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot, **kwargs):
    """Действия при запуске бота."""
    logger.info("🚀 Бот запускается...")
    
    # Получаем scheduler из kwargs
    scheduler = kwargs.get('scheduler')
    
    # Восстанавливаем напоминания из базы данных
    if scheduler:
        logger.info("🔄 Восстановление напоминаний...")
        await scheduler.restore_reminders()
    
    logger.info("✅ Бот успешно запущен!")
    
    # Отправляем уведомление админу
    try:
        await bot.send_message(
            config.ADMIN_ID,
            "✅ <b>Бот запущен и готов к работе!</b>",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.warning(f"Не удалось отправить уведомление админу: {e}")


async def on_shutdown(bot: Bot, **kwargs):
    """Действия при остановке бота."""
    logger.info("🛑 Остановка бота...")
    
    # Получаем scheduler из kwargs
    scheduler = kwargs.get('scheduler')
    
    # Останавливаем планировщик
    if scheduler:
        scheduler.scheduler.shutdown()
    
    logger.info("✅ Бот остановлен.")


def create_bot() -> Bot:
    """
    Создаёт экземпляр бота с или без прокси.
    
    Если в config.py указан PROXY_URL, бот будет использовать прокси.
    Поддерживаются HTTP и SOCKS5 прокси.
    """
    # Базовые настройки бота
    default_properties = DefaultBotProperties(parse_mode=ParseMode.HTML)
    
    # Если прокси настроен, создаём сессию с прокси
    if config.PROXY_URL:
        logging.info(f"🔌 Используется прокси: {config.PROXY_URL}")
        
        # Дополнительные параметры для прокси
        session_kwargs = {}
        if config.PROXY_EXTRA:
            session_kwargs.update(config.PROXY_EXTRA)
        
        # Создаём сессию aiohttp с прокси
        session = AiohttpSession(
            proxy=config.PROXY_URL,
            **session_kwargs
        )
        
        return Bot(
            token=config.BOT_TOKEN,
            session=session,
            default=default_properties
        )
    else:
        # Без прокси
        return Bot(
            token=config.BOT_TOKEN,
            default=default_properties
        )


async def main():
    """Главная функция запуска бота."""
    
    # Инициализация бота (с поддержкой прокси)
    bot = create_bot()
    
    # Инициализация планировщика напоминаний
    scheduler = ReminderScheduler(bot)
    
    # Создаём диспетчер
    dp = Dispatcher()
    
    # Подключаем роутеры
    dp.include_router(user_router)
    dp.include_router(admin_router)
    
    # Регистрируем middleware для передачи scheduler в хендлеры
    @dp.callback_query.middleware
    async def scheduler_middleware_cq(handler, event, data):
        data["scheduler"] = scheduler
        return await handler(event, data)
    
    @dp.message.middleware
    async def scheduler_middleware_msg(handler, event, data):
        data["scheduler"] = scheduler
        return await handler(event, data)
    
    # Регистрируем события запуска и остановки
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    
    # Удаляем вебхук и очищаем updates
    await bot.delete_webhook(drop_pending_updates=True)
    
    # Запускаем polling
    logger.info("🔄 Запуск polling...")
    await dp.start_polling(
        bot,
        scheduler=scheduler  # Передаём scheduler в on_startup
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
