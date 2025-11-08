# mcp_server_telegram.py
import asyncio

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# Import the telegram agent processor
from telegram_agent import run_agent_once

# Telegram Bot Token
TELEGRAM_TOKEN = "MY_TOKEN"

# Telegram application (global so handlers can access it)
telegram_app = None


# --- Telegram Bot Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle the /start command"""
    await update.message.reply_text(
        "🤖 MCP Telegram Bridge Active!\n\n"
        "Send me any search query and I will:\n"
        "1. 🔍 Search the internet\n"
        "2. 📊 Save results to Google Sheet\n"
        "3. 📧 Email you the link\n\n"
        "Just send your query as a message!"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle all text messages"""
    command_text = update.message.text
    chat_id = update.message.chat_id

    await update.message.reply_text(
        f"⏳ Processing: {command_text}\n\nThis may take 30-60 seconds..."
    )

    # Run the agent in the background with telegram_app reference
    asyncio.create_task(run_agent_once(command_text, str(chat_id), telegram_app))


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle the /help command"""
    help_text = """
🤖 *MCP Telegram Bot Help*

*How it works:*
Send any search query and the bot will:
1. Search the internet using DuckDuckGo
2. Create a Google Sheet with organized results
3. Email the sheet link to myemail@gmail.com

*Examples:*
• "Latest AI trends in 2025"
• "Best Python frameworks for web development"
• "Climate change statistics"

*Commands:*
/start - Show welcome message
/help - Show this help message

*Note:* Processing takes 30-60 seconds depending on query complexity.
    """
    await update.message.reply_text(help_text, parse_mode="Markdown")


# --- Main Execution ---
async def main():
    """Run the Telegram bot"""
    global telegram_app

    telegram_app = Application.builder().token(TELEGRAM_TOKEN).build()
    telegram_app.add_handler(CommandHandler("start", start))
    telegram_app.add_handler(CommandHandler("help", help_command))
    telegram_app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.updater.start_polling()

    print("✅ Telegram Bot is running and ready to process commands!")
    print("📱 Send a message to your bot to test it")

    # Keep running
    await asyncio.Event().wait()


if __name__ == "__main__":
    print("🚀 Starting MCP Telegram Bot...")
    asyncio.run(main())
