"""Запуск, вход и выбор команды. Начни чтение с функции handle_message."""
import asyncio
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from dotenv import load_dotenv
from requests import RequestException

import top_api as api

load_dotenv(Path(__file__).with_name(".env"), interpolate=False)
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
dp = Dispatcher()

# Ключ в обоих словарях — номер пользователя Telegram.
logins = {}  # Пустая строка — ждём логин. Если логин уже есть, ждём пароль.
users = {}   # Здесь только те, кто вошёл в журнал.

# Кнопка и соответствующая ей команда обрабатываются одинаково.
buttons = {
    "📅 На сегодня": "/today", "📅 На завтра": "/tomorrow",
    "🗓 На неделю": "/week", "🔔 Ближайшая пара": "/next",
    "📊 Нагрузка": "/load", "⏰ Домашки < 24ч": "/hw",
    "📚 Кол-во домашек": "/count", "📖 Все домашки": "/hw_all",
    "📋 Мои группы": "/groups", "👤 Мой профиль": "/whoami",
    "🚪 Выйти": "/logout",
}


def keyboard(labels):
    keys = [KeyboardButton(text=name) for name in labels]
    rows = []
    for i in range(0, len(keys), 2):
        rows.append(keys[i:i + 2])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


menu = keyboard(buttons)
cancel = keyboard(["❌ Отмена"])
hide = ReplyKeyboardRemove()


def login(name, password):
    token = api.get_access_token(name, password)
    session = api.build_session(token)
    group = api.get_current_group_id(session)
    groups = api.get_user_groups(session)
    return {"session": session, "group_id": group, "groups": groups}


async def enter(message, user_id, text):
    if text == "❌ Отмена":
        logins.pop(user_id)
        await message.answer("Вход отменён. Начать заново — /start", reply_markup=hide)
        return
    if not text:
        await message.answer("Введи текст или нажми «❌ Отмена».")
        return
    if not logins[user_id]:
        logins[user_id] = text
        await message.answer("Введи пароль. Попробую удалить сообщение с ним.")
        return

    name = logins.pop(user_id)
    try:
        await message.delete()
    except TelegramBadRequest:
        await message.answer("Не удалось удалить пароль. Удали сообщение вручную.")
    try:
        user = await asyncio.to_thread(login, name, text)
    except (RequestException, ValueError):
        await message.answer("Не удалось войти. Проверь данные и повтори /start.", reply_markup=hide)
        return

    users[user_id] = user
    await message.answer(f"Вход выполнен, {name}! Групп: {len(user['groups'])}.", reply_markup=menu)


@dp.message()
async def handle_message(message):
    if message.chat.type != "private":
        await message.answer("Для работы с журналом открой личный чат с ботом.")
        return

    user_id = message.from_user.id
    text = (message.text or "").strip()
    if text == "/start" and user_id not in users:
        logins[user_id] = ""
        await message.answer("Введи логин от TOP Academy.", reply_markup=cancel)
        return
    if user_id in logins and text != "/logout":
        await enter(message, user_id, text)
        return

    # Например, «/att Python» делится на команду /att и аргумент Python.
    command, _, argument = buttons.get(text, text).partition(" ")
    if command == "/logout":
        logins.pop(user_id, None)
        users.pop(user_id, None)
        await message.answer("Ты вышел. Войти снова — /start", reply_markup=hide)
        return
    if user_id not in users:
        await message.answer("Сначала войди через /start.")
        return
    if command in ("/start", "/menu"):
        await message.answer("Выбери действие.", reply_markup=menu)
        return

    user = users[user_id]
    try:
        if command == "/week":
            await show_week(message, user_id, user["session"])
            return
        # Журнал может отвечать медленно. Пока ждём, бот принимает другие сообщения.
        reply = await asyncio.to_thread(get_reply, command, argument.strip(), user)
        for part in pages(reply):
            await message.answer(part)
    except (RequestException, ValueError):
        await message.answer("Журнал не ответил. Повтори запрос или войди заново через /logout и /start.")


@dp.callback_query(F.data.startswith("week:"))
async def arrows(query):
    _, owner, day, page = query.data.split(":")
    user_id = query.from_user.id
    if str(user_id) != owner or user_id not in users:
        await query.answer("Войди через /start и открой своё расписание.")
        return
    await query.answer()
    try:
        await show_week(query.message, user_id, users[user_id]["session"], day, int(page))
    except (RequestException, ValueError):
        await query.message.answer("Не удалось загрузить неделю. Попробуй ещё раз.")


# Команды и ответы
def get_reply(command, argument, user):
    session = user["session"]
    group = user["group_id"]

    if command in ("/today", "/tomorrow"):
        day = date.today()
        if command == "/tomorrow":
            day += timedelta(days=1)
        lessons = api.lessons_for_day(session, day)
        return day_text(day, lessons)
    if command == "/next":
        return next_lesson(session)
    if command == "/whoami":
        return api.format_user_profile(api.get_user_info(session))
    if command == "/groups":
        user["groups"] = api.get_user_groups(session)
        return group_list(user)
    if command == "/setgroup":
        return choose_group(user, argument)
    if command == "/debug_groups":
        return str(api.debug_groups(session))[:3800]
    if command == "/load":
        return load_text(api.get_visits(session))
    if command == "/att":
        if not argument:
            return "Например, /att Python"
        stats = api.attendance_for_subject(api.get_visits(session), argument)
        if not stats:
            return "Предмет не найден."
        return f"{argument}: {stats['visited']}/{stats['total']} ({stats['percent']}%)"

    if command in ("/count", "/hw", "/hw_all") and not group:
        return "Сначала выбери группу через /groups и /setgroup."
    if command == "/count":
        return counters(api.get_homework_count(session, group))
    if command == "/hw":
        soon = api.homework_with_deadlines(session, group, hours_before=24)
        if not soon:
            return "На ближайшие 24 часа заданий нет."
        lines = [f"⏰ Заданий на ближайшие 24 часа: {len(soon)}"]
        for deadline, task, hours in soon:
            minutes = max(1, int(hours * 60))
            lines.append(task_text(task) + f"\nОсталось {minutes // 60} ч {minutes % 60} мин.")
        return "\n\n".join(lines)
    if command == "/hw_all":
        tasks = api.all_homework(session, group)
        lines = [f"📚 Всего заданий: {len(tasks)}"]
        for number, task in enumerate(tasks, 1):
            lines.append(f"{number}. {task_text(task)}")
        return "\n\n".join(lines)
    return "Не знаю такую команду. Открой /menu."


def task_text(task):
    subject = api.display(task.get("name_spec")) or "Предмет не указан"
    theme = api.display(task.get("theme")) or "Без темы"
    due = task.get("completion_time") or task.get("overdue_time") or "не указан"
    teacher = api.display(task.get("fio_teach"))
    text = f"📘 {subject}\n📝 {theme}\n📅 Срок сдачи: {due}"
    if teacher:
        text += f"\n👨‍🏫 {teacher}"
    return text


def counters(data):
    labels = ["Просрочено", "Проверено", "На проверке", "Активные", "Всего", "Удалено"]
    lines = ["📚 Домашние задания"]
    for item in api.extract_list(data, "counter_list", "data", "items", "result"):
        code = str(item.get("counter_type"))
        if code in ("0", "1", "2", "3", "4", "5"):
            lines.append(f"{labels[int(code)]}: {item.get('counter', 0)}")
    return "\n".join(lines)


def group_list(user):
    if not user["groups"]:
        return "Групп не найдено."
    lines = ["📋 Твои группы"]
    for number, group in enumerate(user["groups"], 1):
        line = f"{number}. {group['name']} [{group['id']}]"
        if group.get("is_primary"):
            line += " (основная)"
        if str(group["id"]) == str(user["group_id"]):
            line += " ← выбрана"
        lines.append(line)
    lines.append("Для выбора первой группы отправь /setgroup 1")
    return "\n".join(lines)


def choose_group(user, number):
    groups = user["groups"]
    if number.isdecimal() and 1 <= int(number) <= len(groups):
        chosen = groups[int(number) - 1]
    else:
        for group in groups:
            if str(group["id"]) == number:
                chosen = group
                break
        else:
            return "Проверь номер группы через /groups."
    user["group_id"] = str(chosen["id"])
    return f"Группа для домашних заданий: {chosen['name']}"


def load_text(visits):
    subjects = api.student_load_by_subject(visits)
    if not subjects:
        return "Нет данных о посещениях."
    lines = ["📊 Нагрузка по предметам"]
    total = 0
    for name in sorted(subjects):
        count = subjects[name]["total"]
        visited = subjects[name]["visited"]
        total += count
        lines.append(f"{name}: {visited}/{count} ({visited / count:.1%})")
    lines.append(f"Всего занятий: {total}")
    return "\n".join(lines)


# Расписание и кнопки переключения недель
days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def pages(text):
    # Оставляем место для заголовка и номера страницы.
    parts = []
    while len(text) > 3700:
        end = text.rfind("\n\n", 0, 3700)
        if end < 1:
            end = 3700
        parts.append(text[:end])
        text = text[end:].lstrip()
    parts.append(text)
    return parts


def day_text(day, lessons):
    title = f"📅 {days[day.weekday()]}, {day:%d.%m.%Y}"
    lines = [title]
    if not lessons:
        lines.append("Занятий нет.")
    for number, lesson in enumerate(lessons, 1):
        lines.append(api.format_lesson(lesson, number))
    return "\n\n".join(lines)


def next_lesson(session):
    pair = api.find_next_lesson(session)
    if not pair:
        return "В ближайшие 14 дней занятий нет."
    start, lesson = pair
    minutes = int((start - datetime.now()).total_seconds() // 60)
    return (f"🔔 Ближайшая пара {start:%d.%m.%Y}\n{api.format_lesson(lesson)}"
            f"\nДо начала {minutes // 60} ч {minutes % 60} мин.")


def week_text(session, monday):
    result = []
    for offset in range(7):
        day = monday + timedelta(days=offset)
        lessons = api.lessons_for_day(session, day)
        if lessons:
            result.append(day_text(day, lessons))
    return "\n\n".join(result) or "На эту неделю занятий нет."


def button(label, owner, day, page=0):
    # В кнопке храним дату, которую нужно открыть при нажатии.
    data = f"week:{owner}:{day}:{page}"
    return InlineKeyboardButton(text=label, callback_data=data)


async def show_week(message, owner, session, day="", page=0):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    if day:
        monday = date.fromisoformat(day)
    sunday = monday + timedelta(days=6)
    week = timedelta(days=7)

    text = await asyncio.to_thread(week_text, session, monday)
    parts = pages(text)
    page = max(0, min(page, len(parts) - 1))
    title = f"🗓 {monday:%d.%m.%Y} — {sunday:%d.%m.%Y}"
    rows = []
    if len(parts) > 1:
        title += f" · Стр. {page + 1} из {len(parts)}"
        row = []
        if page > 0:
            row.append(button("‹ Пред. страница", owner, monday, page - 1))
        if page + 1 < len(parts):
            row.append(button("След. страница ›", owner, monday, page + 1))
        rows.append(row)

    rows.append([
        button("⬅️ Пред. неделя", owner, monday - week),
        button("След. неделя ➡️", owner, monday + week),
    ])
    keyboard = InlineKeyboardMarkup(inline_keyboard=rows)
    reply = title + "\n\n" + parts[page]
    if not day:
        await message.answer(reply, reply_markup=keyboard)
    elif message.text != reply or message.reply_markup != keyboard:
        await message.edit_text(reply, reply_markup=keyboard)


async def main():
    if not BOT_TOKEN:
        raise SystemExit("Укажи BOT_TOKEN в bot/.env")
    async with Bot(token=BOT_TOKEN) as bot:
        # Telegram не даёт получать сообщения через polling при включённом вебхуке.
        info = await bot.get_webhook_info()
        if info.url:
            print("Включён вебхук. Если отключить его, сервер перестанет получать сообщения.")
            choice = input("Переключить бота на этот компьютер? [да/нет] ")
            if choice.strip().lower() not in ("да", "д", "yes", "y"):
                print("Вебхук сохранён. Локальный запуск отменён.")
                return
            await bot.delete_webhook(drop_pending_updates=False)
        print("Бот запускается. Для остановки нажми Ctrl+C.")
        await dp.start_polling(bot, close_bot_session=False)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен.")
