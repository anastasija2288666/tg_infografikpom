import asyncio
import io
import logging
import os
import sqlite3
import sys
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from google import genai
from PIL import Image

# Токен бота берем строго из переменных окружения Bothost
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
  print("ОШИБКА: Не найден BOT_TOKEN!")
  sys.exit(1)


# --- РАБОТА С БАЗОЙ ДАННЫХ (SQLite) ---
def init_db():
  conn = sqlite3.connect("bot_database.db")
  cursor = conn.cursor()
  # Таблица для хранения API ключей пользователей
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            gemini_key TEXT
        )
    """)
  conn.commit()
  conn.close()


def save_user_key(user_id: int, key: str):
  conn = sqlite3.connect("bot_database.db")
  cursor = conn.cursor()
  cursor.execute(
      "INSERT OR REPLACE INTO users (user_id, gemini_key) VALUES (?, ?)",
      (user_id, key),
  )
  conn.commit()
  conn.close()


def get_user_key(user_id: int) -> str | None:
  conn = sqlite3.connect("bot_database.db")
  cursor = conn.cursor()
  cursor.execute("SELECT gemini_key FROM users WHERE user_id = ?", (user_id,))
  row = cursor.fetchone()
  conn.close()
  return row[0] if row else None


# Инициализируем БД при старте
init_db()

# Системный промпт для дизайнера инфографики
SYSTEM_PROMPT = (
    "Ты — профессиональный арт-директор и эксперт по инфографике для маркетплейсов"
    " (Wildberries, Ozon). Твоя задача — проанализировать товар на фото или"
    " текстовое ТЗ от заказчика и выдать детальный план создания карточек"
    " товара (по слайдам). Пиши по делу, профессиональным языком дизайнера:"
    " указывай точные стили шрифтов (без засечек/с засечками), цветовую гамму,"
    " сильные офферы для 1-го слайда и структуру информации для последующих"
    " слайдов. Форматируй ответ красиво с помощью Markdown."
)


# Состояния FSM
class DesignState(StatesGroup):
  waiting_for_key = State()
  waiting_for_input = State()


dp = Dispatcher()


# Главная клавиатура
def get_main_keyboard(has_key: bool):
  buttons = []
  if has_key:
    buttons.append([
        InlineKeyboardButton(
            text="📥 Сделать разбор ТЗ / Фото", callback_data="start_task"
        )
    ])
    buttons.append([
        InlineKeyboardButton(
            text="🤖 Выбрать модель ИИ", callback_data="select_model"
        )
    ])
  buttons.append([
      InlineKeyboardButton(text="🔑 Изменить API-ключ", callback_data="set_key")
  ])
  return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
  user_id = message.from_user.id
  user_key = get_user_key(user_id)
  has_key = user_key is not None

  text = (
      f"Привет, {message.from_user.first_name}! 🎨\n"
      "Я твой ИИ-ассистент по инфографике для маркетплейсов.\n\n"
  )
  if has_key:
    text += "✅ Твой Gemini API-ключ успешно настроен!"
  else:
    text += (
        "⚠️ У тебя не добавлен API-ключ Gemini. Нажми кнопку ниже, чтобы ввести"
        " его:"
    )

  await message.answer(text, reply_markup=get_main_keyboard(has_key))


# Настройка ключа
@dp.callback_query(F.data == "set_key")
async def set_key_handler(callback: types.CallbackQuery, state: FSMContext):
  await callback.message.answer(
      "🔑 Введи свой **Gemini API ключ** (получить можно в Google AI Studio):"
  )
  await state.set_state(DesignState.waiting_for_key)
  await callback.answer()


@dp.message(DesignState.waiting_for_key, F.text)
async def save_key_message(message: types.Message, state: FSMContext):
  key = message.text.strip()
  user_id = message.from_user.id

  # Проверяем ключ на валидность
  try:
    test_client = genai.Client(api_key=key)
    # Делаем тестовый запрос моделей
    _ = list(test_client.models.list())

    save_user_key(user_id, key)
    await message.answer(
        "✅ Ключ успешно принят и сохранен в базе данных!",
        reply_markup=get_main_keyboard(has_key=True),
    )
    await state.clear()
  except Exception as e:
    await message.answer(
        f"❌ Ошибка! Ключ недействителен или произошла ошибка: {e}\nПопробуй"
        " ввести ключ еще раз:"
    )


# Выбор модели ИИ
@dp.callback_query(F.data == "select_model")
async def select_model_handler(callback: types.CallbackQuery):
  user_id = callback.from_user.id
  user_key = get_user_key(user_id)

  if not user_key:
    await callback.message.answer("Сначала добавь API-ключ!")
    await callback.answer()
    return

  try:
    client = genai.Client(api_key=user_key)
    # Получаем список доступных моделей от Google
    models = list(client.models.list())

    text = "🤖 *Доступные модели ИИ в твоем аккаунте:*\n\n"
    for m in models[:10]:  г  # Выведем первые 10 доступных
      # Нас интересуют модели, поддерживающие генерацию текста/контента
      if "flash" in m.name or "pro" in m.name:
        text += f"• `{m.name}`\n"

    text += (
        "\nСейчас бот использует стабильную модель `gemini-2.5-flash` для"
        " максимальной скорости и точности анализа."
    )
    await callback.message.answer(text, parse_mode="Markdown")
  except Exception as e:
    await callback.message.answer(f"❌ Не удалось получить список моделей: {e}")

  await callback.answer()


# Старт задачи на разбор
@dp.callback_query(F.data == "start_task")
async def start_task_handler(callback: types.CallbackQuery, state: FSMContext):
  user_id = callback.from_user.id
  if not get_user_key(user_id):
    await callback.message.answer("Сначала добавь API-ключ!")
    await callback.answer()
    return

  await callback.message.answer(
      "📸 Пришли мне **фотографию товара** (или макета) ИЛИ текстом **ТЗ от"
      " заказчика**.\n\nИИ проанализирует и выдаст структуру!"
  )
  await state.set_state(DesignState.waiting_for_input)
  await callback.answer()


# Обработка ТЕКСТА (ТЗ)
@dp.message(DesignState.waiting_for_input, F.text)
async def process_text_input(message: types.Message, state: FSMContext):
  user_id = message.from_user.id
  user_key = get_user_key(user_id)

  processing_msg = await message.answer(
      "⏳ ИИ анализирует ТЗ и готовит структуру..."
  )

  try:
    client = genai.Client(api_key=user_key)
    prompt = (
        f"{SYSTEM_PROMPT}\n\nЗапрос/ТЗ от заказчика: {message.text}\n\nСоставь"
        " подробный план по слайдам."
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash", contents=prompt
    )

    await processing_msg.delete()
    await message.answer(
        response.text,
        parse_mode="Markdown",
        reply_markup=get_main_keyboard(has_key=True),
    )
  except Exception as e:
    await processing_msg.delete()
    await message.answer(
        f"❌ Ошибка ИИ: {e}", reply_markup=get_main_keyboard(has_key=True)
    )

  await state.clear()


# Обработка ФОТО (Товар)
@dp.message(DesignState.waiting_for_input, F.photo)
async def process_photo_input(message: types.Message, state: FSMContext):
  user_id = message.from_user.id
  user_key = get_user_key(user_id)

  processing_msg = await message.answer(
      "👁️ ИИ изучает фото товара и подбирает стиль..."
  )

  try:
    client = genai.Client(api_key=user_key)

    # Скачиваем фото
    photo = message.photo[-1]
    file_info = await message.bot.get_file(photo.file_id)
    downloaded_file = await message.bot.download_file(file_info.file_path)
    image = Image.open(io.BytesIO(downloaded_file.read()))

    caption = (
        message.caption
        if message.caption
        else "Проанализируй этот товар для инфографики"
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash", contents=[image, f"{SYSTEM_PROMPT}\n{caption}"]
    )

    await processing_msg.delete()
    await message.answer(
        response.text,
        parse_mode="Markdown",
        reply_markup=get_main_keyboard(has_key=True),
    )
  except Exception as e:
    await processing_msg.delete()
    await message.answer(
        f"❌ Ошибка изображения: {e}",
        reply_markup=get_main_keyboard(has_key=True),
    )

  await state.clear()


async def main():
  bot = Bot(token=BOT_TOKEN)
  await dp.start_polling(bot)


if __name__ == "__main__":
  logging.basicConfig(level=logging.INFO, stream=sys.stdout)
  asyncio.run(main())
