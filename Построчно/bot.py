"""Запуск, вход и выбор команды. Начни чтение с функции obrabotat_soobshenie."""  # Описание этого файла
import telebot  # Подключаю библиотеку для Telegram
import os  # Даёт доступ к настройкам системы
from datetime import date, datetime, timedelta  # Подключаю даты, время и промежутки
from pathlib import Path  # Помогает найти нужный файл

from telebot.apihelper import ApiTelegramException  # Подключаю ошибку Telegram
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup  # Подключаю кнопки под сообщением
from telebot.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove  # Подключаю клавиатуру и способ её скрыть


from dotenv import load_dotenv  # Подключаю чтение файла .env
from requests import RequestException  # Подключаю ошибки запросов к журналу

import top_api as api  # Даю файлу top_api короткое имя api

load_dotenv(Path(__file__).with_name(".env"), interpolate=False)  # Читаю настройки рядом с bot.py
TOKEN_BOTA = os.getenv("BOT_TOKEN", "").strip()  # Беру токен Telegram из настроек
if not TOKEN_BOTA:  # Проверяю, задан ли токен
    raise SystemExit("Укажи BOT_TOKEN в bot/.env")  # Без токена останавливаю запуск
bot = telebot.TeleBot(TOKEN_BOTA)  # Создаю бота с этим токеном

# Ключ в обоих словарях — номер пользователя Telegram.
loginy = {}  # Здесь запоминаю, кто ещё вводит данные
polzovateli = {}  # Здесь храню тех, кто уже вошёл

# Кнопка и соответствующая ей команда обрабатываются одинаково.
knopki = {  # Связываю надписи на кнопках с командами
    "📅 На сегодня": "/today", "📅 На завтра": "/tomorrow",  # Расписание на сегодня и завтра
    "🗓 На неделю": "/week", "🔔 Ближайшая пара": "/next",  # Расписание на неделю и ближайшая пара
    "📊 Нагрузка": "/load", "⏰ Домашки < 24ч": "/hw",  # Посещения и срочные задания
    "📚 Кол-во домашек": "/count", "📖 Все домашки": "/hw_all",  # Количество заданий и весь список
    "📋 Мои группы": "/groups", "👤 Мой профиль": "/whoami",  # Группы и профиль
    "🚪 Выйти": "/logout",  # Выход из аккаунта
}  # Конец словаря кнопок


# Раскладываю кнопки по две в ряд.
def sozdat_klaviaturu(nadpisi):  # Принимаю названия кнопок
    menyu = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)  # Ставлю по две кнопки в ряд
    klyuchi = []  # Готовлю пустой список
    for imya in nadpisi:  # Беру названия по одному
        klyuchi.append(KeyboardButton(imya))  # Создаю кнопку с этим текстом
    menyu.add(*klyuchi)  # Добавляю все кнопки в меню
    return menyu  # Возвращаю готовое меню


menyu = sozdat_klaviaturu(knopki)  # Создаю главное меню
otmena = sozdat_klaviaturu(["❌ Отмена"])  # Создаю кнопку отмены
skryt_menu = ReplyKeyboardRemove()  # Готовлю команду скрыть клавиатуру


# Вхожу в журнал и получаю данные студента.
def voiti(imya, parol):  # Принимаю логин и пароль
    token_zhurnala = api.poluchit_token(imya, parol)  # Получаю ключ для входа в журнал
    seans = api.sozdat_seans(token_zhurnala)  # Создаю подключение с этим ключом
    gruppa = api.tekushaya_gruppa_id(seans)  # Узнаю номер текущей группы
    gruppy = api.poluchit_gruppy(seans)  # Получаю все группы студента
    return {"session": seans, "group_id": gruppa, "groups": gruppy}  # Возвращаю подключение и данные групп


# Сначала жду логин, потом пароль. Можно отменить вход.
def vvod_dannyh(soobshenie, id_polzovatelya, tekst):  # Принимаю сообщение на этапе входа
    if tekst == "❌ Отмена":  # Проверяю, нажата ли отмена
        loginy.pop(id_polzovatelya)  # Убираю запись о незавершённом входе
        bot.send_message(soobshenie.chat.id, "Вход отменён. Начать заново /start", reply_markup=skryt_menu)  # Сообщаю об отмене и скрываю меню
        return  # Завершаю этот вызов функции
    if not tekst:  # Проверяю, пуст ли текст
        bot.send_message(soobshenie.chat.id, "Введи текст или нажми «❌ Отмена».")  # Прошу прислать текст
        return  # Не перехожу к следующему шагу
    if not loginy[id_polzovatelya]:  # Проверяю, жду ли я ещё логин
        loginy[id_polzovatelya] = tekst  # Запоминаю логин
        bot.send_message(soobshenie.chat.id, "Введи пароль. Попробую удалить сообщение с ним.")  # Прошу пароль и предупреждаю об удалении
        return  # Теперь жду следующего сообщения

    imya = loginy.pop(id_polzovatelya)  # Забираю логин и удаляю его из loginy
    try:  # Пробую удалить сообщение
        bot.delete_message(soobshenie.chat.id, soobshenie.message_id)  # Удаляю сообщение с паролем
    except ApiTelegramException:  # Если Telegram не дал его удалить
        bot.send_message(soobshenie.chat.id, "Не удалось удалить пароль. Удали сообщение вручную.")  # Прошу удалить пароль вручную
    try:  # Пробую войти в журнал
        polzovatel = voiti(imya, tekst)  # Пробую войти в журнал
    except (RequestException, ValueError):  # Если запрос или разбор ответа не удался
        bot.send_message(soobshenie.chat.id, "Не удалось войти. Проверь данные и повтори /start.", reply_markup=skryt_menu)  # Предлагаю войти ещё раз
        return  # Останавливаю неудачный вход

    polzovateli[id_polzovatelya] = polzovatel  # Сохраняю данные вошедшего студента
    bot.send_message(soobshenie.chat.id, f"Вход выполнен, {imya}! Групп: {len(polzovatel['groups'])}.", reply_markup=menyu)  # Показываю имя, число групп и меню


# Здесь бот решает, что делать с новым сообщением.
@bot.message_handler(content_types=telebot.util.content_type_media)  # Передаю сообщения в функцию ниже
def obrabotat_soobshenie(soobshenie):  # Принимаю новое сообщение
    if soobshenie.chat.type != "private":  # Это групповой чат или канал?
        bot.send_message(soobshenie.chat.id, "Для работы с журналом открой личный чат с ботом.")  # Прошу написать боту лично
        return  # В группе дальше не работаю

    id_polzovatelya = soobshenie.from_user.id  # Узнаю номер отправителя
    tekst = (soobshenie.text or "").strip()  # Беру текст и убираю пробелы по краям
    if tekst == "/start" and id_polzovatelya not in polzovateli:  # Проверяю, начинает ли человек вход
        loginy[id_polzovatelya] = ""  # Отмечаю, что жду логин
        bot.send_message(soobshenie.chat.id, "Введи логин от TOP Academy.", reply_markup=otmena)  # Прошу логин и показываю отмену
        return  # Жду ответа пользователя
    if id_polzovatelya in loginy and tekst != "/logout":  # Проверяю, продолжается ли вход без команды выхода
        vvod_dannyh(soobshenie, id_polzovatelya, tekst)  # Передаю текст функции входа
        return  # Не обрабатываю его второй раз

    # Например, «/att Python» делится на команду /att и аргумент Python.
    if tekst in knopki:  # Проверяю, нажата ли кнопка меню
        tekst = knopki[tekst]  # Заменяю её название на команду

    komanda = tekst  # Сначала беру весь текст
    utochnenie = ""  # Пока уточнения нет
    if " " in tekst:  # Ищу пробел после команды
        komanda, utochnenie = tekst.split(" ", 1)  # Отделяю команду от уточнения
        utochnenie = utochnenie.strip()  # Убираю лишние пробелы по краям

    if komanda == "/logout":  # Проверяю, выбрал ли человек выход
        loginy.pop(id_polzovatelya, None)  # Отменяю незаконченный вход, если он был
        polzovateli.pop(id_polzovatelya, None)  # Удаляю данные входа из памяти
        bot.send_message(soobshenie.chat.id, "Ты вышел. Войти снова — /start", reply_markup=skryt_menu)  # Сообщаю о выходе и убираю меню
        return  # Заканчиваю выход
    if id_polzovatelya not in polzovateli:  # Пользователь ещё не вошёл?
        bot.send_message(soobshenie.chat.id, "Сначала войди через /start.")  # Предлагаю войти
        return  # Без входа дальше не иду
    if komanda in ("/start", "/menu"):  # Проверяю, нужно ли открыть меню
        bot.send_message(soobshenie.chat.id, "Выбери действие.", reply_markup=menyu)  # Показываю кнопки
        return  # Меню уже отправлено

    polzovatel = polzovateli[id_polzovatelya]  # Получаю данные этого студента
    try:  # Пробую выполнить запрос
        if komanda == "/week":  # Проверяю, выбрана ли неделя
            pokazat_nedelyu(soobshenie, id_polzovatelya, polzovatel["session"])  # Показываю расписание со стрелками
            return  # Второй ответ не нужен
        otvet = podgotovit_otvet(komanda, utochnenie, polzovatel)  # Получаю ответ для этой команды
        for chast in razbit_na_stranitsy(otvet):  # Беру по одной части ответа
            bot.send_message(soobshenie.chat.id, chast)  # Отправляю эту часть в чат
    except (RequestException, ValueError):  # Если запрос или разбор данных не удался
        bot.send_message(soobshenie.chat.id, "Журнал не ответил. Повтори запрос или войди заново через /logout и /start.")  # Подсказываю, как повторить попытку


# Выбираю только кнопки расписания.
def eto_knopka_nedeli(nazhatie):  # Проверяю кнопку под сообщением
    if not nazhatie.data:  # Если у кнопки нет данных
        return False  # Пропускаю её
    return nazhatie.data.startswith("week:")  # Выбираю кнопки с началом week:


# Проверяю, кто нажал стрелку, и открываю нужную неделю.
@bot.callback_query_handler(func=eto_knopka_nedeli)  # При нажатии стрелки вызываю функцию ниже
def nazhatie_strelki(nazhatie):  # Получаю данные нажатия
    # Например, week:42:2026-12-21:0 открывает первую страницу недели.
    chasti = nazhatie.data.split(":")  # Делю данные кнопки по двоеточиям
    if len(chasti) != 4:  # Должно быть четыре части
        bot.answer_callback_query(nazhatie.id, "Открой расписание ещё раз.")  # Прошу заново открыть неделю
        return  # Заканчиваю обработку
    vladelets = chasti[1]  # Беру номер владельца
    den = chasti[2]  # Беру дату понедельника
    stranitsa = chasti[3]  # Беру номер страницы
    id_polzovatelya = nazhatie.from_user.id  # Узнаю, кто нажал кнопку
    if str(id_polzovatelya) != vladelets or id_polzovatelya not in polzovateli:  # Проверяю, чужая ли кнопка или нет входа
        bot.answer_callback_query(nazhatie.id, "Войди через /start и открой своё расписание.")  # Прошу открыть своё расписание
        return  # Не меняю это сообщение
    bot.answer_callback_query(nazhatie.id)  # Сообщаю Telegram, что нажатие принято
    try:  # Пробую открыть расписание
        seans = polzovateli[id_polzovatelya]["session"]  # Беру сохранённое подключение к журналу
        pokazat_nedelyu(nazhatie.message, id_polzovatelya, seans, den, int(stranitsa))  # Показываю выбранную неделю и страницу
    except (RequestException, ValueError):  # Если неделю не удалось получить
        bot.send_message(nazhatie.message.chat.id, "Не удалось загрузить неделю. Попробуй ещё раз.")  # Сообщаю, что загрузка не удалась


# Команды и ответы
# Выбираю ответ по команде. Например, для «На завтра» прибавляю один день.
def podgotovit_otvet(komanda, utochnenie, polzovatel):  # Получаю команду, уточнение и данные студента
    seans = polzovatel["session"]  # Беру подключение к журналу
    gruppa = polzovatel["group_id"]  # Беру номер выбранной группы

    # Расписание
    if komanda == "/today":  # Если выбрано расписание на сегодня
        segodnya = date.today()  # Узнаю сегодняшнюю дату
        pary = api.pary_na_den(seans, segodnya)  # Запрашиваю пары на эту дату
        return raspisanie_na_den(segodnya, pary)  # Возвращаю расписание в виде текста

    if komanda == "/tomorrow":  # Проверяю, выбрано ли завтра
        zavtra = date.today() + timedelta(days=1)  # Прибавляю один день к сегодняшней дате
        pary = api.pary_na_den(seans, zavtra)  # Запрашиваю завтрашние пары
        return raspisanie_na_den(zavtra, pary)  # Возвращаю расписание на завтра

    if komanda == "/next":  # Нужна ближайшая пара?
        return blizhayshaya_para(seans)  # Возвращаю данные ближайшей пары

    # Профиль и группы
    if komanda == "/whoami":  # Нужен профиль?
        profil = api.poluchit_profil(seans)  # Загружаю профиль
        return api.tekst_profilya(profil)  # Превращаю профиль в текст

    if komanda == "/groups":  # Нужны группы?
        polzovatel["groups"] = api.poluchit_gruppy(seans)  # Обновляю список групп
        return spisok_grupp(polzovatel)  # Возвращаю названия и номера групп

    if komanda == "/setgroup":  # Нужно сменить группу?
        return vybrat_gruppu(polzovatel, utochnenie)  # Передаю введённый номер для выбора

    if komanda == "/debug_groups":  # Нужно проверить данные групп?
        svedeniya = api.proverit_gruppy(seans)  # Проверяю данные о группах
        return str(svedeniya)[:3800]  # Оставляю первые 3800 знаков

    # Посещения
    if komanda == "/load":  # Нужна нагрузка?
        posesheniya = api.poluchit_posesheniya(seans)  # Запрашиваю посещения
        return tekst_nagruzki(posesheniya)  # Собираю сводку по предметам

    if komanda == "/att":  # Нужен один предмет?
        return tekst_poseshaemosti(seans, utochnenie)  # Показываю посещаемость по предмету

    # Домашние задания
    if komanda in ("/count", "/hw", "/hw_all") and not gruppa:  # Проверяю, запрашивают ли домашку без группы
        return "Сначала выбери группу через /groups и /setgroup."  # Прошу выбрать группу

    if komanda == "/count":  # Нужно количество заданий?
        dannye = api.kolichestvo_domashki(seans, gruppa)  # Узнаю количество заданий
        return schetchiki(dannye)  # Показываю числа с подписями

    if komanda == "/hw":  # Нужны срочные задания?
        zadaniya = api.domashka_po_sroku(seans, gruppa, za_chasov=24)  # Ищу задания со сроком в ближайшие сутки
        return srochnye_zadaniya(zadaniya)  # Показываю оставшееся время

    if komanda == "/hw_all":  # Нужен весь список?
        zadaniya = api.vsya_domashka(seans, gruppa)  # Получаю задания группы
        return spisok_zadaniy(zadaniya)  # Возвращаю весь список заданий

    return "Не знаю такую команду. Открой /menu."  # Подсказываю, где найти меню


# Показываю посещаемость по названию предмета.
def tekst_poseshaemosti(seans, predmet):  # Готовлю ответ по предмету
    if not predmet:  # Проверяю, указано ли название
        return "Например, /att Python"  # Показываю пример команды
    posesheniya = api.poluchit_posesheniya(seans)  # Загружаю посещения
    statistika = api.poseshaemost_po_predmetu(posesheniya, predmet)  # Считаю пары по этому предмету
    if not statistika:  # Если совпадений нет
        return "Предмет не найден."  # Сообщаю об этом
    return f"{predmet}: {statistika['visited']}/{statistika['total']} ({statistika['percent']}%)"  # Вывожу число посещений и процент


# Показываю, сколько времени осталось на каждое задание.
def srochnye_zadaniya(zadaniya):  # Готовлю список срочных заданий
    if not zadaniya:  # Если список пуст
        return "На ближайшие 24 часа заданий нет."  # Говорю, что срочных заданий нет

    stroki = [f"⏰ Заданий на ближайшие 24 часа: {len(zadaniya)}"]  # Начинаю с количества заданий
    for srok, zadanie, chasy in zadaniya:  # Беру срок, задание и остаток времени
        minuty = int(chasy * 60)  # Перевожу часы в минуты
        if minuty < 1:  # Проверяю, осталась ли хотя бы минута
            minuty = 1  # Показываю минимум одну минуту
        # Например, 95 минут — это 1 час и 35 минут.
        tselye_chasy = minuty // 60  # Считаю целые часы
        ostatok = minuty % 60  # Считаю оставшиеся минуты
        ostalos = f"Осталось {tselye_chasy} ч {ostatok} мин."  # Пишу, сколько времени осталось
        stroki.append(tekst_zadaniya(zadanie) + "\n" + ostalos)  # Добавляю задание и время
    return "\n\n".join(stroki)  # Разделяю задания пустой строкой


# Нумерую задания и собираю их в одно сообщение.
def spisok_zadaniy(zadaniya):  # Готовлю полный список заданий
    stroki = [f"📚 Всего заданий: {len(zadaniya)}"]  # Пишу общее число заданий
    for nomer, zadanie in enumerate(zadaniya, 1):  # Нумерую задания с единицы
        stroki.append(f"{nomer}. {tekst_zadaniya(zadanie)}")  # Добавляю номер и описание
    return "\n\n".join(stroki)  # Соединяю всё в один ответ


# Собираю текст одного домашнего задания.
def tekst_zadaniya(zadanie):  # Получаю одно задание
    predmet = api.v_tekst(zadanie.get("name_spec")) or "Предмет не указан"  # Беру название предмета
    tema = api.v_tekst(zadanie.get("theme")) or "Без темы"  # Беру тему или пишу «Без темы»
    srok_sdachi = zadanie.get("completion_time") or zadanie.get("overdue_time") or "не указан"  # Ищу срок сдачи в двух полях
    prepodavatel = api.v_tekst(zadanie.get("fio_teach"))  # Беру имя преподавателя
    tekst = f"📘 {predmet}\n📝 {tema}\n📅 Срок сдачи: {srok_sdachi}"  # Собираю предмет, тему и срок
    if prepodavatel:  # Проверяю, есть ли имя
        tekst += f"\n👨‍🏫 {prepodavatel}"  # Дописываю имя преподавателя
    return tekst  # Возвращаю описание задания


# Показываю, сколько заданий проверено, просрочено и так далее.
def schetchiki(dannye):  # Получаю данные о числе заданий
    nadpisi = ["Просрочено", "Проверено", "На проверке", "Активные", "Всего", "Удалено"]  # Перечисляю названия статусов по порядку
    stroki = ["📚 Домашние задания"]  # Пишу заголовок
    for element in api.nayti_spisok(dannye, "counter_list", "data", "items", "result"):  # Перебираю записи с количеством заданий
        kod = str(element.get("counter_type"))  # Превращаю код статуса в текст
        if kod in ("0", "1", "2", "3", "4", "5"):  # Проверяю, знаком ли этот код
            stroki.append(f"{nadpisi[int(kod)]}: {element.get('counter', 0)}")  # Добавляю название статуса и число
    return "\n".join(stroki)  # Каждый статус пишу с новой строки


# Показываю группы студента и отмечаю выбранную.
def spisok_grupp(polzovatel):  # Беру данные студента
    if not polzovatel["groups"]:  # Проверяю, пуст ли список групп
        return "Групп не найдено."  # Сообщаю, что групп нет
    stroki = ["📋 Твои группы"]  # Пишу заголовок
    for nomer, gruppa in enumerate(polzovatel["groups"], 1):  # Нумерую группы с единицы
        stroka = f"{nomer}. {gruppa['name']} [{gruppa['id']}]"  # Собираю номер, название и ID группы
        if gruppa.get("is_primary"):  # Проверяю, основная ли группа
            stroka += " (основная)"  # Ставлю пометку «основная»
        if str(gruppa["id"]) == str(polzovatel["group_id"]):  # Сравниваю номер с выбранной группой
            stroka += " ← выбрана"  # Помечаю выбранную группу
        stroki.append(stroka)  # Добавляю строку в список
    stroki.append("Для выбора первой группы отправь /setgroup 1")  # Показываю пример выбора группы
    return "\n".join(stroki)  # Возвращаю список одним сообщением


# Запоминаю, для какой группы показывать домашку.
def vybrat_gruppu(polzovatel, nomer):  # Получаю студента и номер группы
    gruppy = polzovatel["groups"]  # Беру его группы
    vybrannaya_gruppa = None  # Пока группа не выбрана
    # Сначала ищу по позиции в списке. В Python первая позиция имеет номер 0.
    if nomer.isdecimal():  # Проверяю, введены ли цифры
        pozitsiya = int(nomer)  # Превращаю строку в число
        if 1 <= pozitsiya <= len(gruppy):  # Проверяю границы списка
            vybrannaya_gruppa = gruppy[pozitsiya - 1]  # В списке отсчёт начинается с нуля

    # Если позиции нет, ищу по номеру группы из журнала.
    if vybrannaya_gruppa is None:  # Если по номеру не нашли
        for gruppa in gruppy:  # Перебираю все группы
            if str(gruppa["id"]) == nomer:  # Сравниваю с номером группы в журнале
                vybrannaya_gruppa = gruppa  # Запоминаю найденную группу
                break  # Останавливаю поиск
    if vybrannaya_gruppa is None:  # Проверяю, нашлась ли группа
        return "Проверь номер группы через /groups."  # Прошу проверить номер


    polzovatel["group_id"] = str(vybrannaya_gruppa["id"])  # Сохраняю номер выбранной группы
    return f"Группа для домашних заданий: {vybrannaya_gruppa['name']}"  # Показываю её название


# Показываю, сколько пар студент посетил по каждому предмету.
def tekst_nagruzki(posesheniya):  # Получаю записи о посещениях
    predmety = api.nagruzka_po_predmetam(posesheniya)  # Считаю пары по каждому предмету
    if not predmety:  # Проверяю, пуст ли результат
        return "Нет данных о посещениях."  # Сообщаю, что данных нет
    stroki = ["📊 Нагрузка по предметам"]  # Пишу заголовок отчёта
    vsego = 0  # Начинаю считать с нуля
    for imya in sorted(predmety):  # Беру предметы по алфавиту
        kolichestvo = predmety[imya]["total"]  # Узнаю, сколько всего пар
        posetil = predmety[imya]["visited"]  # Узнаю, сколько пар посетили
        vsego += kolichestvo  # Прибавляю пары к общему числу
        protsent = round(posetil / kolichestvo * 100, 1)  # Округляю процент до десятых
        stroki.append(f"{imya}: {posetil}/{kolichestvo} ({protsent}%)")  # Добавляю строку с результатом
    stroki.append(f"Всего занятий: {vsego}")  # Дописываю общее число пар
    return "\n".join(stroki)  # Возвращаю отчёт


# Расписание и кнопки переключения недель
dni = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]  # Записываю дни недели. Понедельник имеет номер 0


# Делю длинный ответ на части, чтобы он поместился в Telegram.
def razbit_na_stranitsy(tekst):  # Получаю текст для разбивки на части
    # Оставляем место для заголовка и номера страницы.
    chasti = []  # Готовлю список страниц
    while len(tekst) > 3700:  # Пока осталось больше 3700 символов
        konets = tekst.rfind("\n\n", 0, 3700)  # Ищу последнюю пустую строку до границы
        if konets < 1:  # Если подходящего места нет
            konets = 3700  # Делю на отметке 3700 символов
        chasti.append(tekst[:konets])  # Сохраняю первую часть
        tekst = tekst[konets:].lstrip()  # Оставляю хвост без начальных пробелов
    chasti.append(tekst)  # Добавляю остаток текста
    return chasti  # Возвращаю все страницы


# Пишу дату и добавляю под ней все пары за день.
def raspisanie_na_den(den, pary):  # Получаю дату и пары
    zagolovok = f"📅 {dni[den.weekday()]}, {den:%d.%m.%Y}"  # Пишу день недели и дату
    stroki = [zagolovok]  # Начинаю список с заголовка
    if not pary:  # Проверяю, пуст ли список пар
        stroki.append("Занятий нет.")  # Пишу, что занятий нет
    for nomer, para in enumerate(pary, 1):  # Нумерую пары с единицы
        stroki.append(api.opisanie_pary(para, nomer))  # Оформляю пару и добавляю в список
    return "\n\n".join(stroki)  # Соединяю пары через пустую строку


# Показываю ближайшую пару и сколько до неё осталось.
def blizhayshaya_para(seans):  # Готовлю ответ о ближайшей паре
    para_so_vremenem = api.nayti_blizhayshuyu_paru(seans)  # Ищу ближайшую пару
    if not para_so_vremenem:  # Проверяю, не пуст ли результат
        return "В ближайшие 14 дней занятий нет."  # Сообщаю, что пар не нашлось
    nachalo, para = para_so_vremenem  # Разделяю время начала и данные пары
    minuty = int((nachalo - datetime.now()).total_seconds() // 60)  # Считаю минуты до начала
    return (f"🔔 Ближайшая пара {nachalo:%d.%m.%Y}\n{api.opisanie_pary(para)}"  # Добавляю дату и описание пары
            f"\nДо начала {minuty // 60} ч {minuty % 60} мин.")  # Перевожу минуты в часы и остаток минут


# Главный пример для защиты. Проверяю семь дней и собираю расписание.
def raspisanie_na_nedelyu(seans, ponedelnik):  # Получаю подключение и дату понедельника
    rezultat = []  # Создаю пустой список
    for sdvig in range(7):  # Повторяю 7 раз. Числа идут от 0 до 6
        den = ponedelnik + timedelta(days=sdvig)  # Прибавляю дни к понедельнику
        pary = api.pary_na_den(seans, den)  # Получаю пары на этот день
        if pary:  # Проверяю, есть ли пары
            tekst = raspisanie_na_den(den, pary)  # Оформляю пары за один день
            rezultat.append(tekst)  # Добавляю день в расписание

    if not rezultat:  # Если нет ни одного дня с парами
        return "На эту неделю занятий нет."  # Сообщаю о свободной неделе
    return "\n\n".join(rezultat)  # Разделяю дни пустой строкой


# Внутри кнопки сохраняю, кому и какую дату показать при нажатии.
def sozdat_knopku(nadpis, vladelets, den, stranitsa=0):  # Получаю подпись, владельца, дату и страницу
    # В кнопке храним дату, которую нужно открыть при нажатии.
    dannye = f"week:{vladelets}:{den}:{stranitsa}"  # Записываю данные кнопки в одну строку
    return InlineKeyboardButton(text=nadpis, callback_data=dannye)  # Возвращаю кнопку с надписью и данными


# Собираю стрелки под расписанием.
def strelki_nedeli(vladelets, ponedelnik, stranitsa, kolichestvo):  # Создаю стрелки для недели и страниц
    nedelya = timedelta(days=7)  # Запоминаю, что неделя длится 7 дней
    ryady = []  # Готовлю список рядов кнопок
    if kolichestvo > 1:  # Если страниц несколько
        ryad = []  # Готовлю ряд кнопок для страниц
        if stranitsa > 0:  # Есть страница слева?
            ryad.append(sozdat_knopku("‹ Пред. страница", vladelets, ponedelnik, stranitsa - 1))  # Добавляю предыдущую страницу
        if stranitsa + 1 < kolichestvo:  # Проверяю, есть ли следующая страница
            ryad.append(sozdat_knopku("След. страница ›", vladelets, ponedelnik, stranitsa + 1))  # Добавляю следующую страницу
        ryady.append(ryad)  # Сохраняю ряд кнопок

    ryady.append([  # Начинаю ряд стрелок для недель
        sozdat_knopku("⬅️ Пред. неделя", vladelets, ponedelnik - nedelya),  # Отнимаю неделю для левой кнопки
        sozdat_knopku("След. неделя ➡️", vladelets, ponedelnik + nedelya),  # Прибавляю неделю для правой кнопки
    ])  # Заканчиваю ряд стрелок
    return InlineKeyboardMarkup(inline_keyboard=ryady)  # Собираю ряды кнопок под сообщением


# Выбираю неделю и отправляю расписание со стрелками.
def pokazat_nedelyu(soobshenie, vladelets, seans, den="", stranitsa=0):  # Показываю одну страницу недели
    if den:  # Если дата пришла из кнопки
        ponedelnik = date.fromisoformat(den)  # Превращаю текст в дату
    else:  # Если открыли неделю из меню
        segodnya = date.today()  # Узнаю сегодняшнюю дату
        ponedelnik = segodnya - timedelta(days=segodnya.weekday())  # Вычитаю дни с начала недели
    voskresene = ponedelnik + timedelta(days=6)  # От понедельника до воскресенья шесть дней

    tekst = raspisanie_na_nedelyu(seans, ponedelnik)  # Получаю расписание всей недели
    chasti = razbit_na_stranitsy(tekst)  # Делю длинный текст на страницы
    if stranitsa < 0:  # Если номер меньше нуля
        stranitsa = 0  # Беру первую страницу
    if stranitsa >= len(chasti):  # Если номер слишком большой
        stranitsa = len(chasti) - 1  # Беру последнюю страницу
    zagolovok = f"🗓 {ponedelnik:%d.%m.%Y} — {voskresene:%d.%m.%Y}"  # Пишу начало и конец недели
    if len(chasti) > 1:  # Если всё не поместилось на одну страницу
        zagolovok += f" · Стр. {stranitsa + 1} из {len(chasti)}"  # Добавляю номер страницы к заголовку
    klaviatura = strelki_nedeli(vladelets, ponedelnik, stranitsa, len(chasti))  # Готовлю стрелки под текстом
    otvet = zagolovok + "\n\n" + chasti[stranitsa]  # Соединяю заголовок и выбранную страницу
    if not den:  # Проверяю, открыли ли неделю из меню
        bot.send_message(soobshenie.chat.id, otvet, reply_markup=klaviatura)  # Отправляю новое сообщение
    elif soobshenie.text != otvet or not soobshenie.reply_markup or soobshenie.reply_markup.to_dict() != klaviatura.to_dict():  # Проверяю, изменились ли текст или кнопки
        bot.edit_message_text(otvet, soobshenie.chat.id, soobshenie.message_id, reply_markup=klaviatura)  # Обновляю прежнее сообщение в чате


# Подключаюсь к Telegram и начинаю получать сообщения.
def zapustit_bota():  # Готовлю запуск бота
    svedeniya = bot.get_webhook_info()  # Узнаю, настроена ли пересылка событий на сервер
    if svedeniya.url:  # Проверяю, указан ли адрес сервера
        print("Включён вебхук. Если отключить его, сервер перестанет получать сообщения.")  # Предупреждаю, что сервер перестанет получать сообщения
        vybor = input("Переключить бота на этот компьютер? [да/нет] ")  # Спрашиваю разрешение на переключение
        if vybor.strip().lower() not in ("да", "д", "yes", "y"):  # Проверяю, что ответ не означает согласие
            print("Вебхук сохранён. Локальный запуск отменён.")  # Сообщаю, что настройки остались прежними
            return  # Завершаю запуск
        bot.delete_webhook(drop_pending_updates=False)  # Отключаю вебхук, сохраняя очередь сообщений

    print("Бот запускается. Для остановки нажми Ctrl+C.")  # Печатаю подсказку в терминале
    bot.infinity_polling(allowed_updates=["message", "callback_query"])  # Слушаю новые сообщения и нажатия кнопок


if __name__ == "__main__":  # Проверяю, запустили ли этот файл напрямую
    zapustit_bota()  # Запускаю главную функцию
