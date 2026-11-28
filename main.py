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


# Состояния для генерации идей под товар
class DesignState(StatesGroup):
  waiting_for_product = State()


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
              text="💡 Сгенерировать идею под товар", callback_data="ai_idea"
          )
      ],
  ]
  return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
  await message.answer(
      f"Привет, {message.from_user.first_name}! 🎨\n"
      "Я твой личный бот-ассистент по инфографике для Wildberries и Ozon.\n\n"
      "Выбирай категорию товара или попроси меня придумать концепцию:",
      reply_markup=get_main_keyboard(),
  )


# Обработка выбора ниши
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
      "Выбирай категорию товара:", reply_markup=get_main_keyboard()
  )
  await callback.answer()


@dp.callback_query(F.data == "ai_idea")
async def ai_idea_handler(callback: types.CallbackQuery, state: FSMContext):
  await callback.message.answer(
      "Напиши название своего товара (например: *массажный коврик для ног* или"
      " *увлажнитель воздуха*), и я подскажу концепцию для дизайна!"
  )
  await state.set_state(DesignState.waiting_for_product)
  await callback.answer()


@dp.message(DesignState.waiting_for_product)
async def generate_idea(message: types.Message, state: FSMContext):
  product = message.text
  response = (
      f"🎯 *Концепция дизайна для: {product}*\n\n"
      "1. **Главный оффер (1-й слайд):** Выдели самую сильную боль покупателя."
      " Текст должен читаться за 2 секунды с экрана телефона.\n2. **Цветовая"
      " гамма:** Используй контрастный фон, чтобы карточка выделялась в"
      " поисковой выдаче маркетплейса на фоне конкурентов.\n3. **Инфографика по"
      " слайдам:**\n   • Слайд 1: Красивое фото + главный плюс + оффер.\n   •"
      " Слайд 2: Размеры, комплектация или габариты.\n   • Слайд 3: Польза/выгода"
      " для покупателя в иконках.\n   • Слайд 4: Детали крупным планом (качество"
      " ткани/материала).\n\n💡 *Совет:* Не пиши слишком много текста на первом"
      " слайде!"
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