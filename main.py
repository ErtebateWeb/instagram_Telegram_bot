"""
Instagram Telegram Bot - Main Entry Point
===========================================
Run this file to start the bot.

Usage:
    python main.py
    python main.py --test-url https://www.instagram.com/reel/ABC123/
"""

import os
import sys
import argparse


def test_download(url: str):
    """Test downloading from a URL without Telegram bot."""
    from config import DOWNLOAD_DIR, COOKIE_FILE
    from instagram import InstagramDownloader

    print(f"\n🔗 Testing download: {url}\n")

    downloader = InstagramDownloader(
        download_dir=DOWNLOAD_DIR,
        cookie_file=os.getenv("INSTAGRAM_COOKIE_FILE", COOKIE_FILE),
    )

    try:
        info = downloader.download_from_url(url)

        print("=" * 50)
        print(f"✅ Download successful!")
        print(f"   Author:  @{info.author}")
        print(f"   Type:    {info.media_type}")
        print(f"   Caption: {info.caption[:100]}..." if info.caption else "   Caption: (none)")
        print(f"   Files:   {len(info.files)}")
        for f in info.files:
            size = os.path.getsize(f) / 1024
            print(f"     - {os.path.basename(f)} ({size:.1f} KB)")
        print("=" * 50)

    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Instagram Telegram Downloader Bot")
    parser.add_argument(
        "--test-url",
        type=str,
        help="Test downloading a single URL (no Telegram bot)",
    )
    parser.add_argument(
        "--test-download",
        action="store_true",
        help="Test download functionality",
    )
    args = parser.parse_args()

    # Test mode
    if args.test_url:
        test_download(args.test_url)
        return

    if args.test_download:
        print("Enter an Instagram URL to test download:")
        url = input("> ").strip()
        if url:
            test_download(url)
        return

    # Run bot
    print("=" * 60)
    print("🤖 Instagram Downloader Telegram Bot")
    print("=" * 60)
    print()

    from bot import create_bot

    app = create_bot()

    print("✅ Bot is running! Press Ctrl+C to stop.")
    print()

    app.run_polling(
        allowed_updates=["message"],
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
