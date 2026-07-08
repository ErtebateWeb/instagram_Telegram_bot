"""
Instagram Downloader Bot - Configuration
==========================================
Fill in your tokens below before running the bot.
"""
import os

# ─── Telegram Bot Token ───────────────────────────────────────────────
# Get it from @BotFather on Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# ─── Instagram Cookie File (REQUIRED for carousels) ──────────────────
# Export cookies from your browser using "Get cookies.txt" extension
# Default path: cookies.txt in the same folder as this config
COOKIE_FILE = os.getenv("INSTAGRAM_COOKIE_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.txt"))

# ─── Download Settings ────────────────────────────────────────────────
DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
MAX_FILE_SIZE_MB = 50  # Telegram limit: 50 MB for bots

# ─── Allowed Users (empty = everyone can use) ────────────────────────
# Add Telegram user IDs to restrict access
ALLOWED_USERS: list[int] = []
