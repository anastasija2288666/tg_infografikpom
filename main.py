import asyncio
import logging
import os
import sys
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

# Получаем токен из переменных окружения Bothost / GitHub Actions
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
  print("ОШИБКА: Не найден токен бота! Проверь переменную BOT_TOKEN.")
  sys.exit(1)

# База знаний для дизайнера инфографики по нишам
NICHE_DATA = {
    "cosmetics": {
        "name": "💄 Косметика и уход",
        "fonts": "Шрифты: Без засечек, современные, легкие (Montserrat, Open Sans, Comfortaa).",
        "colors": "Цвета: Пастельные, розовые, бежевые, золотые акценты, чистый белый.",
        "structure": (
            "1 слайд: Премиум-вид + главный эффект (например, 'Увлажнение"
            " 24/7').\n2 слайд: Состав / Активные компоненты.\n3 слайд: До/После"
            " или способ применения."
        ),
    },
    "clothes": {
        "name": "👗 Одежда и текстиль",
        "fonts": (
            "Шрифты: Стильные журнальные с засечками или строгий минимализм"
            " (Playfair Display, Helvetica)."
        ),
        "colors": (
            "Цвета: Зависят от ткани, но фон лучше нейтральный (серый, бежевый),"
            " чтобы цвет вещи горел."
        ),
        "structure": (
            "1 слайд: Крупно модель в товаре + состав ткани.\n2 слайд: Размерная"
            " сетка (ОБЯЗАТЕЛЬНО!)\n3 слайд: Преимущества (не мнется, дышащий"
            " материал)."
        ),
    },
    "tech": {
        "name": "🔋 Гаджеты и электроника",
        "fonts": (
            "Шрифты: Технологичные, рубленые, жирные (Roboto, Exo 2, Montserrat"
            " Black)."
        ),
        "colors": (
            "Цвета: Темные фон (глубокий синий, графит, черный) + яркие неоновые"
            " акценты (кислотно-зеленый, синий)."
        ),
        "structure": (
            "1 слайд: Товар во всей красе + топ-3 фишки.\n2 слайд: Технические"
            " характеристики в иконках.\n3 слайд: Комплектация."
        ),
    },
    "home": {
        "name": "🏠 Товары для дома",
        "fonts": "Шрифты: Уютные, округлые или классические аккуратные (Nunito, Lato).",
        "colors": (
            "Цвета: Теплые домашние оттенки (теракотовый, оливковый, беж,"
            " дерево)."
        ),
        "structure": (
            "1 слайд: Товар в интерьере (эмоциональное фото).\n2 слайд: Размеры"
            " и габариты.\n3 слайд: Польза в быту (удобно, долговечно, легко"
            " мыть)."
        ),
    },
}


# Состояния для FSM (ожидание товара или ТЗ)
class DesignState(StatesGroup):
  waiting_for_input = State()


dp = Dispatcher()


# Главное меню
def get_main_keyboard():
  buttons = [
      [
          InlineKeyboardButton(
              text="💄 Косметика", callback_data="niche_cosmetics"
          ),
          InlineKeyboardButton(text="👗 Одежда", callback_data="niche_clothes"),
      ],
      [
          InlineKeyboardButton(text="🔋 Гаджеты", callback_data="niche_tech"),
          InlineKeyboardButton(text="🏠 Для дома", callback_data="niche_home"),
      ],
      [
          InlineKeyboardButton(
              text="📥 Разобрать ТЗ / Оценить товар (Фото или текст)",
              callback_data="ai_idea",
          )
      ],
  ]
  return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
  await message.answer(
      f"Привет, {message.from_user.first_name}! 🎨\n"
      "Я твой личный бот-ассистент по инфографике для Wildberries и Ozon.\n\n"
      "Выбирай категорию или отправь ТЗ/фото товара, чтобы я помог разложить всё"
      " по полочкам:",
      reply_markup=get_main_keyboard(),
  )


# Обработка выбора ниши кнопками
@dp.callback_query(F.data.startswith("niche_"))
async def process_niche(callback: types.CallbackQuery):
  niche_key = callback.data.replace("niche_", "")
  data = NICHE_DATA.get(niche_key)

  if data:
    text = (
        f"*{data['name']}*\n\n"
        f"🔤 {data['fonts']}\n\n"
        f"🎨 {data['colors']}\n\n"
        f"📋 *Структура карточек:*\n{data['structure']}"
    )
    back_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Назад к меню", callback_data="back_to_menu"
                )
            ]
        ]
    )
    await callback.message.edit_text(
        text, parse_mode="Markdown", reply_markup=back_kb
    )
  await callback.answer()


@dp.callback_query(F.data == "back_to_menu")
async def back_menu(callback: types.CallbackQuery):
  await callback.message.edit_text(
      "Выбирай категорию товара или отправь ТЗ:", reply_markup=get_main_keyboard()
  )
  await callback.answer()


# Кнопка разбора ТЗ/фото
@dp.callback_query(F.data == "ai_idea")
async def ai_idea_handler(callback: types.CallbackQuery, state: FSMContext):
  await callback.message.answer(
      "📸 Пришли мне **фотографию товара** ИЛИ текст ТЗ от заказчика (можно"
      " с описанием требований).\n\nЯ проанализирую и выдам структуру для"
      " дизайна!"
  )
  await state.set_state(DesignState.waiting_for_input)
  await callback.answer()


# Ловим Текст (описание товара или ТЗ)
@dp.message(DesignState.waiting_for_input, F.text)
async def process_text_input(message: types.Message, state: FSMContext):
  tz_text = message.text
  response = (
      f"📋 *Разбор ТЗ / Товара:*\n_{tz_text}_\n\n"
      f"🎯 *План работы для карточек:*\n"
      f"1. **Главный слайд (Лицевая часть):** Вынеси главный триггер из ТЗ заказчика. Текст должен цеплять за 2 секунды.\n"
      f"2. **Второй слайд (Характеристики):** Оформи основные параметры аккуратными иконками, не перегружая текстом.\n"
      f"3. **Третий слайд (Преимущества/Комплектация):** Покажи выгоду для покупателя или что входит в набор.\n"
      f"4. **Четвертый слайд (Размеры/Детали):** Обязательно добавь габариты (если это требуется по правилам WB/Ozon).\n\n"
      f"💡 *Совет дизайнера:* Убедись, что контраст текста и фона соответствует требованиям маркетплейса."
  )
  await message.answer(
      response, parse_mode="Markdown", reply_markup=get_main_keyboard()
  )
  await state.clear()


# Ловим Фото (товар или скриншот ТЗ)
@dp.message(DesignState.waiting_for_input, F.photo)
async def process_photo_input(message: types.Message, state: FSMContext):
  # Берем самое качественное фото из тех, что прислал пользователь
  photo = message.photo[-1]
  caption = (
      message.caption
      if message.caption
      else "Без описания (анализирую визуально)"
  )

  response = (
      f"📸 *Фото получено!* Отличный визуальный исходник.\n"
      f"💬 *Комментарий к фото:* {caption}\n\n"
      f"🎨 *Рекомендации по дизайну на основе макета:*\n"
      f"1. **Фон:** Выбирай нейтральный или комплементарный цвет, чтобы товар выглядел объемным, а не «плоским».\n"
      f"2. **Типографика:** Используй максимум 2 шрифта (один крупный жирный для заголовков, второй тонкий для пояснений).\n"
      f"3. **Акценты:** Выдели главную фишку товара плашкой контрастного цвета (например, желтой или красной), чтобы взгляд покупателя падал в первую очередь туда.\n\n"
      f"🚀 Сохраняй в работу и приступай к верстке!"
  )
  await message.answer(
      response, parse_mode="Markdown", reply_markup=get_main_keyboard()
  )
  await state.clear()


async def main():
  bot = Bot(token=TOKEN)
  await dp.start_polling(bot)


if __name__ == "__main__":
  logging.basicConfig(level=logging.INFO, stream=sys.stdout)
  asyncio.run(main())
