import asyncio
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.storage.memory import MemoryStorage
import asyncpg

# ── Config ────────────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL", "YOUR_DATABASE_URL")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
db_pool = None

# ── Database ──────────────────────────────────────────────────────────────────
async def init_db():
    global db_pool
    db_pool = await asyncpg.create_pool(DATABASE_URL)
    await db_pool.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id BIGINT PRIMARY KEY,
            username TEXT,
            language TEXT DEFAULT 'uz',
            is_premium BOOLEAN DEFAULT FALSE,
            coins INTEGER DEFAULT 0,
            xp INTEGER DEFAULT 0,
            rank_level INTEGER DEFAULT 0,
            referral_code TEXT UNIQUE,
            referred_by BIGINT,
            created_at TIMESTAMP DEFAULT NOW()
        );
    """)

async def get_user(user_id: int):
    return await db_pool.fetchrow("SELECT * FROM users WHERE id = $1", user_id)

async def create_user(user_id: int, username: str, lang: str, ref_code: str, referred_by=None):
    await db_pool.execute("""
        INSERT INTO users (id, username, language, referral_code, referred_by)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (id) DO NOTHING
    """, user_id, username, lang, ref_code, referred_by)

async def update_lang(user_id: int, lang: str):
    await db_pool.execute("UPDATE users SET language = $1 WHERE id = $2", lang, user_id)

async def add_coins(user_id: int, amount: int):
    await db_pool.execute("UPDATE users SET coins = coins + $1 WHERE id = $2", amount, user_id)

async def add_xp(user_id: int, amount: int):
    await db_pool.execute("UPDATE users SET xp = xp + $1 WHERE id = $2", amount, user_id)
    user = await get_user(user_id)
    new_rank = get_rank_level(user["xp"])
    if new_rank > user["rank_level"]:
        await db_pool.execute("UPDATE users SET rank_level = $1 WHERE id = $2", new_rank, user_id)

# ── Helpers ───────────────────────────────────────────────────────────────────
RANKS = ["Reader", "Hunter", "Elite Hunter", "S Rank Hunter", "Monarch"]
RANK_XP = [0, 500, 2000, 5000, 10000]

def get_rank_level(xp: int) -> int:
    level = 0
    for i, threshold in enumerate(RANK_XP):
        if xp >= threshold:
            level = i
    return level

import hashlib
def make_ref_code(user_id: int) -> str:
    return hashlib.md5(str(user_id).encode()).hexdigest()[:8].upper()

# ── Texts ─────────────────────────────────────────────────────────────────────
def t(key: str, lang: str) -> str:
    texts = {
        "choose_lang": {
            "uz": "🌐 Tilni tanlang:",
            "ru": "🌐 Выберите язык:"
        },
        "welcome": {
            "uz": "👑 <b>MONARCH HUB</b> ga xush kelibsiz!\n\n<i>The Kingdom of Manhwa</i>\n\nManhwa, Manhua va Web Novel recaplarining eng yaxshi platformasi!",
            "ru": "👑 Добро пожаловать в <b>MONARCH HUB</b>!\n\n<i>Королевство Манхвы</i>\n\nЛучшая платформа рекапов Manhwa, Manhua и Web Novel!"
        },
        "profile": {
            "uz": "👤 <b>Profil</b>",
            "ru": "👤 <b>Профиль</b>"
        },
        "coins": {
            "uz": "💰 Tangalar",
            "ru": "💰 Монеты"
        },
        "premium": {
            "uz": "👑 Premium",
            "ru": "👑 Премиум"
        },
        "referral": {
            "uz": "👥 Referal",
            "ru": "👥 Реферал"
        },
        "daily": {
            "uz": "🎁 Kunlik bonus",
            "ru": "🎁 Дневной бонус"
        },
        "settings": {
            "uz": "⚙️ Sozlamalar",
            "ru": "⚙️ Настройки"
        },
        "back": {
            "uz": "◀️ Orqaga",
            "ru": "◀️ Назад"
        },
        "premium_plans": {
            "uz": "👑 <b>Monarch Premium</b>\n\n✅ Cheksiz kontent\n✅ Reklama yo'q\n✅ Erta kirish\n✅ Eksklyuziv hikoyalar\n✅ Premium badge\n\n💎 Tariflar:",
            "ru": "👑 <b>Monarch Premium</b>\n\n✅ Безлимитный контент\n✅ Без рекламы\n✅ Ранний доступ\n✅ Эксклюзивные истории\n✅ Премиум значок\n\n💎 Тарифы:"
        },
        "coins_info": {
            "uz": "💰 <b>Tanga tizimi</b>\n\nTangalar bilan:\n🔓 Premium videolarni ochish\n🔓 Eksklyuziv hikoyalar\n⭐ Vaqtinchalik premium\n\nTanga ishlash:",
            "ru": "💰 <b>Система монет</b>\n\nМонеты для:\n🔓 Разблокировать видео\n🔓 Эксклюзивные истории\n⭐ Временный премиум\n\nЗаработать монеты:"
        }
    }
    return texts.get(key, {}).get(lang, key)

# ── Keyboards ─────────────────────────────────────────────────────────────────
def lang_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇺🇿 O'zbek tili", callback_data="lang_uz")],
        [InlineKeyboardButton(text="🇷🇺 Русский язык", callback_data="lang_ru")]
    ])

def main_menu(lang: str):
    if lang == "uz":
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📺 Kontentlar", callback_data="content"),
             InlineKeyboardButton(text="👤 Profil", callback_data="profile")],
            [InlineKeyboardButton(text="💰 Tangalar", callback_data="coins"),
             InlineKeyboardButton(text="👑 Premium", callback_data="premium")],
            [InlineKeyboardButton(text="👥 Do'st taklif qilish", callback_data="referral")],
            [InlineKeyboardButton(text="🎁 Kunlik bonus", callback_data="daily"),
             InlineKeyboardButton(text="⚙️ Sozlamalar", callback_data="settings")]
        ])
    else:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📺 Контент", callback_data="content"),
             InlineKeyboardButton(text="👤 Профиль", callback_data="profile")],
            [InlineKeyboardButton(text="💰 Монеты", callback_data="coins"),
             InlineKeyboardButton(text="👑 Премиум", callback_data="premium")],
            [InlineKeyboardButton(text="👥 Пригласить друга", callback_data="referral")],
            [InlineKeyboardButton(text="🎁 Дневной бонус", callback_data="daily"),
             InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings")]
        ])

def back_keyboard(lang: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t("back", lang), callback_data="back_main")]
    ])

def premium_keyboard(lang: str):
    if lang == "uz":
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1 Oy — 29 900 so'm", callback_data="buy_1m")],
            [InlineKeyboardButton(text="3 Oy — 74 900 so'm 🔥", callback_data="buy_3m")],
            [InlineKeyboardButton(text="12 Oy — 249 900 so'm", callback_data="buy_12m")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data="back_main")]
        ])
    else:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1 Месяц — 290 ₽", callback_data="buy_1m")],
            [InlineKeyboardButton(text="3 Месяца — 690 ₽ 🔥", callback_data="buy_3m")],
            [InlineKeyboardButton(text="12 Месяцев — 1990 ₽", callback_data="buy_12m")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")]
        ])

def coins_keyboard(lang: str):
    if lang == "uz":
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎁 Kunlik bonus (+5 💰)", callback_data="daily")],
            [InlineKeyboardButton(text="👥 Do'st taklif qilish (+25 💰)", callback_data="referral")],
            [InlineKeyboardButton(text="◀️ Orqaga", callback_data="back_main")]
        ])
    else:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎁 Дневной бонус (+5 💰)", callback_data="daily")],
            [InlineKeyboardButton(text="👥 Пригласить друга (+25 💰)", callback_data="referral")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")]
        ])

# ── Handlers ──────────────────────────────────────────────────────────────────
@dp.message(CommandStart())
async def start_handler(msg: Message):
    user = await get_user(msg.from_user.id)
    if not user:
        await msg.answer(
            "👑 <b>MONARCH HUB</b>\n\n🌐 Tilni tanlang / Выберите язык:",
            reply_markup=lang_keyboard(),
            parse_mode="HTML"
        )
    else:
        lang = user["language"]
        await msg.answer(
            t("welcome", lang),
            reply_markup=main_menu(lang),
            parse_mode="HTML"
        )

@dp.callback_query(F.data.startswith("lang_"))
async def lang_handler(cb: CallbackQuery):
    lang = cb.data.split("_")[1]
    user_id = cb.from_user.id
    username = cb.from_user.username or cb.from_user.first_name
    ref_code = make_ref_code(user_id)

    await create_user(user_id, username, lang, ref_code)
    await add_coins(user_id, 10)  # Welcome bonus

    if lang == "uz":
        welcome_bonus = "🎉 Tabriklaymiz! Siz ro'yxatdan o'tdingiz!\n💰 +10 tanga sovg'a sifatida berildi!\n\n"
    else:
        welcome_bonus = "🎉 Поздравляем! Вы зарегистрировались!\n💰 +10 монет в подарок!\n\n"

    await cb.message.edit_text(
        welcome_bonus + t("welcome", lang),
        reply_markup=main_menu(lang),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "back_main")
async def back_main(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"] if user else "uz"
    await cb.message.edit_text(
        t("welcome", lang),
        reply_markup=main_menu(lang),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "profile")
async def profile_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    rank = RANKS[user["rank_level"]]
    next_rank = RANKS[min(user["rank_level"] + 1, len(RANKS) - 1)]
    next_xp = RANK_XP[min(user["rank_level"] + 1, len(RANK_XP) - 1)]

    if lang == "uz":
        text = (
            f"👤 <b>Profil</b>\n\n"
            f"🆔 ID: <code>{user['id']}</code>\n"
            f"👤 Username: @{user['username']}\n"
            f"⚔️ Daraja: <b>{rank}</b>\n"
            f"✨ XP: <b>{user['xp']}</b> / {next_xp} → {next_rank}\n"
            f"💰 Tangalar: <b>{user['coins']}</b>\n"
            f"👑 Premium: {'✅ Ha' if user['is_premium'] else '❌ Yo\\'q'}\n"
            f"📅 Ro'yxatdan o'tgan: {user['created_at'].strftime('%d.%m.%Y')}"
        )
    else:
        text = (
            f"👤 <b>Профиль</b>\n\n"
            f"🆔 ID: <code>{user['id']}</code>\n"
            f"👤 Username: @{user['username']}\n"
            f"⚔️ Ранг: <b>{rank}</b>\n"
            f"✨ XP: <b>{user['xp']}</b> / {next_xp} → {next_rank}\n"
            f"💰 Монеты: <b>{user['coins']}</b>\n"
            f"👑 Премиум: {'✅ Да' if user['is_premium'] else '❌ Нет'}\n"
            f"📅 Зарегистрирован: {user['created_at'].strftime('%d.%m.%Y')}"
        )

    await cb.message.edit_text(text, reply_markup=back_keyboard(lang), parse_mode="HTML")

@dp.callback_query(F.data == "premium")
async def premium_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    await cb.message.edit_text(
        t("premium_plans", lang),
        reply_markup=premium_keyboard(lang),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "coins")
async def coins_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    if lang == "uz":
        text = t("coins_info", lang) + f"\n\n💰 Sizning tangalaringiz: <b>{user['coins']}</b>"
    else:
        text = t("coins_info", lang) + f"\n\n💰 Ваши монеты: <b>{user['coins']}</b>"
    await cb.message.edit_text(text, reply_markup=coins_keyboard(lang), parse_mode="HTML")

@dp.callback_query(F.data == "daily")
async def daily_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    # Simple daily bonus (no time check for now)
    await add_coins(cb.from_user.id, 5)
    await add_xp(cb.from_user.id, 30)
    if lang == "uz":
        text = "🎁 <b>Kunlik bonus olindi!</b>\n\n💰 +5 tanga\n✨ +30 XP\n\nErtaga qaytib keling!"
    else:
        text = "🎁 <b>Дневной бонус получен!</b>\n\n💰 +5 монет\n✨ +30 XP\n\nВозвращайтесь завтра!"
    await cb.message.edit_text(text, reply_markup=back_keyboard(lang), parse_mode="HTML")

@dp.callback_query(F.data == "referral")
async def referral_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{user['referral_code']}"
    if lang == "uz":
        text = (
            f"👥 <b>Referal tizimi</b>\n\n"
            f"Do'stingizni taklif qiling va har biri uchun <b>+25 💰</b> oling!\n\n"
            f"🔗 Sizning havolangiz:\n<code>{ref_link}</code>\n\n"
            f"Nusxalab do'stlaringizga yuboring!"
        )
    else:
        text = (
            f"👥 <b>Реферальная система</b>\n\n"
            f"Приглашайте друзей и получайте <b>+25 💰</b> за каждого!\n\n"
            f"🔗 Ваша ссылка:\n<code>{ref_link}</code>\n\n"
            f"Скопируйте и отправьте друзьям!"
        )
    await cb.message.edit_text(text, reply_markup=back_keyboard(lang), parse_mode="HTML")

@dp.callback_query(F.data == "settings")
async def settings_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    if lang == "uz":
        text = "⚙️ <b>Sozlamalar</b>\n\nTilni o'zgartirish:"
    else:
        text = "⚙️ <b>Настройки</b>\n\nИзменить язык:"
    await cb.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🇺🇿 O'zbek tili", callback_data="change_lang_uz")],
            [InlineKeyboardButton(text="🇷🇺 Русский язык", callback_data="change_lang_ru")],
            [InlineKeyboardButton(text="◀️ Orqaga / Назад", callback_data="back_main")]
        ]),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("change_lang_"))
async def change_lang(cb: CallbackQuery):
    lang = cb.data.split("_")[-1]
    await update_lang(cb.from_user.id, lang)
    await cb.message.edit_text(
        t("welcome", lang),
        reply_markup=main_menu(lang),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "content")
async def content_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    if lang == "uz":
        text = (
            "📺 <b>Kontentlar</b>\n\n"
            "🔥 Trendda:\n"
            "• Solo Leveling — Ep 187\n"
            "• Omniscient Reader — Ep 154 👑\n"
            "• Martial Peak — Ch 3421\n\n"
            "👑 = Premium kontent\n\n"
            "<i>Tez orada to'liq kontent bazasi qo'shiladi!</i>"
        )
    else:
        text = (
            "📺 <b>Контент</b>\n\n"
            "🔥 В тренде:\n"
            "• Solo Leveling — Ep 187\n"
            "• Omniscient Reader — Ep 154 👑\n"
            "• Martial Peak — Ch 3421\n\n"
            "👑 = Премиум контент\n\n"
            "<i>Скоро добавится полная база контента!</i>"
        )
    await cb.message.edit_text(text, reply_markup=back_keyboard(lang), parse_mode="HTML")

@dp.callback_query(F.data.startswith("buy_"))
async def buy_handler(cb: CallbackQuery):
    user = await get_user(cb.from_user.id)
    lang = user["language"]
    plan = cb.data.split("_")[1]
    plans = {"1m": ("1 oy", "1 месяц"), "3m": ("3 oy", "3 месяца"), "12m": ("12 oy", "12 месяцев")}
    plan_name = plans.get(plan, ("?", "?"))
    if lang == "uz":
        text = f"💳 <b>{plan_name[0]} Premium</b>\n\nTo'lov tizimi tez orada ulanadi!\n\nHozircha admin bilan bog'laning: @admin"
    else:
        text = f"💳 <b>Премиум на {plan_name[1]}</b>\n\nСистема оплаты скоро подключится!\n\nПока свяжитесь с admin: @admin"
    await cb.message.edit_text(text, reply_markup=back_keyboard(lang), parse_mode="HTML")

# ── Main ──────────────────────────────────────────────────────────────────────
async def main():
    await init_db()
    print("✅ Monarch Hub bot ishga tushdi!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
