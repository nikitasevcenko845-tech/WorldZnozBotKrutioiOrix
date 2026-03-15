import os
import sqlite3
import asyncio
import random
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ========== НАСТРОЙКИ ==========
API_ID = 33437140  # Замени
API_HASH = "0bf22b651d26f3ce5de389c08161fab1"  # Замени
BOT_TOKEN = "8653024594:AAG4gswC610E8j-vbfJPhYIYmaY1tdRvHXU"  # Замени
ADMIN_ID = 5437842780  # Замени
SUPPORT = "yswkm"  # Замени
SESSIONS_PATH = os.path.join(os.path.dirname(__file__), "sessions")
# ===============================

app = Client("worldfreezer", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

conn = sqlite3.connect('worldfreezer.db')
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, sub_end TIMESTAMP)''')
c.execute('''CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY, session_file TEXT)''')
c.execute('''CREATE TABLE IF NOT EXISTS frozen_log (id INTEGER PRIMARY KEY AUTOINCREMENT, target_id INTEGER, frozen_by INTEGER, date TIMESTAMP)''')
conn.commit()

user_state = {}

def load_sessions():
    if not os.path.exists(SESSIONS_PATH):
        print(f"❌ Папка не найдена")
        return 0
    count = 0
    for file in os.listdir(SESSIONS_PATH):
        if file.endswith('.session'):
            full_path = os.path.join(SESSIONS_PATH, file)
            c.execute('INSERT OR IGNORE INTO sessions (session_file) VALUES (?)', (full_path,))
            count += 1
    conn.commit()
    return count

load_sessions()

def has_sub(user_id):
    data = c.execute('SELECT sub_end FROM users WHERE user_id = ?', (user_id,)).fetchone()
    return data and datetime.fromisoformat(data[0]) > datetime.now()

def get_random_session():
    sessions = c.execute('SELECT session_file FROM sessions').fetchall()
    if not sessions:
        return None
    return random.choice(sessions)[0]

async def delete_account(target_id, session_path):
    try:
        acc = Client("temp", session_path)
        await acc.start()
        
        bots = ["@SpamRobot", "@tg_fake_bot", "@SupportBot", "@ReportBot"]
        
        for bot in bots:
            try:
                await acc.send_message(bot, f"/report {target_id}")
                await asyncio.sleep(2)
            except:
                continue
        
        for _ in range(5):
            try:
                await acc.send_message("@SupportBot", f"❗️ Аккаунт {target_id} нарушает правила")
                await asyncio.sleep(3)
            except:
                continue
        
        await acc.stop()
        return True
    except:
        return False

@app.on_message(filters.command("start"))
async def start(client, message):
    user_id = message.from_user.id
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("❄️ Морозить", callback_data="freeze")],
        [InlineKeyboardButton("📞 Поддержка", url=f"https://t.me/{SUPPORT}")],
        [InlineKeyboardButton("👤 Профиль", callback_data="profile")]
    ])
    
    if has_sub(user_id):
        text = "🌍 WorldFreezer❄️\n\n❄️ Бот активен"
    else:
        text = f"🌍 WorldFreezer❄️\n\n❌ Нет доступа\n👤 @{SUPPORT}"
    
    await message.reply(text, reply_markup=keyboard)

@app.on_callback_query(filters.regex("profile"))
async def profile_callback(client, callback):
    user_id = callback.from_user.id
    
    text = f"👤 ПРОФИЛЬ\n\nID: {user_id}\nСтатус: {'✅' if has_sub(user_id) else '❌'}"
    await callback.message.edit(text)

@app.on_callback_query(filters.regex("freeze"))
async def freeze_callback(client, callback):
    user_id = callback.from_user.id
    
    if not has_sub(user_id):
        await callback.message.edit(f"❌ Нет доступа\nОбратись к @{SUPPORT}")
        return
    
    await callback.message.edit("💀 Введи ID аккаунта:")
    user_state[user_id] = "waiting"

@app.on_message(filters.text & filters.private)
async def handle_message(client, message):
    user_id = message.from_user.id
    
    if user_state.get(user_id) == "waiting":
        try:
            target = int(message.text.strip())
            
            session = get_random_session()
            if not session:
                await message.reply("❌ Ошибка системы")
                user_state[user_id] = None
                return
            
            await message.reply(f"🔄 Процесс запущен...")
            
            result = await delete_account(target, session)
            
            if result:
                c.execute('INSERT INTO frozen_log (target_id, frozen_by, date) VALUES (?,?,?)',
                         (target, user_id, datetime.now()))
                conn.commit()
                await message.reply(f"✅ Аккаунт {target} заморожен")
            else:
                await message.reply(f"❌ Не удалось")
            
        except:
            await message.reply("❌ Ошибка")
        
        user_state[user_id] = None

@app.on_message(filters.command("admin") & filters.user(ADMIN_ID))
async def admin(client, message):
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("💎 Выдать", callback_data="admin_sub")],
        [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")]
    ])
    await message.reply("🔐 АДМИН", reply_markup=keyboard)

@app.on_callback_query(filters.user(ADMIN_ID))
async def admin_callback(client, callback):
    data = callback.data
    
    if data == "admin_sub":
        await callback.message.edit("Введи ID и дни:")
        user_state[ADMIN_ID] = "admin_waiting"
    
    elif data == "admin_stats":
        users = c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        subs = c.execute('SELECT COUNT(*) FROM users WHERE sub_end > ?', 
                        (datetime.now().isoformat(),)).fetchone()[0]
        frozen = c.execute('SELECT COUNT(*) FROM frozen_log').fetchone()[0]
        
        await callback.message.edit(f"📊 Статистика\n\n👥 Всего: {users}\n💎 С подпиской: {subs}\n❄️ Заморожено: {frozen}")

@app.on_message(filters.user(ADMIN_ID) & filters.text & filters.private)
async def admin_message(client, message):
    user_id = message.from_user.id
    
    if user_state.get(user_id) == "admin_waiting":
        try:
            uid, days = map(int, message.text.split())
            end = datetime.now() + timedelta(days=days)
            c.execute('INSERT OR REPLACE INTO users (user_id, sub_end) VALUES (?,?)', 
                     (uid, end.isoformat()))
            conn.commit()
            await message.reply(f"✅ Готово")
        except:
            await message.reply("❌ Ошибка")
        
        user_state[user_id] = None

@app.on_message(filters.command("id"))
async def get_id(client, message):
    await message.reply(f"Твой ID: {message.from_user.id}")

print("✅ Бот запущен")
app.run()