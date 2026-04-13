"""FSM состояния для бота."""

from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    """Состояния для процесса бронирования."""
    selecting_date = State()      # Выбор даты
    selecting_time = State()    # Выбор времени
    entering_name = State()       # Ввод имени
    entering_phone = State()      # Ввод телефона
    confirming = State()          # Подтверждение записи


class AdminStates(StatesGroup):
    """Состояния для админ-панели."""
    adding_work_day = State()     # Добавление рабочего дня
    adding_time_slot = State()    # Добавление временного слота
    removing_time_slot = State()  # Удаление временного слота
    closing_work_day = State()    # Закрытие рабочего дня
    viewing_schedule = State()    # Просмотр расписания
    canceling_appointment = State()  # Отмена записи клиента
