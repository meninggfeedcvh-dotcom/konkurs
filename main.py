import asyncio
import logging
import sqlite3
import aiosqlite
import random

import string
import os
import datetime
from typing import List, Optional, Dict
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ChatMemberUpdated
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# --- LOAD ENVIRONMENT VARIABLES ---
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = [int(i.strip()) for i in os.getenv("ADMIN_IDS", os.getenv("ADMIN_ID", "0")).split(",") if i.strip().isdigit()]
DB_NAME = os.getenv("DB_NAME", "contest_bot.db")
# If running on Render with a disk mounted at /data, use that path
if os.path.exists("/data") and os.path.isdir("/data"):
    DB_NAME = os.path.join("/data", os.path.basename(DB_NAME))


# --- TRANSLATIONS ---
LANGUAGES = {
    "uz": "🇺🇿 O'zbekcha",
    "ru": "🇷🇺 Русский",
    "en": "🇺🇸 English"
}

STRINGS = {
    "uz": {
        "welcome": "👋 Xush kelibsiz, {name}!\n\nTanlovda ishtirok etish uchun quyidagilarni bajaring:\n1. Kanallarga a'zo bo'ling.\n2. Do'stlarni taklif qiling.\n3. Sovrinlarni yuting!",
        "select_lang": "Iltimos, tilni tanlang:",
        "join_contest": "🚀 Tanlovga qo'shilish",
        "profile": "👤 Profil",
        "top": "🏆 Reyting",
        "force_join": "❌ Iltimos, barcha kanallarga a'zo bo'ling!",
        "join_channel": "📢 {index}-kanalga a'zo bo'lish",
        "i_joined": "✅ A'zo bo'ldim",
        "already_joined": "✅ Siz allaqachon tanlovdasiz! Havolangizni ulashing.",
        "referral_notify": "🎉 Havolangiz orqali kimdir qo'shildi! +1 ball.",
        "profile_text": "👤 <b>Sizning profilingiz</b>\n\n🆔 ID: <code>{user_id}</code>\n🏆 Takliflar: <b>{count}</b>\n\n🔗 Taklif havolangiz:\n<code>{link}</code>",
        "leaderboard_title": "🏆 <b>Reyting (Top 5)</b>\n\n",
        "your_rank": "\n---\n👤 Sizning o'riningiz: <b>{rank}</b> ({count} taklif)",
        "contest_stopped": "🛑 Tanlov yakunlandi. Ishtirokchilar topilmadi.",
        "winner_admin": "🛑 <b>Tanlov yakunlandi!</b> G'oliblar:\n\n",
        "winner_user": "🎊 Tabriklaymiz! Siz tanlovda {medal} o'rinni egalladingiz! ({count} taklif)\n\n🎁 Sovriningiz: {prize}",
        "lang_changed": "✅ Til muvaffaqiyatli o'zgartirildi!",
        "ref_start_notify": "👤 Sizning havolangiz orqali yangi foydalanuvchi kirdi (ID: <code>{user_id}</code>). U barcha shartlarni bajarib '🚀 Tanlovga qo'shilish' tugmasini bossa, sizga +1 ball beriladi.",
        "top_no_active": "🛑 Hozirda aktiv tanlov yo'q. Keyinroq urinib ko'ring.",
        "top_not_joined": "❌ Reytingni ko'rish uchun avval '🚀 Tanlovga qo'shilish' tugmasini bosing!",
        "no_active_contest": "🛑 Hozirda hech qanday faol tanlov yo'q!",
        "invited_by_msg": "👤 Sizni <code>{inviter_name}</code> taklif qildi! Sovrin yutish uchun '🚀 Tanlovga qo'shilish' tugmasini bosing.",
        "no_participants": "Hali ishtirokchilar yo'q.",
        "admin_welcome": "🛠 <b>Admin Panelga xush kelibsiz</b>",
        "admin_stats": "📊 Statistika",
        "admin_contest": "🏆 Tanlovni boshqarish",
        "admin_prizes": "🎁 Sovrinlar",
        "admin_channels": "📢 Kanallar",
        "admin_broadcast": "📨 Xabar yuborish",
        "admin_users": "👥 Foydalanuvchilar",
        "admin_reset": "🔄 Tanlovni yangilash",
        "admin_close": "❌ Yopish",
        "admin_back": "🔙 Orqaga",
        "back_to_menu": "🔙 Ortga qaytish",
        "admin_confirm": "⚠️ Diqqat! Ushbu amalni qaytarib bo'lmaydi. Rozimisiz?",
        "admin_yes": "✅ Ha",
        "admin_no": "❌ Yo'q",
        "admin_reset_done": "✅ Tanlov muvaffaqiyatli yangilandi!",
        "admin_broadcast_prompt": "📨 Xabarni kiriting:",
        "admin_broadcast_confirm": "⚠️ <b>Xabar namunasi:</b>\n---\n{text}",
        "admin_broadcast_done": "✅ <b>Yuborildi:</b> <code>{sent}</code> | Xatolik: <code>{failed}</code>",
        "admin_prize_prompt": "📝 {rank}-o'rin sovrini:",
        "admin_ch_prompt": "🔗 Kanal usernameni kiriting (@ bilan):",
        "admin_prize_no_set": "Sovrin belgilanmagan",
        "join_success": "🎉 Raxmat! Siz tanlovda muvaffaqiyatli qatnashyapsiz!",
        "contest_rules_title": "📜 <b>Tanlov shartlari:</b>",
        "i_agree": "✅ Roziman",
        "admin_rules_prompt": "📝 Tanlov shartlarini kiriting:",
        "admin_edit_rules": "📝 Shartlarni tahrirlash",
        "admin_rules_updated": "✅ Shartlar yangilandi!",
        "admin_gen_ch": "📢 Asosiy kanallar",
        "admin_con_ch": "🏆 Tanlov kanallari",
        "admin_add_gen": "➕ Asosiy kanal",
        "admin_add_con": "➕ Tanlov kanali",
        "admin_prizes_title": "🎁 <b>Sovrinlar boshqaruvi</b>",
        "admin_add_prize": "➕ O'rin qo'shish",
        "admin_rem_prize": "➖ Oxirgi o'rinni o'chirish",
        "admin_clear_prizes": "🧹 Sovrinlarni tozalash",
        "admin_users_title": "👥 <b>Foydalanuvchilar ro'yxati (Oxirgi 10 ta):</b>",
        "admin_no_users": "Foydalanuvchilar hali yo'q."
    },
    "ru": {
        "welcome": "👋 Добро пожаловать, {name}!\n\nДля участия в конкурсе:\n1. Подпишитесь на каналы.\n2. Приглашайте друзей.\n3. Выигрывайте призы!",
        "select_lang": "Пожалуйста, выберите язык:",
        "join_contest": "🚀 Участвовать",
        "profile": "👤 Профиль",
        "top": "🏆 Топ",
        "force_join": "❌ Пожалуйста, подпишитесь на все каналы!",
        "join_channel": "📢 Подписаться на {index}-й канал",
        "i_joined": "✅ Я подписался",
        "already_joined": "✅ Вы уже участвуете в конкурсе! Делитесь ссылкой.",
        "referral_notify": "🎉 Кто-то присоединился по вашей ссылке! +1 балл.",
        "profile_text": "👤 **Ваш профиль**\n\n🆔 ID: `{user_id}`\n🏆 Рефералы: **{count}**\n\n🔗 Ваша ссылка:\n`{link}`",
        "leaderboard_title": "🏆 **Рейтинг (Топ-5)**\n\n",
        "your_rank": "\n---\n👤 Ваша позиция: **{rank}** ({count} реф.)",
        "contest_stopped": "🛑 Конкурс завершен. Участники не найдены.",
        "winner_admin": "🛑 **Конкурс завершен!** Победители:\n\n",
        "winner_user": "🎊 Поздравляем! Вы заняли {medal} место в конкурсе! ({count} реф.)\n\n🎁 Ваш приз: {prize}",
        "lang_changed": "✅ Язык успешно изменен!",
        "ref_start_notify": "👤 По вашей ссылке зашел новый пользователь (ID: `{user_id}`). Когда он выполнит все условия и нажмет '🚀 Участвовать', вы получите +1 балл.",
        "top_no_active": "🛑 В данный момент активных конкурсов нет.",
        "top_not_joined": "❌ Чтобы увидеть рейтинг, сначала нажмите '🚀 Участвовать'!",
        "no_active_contest": "🛑 В настоящее время нет активных конкурсов!",
        "invited_by_msg": "👤 Вас пригласил `{inviter_name}`! Нажмите '🚀 Участвовать', чтобы выиграть приз.",
        "no_participants": "Участников пока нет.",
        "admin_welcome": "🛠 **Добро пожаловать в админ-панель**",
        "admin_stats": "📊 Статистика",
        "admin_contest": "🏆 Управление конкурсом",
        "admin_prizes": "🎁 Призы",
        "admin_channels": "📢 Каналы",
        "admin_broadcast": "📨 Рассылка",
        "admin_users": "👥 Пользователи",
        "admin_reset": "🔄 Начать новый сезон",
        "admin_close": "❌ Закрыть",
        "admin_back": "🔙 Назад",
        "back_to_menu": "🔙 Назад",
        "admin_confirm": "⚠️ Вы уверены?",
        "admin_yes": "✅ Да",
        "admin_no": "❌ Нет",
        "admin_reset_done": "✅ Конкурс обновлен!",
        "admin_broadcast_prompt": "📨 Введите сообщение:",
        "admin_broadcast_confirm": "⚠️ **Предпросмотр:**\n---\n{text}",
        "admin_broadcast_done": "✅ **Отправлено:** `{sent}` | Ошибки: `{failed}`",
        "admin_prize_prompt": "📝 Приз за {rank} место:",
        "admin_ch_prompt": "🔗 Введите username канала (@):",
        "admin_prize_no_set": "Приз не установлен",
        "join_success": "🎉 Спасибо! Вы успешно участвуете в конкурсе!",
        "contest_rules_title": "📜 **Условия конкурса:**",
        "i_agree": "✅ Согласен",
        "admin_rules_prompt": "📝 Текст условий конкурса:",
        "admin_edit_rules": "📝 Редактировать условия",
        "admin_rules_updated": "✅ Условия обновлены!",
        "admin_gen_ch": "📢 Основные каналы",
        "admin_con_ch": "🏆 Конкурсные каналы",
        "admin_add_gen": "➕ Основной канал",
        "admin_add_con": "➕ Конкурсный канал",
        "admin_prizes_title": "🎁 **Управление призами**",
        "admin_add_prize": "➕ Добавить место",
        "admin_rem_prize": "➖ Удалить последнее место",
        "admin_clear_prizes": "🧹 Очистить призы",
        "admin_users_title": "👥 **Список пользователей (Последние 10):**",
        "admin_no_users": "Пользователей пока нет."
    },
    "en": {
        "welcome": "👋 Welcome, {name}!\n\nTo participate in the contest:\n1. Join our channels.\n2. Invite your friends.\n3. Win amazing prizes!",
        "select_lang": "Please select your language:",
        "join_contest": "🚀 Join Contest",
        "profile": "👤 Profile",
        "top": "🏆 Leaderboard",
        "force_join": "❌ Please join all required channels!",
        "join_channel": "📢 Join channel #{index}",
        "i_joined": "✅ I Joined",
        "already_joined": "✅ You are already in the contest! Share your link.",
        "referral_notify": "🎉 Someone joined via your link! You gained +1 point.",
        "profile_text": "👤 **Your Profile**\n\n🆔 ID: `{user_id}`\n🏆 Referrals: **{count}**\n\n🔗 Your Referral Link:\n`{link}`",
        "leaderboard_title": "🏆 **Leaderboard (Top 5)**\n\n",
        "your_rank": "\n---\n👤 Your Position: **{rank}** ({count} refs)",
        "contest_stopped": "🛑 Contest stopped. No participants found.",
        "winner_admin": "🛑 **Contest STOPPED!** Winners:\n\n",
        "winner_user": "🎊 Congratulations! You took {medal} place in the contest! ({count} refs)\n\n🎁 Your prize: {prize}",
        "lang_changed": "✅ Language updated successfully!",
        "ref_start_notify": "👤 A new user joined via your link (ID: `{user_id}`). You will get +1 point after they complete all tasks and click '🚀 Join Contest'.",
        "top_no_active": "🛑 There is no active contest right now.",
        "top_not_joined": "❌ To see the leaderboard, first click '🚀 Join Contest'!",
        "no_active_contest": "🛑 There are no active contests right now!",
        "invited_by_msg": "👤 You were invited by `{inviter_name}`! Click '🚀 Join Contest' to win prizes.",
        "no_participants": "No participants yet.",
        "admin_welcome": "🛠 **Welcome to Admin Panel**",
        "admin_stats": "📊 Statistics",
        "admin_contest": "🏆 Manage Contest",
        "admin_prizes": "🎁 Manage Prizes",
        "admin_channels": "📢 Manage Channels",
        "admin_broadcast": "📨 Broadcast",
        "admin_users": "👥 Users List",
        "admin_reset": "🔄 Reset Season",
        "admin_close": "❌ Close",
        "admin_back": "🔙 Back",
        "back_to_menu": "🔙 Back",
        "admin_confirm": "⚠️ Are you sure?",
        "admin_yes": "✅ Yes",
        "admin_no": "❌ No",
        "admin_reset_done": "✅ Contest updated!",
        "admin_broadcast_prompt": "📨 Enter message:",
        "admin_broadcast_confirm": "⚠️ **Preview:**\n---\n{text}",
        "admin_broadcast_done": "✅ **Sent:** `{sent}` | Failed: `{failed}`",
        "admin_prize_prompt": "📝 Prize for {rank} place:",
        "admin_ch_prompt": "🔗 Enter username (@):",
        "admin_prize_no_set": "No prize set",
        "join_success": "🎉 Thank you! You are now successfully participating!",
        "contest_rules_title": "📜 **Contest Terms:**",
        "i_agree": "✅ I Agree",
        "admin_rules_prompt": "📝 Contest rules text:",
        "admin_edit_rules": "📝 Edit Rules",
        "admin_rules_updated": "✅ Rules updated!",
        "admin_gen_ch": "📢 General Channels",
        "admin_con_ch": "🏆 Contest Channels",
        "admin_add_gen": "➕ General Channel",
        "admin_add_con": "➕ Contest Channel",
        "admin_prizes_title": "🎁 **Prizes Management**",
        "admin_add_prize": "➕ Add Prize Rank",
        "admin_rem_prize": "➖ Remove Last Rank",
        "admin_clear_prizes": "🧹 Clear All Prizes",
        "admin_users_title": "👥 **Users List (Last 10):**",
        "admin_no_users": "No users found yet."
    }
}

# --- LOGGING SETUP ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- DATABASE SYSTEM ---
class Database:
    def __init__(self, db_name: str):
        self.db_name = db_name
        self.conn = None

    async def connect(self):
        self.conn = await aiosqlite.connect(self.db_name)
        self.conn.row_factory = aiosqlite.Row
        await self.create_tables()

    async def create_tables(self):
        await self.conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                referral_code TEXT UNIQUE,
                invited_by INTEGER,
                referrals_count INTEGER DEFAULT 0,
                is_participant INTEGER DEFAULT 0,
                is_counted INTEGER DEFAULT 0,
                joined_channels INTEGER DEFAULT 0,
                language TEXT
            )
        ''')
        async with self.conn.execute("PRAGMA table_info(users)") as cursor:
            cols = [c[1] for c in await cursor.fetchall()]
        if 'is_participant' not in cols: await self.conn.execute("ALTER TABLE users ADD COLUMN is_participant INTEGER DEFAULT 0")
        if 'is_counted' not in cols: await self.conn.execute("ALTER TABLE users ADD COLUMN is_counted INTEGER DEFAULT 0")
        if 'joined_channels' not in cols: await self.conn.execute("ALTER TABLE users ADD COLUMN joined_channels INTEGER DEFAULT 0")
        if 'language' not in cols: await self.conn.execute("ALTER TABLE users ADD COLUMN language TEXT")
            
        await self.conn.execute('CREATE TABLE IF NOT EXISTS channels (channel_id TEXT PRIMARY KEY, is_contest INTEGER DEFAULT 0)')
        async with self.conn.execute("PRAGMA table_info(channels)") as cursor:
            ch_cols = [c[1] for c in await cursor.fetchall()]
        if 'is_contest' not in ch_cols: await self.conn.execute("ALTER TABLE channels ADD COLUMN is_contest INTEGER DEFAULT 0")

        await self.conn.execute('CREATE TABLE IF NOT EXISTS contest (id INTEGER PRIMARY KEY, is_active INTEGER DEFAULT 0, description TEXT, start_time TEXT)')
        async with self.conn.execute("PRAGMA table_info(contest)") as cursor:
            c_cols = [c[1] for c in await cursor.fetchall()]
        if 'description' not in c_cols: await self.conn.execute("ALTER TABLE contest ADD COLUMN description TEXT")
        if 'start_time' not in c_cols: await self.conn.execute("ALTER TABLE contest ADD COLUMN start_time TEXT")

        await self.conn.execute('CREATE TABLE IF NOT EXISTS prizes (rank INTEGER PRIMARY KEY, prize_text TEXT)')
        for i in range(1, 4):
            await self.conn.execute("INSERT OR IGNORE INTO prizes (rank, prize_text) VALUES (?, ?)", (i, "Sovrin belgilanmagan"))
            
        await self.conn.execute("INSERT OR IGNORE INTO contest (id, is_active) VALUES (1, 0)")
        
        # --- ADD PERFORMANCE INDEXES ---
        await self.conn.execute("CREATE INDEX IF NOT EXISTS idx_users_invited_by ON users(invited_by)")
        await self.conn.execute("CREATE INDEX IF NOT EXISTS idx_users_participant ON users(is_participant)")
        await self.conn.execute("CREATE INDEX IF NOT EXISTS idx_users_referrals ON users(referrals_count)")
        
        await self.conn.commit()

    async def get_user(self, user_id: int):
        async with self.conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
            return await cursor.fetchone()

    async def register_user(self, user_id: int, username: str, invited_by: Optional[int] = None):
        if await self.get_user(user_id): return False
        ref_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        await self.conn.execute("INSERT INTO users (user_id, username, referral_code, invited_by) VALUES (?, ?, ?, ?)",
                       (user_id, username, ref_code, invited_by))
        await self.conn.commit()
        return True

    async def set_language(self, user_id: int, lang: str):
        await self.conn.execute("UPDATE users SET language = ? WHERE user_id = ?", (lang, user_id))
        await self.conn.commit()

    async def set_participant(self, user_id: int):
        await self.conn.execute("UPDATE users SET is_participant = 1, joined_channels = 1 WHERE user_id = ?", (user_id,))
        await self.conn.commit()

    async def update_inviter(self, user_id: int, inviter_id: int):
        await self.conn.execute("UPDATE users SET invited_by = ? WHERE user_id = ? AND invited_by IS NULL", (inviter_id, user_id))
        await self.conn.commit()

    async def mark_counted(self, user_id: int):
        await self.conn.execute("UPDATE users SET is_counted = 1 WHERE user_id = ?", (user_id,))
        await self.conn.commit()

    async def increment_referral(self, inviter_id: int):
        await self.conn.execute("UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = ?", (inviter_id,))
        await self.conn.commit()

    async def get_channels_rows(self):
        async with self.conn.execute("SELECT * FROM channels") as cursor:
            return await cursor.fetchall()

    async def add_channel(self, channel_id: str, is_contest: bool = False):
        await self.conn.execute("INSERT OR IGNORE INTO channels (channel_id, is_contest) VALUES (?, ?)", (channel_id, 1 if is_contest else 0))
        await self.conn.commit()

    async def remove_channel(self, channel_id: str):
        await self.conn.execute("DELETE FROM channels WHERE channel_id = ?", (channel_id,))
        await self.conn.commit()

    async def is_contest_active(self):
        async with self.conn.execute("SELECT is_active FROM contest WHERE id = 1") as cursor:
            res = await cursor.fetchone()
            return res['is_active'] == 1 if res else False

    async def set_contest_active(self, active: bool):
        now = datetime.datetime.now().isoformat() if active else None
        await self.conn.execute("UPDATE contest SET is_active = ?, start_time = ? WHERE id = 1", (1 if active else 0, now))
        await self.conn.commit()

    async def get_contest_data(self):
        async with self.conn.execute("SELECT * FROM contest WHERE id = 1") as cursor:
            return await cursor.fetchone()

    async def update_contest_description(self, text: str):
        await self.conn.execute("UPDATE contest SET description = ? WHERE id = 1", (text,))
        await self.conn.commit()

    async def get_prizes_rows(self):
        async with self.conn.execute("SELECT * FROM prizes ORDER BY rank ASC") as cursor:
            return await cursor.fetchall()

    async def add_prize_rank(self):
        async with self.conn.execute("SELECT MAX(rank) FROM prizes") as cursor:
            max_r = (await cursor.fetchone())[0] or 0
        await self.conn.execute("INSERT INTO prizes (rank, prize_text) VALUES (?, ?)", (max_r + 1, "Sovrin belgilanmagan"))
        await self.conn.commit()

    async def remove_prize_rank(self):
        async with self.conn.execute("SELECT MAX(rank) FROM prizes") as cursor:
            max_r = (await cursor.fetchone())[0]
        if max_r and max_r > 1:
            await self.conn.execute("DELETE FROM prizes WHERE rank = ?", (max_r,))
            await self.conn.commit()

    async def clear_prizes(self):
        await self.conn.execute("UPDATE prizes SET prize_text = 'Sovrin belgilanmagan'")
        await self.conn.commit()

    async def get_prizes(self, lang: str = "en"):
        rows = await self.get_prizes_rows()
        return {r['rank']: (r['prize_text'] if r['prize_text'] != "Sovrin belgilanmagan" else STRINGS[lang]["admin_prize_no_set"]) for r in rows}

    async def set_prize(self, rank: int, text: str):
        await self.conn.execute("UPDATE prizes SET prize_text = ? WHERE rank = ?", (text, rank))
        await self.conn.commit()

    async def get_top_users(self, limit: int = 5):
        async with self.conn.execute("SELECT username, referrals_count, user_id FROM users WHERE is_participant = 1 ORDER BY referrals_count DESC, user_id ASC LIMIT ?", (limit,)) as cursor:
            return await cursor.fetchall()

    async def get_user_rank(self, user_id: int):
        async with self.conn.execute("""
            SELECT count(*) + 1 FROM users 
            WHERE is_participant = 1 AND (referrals_count > (SELECT referrals_count FROM users WHERE user_id = ?)
            OR (referrals_count = (SELECT referrals_count FROM users WHERE user_id = ?) AND user_id < ?))
        """, (user_id, user_id, user_id)) as cursor:
            return (await cursor.fetchone())[0]

    async def get_user_by_ref_code(self, ref_code: str):
        async with self.conn.execute("SELECT user_id FROM users WHERE referral_code = ?", (ref_code,)) as cursor:
            res = await cursor.fetchone()
            return res['user_id'] if res else None

    async def get_total_stats(self):
        async with self.conn.execute("SELECT COUNT(*), SUM(referrals_count), (SELECT COUNT(*) FROM users WHERE is_participant = 1) FROM users") as cursor:
            return await cursor.fetchone()

    async def reset_contest(self):
        await self.conn.execute("UPDATE users SET referrals_count = 0, is_participant = 0, is_counted = 0, joined_channels = 0")
        await self.conn.commit()

    async def get_recent_users(self, limit: int = 10):
        async with self.conn.execute("SELECT user_id, username FROM users ORDER BY user_id DESC LIMIT ?", (limit,)) as cursor:
            return await cursor.fetchall()

    async def get_all_user_ids(self):
        async with self.conn.execute("SELECT user_id FROM users") as cursor:
            return [row['user_id'] for row in await cursor.fetchall()]


db = Database(DB_NAME)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- FSM STATES ---
class AdminStates(StatesGroup):
    waiting_for_prize = State()
    waiting_for_channel = State()
    waiting_for_broadcast = State()
    confirm_broadcast = State()
    confirm_reset = State()
    waiting_for_rules = State()

# --- HELPERS ---
def get_lang_kb():
    builder = InlineKeyboardBuilder()
    for code, name in LANGUAGES.items():
        builder.row(InlineKeyboardButton(text=name, callback_data=f"set_lang_{code}"))
    return builder.as_markup()

def get_main_keyboard(lang: str):
    lt = STRINGS.get(lang, STRINGS["en"])
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=lt["join_contest"], callback_data="join_contest"))
    builder.row(
        InlineKeyboardButton(text=lt["profile"], callback_data="profile"),
        InlineKeyboardButton(text=lt["top"], callback_data="top")
    )
    return builder.as_markup()

# --- ADMIN KEYBOARDS ---
def get_admin_kb(lang: str):
    lt = STRINGS.get(lang, STRINGS["en"])
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=lt["admin_stats"], callback_data="admin_stats"))
    builder.row(
        InlineKeyboardButton(text=lt["admin_contest"], callback_data="admin_contest"),
        InlineKeyboardButton(text=lt["admin_prizes"], callback_data="admin_prizes")
    )
    builder.row(
        InlineKeyboardButton(text=lt["admin_channels"], callback_data="admin_channels"),
        InlineKeyboardButton(text=lt["admin_broadcast"], callback_data="admin_broadcast")
    )
    builder.row(InlineKeyboardButton(text=lt["admin_users"], callback_data="admin_users"))
    builder.row(InlineKeyboardButton(text=lt["admin_reset"], callback_data="admin_reset_confirm"))
    builder.row(InlineKeyboardButton(text=lt["admin_close"], callback_data="admin_close"))
    return builder.as_markup()

def get_back_admin_kb(lang: str):
    lt = STRINGS.get(lang, STRINGS["en"])
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=lt["admin_back"], callback_data="admin_main"))
    return builder.as_markup()

async def check_subs(user_id: int) -> bool:
    is_active = await db.is_contest_active()
    rows = await db.get_channels_rows()
    for row in rows:
        if row['is_contest'] == 1 and not is_active: continue
        ch = row['channel_id']

        try:
            m = await bot.get_chat_member(chat_id=ch, user_id=user_id)
            if m.status in ["left", "kicked"]: return False
        except: return False
    return True

# --- HANDLERS ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, command: CommandObject):
    user_id = message.from_user.id; username = message.from_user.username or f"User_{user_id}"; args = command.args; invited_by = None
    if args and args.startswith("ref_"):
        try:
            v = args.replace("ref_", "")
            if v.isdigit(): invited_by = int(v)
            else: invited_by = await db.get_user_by_ref_code(v)
        except: pass
    is_new = await db.register_user(user_id, username, invited_by); user = await db.get_user(user_id)
    if not user: return await message.answer("Error")
    if not is_new and not user['invited_by'] and invited_by and invited_by != user_id: await db.update_inviter(user_id, invited_by)
    if invited_by and invited_by != user_id:
        inviter = await db.get_user(invited_by)
        if inviter and inviter['language']:
            try: await bot.send_message(invited_by, STRINGS[inviter['language']]["ref_start_notify"].format(user_id=user_id), parse_mode="Markdown")
            except: pass
    if not user['language'] or user['language'] not in LANGUAGES:
        return await message.answer(STRINGS["en"]["select_lang"], reply_markup=get_lang_kb())
    lang = user['language']
    if not await check_subs(user_id):
        rows = await db.get_channels_rows(); is_active = await db.is_contest_active(); builder = InlineKeyboardBuilder(); idx = 1
        for r in rows:
            if r['is_contest'] == 1 and not is_active: continue
            builder.row(InlineKeyboardButton(text=STRINGS[lang]["join_channel"].format(index=idx), url=f"https://t.me/{r['channel_id'][1:]}"))
            idx += 1
        builder.row(InlineKeyboardButton(text=STRINGS[lang]["i_joined"], callback_data="check_subs"))
        return await message.answer(STRINGS[lang]["force_join"], reply_markup=builder.as_markup())
    logger.info(f"User {user_id} started bot with {lang}"); welcome_text = STRINGS[lang]["welcome"].format(name=message.from_user.full_name)
    if invited_by and invited_by != user_id:
        i = await db.get_user(invited_by); inv_name = i['username'] or f"id{invited_by}"; welcome_text = STRINGS[lang]["invited_by_msg"].format(inviter_name=inv_name) + "\n\n" + welcome_text
    await message.answer(welcome_text, reply_markup=get_main_keyboard(lang))

@dp.message(Command("lang"))
async def cmd_lang(message: types.Message):
    await message.answer(STRINGS["en"]["select_lang"], reply_markup=get_lang_kb())

@dp.callback_query(F.data.startswith("set_lang_"))
async def cb_set_lang(callback: types.CallbackQuery):
    lang = callback.data.replace("set_lang_", ""); await db.set_language(callback.from_user.id, lang)
    await callback.message.edit_text(STRINGS[lang]["lang_changed"])
    await callback.message.answer(STRINGS[lang]["welcome"].format(name=callback.from_user.full_name), reply_markup=get_main_keyboard(lang))
    await callback.answer()

# --- ADMIN PANEL HANDLERS ---
@dp.message(Command("admin"), F.from_user.id.in_(ADMIN_IDS))
async def cmd_admin(message: types.Message):
    u = await db.get_user(message.from_user.id); lang = u['language'] or "en"
    await message.answer(STRINGS[lang]["admin_welcome"], reply_markup=get_admin_kb(lang))

@dp.callback_query(F.data == "admin_main", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_main(callback: types.CallbackQuery, state: FSMContext):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"
    await state.clear(); await callback.message.edit_text(STRINGS[lang]["admin_welcome"], reply_markup=get_admin_kb(lang))
    await callback.answer()

@dp.callback_query(F.data == "admin_stats", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_stats(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; s = await db.get_total_stats(); act = "✅ ON" if await db.is_contest_active() else "❌ OFF"
    t = f"📊 <b>Statistika</b>\n\n👥 Hammasi: <code>{s[0]}</code>\n🚀 Ishtirokchilar: <code>{s[2]}</code>\n🏆 Takliflar: <code>{s[1] or 0}</code>\n📅 Tanlov: <b>{act}</b>"
    await callback.message.edit_text(t, parse_mode="HTML", reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.callback_query(F.data == "admin_contest", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_contest(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; is_act = await db.is_contest_active()
    t = f"🏆 <b>Tanlov</b>\nStatus: {'ON' if is_act else 'OFF'}"
    b = InlineKeyboardBuilder()
    if is_act: b.row(InlineKeyboardButton(text="⏹ Stop", callback_data="admin_stop_contest"))
    else: b.row(InlineKeyboardButton(text="▶️ Start", callback_data="admin_start_contest"))
    b.row(InlineKeyboardButton(text=STRINGS[lang]["admin_edit_rules"], callback_data="admin_edit_rules")).row(InlineKeyboardButton(text=STRINGS[lang]["admin_back"], callback_data="admin_main"))
    await callback.message.edit_text(t, reply_markup=b.as_markup()); await callback.answer()

@dp.callback_query(F.data == "admin_edit_rules", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_edit_rules(callback: types.CallbackQuery, state: FSMContext):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; await state.set_state(AdminStates.waiting_for_rules)
    await callback.message.edit_text(STRINGS[lang]["admin_rules_prompt"], reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.message(AdminStates.waiting_for_rules, F.from_user.id.in_(ADMIN_IDS))
async def msg_save_rules(message: types.Message, state: FSMContext):
    u = await db.get_user(message.from_user.id); lang = u['language'] or "en"
    await db.update_contest_description(message.text); await state.clear(); await message.answer(STRINGS[lang]["admin_rules_updated"], reply_markup=get_admin_kb(lang))

@dp.callback_query(F.data == "admin_start_contest", F.from_user.id.in_(ADMIN_IDS))
async def cb_start_contest(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; await db.set_contest_active(True)
    await callback.message.edit_text("🚀 Started!", reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.callback_query(F.data == "admin_stop_contest", F.from_user.id.in_(ADMIN_IDS))
async def cb_stop_contest(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; await db.set_contest_active(False)
    rows = await db.get_prizes_rows(); num = len(rows); top = await db.get_top_users(num); prizes = await db.get_prizes(lang)
    if not top: 
        await callback.message.edit_text(STRINGS[lang]["contest_stopped"], reply_markup=get_back_admin_kb(lang))
        return await callback.answer()
    t = STRINGS[lang]["winner_admin"]; m = ["🥇", "🥈", "🥉"] + [f"{i+4}." for i in range(100)]
    for i, row in enumerate(top):
        prize = prizes.get(i+1, "-"); t += f"{m[i]} @{row['username']} — {row['referrals_count']}\n"
        try: await bot.send_message(row['user_id'], STRINGS[lang]["winner_user"].format(medal=m[i], count=row['referrals_count'], prize=prize))
        except: pass
    await callback.message.edit_text(t, parse_mode="HTML", reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.callback_query(F.data == "admin_prizes", F.from_user.id.in_(ADMIN_IDS))
async def cb_advanced_prizes(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; rows = await db.get_prizes_rows(); lt = STRINGS[lang]
    text = f"{lt['admin_prizes_title']}\n\n"
    medals = ["🥇", "🥈", "🥉"] + [f"{i+4}." for i in range(100)]
    builder = InlineKeyboardBuilder()
    for i, r in enumerate(rows):
        p_text = r['prize_text'] if r['prize_text'] != "Sovrin belgilanmagan" else lt["admin_prize_no_set"]
        text += f"{medals[i]} {p_text}\n"
        builder.row(InlineKeyboardButton(text=f"✏️ {medals[i]} Edit", callback_data=f"edit_prize_{r['rank']}"))
    builder.row(InlineKeyboardButton(text=lt["admin_add_prize"], callback_data="prize_add_rank"))
    if len(rows) > 1: builder.row(InlineKeyboardButton(text=lt["admin_rem_prize"], callback_data="prize_rem_rank"))
    builder.row(InlineKeyboardButton(text=lt["admin_clear_prizes"], callback_data="prize_clear_all"))
    builder.row(InlineKeyboardButton(text=lt["admin_back"], callback_data="admin_main"))
    await callback.message.edit_text(text, reply_markup=builder.as_markup()); await callback.answer()

@dp.callback_query(F.data == "prize_add_rank", F.from_user.id.in_(ADMIN_IDS))
async def cb_prize_add(callback: types.CallbackQuery):
    await db.add_prize_rank(); await cb_advanced_prizes(callback)

@dp.callback_query(F.data == "prize_rem_rank", F.from_user.id.in_(ADMIN_IDS))
async def cb_prize_rem(callback: types.CallbackQuery):
    await db.remove_prize_rank(); await cb_advanced_prizes(callback)

@dp.callback_query(F.data == "prize_clear_all", F.from_user.id.in_(ADMIN_IDS))
async def cb_prize_clear(callback: types.CallbackQuery):
    await db.clear_prizes(); await cb_advanced_prizes(callback)

@dp.callback_query(F.data.startswith("edit_prize_"), F.from_user.id.in_(ADMIN_IDS))
async def cb_edit_prize(callback: types.CallbackQuery, state: FSMContext):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; rank = int(callback.data.replace("edit_prize_", ""))
    await state.update_data(edit_rank=rank); await state.set_state(AdminStates.waiting_for_prize)
    await callback.message.edit_text(STRINGS[lang]["admin_prize_prompt"].format(rank=rank), reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.message(AdminStates.waiting_for_prize, F.from_user.id.in_(ADMIN_IDS))
async def msg_save_prize(message: types.Message, state: FSMContext):
    u = await db.get_user(message.from_user.id); lang = u['language'] or "en"; data = await state.get_data(); rank = data['edit_rank']
    await db.set_prize(rank, message.text); await state.clear(); await message.answer("✅ OK", reply_markup=get_admin_kb(lang))

@dp.callback_query(F.data == "admin_channels", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_channels(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; rows = await db.get_channels_rows()
    gen = [r['channel_id'] for r in rows if r['is_contest'] == 0]; con = [r['channel_id'] for r in rows if r['is_contest'] == 1]
    text = f"📢 <b>{STRINGS[lang]['admin_gen_ch']}</b>\n" + ("\n".join(gen) if gen else "-") + f"\n\n🏆 <b>{STRINGS[lang]['admin_con_ch']}</b>\n" + ("\n".join(con) if con else "-")
    b = InlineKeyboardBuilder().row(InlineKeyboardButton(text=STRINGS[lang]["admin_add_gen"], callback_data="add_ch_gen")).row(InlineKeyboardButton(text=STRINGS[lang]["admin_add_con"], callback_data="add_ch_con"))
    if rows: b.row(InlineKeyboardButton(text="➖ Remove", callback_data="admin_remove_channel_list"))
    b.row(InlineKeyboardButton(text=STRINGS[lang]["admin_back"], callback_data="admin_main"))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=b.as_markup()); await callback.answer()

@dp.callback_query(F.data.startswith("add_ch_"), F.from_user.id.in_(ADMIN_IDS))
async def cb_add_ch_type(callback: types.CallbackQuery, state: FSMContext):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; is_con = 1 if callback.data == "add_ch_con" else 0
    await state.update_data(is_contest=is_con); await state.set_state(AdminStates.waiting_for_channel)
    await callback.message.edit_text(STRINGS[lang]["admin_ch_prompt"], reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.message(AdminStates.waiting_for_channel, F.from_user.id.in_(ADMIN_IDS))
async def msg_save_ch(message: types.Message, state: FSMContext):
    if not message.text.startswith("@"): return await message.answer("❌ Error")
    data = await state.get_data(); await db.add_channel(message.text.strip(), is_contest=bool(data.get('is_contest', 0)))
    u = await db.get_user(message.from_user.id); lang = u['language'] or "en"
    await state.clear(); await message.answer("✅ OK", reply_markup=get_admin_kb(lang))

@dp.callback_query(F.data == "admin_remove_channel_list", F.from_user.id.in_(ADMIN_IDS))
async def cb_rem_ch_list(callback: types.CallbackQuery):
    b = InlineKeyboardBuilder(); rows = await db.get_channels_rows()
    for r in rows: b.row(InlineKeyboardButton(text=f"❌ {r['channel_id']}", callback_data=f"del_ch_{r['channel_id']}"))
    b.row(InlineKeyboardButton(text="🔙", callback_data="admin_channels")); await callback.message.edit_text("Select:", reply_markup=b.as_markup())
    await callback.answer()

@dp.callback_query(F.data.startswith("del_ch_"), F.from_user.id.in_(ADMIN_IDS))
async def cb_del_ch(callback: types.CallbackQuery):
    ch = callback.data.replace("del_ch_", ""); await db.remove_channel(ch); await cb_admin_channels(callback)

@dp.callback_query(F.data == "admin_broadcast", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_broadcast(callback: types.CallbackQuery, state: FSMContext):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; await state.set_state(AdminStates.waiting_for_broadcast)
    await callback.message.edit_text(STRINGS[lang]["admin_broadcast_prompt"], reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.message(AdminStates.waiting_for_broadcast, F.from_user.id.in_(ADMIN_IDS))
async def msg_broadcast_preview(message: types.Message, state: FSMContext):
    u = await db.get_user(message.from_user.id); lang = u['language'] or "en"; await state.update_data(msg=message.text); await state.set_state(AdminStates.confirm_broadcast)
    b = InlineKeyboardBuilder().row(InlineKeyboardButton(text=STRINGS[lang]["admin_yes"], callback_data="confirm_send")).row(InlineKeyboardButton(text=STRINGS[lang]["admin_no"], callback_data="admin_main"))
    await message.answer(STRINGS[lang]["admin_broadcast_confirm"].format(text=message.text), parse_mode="Markdown", reply_markup=b.as_markup())

@dp.callback_query(F.data == "confirm_send", F.from_user.id.in_(ADMIN_IDS))
async def cb_send_broadcast(callback: types.CallbackQuery, state: FSMContext):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; data = await state.get_data(); msg = data['msg']
    await state.clear(); users = await db.get_all_user_ids(); sent, failed = 0, 0
    for uid in users:
        try: await bot.send_message(uid, msg); sent += 1
        except: failed += 1
        await asyncio.sleep(0.05) # Anti-flood delay
    await callback.message.edit_text(STRINGS[lang]["admin_broadcast_done"].format(sent=sent, failed=failed), reply_markup=get_back_admin_kb(lang))

@dp.callback_query(F.data == "admin_users", F.from_user.id.in_(ADMIN_IDS))
async def cb_admin_users(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; lt = STRINGS[lang]
    stats = await db.get_total_stats()
    recent = await db.get_recent_users(10)
    text = f"👥 <b>{lt['admin_users_title']}</b>\n\n"
    text += f"Barcha foydalanuvchilar: <code>{stats[0]}</code>\n\n"
    if not recent: text += lt["admin_no_users"]
    else:
        for r in recent:
            u_name = r['username'] or 'no_user'
            text += f"• <code>{r['user_id']}</code> — @{u_name}\n"
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.callback_query(F.data == "admin_reset_confirm", F.from_user.id.in_(ADMIN_IDS))
async def cb_reset_conf(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; b = InlineKeyboardBuilder().row(InlineKeyboardButton(text=STRINGS[lang]["admin_yes"], callback_data="admin_reset_do")).row(InlineKeyboardButton(text=STRINGS[lang]["admin_no"], callback_data="admin_main"))
    await callback.message.edit_text(STRINGS[lang]["admin_confirm"], reply_markup=b.as_markup()); await callback.answer()

@dp.callback_query(F.data == "admin_reset_do", F.from_user.id.in_(ADMIN_IDS))
async def cb_reset_do(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; await db.reset_contest(); await callback.message.edit_text(STRINGS[lang]["admin_reset_done"], reply_markup=get_back_admin_kb(lang))
    await callback.answer()

@dp.callback_query(F.data == "admin_close", F.from_user.id.in_(ADMIN_IDS))
async def cb_close(callback: types.CallbackQuery): 
    await callback.message.delete(); await callback.answer()

# --- USER HANDLERS ---
@dp.callback_query(F.data == "check_subs")
async def cb_check_subs(callback: types.CallbackQuery):
    u_id = callback.from_user.id; u = await db.get_user(u_id); lang = u['language'] or "en"; lt = STRINGS[lang]
    if not await check_subs(u_id):
        return await callback.answer(lt["force_join"], show_alert=True)
    await callback.message.edit_text(lt["welcome"].format(name=callback.from_user.full_name), reply_markup=get_main_keyboard(lang))
    await callback.answer()

@dp.callback_query(F.data == "join_contest")
async def cb_join_contest(callback: types.CallbackQuery):
    u_id = callback.from_user.id; u = await db.get_user(u_id); lang = u['language'] or "en"; lt = STRINGS[lang]
    if not await db.is_contest_active():
        await callback.answer(lt["no_active_contest"], show_alert=True)
        return
    c = await db.get_contest_data(); rules = c['description'] or "..."; t = f"{lt['contest_rules_title']}\n\n{rules}"
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text=lt["i_agree"], callback_data="agree_rules"))
    b.row(InlineKeyboardButton(text=lt["back_to_menu"], callback_data="check_subs"))
    await callback.message.edit_text(t, reply_markup=b.as_markup()); await callback.answer()

@dp.callback_query(F.data == "agree_rules")
async def cb_agree_rules(callback: types.CallbackQuery):
    u_id = callback.from_user.id; u = await db.get_user(u_id); lang = u['language'] or "en"; lt = STRINGS[lang]
    if not await check_subs(u_id):
        rows = await db.get_channels_rows(); is_act = await db.is_contest_active(); b = InlineKeyboardBuilder(); idx = 1
        for r in rows:
            if r['is_contest'] == 1 and not is_act: continue
            b.row(InlineKeyboardButton(text=lt["join_channel"].format(index=idx), url=f"https://t.me/{r['channel_id'][1:]}"))
            idx += 1
        b.row(InlineKeyboardButton(text=lt["i_joined"], callback_data="check_subs"))
        await callback.message.edit_text(lt["force_join"], reply_markup=b.as_markup())
        return await callback.answer()
    is_alr = u['is_participant']; await db.set_participant(u_id); u = await db.get_user(u_id)
    if u['invited_by'] and u['is_counted'] == 0 and await db.is_contest_active():
        await db.increment_referral(u['invited_by']); await db.mark_counted(u_id); i = await db.get_user(u['invited_by'])
        if i and i['language']:
            try: await bot.send_message(u['invited_by'], STRINGS[i['language']]["referral_notify"])
            except: pass
    msg = lt["join_success"] if is_alr == 0 else lt["already_joined"]
    await callback.message.edit_text(msg, reply_markup=get_main_keyboard(lang)); await callback.answer()

@dp.callback_query(F.data == "profile")
async def cb_profile(callback: types.CallbackQuery):
    u = await db.get_user(callback.from_user.id); lang = u['language'] or "en"; me = await bot.get_me(); link = f"https://t.me/{me.username}?start=ref_{u['user_id']}"
    await callback.message.edit_text(STRINGS[lang]["profile_text"].format(user_id=u['user_id'], count=u['referrals_count'], link=link), parse_mode="HTML", reply_markup=get_main_keyboard(lang)); await callback.answer()

@dp.callback_query(F.data == "top")
async def cb_top(callback: types.CallbackQuery):
    u_id = callback.from_user.id; u = await db.get_user(u_id); lang = u['language'] or "en"; lt = STRINGS[lang]
    if not await db.is_contest_active(): return await callback.answer(lt["top_no_active"], show_alert=True)
    if u['is_participant'] == 0: return await callback.answer(lt["top_not_joined"], show_alert=True)
    top = await db.get_top_users(5); medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]; text = lt["leaderboard_title"]
    if not top: text += lt["no_participants"]
    else:
        for i, row in enumerate(top):
            u_name = row['username'] or f"user{row['user_id']}"
            text += f"{medals[i]} @{u_name} — <b>{row['referrals_count']}</b>\n"
    rank = await db.get_user_rank(u_id); text += lt["your_rank"].format(rank=rank, count=u['referrals_count'])
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_main_keyboard(lang)); await callback.answer()

async def main():
    await db.connect()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

