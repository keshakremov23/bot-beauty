"""Конфигурация бота для записи на маникюр."""

import os
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass(frozen=True)
class Config:
    """Конфигурация приложения."""
    
    # Telegram Bot Token (получить у @BotFather)
    BOT_TOKEN: str = "8790054999:AAFxv6qH6GfHR7fVMadeHlgWHaugqEPSkXU"
    
    # ID администратора (узнать у @userinfobot)
    ADMIN_ID: int = 1035088857
    
    # ID Telegram-канала для проверки подписки (начинается с -100)
    # Пользователь должен быть подписан на этот канал
    CHANNEL_ID: str = "-1003780229394"
    
    # Ссылка на канал для подписки (кнопка "Подписаться")
    CHANNEL_LINK: str = "https://t.me/kesha_psix"
    
    # ID отдельного канала для публикации расписания (начинается с -100)
    # Сюда бот будет отправлять расписание после записи
    # Может быть таким же как CHANNEL_ID или другим
    SCHEDULE_CHANNEL_ID: str = ""
    
    # Название базы данных
    DB_NAME: str = "manicure_bot.db"
    
    # Время работы (часы)
    WORK_START_HOUR: int = 10  # Начало работы
    WORK_END_HOUR: int = 20    # Конец работы
    
    # Длительность слота в минутах
    SLOT_DURATION: int = 120   # 2 часа на маникюр
    
    # Количество дней для записи вперёд
    BOOKING_DAYS_AHEAD: int = 30
    
    # ========== Настройки прокси (опционально) ==========
    # Примеры форматов:
    # HTTP прокси:  "http://proxy.example.com:8080"
    #               "http://user:password@proxy.example.com:8080"
    # SOCKS5 прокси: "socks5://proxy.example.com:1080"
    #                "socks5://user:password@proxy.example.com:1080"
    
    # URL прокси (оставьте пустую строку или None, если не используется)
    PROXY_URL: Optional[str] = None
    
    # Дополнительные параметры прокси для aiohttp
    # Пример: {"verify_ssl": False} для самоподписанных сертификатов
    PROXY_EXTRA: Optional[Dict[str, Any]] = None


# Глобальный объект конфигурации
config = Config()
