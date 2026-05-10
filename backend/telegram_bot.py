"""
Telegram Bot for UOG Student Navigation
Handles location sharing via Telegram bot - gets location from the app
"""
import os
import sys
import asyncio
import aiohttp
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

env_path = Path(__file__).parent / '.env'
load_dotenv(env_path)

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
SERVER_URL = os.getenv('SERVER_URL', 'http://localhost:5000')

sys.path.insert(0, str(Path(__file__).parent))
from services.database import Database

db = Database()

if not BOT_TOKEN:
    print("ERROR: TELEGRAM_BOT_TOKEN not set in .env")
    sys.exit(1)

user_sessions = {}

async def get_user_location_from_api(username: str):
    """Get user's current location from the app server API"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'{SERVER_URL}/api/get-user-location?username={username}') as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    return None
    except Exception as e:
        print(f"Error fetching location: {e}")
        return None

async def send_location_to_friend(context: ContextTypes.DEFAULT_TYPE, sender_username: str, friend_username: str, lat: float, lng: float):
    """Send location to friend directly via bot"""
    friend_username_clean = friend_username.lower().strip().replace('@', '').replace('!', '')
    
    try:
        friend_user = db._db.users.find_one({'username': friend_username_clean})
        if not friend_user:
            friend_user = db._db.users.find_one({'telegram_username': friend_username_clean})
        if not friend_user:
            friend_user = db._db.users.find_one({'chat_id': {'$exists': True}})  # Search any
        
        if friend_user and friend_user.get('chat_id'):
            chat_id = friend_user['chat_id']
            maps_url = f"https://www.google.com/maps?q={lat},{lng}"
            message = (f"📍 *Location from @{sender_username}*\n\n"
                      f"Lat: {lat}\n"
                      f"Lng: {lng}\n\n"
                      f"[View on Google Maps]({maps_url})")
            await context.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode='Markdown'
            )
            print(f"✅ Location sent to @{friend_username}")
            return True
    except Exception as e:
        print(f"Error sending to friend: {e}")
    return False

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    user_id = update.message.from_user.id
    username = update.message.from_user.username or update.message.from_user.first_name
    name = update.message.from_user.first_name or username
    
    try:
        db._db.users.update_one(
            {'user_id': user_id},
            {'$set': {
                'user_id': user_id,
                'username': username.lower() if username else None,
                'name': name,
                'chat_id': user_id,
                'updated_at': datetime.utcnow()
            }},
            upsert=True
        )
        print(f"✅ User saved: @{username} (ID: {user_id})")
    except Exception as e:
        print(f"Error saving user: {e}")
    
    await update.message.reply_text(
        text="📍 *Welcome to UOG Student Navigator Bot* 🧭\n\n"
             "Share your location with friends or find campus locations.\n\n"
             "Choose an option:",
        parse_mode='Markdown',
        reply_markup=main_menu_keyboard()
    )

def main_menu_keyboard():
    """Create main menu keyboard"""
    keyboard = [
        [InlineKeyboardButton("📍 Share My Current Location", callback_data="share_location")],
        [InlineKeyboardButton("🗺️ View Campus Map", callback_data="view_campus")],
        [InlineKeyboardButton("🔍 Find Location", callback_data="find_location")],
    ]
    return InlineKeyboardMarkup(keyboard)

async def share_location_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle Share Location button - ask for username"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    user_sessions[user_id] = {'state': 'awaiting_username'}
    
    await query.message.reply_text(
        text="📍 *Share My Location*\n\n"
             "Please enter the Telegram username of your friend (without @):",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="cancel")]])
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages - username input"""
    user_id = update.message.from_user.id
    telegram_username = update.message.from_user.username or update.message.from_user.first_name
    
    if user_id not in user_sessions:
        await update.message.reply_text(
            text="Please use /start to begin.",
        )
        return
    
    session = user_sessions[user_id]
    
    if session.get('state') == 'awaiting_username':
        username = update.message.text.strip().replace('@', '')
        
        if not username:
            await update.message.reply_text(
                text="❌ Please enter a valid username.",
            )
            return
        
        session['state'] = 'getting_location'
        session['friend_username'] = username
        session['telegram_username'] = telegram_username
        
        await update.message.reply_text(
            text=f"✅ Got it! Getting your current location from the app...",
        )
        
        location_data = await get_user_location_from_api(telegram_username)
        
        if location_data and location_data.get('location'):
            try:
                coords = location_data['location'].split(',')
                lat = float(coords[0])
                lng = float(coords[1])
                
                maps_url = f"https://www.google.com/maps?q={lat},{lng}"
                message = (f"📍 *Location from @{telegram_username}*\n\n"
                          f"📌 Lat: {lat}\n"
                          f"📌 Lng: {lng}\n\n"
                          f"[View on Google Maps]({maps_url})")
                
                await update.message.reply_text(
                    text=message,
                    parse_mode='Markdown',
                )
                
                await send_location_to_friend(context, telegram_username, username, lat, lng)
                
                await update.message.reply_text(
                    text=f"✅ Location sent to @{username}!",
                )
                
                del user_sessions[user_id]
                
            except Exception as e:
                await update.message.reply_text(
                    text=f"❌ Error processing location: {str(e)}",
                )
        else:
            await update.message.reply_text(
                text="❌ Could not get your location.\n\n"
                     "Please open the UOG Navigator app and tap \"Get My Location\" button first, then come back here.",
            )

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries"""
    query = update.callback_query
    await query.answer()
    
    callback_data = query.data
    
    if callback_data == "share_location":
        await share_location_button(update, context)
    elif callback_data == "view_campus":
        await query.message.reply_text(
            text="🗺️ Open the UOG Navigator app to view campus maps.",
        )
    elif callback_data == "find_location":
        await query.message.reply_text(
            text="🔍 To find a location, open the UOG Navigator app.\n\n"
                 "The app will help you find buildings, libraries, cafes, and more on campus.",
        )
    elif callback_data == "cancel":
        user_id = query.from_user.id
        if user_id in user_sessions:
            del user_sessions[user_id]
        await query.message.reply_text(
            text="❌ Cancelled.",
        )

async def share_location_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /share command - start share location flow"""
    user_id = update.message.from_user.id
    telegram_username = update.message.from_user.username or update.message.from_user.first_name
    
    user_sessions[user_id] = {'state': 'awaiting_username', 'telegram_username': telegram_username}
    
    await update.message.reply_text(
        text="📍 *Share My Location*\n\n"
             "Please enter the Telegram username of your friend (without @):",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="cancel")]])
    )

async def view_campus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /map command - show campus info"""
    await update.message.reply_text(
        text="🗺️ *University of Gondar Campuses*\n\n"
             "Campuses are managed from the admin panel now.\n\n"
             "Add campuses and locations there, and the app will show them here for navigation.",
        parse_mode='Markdown'
    )

async def find_location_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /find command - find a location"""
    await update.message.reply_text(
        text="🔍 *Find a Location*\n\n"
             "Tell me which campus and location you want to find.\n\n"
             "Once campuses and locations are added in the admin panel, I can help guide you to them.",
        parse_mode='Markdown'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command - show help"""
    await update.message.reply_text(
        text="📖 *UOG Navigator Bot Help*\n\n"
             "*Commands:*\n"
             "/start - Start the bot\n"
             "/share - Share your location with a friend\n"
             "/map - View campus information\n"
             "/find - Find a location\n"
             "/help - Show this help message\n"
             "/cancel - Cancel current operation\n\n"
             "*Menu Buttons:*\n"
             "Use the menu button (📎) below to access quick actions!",
        parse_mode='Markdown'
    )

async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /cancel command"""
    user_id = update.message.from_user.id
    if user_id in user_sessions:
        del user_sessions[user_id]
    await update.message.reply_text(
        text="❌ Cancelled.",
    )

def main():
    """Start the bot"""
    db.connect()
    print("✅ Database connected")
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Register commands for menu button
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("share", share_location_command))
    app.add_handler(CommandHandler("map", view_campus_command))
    app.add_handler(CommandHandler("find", find_location_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("🤖 Telegram Bot Starting...")
    print(f"Bot: @UOGStudentNavBot")
    print(f"Server: {SERVER_URL}")
    
    # Set up bot commands for menu button (before polling)
    from telegram import BotCommand
    
    async def set_bot_commands():
        await app.bot.set_my_commands([
            BotCommand("start", "Start the bot"),
            BotCommand("share", "Share my location"),
            BotCommand("map", "View campuses"),
            BotCommand("find", "Find a location"),
            BotCommand("help", "Get help"),
            BotCommand("cancel", "Cancel"),
        ])
    
    # Run async setup then start polling
    import asyncio
    loop = asyncio.get_event_loop()
    loop.run_until_complete(set_bot_commands())
    
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
