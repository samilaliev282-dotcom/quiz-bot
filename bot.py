import asyncio
import random
import os
import urllib.request

# Полностью блокируем прокси — SOCKS из реестра рвёт соединение
for key in ("ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "SOCKS_PROXY",
            "all_proxy", "http_proxy", "https_proxy", "socks_proxy"):
    os.environ[key] = ""

urllib.request.getproxies = lambda: {}  # отключаем чтение прокси из реестра Windows

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BotCommand
from aiogram.filters import CommandStart, Command
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from questions import QUESTIONS
from database import init_db, update_score, get_leaderboard, get_user_stats

# ===================== ФРАЗЫ =====================

WRONG_PHRASES = [
    "далбаеб, думай еще ❌",
    "Ле ты че в глаза долбишься чтоли? Чуть думай да ❌",
    "Ты че за далбень, я вахуях, думай ❌",
    "ты бухой чтоли ❌",
    "ты вместо того чтобы в школу ходить на ибицу ходил чтоли? ❌",
    "я могу и ебануть за не верные ответы ❌",
    "ты че за алкаш того все ❌",
    "Тфаю мааааааааа ❌",
    "Майи че гит майи че гит ❌",
    "Телефон в туалет смой да вац не мучайся ❌",
    "ле бальной хуйню не жуй да ❌",
    "Не не не иди нахуй ❌",
]

CORRECT_PHRASES = [
    "Арабооооо, правильно! 🔥",
    "Базару ноль вац, верно ✅",
    "Случайно нажал наверное, правильно 😂✅",
    "Лев лев лев, угадал 🦁✅",
    "Харашнюююк ✅",
    "Красавчик 👏",
    "Бодро бодро, правильно! ✅",
    "Ты реально походу на угад нажимаешь, верно 😂✅",
]

QUESTIONS_PER_GAME = 10

# ===================== СОСТОЯНИЯ =====================

class QuizState(StatesGroup):
    playing = State()


# ===================== БОТ =====================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


def make_keyboard(options: list, question_index: int) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(
            text=opt,
            callback_data=f"answer:{question_index}:{opt}"
        )]
        for opt in options
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def make_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 Начать квиз", callback_data="start_quiz")],
        [InlineKeyboardButton(text="🏆 Таблица лидеров", callback_data="leaderboard")],
        [InlineKeyboardButton(text="📊 Моя статистика", callback_data="my_stats")],
    ])


# ===================== КОМАНДЫ =====================

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        f"Салам, <b>{message.from_user.first_name}</b>! 👋\n\n"
        "Добро пожаловать в квиз на общие знания!\n"
        f"📝 В каждой игре <b>{QUESTIONS_PER_GAME} вопросов</b>\n"
        "💡 За каждый правильный ответ — <b>1 очко</b>\n\n"
        "Выбери действие:",
        parse_mode="HTML",
        reply_markup=make_main_keyboard()
    )


@dp.message(Command("menu"))
async def cmd_menu(message: Message):
    await message.answer("Главное меню:", reply_markup=make_main_keyboard())


@dp.message(Command("quiz"))
async def cmd_quiz(message: Message, state: FSMContext):
    await start_quiz_from_message(message, state)


@dp.message(Command("leaderboard"))
async def cmd_leaderboard(message: Message):
    leaders = await get_leaderboard()
    if not leaders:
        await message.answer("Таблица лидеров пока пуста. Будь первым! 🏆")
    else:
        medals = ["🥇", "🥈", "🥉"]
        text = "🏆 <b>Таблица лидеров</b>\n\n"
        for i, (username, score, games) in enumerate(leaders):
            medal = medals[i] if i < 3 else f"{i+1}."
            text += f"{medal} <b>{username}</b> — {score} очков ({games} игр)\n"
        await message.answer(text, parse_mode="HTML")


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    stats = await get_user_stats(message.from_user.id)
    if not stats:
        await message.answer("Ты ещё не играл! Начни квиз 🎮")
    else:
        username, score, games = stats
        avg = round(score / games, 1) if games > 0 else 0
        await message.answer(
            f"📊 <b>Твоя статистика</b>\n\n"
            f"👤 {username}\n"
            f"🎮 Игр сыграно: <b>{games}</b>\n"
            f"⭐ Всего очков: <b>{score}</b>\n"
            f"📈 Среднее за игру: <b>{avg}</b>",
            parse_mode="HTML"
        )


# ===================== КНОПКИ МЕНЮ =====================

async def start_quiz_from_message(message: Message, state: FSMContext):
    questions = random.sample(QUESTIONS, QUESTIONS_PER_GAME)
    await state.set_state(QuizState.playing)
    await state.update_data(questions=questions, current=0, score=0)
    await message.answer(
        f"🎮 Поехали! {QUESTIONS_PER_GAME} вопросов, удачи!\n"
        "Чтобы выйти в меню напиши /menu"
    )
    await send_question(message, state)


@dp.callback_query(F.data == "start_quiz")
async def start_quiz(callback: CallbackQuery, state: FSMContext):
    await start_quiz_from_message(callback.message, state)
    await callback.answer()


@dp.callback_query(F.data == "leaderboard")
async def show_leaderboard(callback: CallbackQuery):
    leaders = await get_leaderboard()
    if not leaders:
        await callback.message.answer("Таблица лидеров пока пуста. Будь первым! 🏆")
    else:
        medals = ["🥇", "🥈", "🥉"]
        text = "🏆 <b>Таблица лидеров</b>\n\n"
        for i, (username, score, games) in enumerate(leaders):
            medal = medals[i] if i < 3 else f"{i+1}."
            text += f"{medal} <b>{username}</b> — {score} очков ({games} игр)\n"
        await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data == "my_stats")
async def show_my_stats(callback: CallbackQuery):
    stats = await get_user_stats(callback.from_user.id)
    if not stats:
        await callback.message.answer("Ты ещё не играл! Начни квиз 🎮")
    else:
        username, score, games = stats
        avg = round(score / games, 1) if games > 0 else 0
        await callback.message.answer(
            f"📊 <b>Твоя статистика</b>\n\n"
            f"👤 {username}\n"
            f"🎮 Игр сыграно: <b>{games}</b>\n"
            f"⭐ Всего очков: <b>{score}</b>\n"
            f"📈 Среднее за игру: <b>{avg}</b>",
            parse_mode="HTML"
        )
    await callback.answer()


# ===================== ЛОГИКА КВИЗА =====================

async def send_question(message: Message, state: FSMContext):
    data = await state.get_data()
    questions = data["questions"]
    current = data["current"]
    score = data["score"]

    if current >= len(questions):
        await finish_quiz(message, state, score)
        return

    q = questions[current]
    options = q["options"].copy()
    random.shuffle(options)

    await state.update_data(
        current_options=options,
        correct_answer=q["answer"]
    )

    await message.answer(
        f"❓ Вопрос {current + 1}/{len(questions)}\n\n"
        f"<b>{q['question']}</b>\n\n"
        f"⭐ Очков сейчас: {score}",
        parse_mode="HTML",
        reply_markup=make_keyboard(options, current)
    )


@dp.callback_query(F.data.startswith("answer:"))
async def process_answer(callback: CallbackQuery, state: FSMContext):
    current_state = await state.get_state()
    if current_state != QuizState.playing:
        await callback.answer("Начни новую игру!", show_alert=True)
        return

    _, question_index, chosen = callback.data.split(":", 2)
    data = await state.get_data()

    if int(question_index) != data["current"]:
        await callback.answer("Это старый вопрос!", show_alert=True)
        return

    correct = data["correct_answer"]
    score = data["score"]
    current = data["current"]

    if chosen == correct:
        score += 1
        phrase = random.choice(CORRECT_PHRASES)
        await callback.message.answer(f"✅ {phrase} — <b>{correct}</b>", parse_mode="HTML")
    else:
        phrase = random.choice(WRONG_PHRASES)
        await callback.message.answer(
            f"❌ {phrase} — правильный ответ: <b>{correct}</b>",
            parse_mode="HTML"
        )

    await state.update_data(current=current + 1, score=score)
    await callback.answer()
    await send_question(callback.message, state)


async def finish_quiz(message: Message, state: FSMContext, score: int):
    data = await state.get_data()
    total = len(data["questions"])
    await state.clear()

    user = message.chat
    username = getattr(user, 'username', None) or getattr(user, 'first_name', 'Игрок')
    await update_score(message.chat.id, username, score)

    if score == total:
        result_text = "🔥 ИДЕАЛЬНЫЙ РЕЗУЛЬТАТ! Красавчик!"
    elif score >= total * 0.8:
        result_text = "💪 Отличный результат, арабооо!"
    elif score >= total * 0.5:
        result_text = "👍 Неплохо, но можно лучше!"
    else:
        result_text = "😂 Телефон в туалет смой да вац, потренируйся!"

    await message.answer(
        f"🏁 <b>Квиз завершён!</b>\n\n"
        f"✅ Правильных ответов: <b>{score}/{total}</b>\n\n"
        f"{result_text}",
        parse_mode="HTML",
        reply_markup=make_main_keyboard()
    )


# ===================== ЗАПУСК =====================

async def main():
    # Отключаем прокси на уровне aiohttp сессии
    connector = aiohttp.TCPConnector()
    bot.session._connector = connector

    await init_db()
    await bot.set_my_commands([
        BotCommand(command="start",       description="🎮 Главное меню"),
        BotCommand(command="quiz",        description="▶️ Начать квиз"),
        BotCommand(command="leaderboard", description="🏆 Таблица лидеров"),
        BotCommand(command="stats",       description="📊 Моя статистика"),
        BotCommand(command="menu",        description="📋 Меню"),
    ])
    print("Бот запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
