"""Работа с журналом. Для примера начни с pary_na_den."""  # Краткое описание файла
import requests  # Подключаю запросы к журналу
import re  # Подключаю поиск по шаблону
from datetime import datetime, timedelta, date, time  # Подключаю работу с датами и временем
from html import unescape  # Помогает заменить HTML-коды обычными символами


ADRES_ZHURNALA = "https://msapi.top-academy.ru/api/v2"  # Указываю общий адрес журнала


# ============================================================
#                   АВТОРИЗАЦИЯ
# ============================================================

# Обмениваю логин и пароль на токен журнала.
def poluchit_token(login, parol):  # Принимаю логин и пароль
    adres = f"{ADRES_ZHURNALA}/auth/login"  # Составляю адрес для входа
    zagolovki = {  # Готовлю служебные данные запроса
        "accept": "application/json, text/plain, */*",  # Указываю, какие ответы могу принять
        "accept-language": "ru_RU, ru",  # Прошу ответ на русском
        "content-type": "application/json",  # Отправляю данные в формате JSON
        "origin": "https://journal.top-academy.ru",  # Указываю сайт журнала
        "referer": "https://journal.top-academy.ru/",  # Указываю страницу журнала
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"  # Передаю описание браузера
    }  # Заканчиваю служебные данные
    dannye_vhoda = {  # Готовлю данные для входа
        "application_key": "6a56a5df2667e65aab73ce76d1dd737f7d1faef9c52e8b8c55ac75f565d8e8a6",  # Указываю ключ приложения журнала
        "id_city": None,  # Не выбираю конкретный город
        "password": parol,  # Передаю пароль
        "username": login  # Передаю логин
    }  # Заканчиваю данные входа
    otvet_zhurnala = requests.post(adres, headers=zagolovki, json=dannye_vhoda, timeout=25)  # Отправляю данные для входа и жду до 25 секунд
    otvet_zhurnala.raise_for_status()  # Проверяю, не вернул ли сервер ошибку

    dannye = otvet_zhurnala.json()  # Перевожу ответ JSON в данные Python
    token_zhurnala = dannye.get("token") or dannye.get("access_token")  # Ищу токен под двумя названиями
    if not token_zhurnala:  # Проверяю, что токен не найден
        raise ValueError("Нет токена журнала")  # Сообщаю программе об ошибке

    return token_zhurnala  # Возвращаю токен журнала


# Сохраняю токен в сеансе, чтобы не вводить пароль при каждом запросе.
def sozdat_seans(token_zhurnala):  # Получаю токен студента
    zagolovki = {  # Готовлю настройки для всех запросов
        "Authorization": f"Bearer {token_zhurnala}",  # Добавляю токен, чтобы журнал узнал студента
        "Content-Type": "application/json",  # Указываю формат данных JSON
        "Accept": "application/json, text/plain, */*",  # Перечисляю допустимые форматы ответа
        "Accept-Language": "ru_RU, ru",  # Прошу ответ на русском
        "user-agent": (  # Начинаю длинное описание браузера
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "  # Первая часть описания браузера
            "(KHTML, like Gecko) Chrome/144.0.0.0 YaBrowser/26.3.0.0 Safari/537.36"  # Вторая часть той же строки
        ),  # Завершаю описание браузера
        "Origin": "https://journal.top-academy.ru",  # Указываю сайт журнала
        "Referer": "https://journal.top-academy.ru/"  # Указываю страницу журнала
    }  # Заканчиваю настройки
    seans = requests.Session()  # Создаю сеанс для повторных запросов
    seans.headers.update(zagolovki)  # Добавляю настройки в сеанс
    return seans  # Возвращаю готовый сеанс


# ============================================================
#                   БАЗОВЫЙ GET
# ============================================================

# Запрашиваю данные у журнала и читаю ответ.
def zapros_v_zhurnal(seans, put, parametry=None, tiho=False):  # Принимаю сеанс, адрес и настройки запроса
    """Все запросы к журналу проходят здесь. Ошибки обрабатывает bot.py."""  # Описание функции чтения данных
    try:  # Пробую запросить данные
        otvet_zhurnala = seans.get(ADRES_ZHURNALA + put, params=parametry, timeout=25)  # Собираю адрес и отправляю запрос
        otvet_zhurnala.raise_for_status()  # Проверяю ответ на ошибки
        return otvet_zhurnala.json()  # Читаю JSON и возвращаю данные
    except (requests.RequestException, ValueError):  # Если запрос или чтение ответа не удалось
        if tiho:  # Проверяю, можно ли пропустить ошибку
            return None  # Возвращаю None, то есть нет результата
        raise  # Передаю ошибку дальше


# Одно поле может называться по-разному. Беру первое подходящее значение.
def vzyat_pole(obekt, *imena, po_umolchaniyu=None):  # Получаю словарь и возможные названия поля
    if not isinstance(obekt, dict):  # Получил что-то кроме словаря?
        return po_umolchaniyu  # Возвращаю запасное значение
    for imya in imena:  # Перебираю названия полей
        znachenie = obekt.get(imya)  # Беру значение по названию
        if znachenie is not None and znachenie != "":  # Пропускаю None и пустую строку
            return znachenie  # Возвращаю первое подходящее значение
    return po_umolchaniyu  # Если ничего нет, беру запасной вариант


# Превращаю данные из журнала в обычный текст.
def v_tekst(znachenie):  # Получаю значение для показа в чате
    chasti = []  # Здесь соберу части текста
    dlya_razbora = [znachenie]  # Начинаю с исходного значения
    while dlya_razbora:  # Пока есть что проверить
        element = dlya_razbora.pop()  # Беру последний элемент
        if isinstance(element, dict):  # Если это словарь
            imya = vzyat_pole(element, "name", "title", "fio", "fio_teach", "full_name",  # Ищу имя или название
                         "teacher_name", "room_name", "auditory_name", "value")  # Проверяю и другие варианты названия
            dlya_razbora.append(imya)  # Добавляю найденное для разбора
        elif isinstance(element, (list, tuple)):  # Если это список или набор значений
            # Беру элементы с конца, поэтому кладу их в обратном порядке.
            dlya_razbora.extend(reversed(element))  # Кладу элементы с конца, чтобы первым взять начало
        elif element is not None:  # Пропускаю пустое значение None
            tekst = unescape(str(element)).replace("\\n", "\n").replace("\\r", "")  # Заменяю специальные символы обычными
            tekst = " ".join(tekst.split())  # Убираю лишние пробелы
            if tekst:  # Если текст остался
                chasti.append(tekst)  # Сохраняю его
    return ", ".join(chasti)  # Соединяю части через запятую


# Нахожу список внутри ответа журнала.
def nayti_spisok(dannye, *klyuchi):  # Получаю ответ журнала и названия полей
    if isinstance(dannye, list):  # Проверяю, пришёл ли готовый список
        return dannye  # Возвращаю его как есть

    imena = list(klyuchi)  # Беру названия полей для поиска
    for imya in ["homework_list", "lesson_list", "lessons", "items", "list", "result", "data"]:  # Перебираю запасные названия
        if imya not in imena:  # Проверяю, нет ли такого названия
            imena.append(imya)  # Добавляю новое название

    # Если внутри ответа есть ещё один словарь, проверяю и его.
    dlya_razbora = [dannye]  # Начинаю с ответа журнала
    while dlya_razbora:  # Пока что-то осталось
        element = dlya_razbora.pop()  # Беру последний элемент
        if isinstance(element, list):  # Если нашёл список
            if element:  # Если он не пуст
                return element  # Возвращаю этот список
            continue  # Пропускаю повтор
        if not isinstance(element, dict):  # Если это не словарь
            continue  # Перехожу к следующему элементу

        vlozhennye_dannye = []  # Собираю вложенные данные
        for imya in imena:  # Проверяю поля по очереди
            znachenie = element.get(imya)  # Беру значение поля
            if isinstance(znachenie, list):  # Проверяю, нашёл ли список
                vlozhennye_dannye.append(znachenie)  # Запоминаю список
                break  # Останавливаю поиск полей
            if isinstance(znachenie, dict):  # Проверяю, есть ли словарь внутри
                vlozhennye_dannye.append(znachenie)  # Запоминаю вложенный словарь
        dlya_razbora.extend(reversed(vlozhennye_dannye))  # Сохраняю порядок при разборе с конца
    return []  # Если ничего нет, возвращаю пустой список


# Оставляю только часы и минуты.
def poluchit_vremya(znachenie):  # Получаю время для показа
    if znachenie is None or znachenie == "":  # Проверяю, пусто ли значение
        return ""  # Возвращаю пустую строку
    if isinstance(znachenie, datetime):  # Проверяю, есть ли готовая дата со временем
        return znachenie.strftime("%H:%M")  # Оставляю часы и минуты
    tekst = str(znachenie).strip()  # Перевожу в текст и убираю крайние пробелы
    if "T" in tekst:  # Ищу разделитель между датой и временем
        tekst = tekst.split("T", 1)[1]  # Беру часть после буквы T
    sovpadenie = re.search(r"(\d{1,2}:\d{2})", tekst)  # Ищу время вроде 9:30 или 14:00
    if sovpadenie:  # Если время найдено
        return sovpadenie.group(1)  # Беру найденное время
    return tekst[:5]  # Иначе беру первые пять знаков


# Оставляю дату без времени.
def poluchit_datu(znachenie):  # Получаю значение с датой
    if isinstance(znachenie, datetime):  # Проверяю, указано ли ещё и время
        return znachenie.date()  # Оставляю только дату
    if isinstance(znachenie, date):  # Проверяю, пришла ли уже дата
        return znachenie  # Возвращаю её без изменений
    if not znachenie:  # Проверяю, отсутствует ли значение
        return None  # Сообщаю, что даты нет
    try:  # Пробую прочитать дату
        return date.fromisoformat(str(znachenie)[:10])  # Читаю первые 10 символов как год, месяц и день
    except (TypeError, ValueError):  # Если дата не подходит
        return None  # Возвращаю None вместо даты


# Беру время начала, чтобы поставить более ранние пары первыми.
def vremya_dlya_sortirovki(para):  # Получаю пару для сортировки
    nachalo = vzyat_pole(para, "started_at", "time_start", "start_time", "begin_time", "start")  # Ищу время начала пары
    if not nachalo:  # Если оно не указано
        return "99:99"  # Ставлю такую пару в конец
    vremya = poluchit_vremya(nachalo)  # Оставляю часы и минуты
    return vremya.zfill(5)  # Дописываю ноль перед однозначным часом


# ============================================================
#                   USER-INFO / ГРУППЫ
# ============================================================

# Получаю профиль студента.
def poluchit_profil(seans):  # Получаю сеанс студента
    return zapros_v_zhurnal(seans, "/settings/user-info")  # Запрашиваю его профиль


# Узнаю номер текущей группы.
def tekushaya_gruppa_id(seans):  # Ищу номер группы студента
    profil = poluchit_profil(seans)  # Получаю профиль студента
    return vzyat_pole(profil, "current_group_id", "group_id", "id_group")  # Ищу номер его группы


# Привожу группы из разных ответов к одному виду.
def dannye_grupp(elementy):  # Привожу данные групп к одному виду
    rezultat = []  # Создаю список для найденных групп
    for gruppa in elementy:  # Беру группы по одной
        id_gruppy = vzyat_pole(gruppa, "id", "group_id", "spec_id")  # Ищу номер группы
        if id_gruppy is None:  # Если номера нет
            continue  # Пропускаю эту группу
        imya = vzyat_pole(gruppa, "name", "group_name", "spec_name", "title", po_umolchaniyu="")  # Ищу название группы
        rezultat.append({  # Добавляю данные одной группы
            "id": id_gruppy,  # Записываю номер
            "name": imya,  # Записываю название
            "is_primary": bool(gruppa.get("is_primary")),  # Отмечаю основную группу
            "raw": gruppa,  # Оставляю исходные данные
        })  # Заканчиваю запись группы
    return rezultat  # Возвращаю собранные группы


# Ищу группы в профиле. Если их там нет, запрашиваю отдельно.
def poluchit_gruppy(seans):  # Узнаю группы студента
    profil = poluchit_profil(seans) or {}  # Получаю профиль или пустой словарь
    gruppy = dannye_grupp(profil.get("groups") or [])  # Беру группы из профиля
    if gruppy:  # Если они есть
        return gruppy  # Сразу отдаю их

    # Если в профиле пусто, проверяю ещё один адрес журнала.
    dannye = zapros_v_zhurnal(seans, "/group-specs", {"include_planned": 1}, tiho=True)  # Запрашиваю группы отдельно
    elementy = nayti_spisok(dannye, "groups", "specs", "data", "items", "result", "list")  # Ищу список в ответе
    return dannye_grupp(elementy)  # Возвращаю группы в едином виде


# Проверяю, что именно журнал прислал про группы.
def proverit_gruppy(seans):  # Проверяю данные о группах
    profil = poluchit_profil(seans)  # Читаю профиль
    if not isinstance(profil, dict):  # Проверяю тип ответа
        profil = {}  # Вместо неверного ответа беру пустой словарь
    dannye_o_gruppah = zapros_v_zhurnal(seans, "/group-specs", {"include_planned": 1}, tiho=True)  # Отдельно запрашиваю группы
    tip = None  # Тип ответа пока неизвестен
    if dannye_o_gruppah is not None:  # Если пришёл ответ
        tip = type(dannye_o_gruppah).__name__  # Узнаю его тип
    return {  # Собираю сведения для проверки
        "user_info_keys": sorted(profil.keys()),  # Перечисляю поля профиля
        "has_groups_key": "groups" in profil,  # Проверяю, есть ли поле групп
        "groups_from_user_info": profil.get("groups"),  # Беру группы из профиля
        "current_group_id": profil.get("current_group_id"),  # Беру номер текущей группы
        "group_name": profil.get("group_name"),  # Беру название группы
        "group_specs_type": tip,  # Указываю тип ответа о группах
        "group_specs": dannye_o_gruppah,  # Добавляю сам ответ о группах
    }  # Заканчиваю словарь


# ============================================================
#                   РАСПИСАНИЕ
# ============================================================


# Достаю из ответа список пар.
def spisok_par(dannye):  # Получаю ответ с расписанием
    return nayti_spisok(  # Запускаю поиск списка
        dannye,  # Передаю весь ответ
        "lessons", "lesson_list", "schedule", "data", "items", "days", "result",  # Указываю возможные названия списка пар
        "days_lessons", "lessons_list"  # Добавляю ещё два варианта
    )  # Возвращаю результат поиска


# Собираю описание одной пары с предметом, временем, преподавателем и кабинетом.
def opisanie_pary(para, nomer=None):  # Принимаю пару и её запасной номер
    """Единый аккуратный блок занятия для Telegram."""  # Описание оформления пары
    predmet = v_tekst(vzyat_pole(  # Ищу название предмета
        para, "spec_name", "subject_name", "name_spec", "subject", "name",  # Проверяю разные названия поля
        "discipline_name", "lesson_name", po_umolchaniyu="Предмет не указан"  # Добавляю запасную подпись
    )) or "Предмет не указан"  # Если текст пустой, пишу «Предмет не указан»
    vremya_nachala = poluchit_vremya(vzyat_pole(  # Ищу время начала
        para, "started_at", "time_start", "start_time", "begin_time", "start", po_umolchaniyu=""  # Проверяю поля начала пары
    ))  # Сохраняю время начала
    vremya_kontsa = poluchit_vremya(vzyat_pole(  # Ищу время окончания
        para, "finished_at", "time_end", "end_time", "finish_time", "end", po_umolchaniyu=""  # Проверяю поля конца пары
    ))  # Сохраняю время окончания
    stroka_vremeni = f"{vremya_nachala or '??:??'}–{vremya_kontsa or '??:??'}"  # Соединяю начало и конец. Пропуски отмечаю вопросами

    prepodavatel = v_tekst(vzyat_pole(  # Ищу имя преподавателя
        para, "fio_teach", "teacher_name", "teacher_fio", "prepod", "teacher", "teachers", po_umolchaniyu=""  # Проверяю возможные поля преподавателя
    ))  # Сохраняю имя в виде текста
    kabinet = v_tekst(vzyat_pole(  # Ищу кабинет
        para, "auditory_name", "room_name", "auditory", "room", "cabinet",  # Проверяю разные названия кабинета
        "classroom", "auditory_number", po_umolchaniyu=""  # Пробую ещё два варианта
    ))  # Сохраняю кабинет в виде текста
    nomer_pary = vzyat_pole(para, "lesson", "lesson_number", "number", "num", po_umolchaniyu=nomer)  # Беру номер пары из журнала или запасной номер
    zagolovok = ""  # Сначала номер не пишу
    if nomer_pary not in (None, ""):  # Если у пары есть номер
        zagolovok = f"{nomer_pary}. "  # Ставлю номер и точку перед названием

    return "\n".join([  # Собираю описание из нескольких строк
        f"{zagolovok}📘 {predmet}",  # Первая строка с номером и предметом
        f"   🕒 {stroka_vremeni}",  # Вторая строка со временем
        f"   👨‍🏫 {prepodavatel or 'Преподаватель не указан'}",  # Третья строка с преподавателем
        f"   🚪 {kabinet or 'Кабинет не указан'}",  # Четвёртая строка с кабинетом
    ])  # Соединяю строки и возвращаю текст


# Передаю журналу одну дату и возвращаю пары по порядку.
def pary_na_den(seans, den):  # Принимаю сеанс и дату
    parametry = {"date_filter": den.isoformat()}  # Передаю дату в формате год-месяц-день
    dannye = zapros_v_zhurnal(seans, "/schedule/operations/get-by-date", parametry)  # Запрашиваю расписание за этот день
    pary = []  # Создаю пустой список пар
    for para in spisok_par(dannye):  # Перебираю полученные пары
        znachenie = vzyat_pole(para, "date", "date_lesson", "day", "lesson_date")  # Ищу дату у этой пары
        data_pary = poluchit_datu(znachenie)  # Получаю дату пары
        # В ответе за один день журнал может не повторять дату для каждой пары.
        if data_pary is None or data_pary == den:  # Беру пары за нужный день и пары без даты
            pary.append(para)  # Добавляю пару в список
    return sorted(pary, key=vremya_dlya_sortirovki)  # Возвращаю пары по времени начала


# Иду по дням, пока не найду ближайшую пару или не закончу поиск.
def nayti_blizhayshuyu_paru(seans):  # Ищу ближайшую пару
    seychas = datetime.now()  # Запоминаю текущие дату и время
    for sdvig in range(15):  # Проверяю сегодня и ещё 14 дней
        den = seychas.date() + timedelta(days=sdvig)  # Вычисляю очередную дату
        for para in pary_na_den(seans, den):  # Перебираю пары этого дня
            try:  # Пробую прочитать время
                vremya = datetime.strptime(vremya_dlya_sortirovki(para), "%H:%M").time()  # Получаю часы и минуты начала
            except ValueError:  # Если время неверное
                continue  # Перехожу к следующей паре
            nachalo = datetime.combine(den, vremya)  # Объединяю дату и время начала
            if nachalo >= seychas:  # Проверяю, что начало пары ещё не прошло
                return nachalo, para  # Возвращаю начало и данные первой подходящей пары
    return None  # Если не нашёл, возвращаю None


# Домашние задания

# Запрашиваю количество заданий по статусам.
def kolichestvo_domashki(seans, id_gruppy):  # Принимаю сеанс и номер группы
    return zapros_v_zhurnal(seans, "/count/homework", {"group_id": id_gruppy})  # Запрашиваю количество заданий группы


# Загружаю задания по страницам и пропускаю повторные номера.
def vsya_domashka(seans, id_gruppy):  # Готовлю список домашних заданий
    zadaniya = []  # Создаю пустой список заданий
    uzhe_byli = set()  # Здесь запомню уже встреченные номера
    for stranitsa in range(1, 21):  # Запрашиваю страницы с 1 по 20
        parametry = {"page": stranitsa, "group_id": id_gruppy}  # Указываю страницу и группу
        try:  # Пробую загрузить страницу
            dannye = zapros_v_zhurnal(seans, "/homework/operations/list", parametry)  # Получаю задания из журнала
        except requests.HTTPError as error:  # Если сервер вернул ошибку
            if stranitsa > 1 and error.response.status_code == 404:  # Проверяю, пришла ли ошибка 404 после первой страницы
                break  # Считаю, что страницы закончились
            raise  # Другие ошибки передаю дальше
        elementy = nayti_spisok(dannye, "homework_list", "homework", "items", "data", "tasks", "result", "list")  # Достаю список заданий из ответа
        bylo = len(zadaniya)  # Запоминаю, сколько заданий уже есть
        for zadanie in elementy:  # Беру следующее задание
            klyuch = zadanie.get("id")  # Ищу его номер
            if klyuch is not None and klyuch in uzhe_byli:  # Уже встречал этот номер?
                continue  # Пропускаю повторное задание
            uzhe_byli.add(klyuch)  # Запоминаю номер
            zadaniya.append(zadanie)  # Добавляю задание в список
        if len(zadaniya) == bylo:  # Проверяю, осталось ли количество прежним
            break  # Если новых заданий нет, прекращаю поиск
    return zadaniya  # Возвращаю весь собранный список


# Превращаю срок сдачи в дату со временем.
def razobrat_srok(znachenie):  # Получаю срок сдачи
    """ДЗ обычно содержит только дату; в таком случае дедлайн — конец этого дня."""  # Пояснение про срок без времени
    if isinstance(znachenie, datetime):  # Проверяю, есть ли готовая дата со временем
        razobrannoe_znachenie = znachenie  # Беру готовое значение
    elif isinstance(znachenie, date):  # Если есть только дата
        razobrannoe_znachenie = datetime.combine(znachenie, time(23, 59, 59))  # Ставлю время 23:59:59
    elif znachenie:  # Если есть другие данные
        ishodnye_dannye = str(znachenie).strip()  # Делаю строку без крайних пробелов
        try:  # Пробую прочитать дату и время
            razobrannoe_znachenie = datetime.fromisoformat(ishodnye_dannye.replace("Z", "+00:00"))  # Заменяю Z на +00:00 и читаю срок
        except ValueError:  # Если всю строку прочитать не получилось
            data_iz_teksta = poluchit_datu(ishodnye_dannye)  # Пробую взять только дату
            if not data_iz_teksta:  # Дату тоже не нашёл?
                return None  # Возвращаю None
            razobrannoe_znachenie = datetime.combine(data_iz_teksta, time(23, 59, 59))  # Ставлю срок на конец найденного дня
    else:  # Если значение было пустым
        return None  # Сообщаю, что срока нет

    # Приводим timezone-aware значения к локальному времени процесса.
    if razobrannoe_znachenie.tzinfo is not None:  # Проверяю, указан ли часовой пояс
        razobrannoe_znachenie = razobrannoe_znachenie.astimezone().replace(tzinfo=None)  # Перевожу в местное время и убираю отметку пояса
    elif razobrannoe_znachenie.hour == 0 and razobrannoe_znachenie.minute == 0 and razobrannoe_znachenie.second == 0:  # Проверяю, стоит ли полночь без часового пояса
        # Дата ISO без времени тоже означает последний момент указанного дня.
        razobrannoe_znachenie = razobrannoe_znachenie.replace(hour=23, minute=59, second=59)  # Переношу срок на конец дня
    return razobrannoe_znachenie  # Возвращаю готовый срок


# Беру срок сдачи, чтобы показать ближайшие задания первыми.
def srok_zadaniya(element):  # Выбираю время для сортировки
    srok, domashka, chasy = element  # Разбираю запись задания
    return srok  # Возвращаю только срок сдачи


# Отбираю задания по сроку. Для кнопки «Домашки < 24ч» бот передаёт 24 часа.
def domashka_po_sroku(seans, id_gruppy, za_chasov=72):  # Получаю группу и число часов. По умолчанию 72
    """Возвращает активные задания, срок которых наступит в заданное число часов."""  # Описание поиска срочных заданий
    seychas = datetime.now()  # Запоминаю текущее время
    srochnye = []  # Создаю список срочных заданий
    elementy = vsya_domashka(seans, id_gruppy)  # Получаю задания всей группы

    for domashka in elementy:  # Беру по одному заданию
        sostoyanie = domashka.get("status", domashka.get("common_status"))  # Ищу статус в одном из двух полей
        try:  # Пробую прочитать номер статуса
            sostoyanie = int(sostoyanie)  # Превращаю статус в число
        except (TypeError, ValueError):  # Если число получить не удалось
            sostoyanie = None  # Считаю статус неизвестным
        if sostoyanie in (0, 1, 5):  # Это просроченное, проверенное или удалённое задание?
            continue  # Пропускаю такое задание

        srok = razobrat_srok(  # Начинаю разбирать срок сдачи
            domashka.get("completion_time") or domashka.get("overdue_time")  # Беру основной срок или запасной
        )  # Запоминаю полученный срок
        if not srok:  # Срок неизвестен?
            continue  # Пропускаю задание без срока
        ostalos_chasov = (srok - seychas).total_seconds() / 3600  # Вычитаю текущее время и перевожу секунды в часы
        if 0 <= ostalos_chasov <= za_chasov:  # Проверяю, попадает ли срок в нужные часы
            srochnye.append((srok, domashka, ostalos_chasov))  # Сохраняю срок, задание и оставшиеся часы

    srochnye.sort(key=srok_zadaniya)  # Ставлю ближайшие сроки первыми
    return srochnye  # Возвращаю срочные задания


# Собираю из профиля только те строки, для которых есть данные.
def tekst_profilya(dannye_studenta):  # Получаю данные профиля
    """Показывает только нужные поля профиля, не печатает весь JSON API."""  # Пояснение о выборе полей
    if not isinstance(dannye_studenta, dict):  # Данные пришли в другом формате?
        return "👤 Профиль\nНе удалось получить данные профиля. Попробуй ещё раз позже."  # Сообщаю, что профиль прочитать не удалось

    tekushaya_gruppa = dannye_studenta.get("current_group") or {}  # Беру данные текущей группы
    if not isinstance(tekushaya_gruppa, dict):  # Данные группы пришли в другом формате?
        tekushaya_gruppa = {}  # Заменяю неподходящие данные пустым словарём

    fio = v_tekst(vzyat_pole(  # Ищу имя студента
        tekushaya_gruppa, "full_name", "fio", "student_name", po_umolchaniyu=""  # Сначала смотрю в данных группы
    ) or vzyat_pole(dannye_studenta, "full_name", "fio", "student_name", "name", po_umolchaniyu=""))  # Затем проверяю сам профиль
    nazvanie_gruppy = v_tekst(vzyat_pole(  # Ищу название группы
        tekushaya_gruppa, "name", "group_name", "title", po_umolchaniyu=""  # Проверяю названия в группе
    ) or vzyat_pole(dannye_studenta, "group_name", "current_group_name", po_umolchaniyu=""))  # Если пусто, ищу в профиле
    nazvanie_potoka = v_tekst(vzyat_pole(  # Ищу название потока
        tekushaya_gruppa, "stream_name", "stream", po_umolchaniyu=""  # Смотрю в данных группы
    ) or vzyat_pole(dannye_studenta, "stream_name", "stream", po_umolchaniyu=""))  # Если пусто, смотрю в профиле
    uroven = v_tekst(vzyat_pole(tekushaya_gruppa, "level", "level_name", po_umolchaniyu=""))  # Ищу уровень обучения

    stroki = ["👤 МОЙ ПРОФИЛЬ"]  # Пишу заголовок профиля
    if fio:  # Есть имя?
        stroki.append(f"Имя: {fio}")  # Дописываю имя
    if nazvanie_gruppy:  # Известна группа?
        stroki.append(f"Группа: {nazvanie_gruppy}")  # Дописываю группу
    if nazvanie_potoka:  # Известен поток?
        stroki.append(f"Поток: {nazvanie_potoka}")  # Дописываю поток
    if uroven:  # Указан уровень?
        stroki.append(f"Уровень: {uroven}")  # Дописываю уровень
    if len(stroki) == 1:  # Остался только заголовок?
        stroki.append("Основная информация профиля пока недоступна.")  # Сообщаю, что данных нет
    return "\n".join(stroki)  # Соединяю строки профиля


# ============================================================
#                   ПОСЕЩАЕМОСТЬ / НАГРУЗКА
# ============================================================

# Получаю отметки о посещении пар.
def poluchit_posesheniya(seans):  # Получаю сеанс студента
    return zapros_v_zhurnal(seans, "/progress/operations/student-visits") or []  # Запрашиваю посещения или беру пустой список


# Считаю все пары и посещённые пары отдельно по каждому предмету.
def nagruzka_po_predmetam(dannye_zhurnala):  # Получаю список занятий
    predmety = {}  # Готовлю словарь для подсчёта
    for para in dannye_zhurnala:  # Проверяю каждую пару
        imya = para.get("spec_name") or "—"  # Беру название или ставлю прочерк
        if imya not in predmety:  # Если предмет встретился впервые
            predmety[imya] = {"total": 0, "visited": 0}  # Начинаю оба счётчика с нуля
        predmety[imya]["total"] += 1  # Добавляю одну пару к общему числу
        if para.get("status_was"):  # Если студент был на паре
            predmety[imya]["visited"] += 1  # Добавляю одно посещение
    return predmety  # Возвращаю подсчёты по предметам


# Ищу предмет по названию и считаю процент посещений.
def poseshaemost_po_predmetu(dannye_zhurnala, nazvanie_predmeta):  # Получаю занятия и название для поиска
    vsego = 0  # Пока всего ноль пар
    posetil = 0  # Пока посещено ноль пар
    poisk = nazvanie_predmeta.lower()  # Перевожу запрос в маленькие буквы
    for para in dannye_zhurnala:  # Перебираю пары
        imya = para.get("spec_name") or ""  # Беру название предмета
        if poisk in imya.lower():  # Ищу совпадение без учёта регистра
            vsego += 1  # Прибавляю одну пару
            if para.get("status_was"):  # Если студент присутствовал
                posetil += 1  # Прибавляю одно посещение

    if vsego == 0:  # Если предмет не встретился
        return None  # Возвращаю None

    protsent = round(posetil / vsego * 100, 1)  # Вычисляю процент и округляю до десятых
    return {  # Собираю результат в словарь
        "subject": nazvanie_predmeta,  # Записываю название
        "total": vsego,  # Возвращаю число пар
        "visited": posetil,  # Число посещений
        "percent": protsent,  # И процент посещаемости
    }  # Возвращаю готовые данные
