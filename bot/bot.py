"""Запуск, вход и выбор команды. Начни чтение с функции obrabotat_soobshenie."""
import telebot
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from telebot.apihelper import ApiTelegramException
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup
from telebot.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove


from dotenv import load_dotenv
from requests import RequestException

import top_api as api

load_dotenv(Path(__file__).with_name(".env"), interpolate=False)
TOKEN_BOTA = os.getenv("BOT_TOKEN", "").strip()
if not TOKEN_BOTA:
    raise SystemExit("Укажи BOT_TOKEN в bot/.env")
bot = telebot.TeleBot(TOKEN_BOTA)

# По ID пользователя бот находит его данные для входа и сеанс журнала.
loginy = {}
polzovateli = {}

# Кнопки меню и команды вызывают одни и те же действия.
knopki = {
    "📅 На сегодня": "/today", "📅 На завтра": "/tomorrow",
    "🗓 На неделю": "/week", "🔔 Ближайшая пара": "/next",
    "📊 Нагрузка": "/load", "⏰ Домашки < 24ч": "/hw",
    "📚 Кол-во домашек": "/count", "📖 Все домашки": "/hw_all",
    "📋 Мои группы": "/groups", "👤 Мой профиль": "/whoami",
    "🚪 Выйти": "/logout",
}


def sozdat_klaviaturu(nadpisi):
    menyu = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    klyuchi = []
    for imya in nadpisi:
        klyuchi.append(KeyboardButton(imya))
    menyu.add(*klyuchi)
    return menyu


menyu = sozdat_klaviaturu(knopki)
otmena = sozdat_klaviaturu(["❌ Отмена"])
skryt_menu = ReplyKeyboardRemove()


def voiti(imya, parol):
    token_zhurnala = api.poluchit_token(imya, parol)
    seans = api.sozdat_seans(token_zhurnala)
    gruppa = api.tekushaya_gruppa_id(seans)
    gruppy = api.poluchit_gruppy(seans)
    return {"session": seans, "group_id": gruppa, "groups": gruppy}


def vvod_dannyh(soobshenie, id_polzovatelya, tekst):
    if tekst == "❌ Отмена":
        loginy.pop(id_polzovatelya)
        bot.send_message(soobshenie.chat.id, "Вход отменён. Начать заново /start", reply_markup=skryt_menu)
        return
    if not tekst:
        bot.send_message(soobshenie.chat.id, "Введи текст или нажми «❌ Отмена».")
        return
    if not loginy[id_polzovatelya]:
        loginy[id_polzovatelya] = tekst
        bot.send_message(soobshenie.chat.id, "Введи пароль. Попробую удалить сообщение с ним.")
        return

    imya = loginy.pop(id_polzovatelya)
    try:
        bot.delete_message(soobshenie.chat.id, soobshenie.message_id)
    except ApiTelegramException:
        bot.send_message(soobshenie.chat.id, "Не удалось удалить пароль. Удали сообщение вручную.")
    try:
        polzovatel = voiti(imya, tekst)
    except (RequestException, ValueError):
        bot.send_message(soobshenie.chat.id, "Не удалось войти. Проверь данные и повтори /start.", reply_markup=skryt_menu)
        return

    polzovateli[id_polzovatelya] = polzovatel
    bot.send_message(soobshenie.chat.id, f"Вход выполнен, {imya}! Групп: {len(polzovatel['groups'])}.", reply_markup=menyu)


# Здесь начинается обработка нового сообщения.
@bot.message_handler(content_types=telebot.util.content_type_media)
def obrabotat_soobshenie(soobshenie):
    if soobshenie.chat.type != "private":
        bot.send_message(soobshenie.chat.id, "Для работы с журналом открой личный чат с ботом.")
        return

    id_polzovatelya = soobshenie.from_user.id
    tekst = (soobshenie.text or "").strip()
    if tekst == "/start" and id_polzovatelya not in polzovateli:
        loginy[id_polzovatelya] = ""
        bot.send_message(soobshenie.chat.id, "Введи логин от TOP Academy.", reply_markup=otmena)
        return
    if id_polzovatelya in loginy and tekst != "/logout":
        vvod_dannyh(soobshenie, id_polzovatelya, tekst)
        return

    if tekst in knopki:
        tekst = knopki[tekst]

    komanda = tekst
    utochnenie = ""
    if " " in tekst:
        komanda, utochnenie = tekst.split(" ", 1)
        utochnenie = utochnenie.strip()

    if komanda == "/logout":
        loginy.pop(id_polzovatelya, None)
        polzovateli.pop(id_polzovatelya, None)
        bot.send_message(soobshenie.chat.id, "Ты вышел. Войти снова — /start", reply_markup=skryt_menu)
        return
    if id_polzovatelya not in polzovateli:
        bot.send_message(soobshenie.chat.id, "Сначала войди через /start.")
        return
    if komanda in ("/start", "/menu"):
        bot.send_message(soobshenie.chat.id, "Выбери действие.", reply_markup=menyu)
        return

    polzovatel = polzovateli[id_polzovatelya]
    try:
        if komanda == "/week":
            pokazat_nedelyu(soobshenie, id_polzovatelya, polzovatel["session"])
            return
        otvet = podgotovit_otvet(komanda, utochnenie, polzovatel)
        for chast in razbit_na_stranitsy(otvet):
            bot.send_message(soobshenie.chat.id, chast)
    except (RequestException, ValueError):
        bot.send_message(soobshenie.chat.id, "Журнал не ответил. Повтори запрос или войди заново через /logout и /start.")


def eto_knopka_nedeli(nazhatie):
    if not nazhatie.data:
        return False
    return nazhatie.data.startswith("week:")


@bot.callback_query_handler(func=eto_knopka_nedeli)
def nazhatie_strelki(nazhatie):
    # В кнопке записаны владелец, понедельник недели и номер страницы.
    chasti = nazhatie.data.split(":")
    if len(chasti) != 4:
        bot.answer_callback_query(nazhatie.id, "Открой расписание ещё раз.")
        return
    vladelets = chasti[1]
    den = chasti[2]
    stranitsa = chasti[3]
    id_polzovatelya = nazhatie.from_user.id
    if str(id_polzovatelya) != vladelets or id_polzovatelya not in polzovateli:
        bot.answer_callback_query(nazhatie.id, "Войди через /start и открой своё расписание.")
        return
    bot.answer_callback_query(nazhatie.id)
    try:
        seans = polzovateli[id_polzovatelya]["session"]
        pokazat_nedelyu(nazhatie.message, id_polzovatelya, seans, den, int(stranitsa))
    except (RequestException, ValueError):
        bot.send_message(nazhatie.message.chat.id, "Не удалось загрузить неделю. Попробуй ещё раз.")


# Выбор ответа по команде
def podgotovit_otvet(komanda, utochnenie, polzovatel):
    seans = polzovatel["session"]
    gruppa = polzovatel["group_id"]

    if komanda == "/today":
        segodnya = date.today()
        pary = api.pary_na_den(seans, segodnya)
        return raspisanie_na_den(segodnya, pary)

    if komanda == "/tomorrow":
        zavtra = date.today() + timedelta(days=1)
        pary = api.pary_na_den(seans, zavtra)
        return raspisanie_na_den(zavtra, pary)

    if komanda == "/next":
        return blizhayshaya_para(seans)

    if komanda == "/whoami":
        profil = api.poluchit_profil(seans)
        return api.tekst_profilya(profil)

    if komanda == "/groups":
        polzovatel["groups"] = api.poluchit_gruppy(seans)
        return spisok_grupp(polzovatel)

    if komanda == "/setgroup":
        return vybrat_gruppu(polzovatel, utochnenie)

    if komanda == "/debug_groups":
        svedeniya = api.proverit_gruppy(seans)
        return str(svedeniya)[:3800]

    if komanda == "/load":
        posesheniya = api.poluchit_posesheniya(seans)
        return tekst_nagruzki(posesheniya)

    if komanda == "/att":
        return tekst_poseshaemosti(seans, utochnenie)

    if komanda in ("/count", "/hw", "/hw_all") and not gruppa:
        return "Сначала выбери группу через /groups и /setgroup."

    if komanda == "/count":
        dannye = api.kolichestvo_domashki(seans, gruppa)
        return schetchiki(dannye)

    if komanda == "/hw":
        zadaniya = api.domashka_po_sroku(seans, gruppa, za_chasov=24)
        return srochnye_zadaniya(zadaniya)

    if komanda == "/hw_all":
        zadaniya = api.vsya_domashka(seans, gruppa)
        return spisok_zadaniy(zadaniya)

    return "Не знаю такую команду. Открой /menu."


def tekst_poseshaemosti(seans, predmet):
    if not predmet:
        return "Например, /att Python"
    posesheniya = api.poluchit_posesheniya(seans)
    statistika = api.poseshaemost_po_predmetu(posesheniya, predmet)
    if not statistika:
        return "Предмет не найден."
    return f"{predmet}: {statistika['visited']}/{statistika['total']} ({statistika['percent']}%)"


def srochnye_zadaniya(zadaniya):
    if not zadaniya:
        return "На ближайшие 24 часа заданий нет."

    stroki = [f"⏰ Заданий на ближайшие 24 часа: {len(zadaniya)}"]
    for srok, zadanie, chasy in zadaniya:
        minuty = int(chasy * 60)
        if minuty < 1:
            minuty = 1
        tselye_chasy = minuty // 60
        ostatok = minuty % 60
        ostalos = f"Осталось {tselye_chasy} ч {ostatok} мин."
        stroki.append(tekst_zadaniya(zadanie) + "\n" + ostalos)
    return "\n\n".join(stroki)


def spisok_zadaniy(zadaniya):
    stroki = [f"📚 Всего заданий: {len(zadaniya)}"]
    for nomer, zadanie in enumerate(zadaniya, 1):
        stroki.append(f"{nomer}. {tekst_zadaniya(zadanie)}")
    return "\n\n".join(stroki)


def tekst_zadaniya(zadanie):
    predmet = api.v_tekst(zadanie.get("name_spec")) or "Предмет не указан"
    tema = api.v_tekst(zadanie.get("theme")) or "Без темы"
    srok_sdachi = zadanie.get("completion_time") or zadanie.get("overdue_time") or "не указан"
    prepodavatel = api.v_tekst(zadanie.get("fio_teach"))
    tekst = f"📘 {predmet}\n📝 {tema}\n📅 Срок сдачи: {srok_sdachi}"
    if prepodavatel:
        tekst += f"\n👨‍🏫 {prepodavatel}"
    return tekst


def schetchiki(dannye):
    nadpisi = ["Просрочено", "Проверено", "На проверке", "Активные", "Всего", "Удалено"]
    stroki = ["📚 Домашние задания"]
    for element in api.nayti_spisok(dannye, "counter_list", "data", "items", "result"):
        kod = str(element.get("counter_type"))
        if kod in ("0", "1", "2", "3", "4", "5"):
            stroki.append(f"{nadpisi[int(kod)]}: {element.get('counter', 0)}")
    return "\n".join(stroki)


def spisok_grupp(polzovatel):
    if not polzovatel["groups"]:
        return "Групп не найдено."
    stroki = ["📋 Твои группы"]
    for nomer, gruppa in enumerate(polzovatel["groups"], 1):
        stroka = f"{nomer}. {gruppa['name']} [{gruppa['id']}]"
        if gruppa.get("is_primary"):
            stroka += " (основная)"
        if str(gruppa["id"]) == str(polzovatel["group_id"]):
            stroka += " ← выбрана"
        stroki.append(stroka)
    stroki.append("Для выбора первой группы отправь /setgroup 1")
    return "\n".join(stroki)


def vybrat_gruppu(polzovatel, nomer):
    gruppy = polzovatel["groups"]
    vybrannaya_gruppa = None
    if nomer.isdecimal():
        pozitsiya = int(nomer)
        if 1 <= pozitsiya <= len(gruppy):
            vybrannaya_gruppa = gruppy[pozitsiya - 1]

    if vybrannaya_gruppa is None:
        for gruppa in gruppy:
            if str(gruppa["id"]) == nomer:
                vybrannaya_gruppa = gruppa
                break
    if vybrannaya_gruppa is None:
        return "Проверь номер группы через /groups."


    polzovatel["group_id"] = str(vybrannaya_gruppa["id"])
    return f"Группа для домашних заданий: {vybrannaya_gruppa['name']}"


def tekst_nagruzki(posesheniya):
    predmety = api.nagruzka_po_predmetam(posesheniya)
    if not predmety:
        return "Нет данных о посещениях."
    stroki = ["📊 Нагрузка по предметам"]
    vsego = 0
    for imya in sorted(predmety):
        kolichestvo = predmety[imya]["total"]
        posetil = predmety[imya]["visited"]
        vsego += kolichestvo
        protsent = round(posetil / kolichestvo * 100, 1)
        stroki.append(f"{imya}: {posetil}/{kolichestvo} ({protsent}%)")
    stroki.append(f"Всего занятий: {vsego}")
    return "\n".join(stroki)


dni = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


# Длинные ответы делим на страницы из-за ограничения Telegram.
def razbit_na_stranitsy(tekst):
    chasti = []
    while len(tekst) > 3700:
        konets = tekst.rfind("\n\n", 0, 3700)
        if konets < 1:
            konets = 3700
        chasti.append(tekst[:konets])
        tekst = tekst[konets:].lstrip()
    chasti.append(tekst)
    return chasti


def raspisanie_na_den(den, pary):
    zagolovok = f"📅 {dni[den.weekday()]}, {den:%d.%m.%Y}"
    stroki = [zagolovok]
    if not pary:
        stroki.append("Занятий нет.")
    for nomer, para in enumerate(pary, 1):
        stroki.append(api.opisanie_pary(para, nomer))
    return "\n\n".join(stroki)


def blizhayshaya_para(seans):
    para_so_vremenem = api.nayti_blizhayshuyu_paru(seans)
    if not para_so_vremenem:
        return "В ближайшие 14 дней занятий нет."
    nachalo, para = para_so_vremenem
    minuty = int((nachalo - datetime.now()).total_seconds() // 60)
    return (f"🔔 Ближайшая пара {nachalo:%d.%m.%Y}\n{api.opisanie_pary(para)}"
            f"\nДо начала {minuty // 60} ч {minuty % 60} мин.")


# Журнал отдаёт расписание по одному дню, поэтому запрашиваем все семь.
def raspisanie_na_nedelyu(seans, ponedelnik):
    rezultat = []
    for sdvig in range(7):
        den = ponedelnik + timedelta(days=sdvig)
        pary = api.pary_na_den(seans, den)
        if pary:
            tekst = raspisanie_na_den(den, pary)
            rezultat.append(tekst)

    if not rezultat:
        return "На эту неделю занятий нет."
    return "\n\n".join(rezultat)


def sozdat_knopku(nadpis, vladelets, den, stranitsa=0):
    dannye = f"week:{vladelets}:{den}:{stranitsa}"
    return InlineKeyboardButton(text=nadpis, callback_data=dannye)


def strelki_nedeli(vladelets, ponedelnik, stranitsa, kolichestvo):
    nedelya = timedelta(days=7)
    ryady = []
    if kolichestvo > 1:
        ryad = []
        if stranitsa > 0:
            ryad.append(sozdat_knopku("‹ Пред. страница", vladelets, ponedelnik, stranitsa - 1))
        if stranitsa + 1 < kolichestvo:
            ryad.append(sozdat_knopku("След. страница ›", vladelets, ponedelnik, stranitsa + 1))
        ryady.append(ryad)

    ryady.append([
        sozdat_knopku("⬅️ Пред. неделя", vladelets, ponedelnik - nedelya),
        sozdat_knopku("След. неделя ➡️", vladelets, ponedelnik + nedelya),
    ])
    return InlineKeyboardMarkup(inline_keyboard=ryady)


def pokazat_nedelyu(soobshenie, vladelets, seans, den="", stranitsa=0):
    if den:
        ponedelnik = date.fromisoformat(den)
    else:
        segodnya = date.today()
        ponedelnik = segodnya - timedelta(days=segodnya.weekday())
    voskresene = ponedelnik + timedelta(days=6)

    tekst = raspisanie_na_nedelyu(seans, ponedelnik)
    chasti = razbit_na_stranitsy(tekst)
    if stranitsa < 0:
        stranitsa = 0
    if stranitsa >= len(chasti):
        stranitsa = len(chasti) - 1
    zagolovok = f"🗓 {ponedelnik:%d.%m.%Y} — {voskresene:%d.%m.%Y}"
    if len(chasti) > 1:
        zagolovok += f" · Стр. {stranitsa + 1} из {len(chasti)}"
    klaviatura = strelki_nedeli(vladelets, ponedelnik, stranitsa, len(chasti))
    otvet = zagolovok + "\n\n" + chasti[stranitsa]
    if not den:
        bot.send_message(soobshenie.chat.id, otvet, reply_markup=klaviatura)
    elif soobshenie.text != otvet or not soobshenie.reply_markup or soobshenie.reply_markup.to_dict() != klaviatura.to_dict():
        bot.edit_message_text(otvet, soobshenie.chat.id, soobshenie.message_id, reply_markup=klaviatura)


# Запуск бота и проверка вебхука
def zapustit_bota():
    svedeniya = bot.get_webhook_info()
    if svedeniya.url:
        print("Включён вебхук. Если отключить его, сервер перестанет получать сообщения.")
        vybor = input("Переключить бота на этот компьютер? [да/нет] ")
        if vybor.strip().lower() not in ("да", "д", "yes", "y"):
            print("Вебхук сохранён. Локальный запуск отменён.")
            return
        bot.delete_webhook(drop_pending_updates=False)

    print("Бот запускается. Для остановки нажми Ctrl+C.")
    bot.infinity_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    zapustit_bota()
