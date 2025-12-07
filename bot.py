import json
import logging
from datetime import datetime
import re

import gspread
from aiogram import Bot, Dispatcher, types
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    WebAppInfo,
)
from aiogram.utils import executor

# ---------- НАЛАШТУВАННЯ ----------
logging.basicConfig(level=logging.INFO)
TOKEN = "8209217065:AAEt8wi5ZdsNxNJvn5dFcnorxOEcng6dc7M"
GSHEET_JSON = "stylofyshop-6abc2e3fc197.json"
GSHEET_NAME = "StylofyOrder"

bot = Bot(token=TOKEN)
dp = Dispatcher(bot)

# ---------- ПІДКЛЮЧЕННЯ ДО GOOGLE SHEETS ----------
try:
    gc = gspread.service_account(filename=GSHEET_JSON)
    sh = gc.open(GSHEET_NAME)
    sheet = sh.sheet1
    logging.info("✅ Google Sheets підключено успішно.")
except Exception as e:
    sheet = None
    logging.exception("❌ Помилка підключення до Google Sheets: %s", e)

# ---------- Локальні дані користувачів ----------
user_data = {}

# ---------- ГОЛОВНЕ МЕНЮ ----------
def main_menu():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton(text="🛍️ Відкрити магазин", web_app=WebAppInfo(
        url="https://stylofystore.netlify.app/"
    )))
    kb.add(KeyboardButton("Мої замовлення 📦"))
    kb.add(KeyboardButton("Історія/Бонуси 💎"), KeyboardButton("Підтримка 💬"))
    return kb

# ---------- СПІЛЬНІ КОЛОНКИ ----------
COMMON_ORDER_HEADERS = ["OrderID", "Order ID", "Order", "ID", "Номер", "НомерЗамовлення", "Номер Замовлення"]
COMMON_PHONE_HEADERS = ["Phone", "Телефон", "Contact", "phone"]
COMMON_PRODUCT_HEADERS = ["Product", "Products", "Товар", "ProductName", "Items"]
COMMON_PRICE_HEADERS = ["Price", "Total", "Сума", "Ціна", "Amount"]
COMMON_STATUS_HEADERS = ["Status", "Статус", "State"]
COMMON_NAME_HEADERS = ["Name", "ПІБ", "Ім'я", "Імя", "Customer"]
COMMON_ADDRESS_HEADERS = ["Address", "Адреса", "Delivery", "Нова Пошта", "Місто", "NP", "Відділення"]

# ---------- ДОПОМІЖНІ ФУНКЦІЇ ----------
def normalize_code(code: str):
    """Вирівнює код замовлення до однакового формату для порівняння"""
    match = re.match(r"^STY0*(\d+)$", code.upper())
    if match:
        return int(match.group(1))
    return None

def find_order_by_code(order_code):
    if sheet is None:
        return None
    try:
        code_num = normalize_code(order_code)
        if code_num is None:
            return None

        records = sheet.get_all_records()
        for row in records:
            for header in COMMON_ORDER_HEADERS:
                if header in row and row[header]:
                    cell_code = str(row[header]).strip().upper()
                    cell_num = normalize_code(cell_code)
                    if cell_num == code_num:
                        return row
        return None
    except Exception as e:
        logging.exception("Помилка пошуку замовлення: %s", e)
        return None

def get_field(row, headers):
    for h in headers:
        if h in row and row[h]:
            return str(row[h])
    return ""

# ---------- ХЕНДЛЕРИ ----------

@dp.message_handler(commands=["start", "help"])
async def start(message: types.Message):
    username = message.from_user.username
    first_name = message.from_user.first_name or ""
    display_name = f"@{username}" if username else first_name or "клієнт"

    text = (
        f"👋 Привіт, {display_name}!\n\n"
        "Вас вітає **StylofyShop** – ваш персональний менеджер 🛍️✨\n\n"
        "✅ Дізнайтеся статус замовлення\n"
        "📦 Відстежуйте доставку\n"
        "📝 Переглядайте деталі оплачених товарів\n\n"
        "Щоб відкрити каталог, натисніть «🛍️ Відкрити магазин»\n\n"
        "📌 Для відстеження замовлення введіть його код у форматі **STY00XX** (будь-яка кількість цифр)\n\n"
        "💎 Деталі вашого замовлення будуть показані після підтвердження телефону 📱\n\n"
        "Підписуйтесь на наш канал: @StylofyStore"
    )
    await message.reply(text, reply_markup=main_menu(), parse_mode="Markdown")

# --- Кнопки меню ---
@dp.message_handler(lambda m: m.text == "Мої замовлення 📦")
async def orders(message: types.Message):
    await message.reply("✏️ Введіть код вашого замовлення (наприклад: STY1 або STY0001):")

@dp.message_handler(lambda m: m.text == "Історія/Бонуси 💎")
async def history(message: types.Message):
    await message.reply("💎 Наразі бонусна програма у розробці. Очікуйте оновлення!")

@dp.message_handler(lambda m: m.text == "Підтримка 💬")
async def support(message: types.Message):
    await message.reply("📞 Зв'яжіться з менеджером у Telegram: @StylofyManager")

# --- Обробка коду замовлення ---
@dp.message_handler(lambda m: re.match(r"^STY\d+$", m.text.upper().replace(" ", "")) or re.match(r"^STY0+\d+$", m.text.upper().replace(" ", "")))
async def handle_order_code(message: types.Message):
    code = message.text.strip().upper()
    order = find_order_by_code(code)
    if not order:
        await message.reply("❌ Замовлення з таким кодом не знайдено. Перевірте правильність або зверніться у підтримку.")
        return

    user_data[message.from_user.id] = {"order_code": code, "order": order}
    await message.reply(
        "📱 Для підтвердження замовлення введіть номер телефону, який ви вказали при оформленні.\n\n"
        "✅ Підтримувані формати:\n• +380 ХХХ ХХХ ХХ ХХ\n• 380 ХХХ ХХХ ХХ ХХ\n• 0XX ХХХ ХХ ХХ\n\n"
        "🔎 Приклад: +380 50 123 45 67\n\n"
        "Якщо виникнуть проблеми — пишіть у підтримку: @StylofyManager"
    )

# --- Обробка номера телефону ---
@dp.message_handler(lambda m: re.match(r"^\+?380\d{9}$", re.sub(r'\D', '', m.text or "")) or re.match(r"^0\d{9}$", re.sub(r'\D', '', m.text or "")))
async def confirm_phone(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_data or "order" not in user_data[user_id]:
        await message.reply("⚠️ Спочатку введіть код вашого замовлення (наприклад: STY0001).")
        return

    phone_input = re.sub(r"\D", "", message.text)
    order = user_data[user_id]["order"]

    phone_in_sheet = get_field(order, COMMON_PHONE_HEADERS)
    phone_in_sheet_clean = re.sub(r"\D", "", phone_in_sheet)

    if phone_in_sheet_clean.endswith(phone_input[-9:]):  # перевірка по останніх 9 цифрах
        name = get_field(order, COMMON_NAME_HEADERS)
        product = get_field(order, COMMON_PRODUCT_HEADERS)
        price = get_field(order, COMMON_PRICE_HEADERS)
        status = get_field(order, COMMON_STATUS_HEADERS)
        address = get_field(order, COMMON_ADDRESS_HEADERS)

        text = (
            "✅ **Замовлення підтверджено!** 🎉\n\n"
            f"👤 **Ім’я:** {name or '—'}\n"
            f"📦 **Код замовлення:** {user_data[user_id]['order_code']}\n\n"
            f"🛒 **Товар:** {product or '—'}\n"
            f"💵 **Сума:** {price or '—'}\n"
            f"📌 **Статус:** {status or 'Обробляється'}\n\n"
            f"🏠 **Адреса доставки:** {address or '—'}\n\n"
            "🙏 **Дякуємо, що обрали StylofyShop!**\n"
            "❓ Якщо залишились питання — пишіть у підтримку: [@StylofyManager](https://t.me/StylofyManager)"
        )

        await message.reply(text, parse_mode="Markdown", disable_web_page_preview=True)
        del user_data[user_id]
    else:
        await message.reply("❌ Номер телефону не збігається з тим, що вказано в замовленні. Перевірте правильність або зверніться у підтримку: @StylofyManager")

# --- Якщо повідомлення не впізнано ---
@dp.message_handler()
async def fallback(message: types.Message):
    await message.reply("🤖 Я не розпізнав команду. Напишіть /start, щоб почати знову.")

# ---------- ЗАПУСК ----------
if __name__ == "__main__":
    logging.info("🚀 Бот запускається...")
    executor.start_polling(dp, skip_updates=True)
