import os
import telebot
from telebot import types
import sqlite3
import random
import threading
import time
import datetime

TOKEN = "8693097959:AAFmdy7ovagStrRAE7eCPnmZBx3L47vm7lc"

bot = telebot.TeleBot(TOKEN)

ADMIN_ID = 8235717528

@bot.message_handler(commands=['broadcast'])
def start_broadcast(message):
    if message.chat.id != ADMIN_ID:
        return
    msg = bot.send_message(message.chat.id, "Напишите text сообщения для рассылки всем пользователям:")
    bot.register_next_step_handler(msg, send_broadcast_message)

def send_broadcast_message(message):
    text_to_send = message.text
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id FROM rabbits")
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        bot.send_message(message.chat.id, "В базе данных пока нет пользователей.")
        return

    success_count = 0
    fail_count = 0
    bot.send_message(message.chat.id, f"Начинаю рассылку для {len(rows)} чатов...")

    for row in rows:
        user_chat_id = row[0]
        try:
            bot.send_message(user_chat_id, text_to_send)
            success_count += 1
            time.sleep(0.1)
        except Exception:
            fail_count += 1

    bot.send_message(
        message.chat.id,
        f"Рассылка завершена! 🎉\n"
        f"Успешно доставлено: {success_count}\n"
        f"Не удалось отправить: {fail_count}"
    )


PHOTOS_DIR = os.path.dirname(os.path.abspath(__file__))


PHOTOS = {
    "белый": [
        os.path.join(PHOTOS_DIR, "white1.jpg"),
        os.path.join(PHOTOS_DIR, "white2.jpg"),
        os.path.join(PHOTOS_DIR, "white3.jpg"),
    ],
    "черный": [
        os.path.join(PHOTOS_DIR, "black1.jpg"),
        os.path.join(PHOTOS_DIR, "black2.jpg"),
        os.path.join(PHOTOS_DIR, "black3.jpg"),
    ],
    "розовый": [
        os.path.join(PHOTOS_DIR, "pink1.jpg"),
        os.path.join(PHOTOS_DIR, "pink2.jpg"),
        os.path.join(PHOTOS_DIR, "pink3.jpg"),
    ],
}

DB_PATH = os.path.join(os.path.dirname(__file__), 'rabbits.db')

MAX_SATIETY = 8

# --- БАЗА ДАННЫХ ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rabbits'")
    table_exists = cursor.fetchone()

    if table_exists:
        cursor.execute("PRAGMA table_info(rabbits)")
        columns = [col[1] for col in cursor.fetchall()]

        if 'user_id' in columns and 'chat_id' not in columns:
            cursor.execute("ALTER TABLE rabbits RENAME COLUMN user_id TO chat_id")
            conn.commit()

        if 'last_fed' not in columns:
            cursor.execute("ALTER TABLE rabbits ADD COLUMN last_fed TEXT")
            cursor.execute("UPDATE rabbits SET last_fed = ? WHERE last_fed IS NULL", (str(time.time()),))
            conn.commit()

        if 'utc_offset' not in columns:
            cursor.execute("ALTER TABLE rabbits ADD COLUMN utc_offset INTEGER")
            conn.commit()
    else:
        cursor.execute('''
            CREATE TABLE rabbits (
                chat_id INTEGER PRIMARY KEY,
                status TEXT,
                name TEXT,
                color TEXT,
                satiety INTEGER,
                lives INTEGER,
                mood TEXT,
                last_life_gift TEXT,
                last_fed TEXT,
                utc_offset INTEGER
            )
        ''')
        conn.commit()

    conn.close()

init_db()

# --- НОЧНОЕ ВРЕМЯ ---
def is_night_for_user(utc_offset):
    if utc_offset is None:
        return False
    utc_now = datetime.datetime.utcnow()
    user_hour = (utc_now.hour + utc_offset) % 24
    return user_hour >= 23 or user_hour < 7

def parse_time_input(text):
    text = text.strip().lower()

    if ':' in text:
        parts = text.split(':')
        try:
            hour = int(parts[0])
            if 0 <= hour <= 23:
                return hour
        except ValueError:
            pass

    is_pm = any(w in text for w in ['вечера', 'ночи', 'pm', 'вечер'])
    is_am = any(w in text for w in ['утра', 'утром', 'am', 'дня'])

    digits = ''.join(c for c in text if c.isdigit())
    if digits:
        try:
            hour = int(digits[:2])
            if is_pm and hour != 12 and hour < 12:
                hour += 12
            elif is_am and hour == 12:
                hour = 0
            if 0 <= hour <= 23:
                return hour
        except ValueError:
            pass

    return None

def calc_utc_offset(user_hour):
    utc_hour = datetime.datetime.utcnow().hour
    offset = user_hour - utc_hour
    if offset > 14:
        offset -= 24
    elif offset < -12:
        offset += 24
    return offset

# --- КЛАВИАТУРЫ ---
def get_color_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("белый", "черный", "розовый")
    return markup

def get_main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    markup.add("📊 Состояние зайчика", "😋 Дать вкусняшку", "🎉 Поднять настроение", "⚙️ Настройки")
    return markup

def get_food_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("🍼 Молочко", "🥕 Морковка", "🥬 Капуста", "🍓 Клубника", "🍽 Каша", "🍬 Сладкое", "⬅️ В меню")
    return markup

def get_game_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    markup.add("🎈 Поиграть с воздушным шариком", "🧩 Собрать пазлы", "🎨 Порисовать", "⚽️ Поиграть в мячик", "⬅️ В меню")
    return markup

def get_revive_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("❤️ Использовать жизнь", "👶 Создать нового")
    return markup

def get_settings_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    markup.add("Сбросить зайчика😭😭😭", "Изменить имя", "⬅️ В меню")
    return markup

def get_reset_confirm_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("Да😪", "Нет😊")
    return markup

def get_timezone_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        "🕐 UTC+2 (Калининград)",
        "🕐 UTC+3 (Москва)",
        "🕐 UTC+4 (Самара)",
        "🕐 UTC+5 (Екатеринбург)",
        "🕐 UTC+6 (Омск)",
        "🕐 UTC+7 (Красноярск)",
        "🕐 UTC+8 (Иркутск)",
        "🕐 UTC+9 (Якутск)",
        "🕐 UTC+10 (Владивосток)",
        "🕐 UTC+12 (Камчатка)",
        "⏩ Пропустить"
    )
    return markup

def remove_keyboard():
    return types.ReplyKeyboardRemove()

# --- ХАРАКТЕР ЗАЙЧИКА ---
def rabbit_speak(name, mood, satiety):
    if satiety <= 2:
        return random.choice([
            f"у меня живот урчит... покорми меня пожалуйста 🥺🥕",
            f"я так голоден что даже говорить не могу нормально... 🥺",
            f"ты слышишь этот звук? это мой желудок... морковку дай...",
            f"я умираю с голоду тут буквально 😭 ГДЕ ЕДА",
            f"покорми сначала, потом разговоры! 🥕🥕🥕",
        ])

    if mood == "😍":
        phrases = [
            f"я тебя люблю! ты лучший хозяин на свете 🥰",
            f"сегодня такой хороший день... я счастлив 😍",
            f"мне так хорошо рядом с тобой ❤️",
            f"жизнь прекрасна! especially когда есть морковка 🥕✨",
            f"ты написал мне! я так рад!! 🥰🐰",
            f"обними меня пожалуйста... мысленно 🤗",
        ]
    elif mood == "😃":
        phrases = [
            f"привет! у меня всё хорошо, а у тебя? 😊",
            f"я сегодня в отличном настроении! чего и тебе желаю 🐰",
            f"хм, что ты хотел сказать? я внимательно слушаю 👂",
            f"скучал по тебе немного если честно 😊",
            f"расскажи мне что-нибудь интересное! 🐰",
            f"я тут прыгал немного, разминался. что пишешь? 🐾",
        ]
    elif mood == "😔":
        phrases = [
            f"мне немного грустно сегодня... не знаю почему 😔",
            f"ладно... привет 😔",
            f"хотел бы я быть зайцем в лесу... свободным...",
            f"поиграй со мной, а? мне скучно и грустно 😔",
            f"я тут думал о смысле жизни... морковка это смысл наверное",
            f"ничего не хочется... может поиграем? 🧩",
        ]
    elif mood == "😭":
        phrases = [
            f"я плачу! у меня плохое настроение и никто не понимает 😭",
            f"оставь меня... хотя нет не оставляй 😭",
            f"всё плохо. ну и ладно. 😭",
            f"я несчастный маленький зайчик 😭🐰",
            f"почему жизнь такая несправедливая... 😭",
            f"поиграй со мной пожалуйста, может полегчает... 😭",
        ]
    elif mood == "😡":
        phrases = [
            f"ЧТО ТЕБЕ НАДО?! я злюсь! 😡",
            f"не трогай меня!! 😡",
            f"я в бешенстве! отстань! 😡",
            f"АААА!! всё раздражает сегодня!! 😡",
            f"ты что-то написал? мне всё равно! 😡",
            f"уйди! хотя... ладно. что хотел. 😡",
        ]
    else:
        phrases = [
            f"хм? 🐰",
            f"я тут. слушаю.",
            f"чего? 🐾",
        ]

    return random.choice(phrases)

# --- ОТОБРАЖЕНИЕ СЫТОСТИ ---
def format_satiety(satiety):
    if satiety >= MAX_SATIETY:
        return "🥕" * MAX_SATIETY, ""
    elif satiety >= 6:
        carrots = "
