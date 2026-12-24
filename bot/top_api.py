"""Работа с журналом. Для примера начни с pary_na_den."""
import requests
import re
from datetime import datetime, timedelta, date, time
from html import unescape


ADRES_ZHURNALA = "https://msapi.top-academy.ru/api/v2"


# Вход в журнал. Для следующих запросов нужен только токен.
def poluchit_token(login, parol):
    adres = f"{ADRES_ZHURNALA}/auth/login"
    zagolovki = {
        "accept": "application/json, text/plain, */*",
        "accept-language": "ru_RU, ru",
        "content-type": "application/json",
        "origin": "https://journal.top-academy.ru",
        "referer": "https://journal.top-academy.ru/",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    dannye_vhoda = {
        "application_key": "6a56a5df2667e65aab73ce76d1dd737f7d1faef9c52e8b8c55ac75f565d8e8a6",
        "id_city": None,
        "password": parol,
        "username": login
    }
    otvet_zhurnala = requests.post(adres, headers=zagolovki, json=dannye_vhoda, timeout=25)
    otvet_zhurnala.raise_for_status()

    dannye = otvet_zhurnala.json()
    token_zhurnala = dannye.get("token") or dannye.get("access_token")
    if not token_zhurnala:
        raise ValueError("Нет токена журнала")

    return token_zhurnala


def sozdat_seans(token_zhurnala):
    zagolovki = {
        "Authorization": f"Bearer {token_zhurnala}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "ru_RU, ru",
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/144.0.0.0 YaBrowser/26.3.0.0 Safari/537.36"
        ),
        "Origin": "https://journal.top-academy.ru",
        "Referer": "https://journal.top-academy.ru/"
    }
    seans = requests.Session()
    seans.headers.update(zagolovki)
    return seans


def zapros_v_zhurnal(seans, put, parametry=None, tiho=False):
    """Все запросы к журналу проходят здесь. Ошибки обрабатывает bot.py."""
    try:
        otvet_zhurnala = seans.get(ADRES_ZHURNALA + put, params=parametry, timeout=25)
        otvet_zhurnala.raise_for_status()
        return otvet_zhurnala.json()
    except (requests.RequestException, ValueError):
        if tiho:
            return None
        raise


# Одно и то же поле в ответах журнала может называться по-разному.
def vzyat_pole(obekt, *imena, po_umolchaniyu=None):
    if not isinstance(obekt, dict):
        return po_umolchaniyu
    for imya in imena:
        znachenie = obekt.get(imya)
        if znachenie is not None and znachenie != "":
            return znachenie
    return po_umolchaniyu


def v_tekst(znachenie):
    chasti = []
    dlya_razbora = [znachenie]
    while dlya_razbora:
        element = dlya_razbora.pop()
        if isinstance(element, dict):
            imya = vzyat_pole(element, "name", "title", "fio", "fio_teach", "full_name",
                         "teacher_name", "room_name", "auditory_name", "value")
            dlya_razbora.append(imya)
        elif isinstance(element, (list, tuple)):
            dlya_razbora.extend(reversed(element))
        elif element is not None:
            tekst = unescape(str(element)).replace("\\n", "\n").replace("\\r", "")
            tekst = " ".join(tekst.split())
            if tekst:
                chasti.append(tekst)
    return ", ".join(chasti)


def nayti_spisok(dannye, *klyuchi):
    if isinstance(dannye, list):
        return dannye

    imena = list(klyuchi)
    for imya in ["homework_list", "lesson_list", "lessons", "items", "list", "result", "data"]:
        if imya not in imena:
            imena.append(imya)

    dlya_razbora = [dannye]
    while dlya_razbora:
        element = dlya_razbora.pop()
        if isinstance(element, list):
            if element:
                return element
            continue
        if not isinstance(element, dict):
            continue

        vlozhennye_dannye = []
        for imya in imena:
            znachenie = element.get(imya)
            if isinstance(znachenie, list):
                vlozhennye_dannye.append(znachenie)
                break
            if isinstance(znachenie, dict):
                vlozhennye_dannye.append(znachenie)
        dlya_razbora.extend(reversed(vlozhennye_dannye))
    return []


def poluchit_vremya(znachenie):
    if znachenie is None or znachenie == "":
        return ""
    if isinstance(znachenie, datetime):
        return znachenie.strftime("%H:%M")
    tekst = str(znachenie).strip()
    if "T" in tekst:
        tekst = tekst.split("T", 1)[1]
    sovpadenie = re.search(r"(\d{1,2}:\d{2})", tekst)
    if sovpadenie:
        return sovpadenie.group(1)
    return tekst[:5]


def poluchit_datu(znachenie):
    if isinstance(znachenie, datetime):
        return znachenie.date()
    if isinstance(znachenie, date):
        return znachenie
    if not znachenie:
        return None
    try:
        return date.fromisoformat(str(znachenie)[:10])
    except (TypeError, ValueError):
        return None


def vremya_dlya_sortirovki(para):
    nachalo = vzyat_pole(para, "started_at", "time_start", "start_time", "begin_time", "start")
    if not nachalo:
        return "99:99"
    vremya = poluchit_vremya(nachalo)
    return vremya.zfill(5)


# Профиль и группы
def poluchit_profil(seans):
    return zapros_v_zhurnal(seans, "/settings/user-info")


def tekushaya_gruppa_id(seans):
    profil = poluchit_profil(seans)
    return vzyat_pole(profil, "current_group_id", "group_id", "id_group")


def dannye_grupp(elementy):
    rezultat = []
    for gruppa in elementy:
        id_gruppy = vzyat_pole(gruppa, "id", "group_id", "spec_id")
        if id_gruppy is None:
            continue
        imya = vzyat_pole(gruppa, "name", "group_name", "spec_name", "title", po_umolchaniyu="")
        rezultat.append({
            "id": id_gruppy,
            "name": imya,
            "is_primary": bool(gruppa.get("is_primary")),
            "raw": gruppa,
        })
    return rezultat


def poluchit_gruppy(seans):
    profil = poluchit_profil(seans) or {}
    gruppy = dannye_grupp(profil.get("groups") or [])
    if gruppy:
        return gruppy

    dannye = zapros_v_zhurnal(seans, "/group-specs", {"include_planned": 1}, tiho=True)
    elementy = nayti_spisok(dannye, "groups", "specs", "data", "items", "result", "list")
    return dannye_grupp(elementy)


def proverit_gruppy(seans):
    profil = poluchit_profil(seans)
    if not isinstance(profil, dict):
        profil = {}
    dannye_o_gruppah = zapros_v_zhurnal(seans, "/group-specs", {"include_planned": 1}, tiho=True)
    tip = None
    if dannye_o_gruppah is not None:
        tip = type(dannye_o_gruppah).__name__
    return {
        "user_info_keys": sorted(profil.keys()),
        "has_groups_key": "groups" in profil,
        "groups_from_user_info": profil.get("groups"),
        "current_group_id": profil.get("current_group_id"),
        "group_name": profil.get("group_name"),
        "group_specs_type": tip,
        "group_specs": dannye_o_gruppah,
    }


# Расписание
def spisok_par(dannye):
    return nayti_spisok(
        dannye,
        "lessons", "lesson_list", "schedule", "data", "items", "days", "result",
        "days_lessons", "lessons_list"
    )


def opisanie_pary(para, nomer=None):
    """Единый аккуратный блок занятия для Telegram."""
    predmet = v_tekst(vzyat_pole(
        para, "spec_name", "subject_name", "name_spec", "subject", "name",
        "discipline_name", "lesson_name", po_umolchaniyu="Предмет не указан"
    )) or "Предмет не указан"
    vremya_nachala = poluchit_vremya(vzyat_pole(
        para, "started_at", "time_start", "start_time", "begin_time", "start", po_umolchaniyu=""
    ))
    vremya_kontsa = poluchit_vremya(vzyat_pole(
        para, "finished_at", "time_end", "end_time", "finish_time", "end", po_umolchaniyu=""
    ))
    stroka_vremeni = f"{vremya_nachala or '??:??'}–{vremya_kontsa or '??:??'}"

    prepodavatel = v_tekst(vzyat_pole(
        para, "fio_teach", "teacher_name", "teacher_fio", "prepod", "teacher", "teachers", po_umolchaniyu=""
    ))
    kabinet = v_tekst(vzyat_pole(
        para, "auditory_name", "room_name", "auditory", "room", "cabinet",
        "classroom", "auditory_number", po_umolchaniyu=""
    ))
    nomer_pary = vzyat_pole(para, "lesson", "lesson_number", "number", "num", po_umolchaniyu=nomer)
    zagolovok = ""
    if nomer_pary not in (None, ""):
        zagolovok = f"{nomer_pary}. "

    return "\n".join([
        f"{zagolovok}📘 {predmet}",
        f"   🕒 {stroka_vremeni}",
        f"   👨‍🏫 {prepodavatel or 'Преподаватель не указан'}",
        f"   🚪 {kabinet or 'Кабинет не указан'}",
    ])


def pary_na_den(seans, den):
    parametry = {"date_filter": den.isoformat()}
    dannye = zapros_v_zhurnal(seans, "/schedule/operations/get-by-date", parametry)
    pary = []
    for para in spisok_par(dannye):
        znachenie = vzyat_pole(para, "date", "date_lesson", "day", "lesson_date")
        data_pary = poluchit_datu(znachenie)
        # Если дата пары не указана, считаем, что она относится к запрошенному дню.
        if data_pary is None or data_pary == den:
            pary.append(para)
    return sorted(pary, key=vremya_dlya_sortirovki)


def nayti_blizhayshuyu_paru(seans):
    seychas = datetime.now()
    for sdvig in range(15):
        den = seychas.date() + timedelta(days=sdvig)
        for para in pary_na_den(seans, den):
            try:
                vremya = datetime.strptime(vremya_dlya_sortirovki(para), "%H:%M").time()
            except ValueError:
                continue
            nachalo = datetime.combine(den, vremya)
            if nachalo >= seychas:
                return nachalo, para
    return None


def kolichestvo_domashki(seans, id_gruppy):
    return zapros_v_zhurnal(seans, "/count/homework", {"group_id": id_gruppy})


# Домашние задания загружаются по страницам. Повторы пропускаем.
def vsya_domashka(seans, id_gruppy):
    zadaniya = []
    uzhe_byli = set()
    for stranitsa in range(1, 21):
        parametry = {"page": stranitsa, "group_id": id_gruppy}
        try:
            dannye = zapros_v_zhurnal(seans, "/homework/operations/list", parametry)
        except requests.HTTPError as error:
            if stranitsa > 1 and error.response.status_code == 404:
                break
            raise
        elementy = nayti_spisok(dannye, "homework_list", "homework", "items", "data", "tasks", "result", "list")
        bylo = len(zadaniya)
        for zadanie in elementy:
            klyuch = zadanie.get("id")
            if klyuch is not None and klyuch in uzhe_byli:
                continue
            uzhe_byli.add(klyuch)
            zadaniya.append(zadanie)
        if len(zadaniya) == bylo:
            break
    return zadaniya


def razobrat_srok(znachenie):
    """ДЗ обычно содержит только дату; в таком случае дедлайн — конец этого дня."""
    if isinstance(znachenie, datetime):
        razobrannoe_znachenie = znachenie
    elif isinstance(znachenie, date):
        razobrannoe_znachenie = datetime.combine(znachenie, time(23, 59, 59))
    elif znachenie:
        ishodnye_dannye = str(znachenie).strip()
        try:
            razobrannoe_znachenie = datetime.fromisoformat(ishodnye_dannye.replace("Z", "+00:00"))
        except ValueError:
            data_iz_teksta = poluchit_datu(ishodnye_dannye)
            if not data_iz_teksta:
                return None
            razobrannoe_znachenie = datetime.combine(data_iz_teksta, time(23, 59, 59))
    else:
        return None

    if razobrannoe_znachenie.tzinfo is not None:
        razobrannoe_znachenie = razobrannoe_znachenie.astimezone().replace(tzinfo=None)
    elif razobrannoe_znachenie.hour == 0 and razobrannoe_znachenie.minute == 0 and razobrannoe_znachenie.second == 0:
        razobrannoe_znachenie = razobrannoe_znachenie.replace(hour=23, minute=59, second=59)
    return razobrannoe_znachenie


def srok_zadaniya(element):
    srok, domashka, chasy = element
    return srok


# Для кнопки «Домашки < 24ч» бот передаёт 24 вместо 72.
def domashka_po_sroku(seans, id_gruppy, za_chasov=72):
    """Возвращает активные задания, срок которых наступит в заданное число часов."""
    seychas = datetime.now()
    srochnye = []
    elementy = vsya_domashka(seans, id_gruppy)

    for domashka in elementy:
        sostoyanie = domashka.get("status", domashka.get("common_status"))
        try:
            sostoyanie = int(sostoyanie)
        except (TypeError, ValueError):
            sostoyanie = None
        if sostoyanie in (0, 1, 5):
            continue

        srok = razobrat_srok(
            domashka.get("completion_time") or domashka.get("overdue_time")
        )
        if not srok:
            continue
        ostalos_chasov = (srok - seychas).total_seconds() / 3600
        if 0 <= ostalos_chasov <= za_chasov:
            srochnye.append((srok, domashka, ostalos_chasov))

    srochnye.sort(key=srok_zadaniya)
    return srochnye


def tekst_profilya(dannye_studenta):
    """Показывает только нужные поля профиля, не печатает весь JSON API."""
    if not isinstance(dannye_studenta, dict):
        return "👤 Профиль\nНе удалось получить данные профиля. Попробуй ещё раз позже."

    tekushaya_gruppa = dannye_studenta.get("current_group") or {}
    if not isinstance(tekushaya_gruppa, dict):
        tekushaya_gruppa = {}

    fio = v_tekst(vzyat_pole(
        tekushaya_gruppa, "full_name", "fio", "student_name", po_umolchaniyu=""
    ) or vzyat_pole(dannye_studenta, "full_name", "fio", "student_name", "name", po_umolchaniyu=""))
    nazvanie_gruppy = v_tekst(vzyat_pole(
        tekushaya_gruppa, "name", "group_name", "title", po_umolchaniyu=""
    ) or vzyat_pole(dannye_studenta, "group_name", "current_group_name", po_umolchaniyu=""))
    nazvanie_potoka = v_tekst(vzyat_pole(
        tekushaya_gruppa, "stream_name", "stream", po_umolchaniyu=""
    ) or vzyat_pole(dannye_studenta, "stream_name", "stream", po_umolchaniyu=""))
    uroven = v_tekst(vzyat_pole(tekushaya_gruppa, "level", "level_name", po_umolchaniyu=""))

    stroki = ["👤 МОЙ ПРОФИЛЬ"]
    if fio:
        stroki.append(f"Имя: {fio}")
    if nazvanie_gruppy:
        stroki.append(f"Группа: {nazvanie_gruppy}")
    if nazvanie_potoka:
        stroki.append(f"Поток: {nazvanie_potoka}")
    if uroven:
        stroki.append(f"Уровень: {uroven}")
    if len(stroki) == 1:
        stroki.append("Основная информация профиля пока недоступна.")
    return "\n".join(stroki)


# Посещаемость и нагрузка
def poluchit_posesheniya(seans):
    return zapros_v_zhurnal(seans, "/progress/operations/student-visits") or []


def nagruzka_po_predmetam(dannye_zhurnala):
    predmety = {}
    for para in dannye_zhurnala:
        imya = para.get("spec_name") or "—"
        if imya not in predmety:
            predmety[imya] = {"total": 0, "visited": 0}
        predmety[imya]["total"] += 1
        if para.get("status_was"):
            predmety[imya]["visited"] += 1
    return predmety


def poseshaemost_po_predmetu(dannye_zhurnala, nazvanie_predmeta):
    vsego = 0
    posetil = 0
    poisk = nazvanie_predmeta.lower()
    for para in dannye_zhurnala:
        imya = para.get("spec_name") or ""
        if poisk in imya.lower():
            vsego += 1
            if para.get("status_was"):
                posetil += 1

    if vsego == 0:
        return None

    protsent = round(posetil / vsego * 100, 1)
    return {
        "subject": nazvanie_predmeta,
        "total": vsego,
        "visited": posetil,
        "percent": protsent,
    }
