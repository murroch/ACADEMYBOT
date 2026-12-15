import asyncio
import contextlib
import os
from datetime import datetime, date, timedelta

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
)

import top_api as api


# ================= НАСТРОЙКИ =================
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'), interpolate=False)
BOT_TOKEN = "8991205946:AAFbbmCtSS9CwX6WK9AxB5qit1LE8Ty0nG4"  # Вставь токен от @BotFather между кавычками. Не публикуй его.
BOT_TOKEN = BOT_TOKEN.strip() or os.getenv("BOT_TOKEN", "").strip()
# =============================================


if not BOT_TOKEN:
    raise RuntimeError(
        "Укажи BOT_TOKEN в bot.py или в bot/.env."
    )

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# ================= FSM =================
class Auth(StatesGroup):
    waiting_username = State()
    waiting_password = State()


# ================= ХРАНИЛИЩЕ СЕССИЙ =================
SESSIONS: dict[int, dict] = {}


def get_user_session(user_id: int):
    return SESSIONS.get(user_id)


def set_user_session(user_id: int, session, group_id=None, username=None, groups=None):
    SESSIONS[user_id] = {
        "session": session,
        "group_id": str(group_id) if group_id else None,
        "username": username,
        "groups": groups or [],
    }


def drop_user_session(user_id: int):
    SESSIONS.pop(user_id, None)


# ================= КЛАВИАТУРЫ =================
def main_keyboard() -> ReplyKeyboardMarkup:
    kb = [
        [KeyboardButton(text="📅 На сегодня"),      KeyboardButton(text="📅 На завтра")],
        [KeyboardButton(text="🗓 На неделю"),       KeyboardButton(text="🔔 Ближайшая пара")],
        [KeyboardButton(text="📊 Нагрузка"),        KeyboardButton(text="⏰ Домашки < 24ч")],
        [KeyboardButton(text="📚 Кол-во домашек"),  KeyboardButton(text="📖 Все домашки")],
        [KeyboardButton(text="📋 Мои группы"),      KeyboardButton(text="👤 Мой профиль")],
        [KeyboardButton(text="🚪 Выйти")],
    ]
    return ReplyKeyboardMarkup(
        keyboard=kb,
        resize_keyboard=True,
        input_field_placeholder="Выбери действие",
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    kb = [[KeyboardButton(text="❌ Отмена")]]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


# ================= ОТМЕНА ВВОДА =================
@dp.message(Auth.waiting_username, F.text == "❌ Отмена")
@dp.message(Auth.waiting_password, F.text == "❌ Отмена")
async def cancel_auth(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Отменено. Чтобы начать заново — /start",
                   reply_markup=ReplyKeyboardRemove())


# ================= /start И АВТОРИЗАЦИЯ =================
@dp.message(Command("start"))
async def cmd_start(m: Message, state: FSMContext):
    await state.clear()
    if get_user_session(m.from_user.id):
        await m.answer("Ты уже вошёл. Выбирай действие:", reply_markup=main_keyboard())
        return

    await m.answer(
        "Привет! Давай авторизуемся в Top Academy.\n\nВведи логин:",
        reply_markup=cancel_keyboard(),
    )
    await state.set_state(Auth.waiting_username)


@dp.message(Auth.waiting_username)
async def process_username(m: Message, state: FSMContext):
    username = (m.text or "").strip()
    if not username:
        await m.answer("Пустой логин, попробуй ещё раз:")
        return
    await state.update_data(username=username)
    await m.answer(
        "Теперь введи пароль (сообщение с паролем я попробую удалить):",
        reply_markup=cancel_keyboard(),
    )
    await state.set_state(Auth.waiting_password)


@dp.message(Auth.waiting_password)
async def process_password(m: Message, state: FSMContext):
    password = (m.text or "").strip()

    with contextlib.suppress(Exception):
        await m.delete()

    data = await state.get_data()
    username = data.get("username")
    await state.clear()

    if not password:
        await m.answer("Пустой пароль. Начнём заново: /start",
                       reply_markup=ReplyKeyboardRemove())
        return

    await m.answer("Проверяю логин/пароль...")

    try:
        token = api.get_access_token(username, password)
        session = api.build_session(token)
    except Exception as e:
        await m.answer(
            f"❌ Не удалось войти: {e}\nПопробуй снова: /start",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    group_id = None
    groups = []
    try:
        group_id = api.get_current_group_id(session)
        groups = api.get_user_groups(session)
    except Exception:
        pass

    set_user_session(
        m.from_user.id, session,
        group_id=group_id,
        username=username,
        groups=groups,
    )

    tail = ""
    if group_id:
        tail = f"\ngroup_id: {group_id}"
        for g in groups:
            if str(g["id"]) == str(group_id):
                tail += f" ({g['name']})"
                break

    await m.answer(
        f"✅ Вошёл как {username}.{tail}\n\n"
        f"Найдено групп: {len(groups)}\n\n"
        "Выбирай действие кнопками ниже.",
        reply_markup=main_keyboard(),
    )


# ================= ПРОВЕРКА =================
def require_auth(m: Message):
    return get_user_session(m.from_user.id)


def russian_weekday(value: date) -> str:
    names = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
    return names[value.weekday()].capitalize()


async def send_day_schedule(m: Message, target: date, lessons, label: str):
    if not lessons:
        await m.answer(
            f"📅 РАСПИСАНИЕ — {label}\n{russian_weekday(target)}, {target:%d.%m.%Y}\n\nЗанятий нет."
        )
        return

    blocks = [api.format_lesson(lesson, i) for i, lesson in enumerate(lessons, 1)]
    # Чистим старый формат "\\n" на случай, если он уже попал в текстовые поля API.
    blocks = [block.replace("\\n", "\n").replace("\\r", "") for block in blocks]
    message = (
        f"📅 РАСПИСАНИЕ — {label}\n"
        f"{russian_weekday(target)}, {target:%d.%m.%Y}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        + "\n━━━━━━━━━━━━━━━━━━\n".join(blocks)
        + f"\n━━━━━━━━━━━━━━━━━━\n📚 Всего пар: {len(lessons)}"
    )
    # Telegram ограничивает обычное сообщение 4096 символами.
    if len(message) <= 4000:
        await m.answer(message)
        return
    chunk = f"📅 РАСПИСАНИЕ — {label}\n{target:%d.%m.%Y}\n"
    for block in blocks:
        candidate = chunk + "\n━━━━━━━━━━━━━━━━━━\n" + block
        if len(candidate) > 3900 and chunk.strip():
            await m.answer(chunk)
            chunk = block
        else:
            chunk = candidate
    if chunk:
        await m.answer(chunk)


# ================= КОМАНДЫ =================
@dp.message(Command("menu"))
async def cmd_menu(m: Message):
    if not get_user_session(m.from_user.id):
        await m.answer("Сначала войди: /start")
        return
    await m.answer("Меню:", reply_markup=main_keyboard())


@dp.message(Command("today"))
async def cmd_today(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    target = date.today()
    lessons = api.lessons_for_day(s["session"], target)
    if lessons is None:
        await m.answer("Не удалось загрузить расписание. Попробуй ещё раз позже.")
        return
    await send_day_schedule(m, target, lessons, "СЕГОДНЯ")


@dp.message(Command("tomorrow"))
async def cmd_tomorrow(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    target = date.today() + timedelta(days=1)
    lessons = api.lessons_for_day(s["session"], target)
    if lessons is None:
        await m.answer("Не удалось загрузить расписание. Попробуй ещё раз позже.")
        return
    await send_day_schedule(m, target, lessons, "ЗАВТРА")


def week_pages(monday, lessons):
    sunday = monday + timedelta(days=6)
    title = f"🗓 {monday:%d.%m.%Y} — {sunday:%d.%m.%Y}"
    if not lessons:
        return [f"{title}\n\nНа эту неделю занятий нет."]

    by_day = {}
    for lesson in lessons:
        day = date.fromisoformat(lesson["date"])
        by_day.setdefault(day, []).append(lesson)

    pages = []
    text = title
    for day, items in sorted(by_day.items()):
        heading = f"\n\n📅 {russian_weekday(day)}, {day:%d.%m.%Y}\n━━━━━━━━━━━━━━━━━━"
        for i, lesson in enumerate(items, 1):
            block = "\n" + api.format_lesson(lesson, i) + "\n━━━━━━━━━━━━━━━━━━"
            prefix = heading if i == 1 else ""
            if len(text + prefix + block) > 3900 and text != title:
                pages.append(text)
                text = title
                prefix = heading
            text += prefix + block
    pages.append(text)
    return pages


def week_keyboard(user_id, monday, page, count):
    def button(label, target, index=0):
        data = f"week:{user_id}:{target.isoformat()}:{index}"
        return InlineKeyboardButton(text=label, callback_data=data)

    rows = []
    if count > 1:
        row = []
        if page > 0:
            row.append(button("‹ Пред. страница", monday, page - 1))
        if page + 1 < count:
            row.append(button("След. страница ›", monday, page + 1))
        rows.append(row)
    rows.append([
        button("⬅️ Пред. неделя", monday - timedelta(weeks=1)),
        button("След. неделя ➡️", monday + timedelta(weeks=1)),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_week(m, user_id, session, monday, page=0, *, edit=False):
    lessons = await asyncio.to_thread(api.lessons_for_week, session, monday)
    if lessons is None:
        await m.answer(f"Не удалось загрузить расписание: {api.LAST_API_ERROR or 'ошибка API'}")
        return
    pages = week_pages(monday, lessons)
    page = min(page, len(pages) - 1)
    text = pages[page]
    if len(pages) > 1:
        text += f"\n\nСтраница {page + 1} из {len(pages)}"
    keyboard = week_keyboard(user_id, monday, page, len(pages))
    if edit:
        if m.text != text or m.reply_markup != keyboard:
            await m.edit_text(text, reply_markup=keyboard)
    else:
        await m.answer(text, reply_markup=keyboard)


@dp.message(Command("week"))
async def cmd_week(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    today = date.today()
    await show_week(m, m.from_user.id, s["session"], today - timedelta(days=today.weekday()))


@dp.callback_query(F.data.startswith("week:"))
async def change_week(query: CallbackQuery):
    try:
        _, owner, value, index = query.data.split(":")
        monday = date.fromisoformat(value)
        page = int(index)
        if monday.weekday() or page < 0:
            raise ValueError
    except ValueError:
        await query.answer("Открой расписание заново через /week.")
        return
    if owner != str(query.from_user.id):
        await query.answer("Открой своё расписание через /week.")
        return
    s = get_user_session(query.from_user.id)
    if not s:
        await query.answer("Сначала войди через /start.", show_alert=True)
        return
    if not isinstance(query.message, Message):
        await query.answer("Открой расписание заново через /week.")
        return
    await query.answer()
    await show_week(query.message, query.from_user.id, s["session"], monday, page, edit=True)


@dp.message(Command("next"))
async def cmd_next(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    pair = api.find_next_lesson(s["session"])
    if pair is None and api.LAST_API_ERROR:
        await m.answer(f"Не удалось загрузить расписание: {api.LAST_API_ERROR}")
        return
    if not pair:
        await m.answer("Ближайших пар в ближайшие 14 дней нет.")
        return
    dt, l = pair
    mins = int((dt - datetime.now()).total_seconds() // 60)
    h, mm = divmod(mins, 60)
    lesson_text = api.format_lesson(l).replace("\\n", "\n")
    await m.answer(
        f"🔔 БЛИЖАЙШАЯ ПАРА\n━━━━━━━━━━━━━━━━━━\n{lesson_text}\n━━━━━━━━━━━━━━━━━━\n⏳ До начала: {h} ч {mm} мин"
    )


@dp.message(Command("load"))
async def cmd_load(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    visits = api.get_visits(s["session"])
    subjects = api.student_load_by_subject(visits)
    if not subjects:
        await m.answer("Нет данных о посещениях.")
        return
    lines = ["📊 Нагрузка по предметам:"]
    total = 0
    for name, st in sorted(subjects.items()):
        total += st["total"]
        pct = round(st["visited"] / st["total"] * 100, 1) if st["total"] else 0
        lines.append(f"{name}: {st['visited']}/{st['total']} ({pct}%)")
    lines.append(f"\nВсего занятий: {total}")
    await m.answer("\n".join(lines))


@dp.message(Command("att"))
async def cmd_att(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await m.answer("Использование: /att <предмет>")
        return
    subject = parts[1].strip()
    visits = api.get_visits(s["session"])
    res = api.attendance_for_subject(visits, subject)
    if not res:
        await m.answer(f"По предмету '{subject}' ничего не найдено.")
        return
    await m.answer(
        f"📊 {res['subject']}: {res['visited']}/{res['total']} → {res['percent']}%"
    )


@dp.message(Command("count"))
async def cmd_count(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    if not s["group_id"]:
        await m.answer("Не известен group_id. Выбери группу: /groups")
        return

    data = api.get_homework_count(s["session"], s["group_id"])

    labels = {
        0: "Просрочено",
        1: "Проверено",
        2: "На проверке",
        3: "Активные",
        4: "Все",
        5: "Удалено",
    }

    if data is None:
        await m.answer(f"Не удалось получить счётчики: {api.LAST_API_ERROR or 'ошибка API'}")
        return

    counters = {}
    for item in api.extract_list(data, "counter_list", "data", "items", "result"):
        if not isinstance(item, dict):
            continue
        t = item.get("counter_type")
        c = item.get("counter", 0)
        try:
            t = int(t)
        except (TypeError, ValueError):
            continue
        counters[t] = c

    lines = ["📚 Домашки по статусам:"]
    if 4 in counters:
        lines.append(f"  Всего: {counters[4]}")
    for t in (3, 2, 1, 0, 5):
        if t in counters:
            lines.append(f"  {labels[t]}: {counters[t]}")

    await m.answer("\n".join(lines))


@dp.message(Command("hw"))
async def cmd_hw(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    if not s["group_id"]:
        await m.answer("Не известен group_id. Выбери группу: /groups")
        return

    soon = api.homework_with_deadlines(s["session"], s["group_id"], hours_before=24)
    if not soon:
        if api.LAST_API_ERROR:
            await m.answer(f"Не удалось загрузить домашние задания: {api.LAST_API_ERROR}")
        else:
            await m.answer("⏰ На ближайшие 24 часа заданий с дедлайном нет.")
        return

    lines = [f"⏰ ДЕДЛАЙНЫ НА БЛИЖАЙШИЕ 24 ЧАСА · {len(soon)}"]
    for deadline, homework, hours_left in soon:
        subject = api._display_value(homework.get("name_spec")) or "Предмет не указан"
        theme = api._display_value(homework.get("theme")) or "Тема не указана"
        teacher = api._display_value(homework.get("fio_teach"))
        if hours_left < 1:
            left = f"{max(1, int(hours_left * 60))} мин"
        elif hours_left < 24:
            left = f"{int(hours_left)} ч"
        else:
            left = f"{hours_left / 24:.1f} дн"

        lines.extend([
            "━━━━━━━━━━━━━━━━━━",
            f"📘 {subject}",
            f"📝 {theme[:180]}",
            f"📅 Сдать до: {deadline:%d.%m.%Y}",
            f"⏳ Осталось: {left}",
        ])
        if teacher:
            lines.append(f"👨‍🏫 {teacher}")

    message = "\n".join(lines)
    if len(message) <= 3900:
        await m.answer(message)
    else:
        await m.answer(message[:3900] + "\n… список сокращён")


@dp.message(Command("hw_all"))
async def cmd_hw_all(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    if not s["group_id"]:
        await m.answer("Не известен group_id. Выбери группу: /groups")
        return

    items = api.all_homework(s["session"], s["group_id"], status=None)
    if not items:
        if api.LAST_API_ERROR:
            await m.answer(f"Не удалось получить список заданий: {api.LAST_API_ERROR}")
        else:
            await m.answer("📚 В этой группе пока нет домашних заданий.")
        return

    lines = [f"📚 ВСЕ ДОМАШНИЕ ЗАДАНИЯ · {len(items)}"]
    for index, homework in enumerate(items, 1):
        subject = api._display_value(homework.get("name_spec")) or "Предмет не указан"
        theme = api._display_value(homework.get("theme")) or "Тема не указана"
        due = api._display_value(homework.get("completion_time")) or "Срок не указан"
        teacher = api._display_value(homework.get("fio_teach"))
        lines.extend([
            "━━━━━━━━━━━━━━━━━━",
            f"{index}. 📘 {subject}",
            f"📝 {theme[:180]}",
            f"📅 Срок: {due}",
        ])
        if teacher:
            lines.append(f"👨‍🏫 {teacher}")

    # Отправляем сообщениями, не превышая лимит Telegram.
    chunk = ""
    for line in lines:
        candidate = f"{chunk}\n{line}" if chunk else line
        if len(candidate) > 3900 and chunk:
            await m.answer(chunk)
            chunk = line
        else:
            chunk = candidate
    if chunk:
        await m.answer(chunk)


@dp.message(Command("whoami"))
async def cmd_whoami(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    ui = api.get_user_info(s["session"])
    if ui is None:
        await m.answer(f"Не удалось загрузить профиль: {api.LAST_API_ERROR or 'ошибка API'}")
        return
    await m.answer(api.format_user_profile(ui))


@dp.message(Command("groups"))
async def cmd_groups(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return

    try:
        groups = api.get_user_groups(s["session"])
        s["groups"] = groups
    except Exception as e:
        await m.answer(f"Ошибка при получении групп: {e}")
        return

    if not groups:
        await m.answer("Групп не найдено. Проверь /debug_groups.")
        return

    lines = ["📋 Твои группы:"]
    current = str(s.get("group_id"))
    for i, g in enumerate(groups, 1):
        mark = " ← текущая" if str(g["id"]) == current else ""
        primary = " (основная)" if g.get("is_primary") else ""
        lines.append(f"{i}. [{g['id']}] {g['name']}{primary}{mark}")
    lines.append("\nПереключить: /setgroup <номер>")
    await m.answer("\n".join(lines))


@dp.message(Command("setgroup"))
async def cmd_setgroup(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return

    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await m.answer("Использование: /setgroup <номер> (см. /groups)")
        return

    arg = parts[1].strip()
    groups = s.get("groups") or []
    if not groups:
        await m.answer("Список групп пуст. Сначала /groups")
        return

    chosen = None
    if arg.isdigit() and 1 <= int(arg) <= len(groups):
        chosen = groups[int(arg) - 1]
    else:
        chosen = next((g for g in groups if str(g["id"]) == arg), None)

    if not chosen:
        await m.answer("Не нашёл такую группу. Список: /groups")
        return

    s["group_id"] = str(chosen["id"])
    await m.answer(
        f"✅ Активная группа: [{chosen['id']}] {chosen['name']}\n\n"
        "Теперь /count, /hw и /hw_all будут считать по этой группе."
    )


@dp.message(Command("debug_groups"))
async def cmd_debug_groups(m: Message):
    s = require_auth(m)
    if not s:
        await m.answer("Сначала войди: /start")
        return
    info = api.debug_groups(s["session"])
    await m.answer(str(info)[:3900])


@dp.message(Command("logout"))
async def cmd_logout(m: Message, state: FSMContext):
    await state.clear()
    drop_user_session(m.from_user.id)
    await m.answer("Вышел. Чтобы войти заново — /start",
                   reply_markup=ReplyKeyboardRemove())


# ================= КНОПКИ =================
@dp.message(F.text == "📅 На сегодня")
async def btn_today(m: Message):
    await cmd_today(m)


@dp.message(F.text == "📅 На завтра")
async def btn_tomorrow(m: Message):
    await cmd_tomorrow(m)


@dp.message(F.text == "🗓 На неделю")
async def btn_week(m: Message):
    await cmd_week(m)


@dp.message(F.text == "🔔 Ближайшая пара")
async def btn_next(m: Message):
    await cmd_next(m)


@dp.message(F.text == "📊 Нагрузка")
async def btn_load(m: Message):
    await cmd_load(m)


@dp.message(F.text == "⏰ Домашки < 24ч")
async def btn_hw(m: Message):
    await cmd_hw(m)


@dp.message(F.text == "📚 Кол-во домашек")
async def btn_count(m: Message):
    await cmd_count(m)


@dp.message(F.text == "📖 Все домашки")
async def btn_hw_all(m: Message):
    await cmd_hw_all(m)


@dp.message(F.text == "📋 Мои группы")
async def btn_groups(m: Message):
    await cmd_groups(m)


@dp.message(F.text == "👤 Мой профиль")
async def btn_whoami(m: Message):
    await cmd_whoami(m)


@dp.message(F.text == "🚪 Выйти")
async def btn_logout(m: Message, state: FSMContext):
    await cmd_logout(m, state)


# ================= FALLBACK =================
@dp.message()
async def fallback(m: Message):
    if get_user_session(m.from_user.id):
        await m.answer(
            "Не понял. Используй кнопки ниже или команды /today, /week, /next, "
            "/load, /hw, /hw_all, /count, /groups, /whoami.",
            reply_markup=main_keyboard(),
        )
    else:
        await m.answer("Сначала войди: /start")


# ================= ЗАПУСК =================
async def main():
    me = await bot.get_me()
    print(f"Бот запущен: @{me.username}")
    try:
        await dp.start_polling(bot)
    except asyncio.CancelledError:
        pass
    finally:
        await bot.session.close()
        print("Бот остановлен.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nОстановлено пользователем.")
