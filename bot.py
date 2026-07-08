"""
Telegram Bot - Instagram Downloader
=====================================
Receives Instagram links and sends back the downloaded media.

Commands:
    /start   - Welcome message
    /help    - Usage instructions
    <link>   - Download and send media from Instagram URL
"""

import os
import re
import asyncio
import logging
from typing import Optional

from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from telegram.constants import ParseMode, ChatAction

from config import (
    TELEGRAM_BOT_TOKEN,
    COOKIE_FILE,
    DOWNLOAD_DIR,
    MAX_FILE_SIZE_MB,
    ALLOWED_USERS,
)
from instagram import InstagramDownloader, MediaInfo

# ─── Logging ──────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ─── Downloader Instance ─────────────────────────────────────────────
downloader = InstagramDownloader(
    download_dir=DOWNLOAD_DIR,
    cookie_file=COOKIE_FILE,
)

# ─── Helpers ──────────────────────────────────────────────────────────
INSTAGRAM_URL_PATTERN = r'instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|tv|reel|stories)/'


def is_allowed(user_id: int) -> bool:
    """Check if user is in the allowed list (empty list = everyone allowed)."""
    if not ALLOWED_USERS:
        return True
    return user_id in ALLOWED_USERS


def is_instagram_url(text: str) -> bool:
    """Check if the text contains an Instagram URL."""
    return bool(re.search(INSTAGRAM_URL_PATTERN, text))


def extract_instagram_url(text: str) -> Optional[str]:
    """Extract the first Instagram URL from text."""
    # Match URLs with optional username prefix
    match = re.search(
        r'(https?://(?:www\.)?instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|tv|reel|stories)/[^\s<>"]+)',
        text,
    )
    if match:
        return match.group(1)
    # Also handle short links
    match = re.search(r'(https?://instagr\.am/[^\s<>"]+)', text)
    if match:
        return match.group(1)
    return None


MAX_CAPTION_LEN = 1024


def format_caption(info: MediaInfo) -> str:
    """Format caption and metadata for display (max 1024 chars for Telegram)."""
    parts = []

    if info.author:
        parts.append(f"👤 @{info.author}")

    if info.caption:
        cap = info.caption
        # Leave room for author line, newlines, and stats (~100 chars overhead)
        max_cap_len = MAX_CAPTION_LEN - 100
        if len(cap) > max_cap_len:
            cap = cap[:max_cap_len] + "..."
        parts.append(cap)

    stats = []
    if info.like_count:
        stats.append(f"❤️ {info.like_count:,}")
    if info.comment_count:
        stats.append(f"💬 {info.comment_count:,}")
    if info.view_count:
        stats.append(f"👁️ {info.view_count:,}")
    if stats:
        parts.append(" | ".join(stats))

    caption = "\n\n".join(parts)

    # Final safety truncation to 1024 chars
    if len(caption) > MAX_CAPTION_LEN:
        caption = caption[:MAX_CAPTION_LEN - 3] + "..."

    return caption


async def send_media(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    info: MediaInfo,
):
    """Send all downloaded media files to the user."""
    chat_id = update.effective_chat.id
    caption_text = format_caption(info)

    if not info.files:
        await context.bot.send_message(
            chat_id=chat_id,
            text="⚠️ فایلی دانلود نشد. ممکن است پست خصوصی باشد.",
        )
        return

    images = [f for f in info.files if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]
    videos = [f for f in info.files if f.lower().endswith(('.mp4', '.webm', '.mkv'))]

    sent_any = False

    for i, video_path in enumerate(videos):
        if not os.path.exists(video_path):
            continue
        file_size_mb = os.path.getsize(video_path) / (1024 * 1024)
        if file_size_mb > MAX_FILE_SIZE_MB:
            await context.bot.send_message(
                chat_id=chat_id,
                text=f"⚠️ ویدیو {file_size_mb:.1f}MB است و از حد تلگرام ({MAX_FILE_SIZE_MB}MB) بیشتر است.",
            )
            continue
        caption = caption_text if (i == 0 and not images) else ""
        try:
            with open(video_path, "rb") as video_file:
                await context.bot.send_video(
                    chat_id=chat_id,
                    video=video_file,
                    caption=caption,
                    supports_streaming=True,
                    read_timeout=120,
                    write_timeout=120,
                )
            sent_any = True
        except Exception as e:
            logger.error(f"Error sending video: {e}")
            await context.bot.send_message(chat_id=chat_id, text=f"❌ خطا در ارسال ویدیو: {e}")

    if len(images) == 1:
        caption = caption_text if not videos else ""
        try:
            with open(images[0], "rb") as photo_file:
                await context.bot.send_photo(chat_id=chat_id, photo=photo_file, caption=caption)
            sent_any = True
        except Exception as e:
            logger.error(f"Error sending photo: {e}")

    elif len(images) > 1:
        from telegram import InputMediaPhoto
        # Telegram limit: max 10 items per sendMediaGroup
        batch_size = 10
        # Read all images into memory first so file handles don't close
        image_data = []
        for img_path in images:
            if os.path.exists(img_path):
                with open(img_path, "rb") as f:
                    image_data.append(f.read())
            else:
                image_data.append(None)
        for batch_start in range(0, len(image_data), batch_size):
            batch = image_data[batch_start:batch_start + batch_size]
            media_group = []
            for j, img_bytes in enumerate(batch):
                if img_bytes is None:
                    continue
                global_idx = batch_start + j
                caption = caption_text if global_idx == 0 else ""
                media_group.append(InputMediaPhoto(media=img_bytes, caption=caption))
            if media_group:
                try:
                    await context.bot.send_media_group(chat_id=chat_id, media=media_group)
                    sent_any = True
                    # Small delay between batches to avoid flood limits
                    if batch_start + batch_size < len(image_data):
                        await asyncio.sleep(0.5)
                except Exception as e:
                    logger.error(f"Error sending media group (batch {batch_start}): {e}")

    if not sent_any:
        await context.bot.send_message(chat_id=chat_id, text="❌ خطا در ارسال فایل‌ها.")


# ─── Command Handlers ────────────────────────────────────────────────
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ شما اجازه استفاده از این ربات را ندارید.")
        return

    welcome = (
        "🤖 **Instagram Downloader Bot**\n\n"
        "لینک پست، ریلز یا ویدیوی اینستاگرام را برای من بفرستید\n"
        "و فایل‌ها را برایتان دانلود و ارسال می‌کنم!\n\n"
        "**پشتیبانی از:**\n"
        "  📸 پست‌ها (عکس)\n"
        "  🎬 ریلز (ویدیو)\n"
        "  📹 IGTV\n"
        "  🖼️ کاروسل (چند عکس)\n\n"
        "💡 فقط کافیه لینک رو بفرستید!\n\n"
        "/help - راهنمای استفاده"
    )
    await update.message.reply_text(welcome, parse_mode=ParseMode.MARKDOWN)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    help_text = (
        "📖 **راهنمای استفاده**\n\n"
        "**لینک‌های پشتیبانی شده:**\n"
        "• `https://www.instagram.com/p/ABC123/`\n"
        "• `https://www.instagram.com/user/p/ABC123/`\n"
        "• `https://www.instagram.com/reel/ABC123/`\n"
        "• `https://www.instagram.com/tv/ABC123/`\n\n"
        "**مراحل:**\n"
        "۱. لینک پست/ریلز مورد نظر را کپی کنید\n"
        "۲. آن را در این چت بفرستید\n"
        "۳. منتظر بمانید تا فایل‌ها دانلود شوند\n"
        "۴. فایل‌ها به صورت خودکار ارسال می‌شوند\n\n"
        "**نکات:**\n"
        "• پست‌های عمومی بدون نیاز به login قابل دانلود هستند\n"
        "• برای کاروسل (چند عکس) نیاز به cookie دارید\n"
        "• حداکثر حجم فایل: ۵۰ مگابایت"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming messages - check for Instagram URLs."""
    if not update.message or not update.message.text:
        return

    logger.info(f"Received message from {update.effective_user.username}: {update.message.text[:100]}")

    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ شما اجازه استفاده از این ربات را ندارید.")
        return

    text = update.message.text

    if not is_instagram_url(text):
        logger.debug(f"Not an Instagram URL: {text[:50]}")
        return

    url = extract_instagram_url(text)
    if not url:
        await update.message.reply_text("❌ لینک اینستاگرام نامعتبر است.")
        return

    logger.info(f"Extracted URL: {url}")

    await update.message.chat.send_action(ChatAction.TYPING)
    status_msg = await update.message.reply_text("⏳ در حال دانلود... لطفاً صبر کنید.")

    try:
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, downloader.download_from_url, url)

        await status_msg.edit_text(f"✅ دانلود کامل شد! در حال ارسال... ({len(info.files)} فایل)")
        await send_media(update, context, info)

        try:
            await status_msg.delete()
        except Exception:
            pass

    except ValueError as e:
        logger.error(f"ValueError: {e}")
        await status_msg.edit_text(f"❌ {str(e)}")

    except Exception as e:
        logger.error(f"Download error: {e}", exc_info=True)
        await status_msg.edit_text(
            f"❌ خطا در دانلود:\n`{str(e)[:200]}`",
            parse_mode=ParseMode.MARKDOWN,
        )


async def post_init(application: Application):
    """Set bot commands after initialization."""
    commands = [
        BotCommand("start", "شروع / پیام خوش‌آمد"),
        BotCommand("help", "راهنمای استفاده"),
    ]
    await application.bot.set_my_commands(commands)
    logger.info("Bot commands set successfully")


def create_bot() -> Application:
    """Create and configure the Telegram bot application."""
    if TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("=" * 60)
        print("⚠️  TELEGRAM_BOT_TOKEN is not set!")
        print("   Get a token from @BotFather on Telegram")
        print("   Then set it in config.py or as an environment variable")
        print("=" * 60)
        raise SystemExit(1)

    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    return app
