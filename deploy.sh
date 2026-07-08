#!/bin/bash
#
# Instagram Telegram Bot - Deployment Script for Ubuntu
# =======================================================
# This script sets up everything needed to run the bot on Ubuntu.
#
# Usage:
#   1. Upload the bot files to /opt/ig-tg-bot/
#   2. chmod +x deploy.sh
#   3. sudo ./deploy.sh
#   4. Set your TELEGRAM_BOT_TOKEN in /etc/systemd/system/ig-tg-bot.service
#   5. Place cookies.txt in /opt/ig-tg-bot/cookies.txt
#   6. sudo systemctl start ig-tg-bot
#

set -e

echo "=============================="
echo " Instagram Telegram Bot Setup"
echo "=============================="

# ─── 1. Update system ──────────────────────────────────────────────────
echo "[1/5] Updating system packages..."
apt update && apt upgrade -y

# ─── 2. Install system dependencies ───────────────────────────────────
echo "[2/5] Installing system dependencies..."
apt install -y python3 python3-pip python3-venv ffmpeg git

# ─── 3. Create directory & venv ───────────────────────────────────────
echo "[3/5] Setting up project directory..."
mkdir -p /opt/ig-tg-bot
# If running from repo clone, files are already there.
# Otherwise copy your files manually to /opt/ig-tg-bot/

cd /opt/ig-tg-bot

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# ─── 4. Install Python dependencies ───────────────────────────────────
echo "[4/5] Installing Python packages..."
pip install --upgrade pip
pip install -r requirements.txt

# ─── 5. Setup systemd service ─────────────────────────────────────────
echo "[5/5] Setting up systemd service..."

# Copy and enable service
cp ig-tg-bot.service /etc/systemd/system/ig-tg-bot.service

# IMPORTANT: Before starting, edit the service file to set your token:
#   sudo nano /etc/systemd/system/ig-tg-bot.service
# Change YOUR_BOT_TOKEN_HERE to your real bot token from @BotFather

systemctl daemon-reload
systemctl enable ig-tg-bot

echo ""
echo "=============================="
echo " Setup Complete!"
echo "=============================="
echo ""
echo "Next steps:"
echo "  1. Set your bot token:"
echo "     sudo nano /etc/systemd/system/ig-tg-bot.service"
echo "     (replace YOUR_BOT_TOKEN_HERE)"
echo ""
echo "  2. Place your cookies.txt:"
echo "     cp /path/to/cookies.txt /opt/ig-tg-bot/cookies.txt"
echo ""
echo "  3. Start the bot:"
echo "     sudo systemctl daemon-reload"
echo "     sudo systemctl start ig-tg-bot"
echo ""
echo "  4. Check status:"
echo "     sudo systemctl status ig-tg-bot"
echo ""
echo "  5. View logs:"
echo "     sudo journalctl -u ig-tg-bot -f"
echo ""
echo "=============================="
