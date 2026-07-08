# 🤖 Instagram Telegram Downloader Bot

بات تلگرامی برای دانلود ویدیو، عکس، ریلز و کپشن اینستاگرام.

## ✨ امکانات

- 📸 دانلود پست‌های عکس
- 🎬 دانلود ریلز (ویدیو)
- 📹 دانلود IGTV
- 🖼️ دانلود کاروسل (چند عکس)
- 📝 ارسال کپشن همراه فایل
- ❤️ نمایش تعداد لایک و کامنت
- 🔒 قابلیت محدود کردن دسترسی کاربران

## 📦 نصب

### پیش‌نیازها

- Python 3.10+
- pip
- ffmpeg (برای پردازش ویدیو)

### نصب روی سرور اوبونتو

```bash
# ۱. آپلود فایل‌ها به سرور
scp -r ig-tg-bot user@your-server:/opt/ig-tg-bot

# ۲. SSH به سرور
ssh user@your-server

# ۳. اجرای اسکریپت دیپلوی
cd /opt/ig-tg-bot
chmod +x deploy.sh
sudo ./deploy.sh
```

### تنظیم دستی

```bash
# ۱. نصب وابستگی‌های سیستم
sudo apt update
sudo apt install -y python3 python3-pip python3-venv ffmpeg

# ۲. ایجاد محیط مجازی
cd /opt/ig-tg-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# ۳. تنظیم توکن (از طریق متغیر محیطی)
export TELEGRAM_BOT_TOKEN="your_token_here"
export INSTAGRAM_COOKIE_FILE="/opt/ig-tg-bot/cookies.txt"

# ۴. اجرا
python main.py
```

> **نکته**: کوکی‌های اینستاگرام برای دانلود کاروسل الزامی است.
> فایل `cookies.txt` را از مرورگر خود با افزونه "Get cookies.txt" استخراج کنید
> و در پوشه پروژه قرار دهید.

### اجرا به عنوان سرویس (systemd)

```bash
# سرویس از قبل توسط deploy.sh نصب شده، یا دستی:
sudo cp ig-tg-bot.service /etc/systemd/system/
sudo nano /etc/systemd/system/ig-tg-bot.service  # توکن را تنظیم کنید
sudo systemctl daemon-reload
sudo systemctl enable ig-tg-bot
sudo systemctl start ig-tg-bot

# مشاهده لاگ
sudo journalctl -u ig-tg-bot -f
```

### تست دانلود (بدون تلگرام)

```bash
# تست با یک لینک خاص
python main.py --test-url "https://www.instagram.com/p/ABC123/"

# تست تعاملی
python main.py --test-download
```

## 📁 ساختار پروژه

```
ig-tg-bot/
├── main.py              # نقطه شروع
├── bot.py               # منطق بات تلگرام
├── instagram.py         # دانلودکننده اینستاگرام
├── config.py            # تنظیمات (توکن، کوکی)
├── requirements.txt     # وابستگی‌ها
├── deploy.sh            # اسکریپت استقرار روی اوبونتو
├── ig-tg-bot.service    # فایل سرویس systemd
├── cookies.txt          # کوکی‌های اینستاگرام (اضافه کنید)
├── downloads/           # پوشه دانلود (خودکار ساخته می‌شود)
└── README.md            # این فایل
```

## 📖 نحوه استفاده

1. ربات را اجرا کنید
2. در تلگرام به ربات پیام بدهید
3. لینک پست/ریلز اینستاگرام را بفرستید
4. فایل‌ها را دریافت کنید!

### فرمت‌های لینک پشتیبانی شده

```
https://www.instagram.com/p/ABC123/
https://www.instagram.com/reel/ABC123/
https://www.instagram.com/tv/ABC123/
https://www.instagram.com/p/ABC123/?img_index=1
https://instagram.com/username/p/ABC123/
```

## ⚙️ تنظیمات

### متغیرهای محیطی

| متغیر | توضیح | اجباری |
|-------|-------|--------|
| `TELEGRAM_BOT_TOKEN` | توکن ربات تلگرام از @BotFather | ✅ بله |
| `INSTAGRAM_COOKIE_FILE` | مسیر فایل کوکی اینستاگرام | ❌ خیر (پیش‌فرض: `cookies.txt`) |

### محدود کردن کاربران

در `config.py`:

```python
ALLOWED_USERS = [123456789, 987654321]  # Telegram user IDs
```

برای پیدا کردن user ID خود، از ربات @userinfobot استفاده کنید.

## ⚠️ محدودیت‌ها

- حداکثر حجم فایل ارسالی در تلگرام: ۵۰ مگابایت
- کاروسل‌های بیش از ۱۰ عکس در گروه‌های ۱۰ تایی ارسال می‌شوند
- rate limiting اینستاگرام ممکن است دانلودهای مکرر را محدود کند

## 🛠️ عیب‌یابی

### خطا: "Could not parse URL"
- مطمئن شوید لینک کامل اینستاگرام را ارسال کرده‌اید

### خطا: "Mobile API failed"
- کوکی‌های اینستاگرام منقضی شده‌اند، فایل `cookies.txt` را به‌روز کنید
- از افزونه "Get cookies.txt" در مرورگر استفاده کنید

### خطا: "No cookies loaded, skipping mobile API"
- فایل `cookies.txt` وجود ندارد یا در مسیر اشتباه است

### خطا: "Telegram token not set"
- توکن ربات را در متغیر محیطی `TELEGRAM_BOT_TOKEN` تنظیم کنید

### خطا: Too many messages to send as an album
- این خطا خودکار مدیریت می‌شود (batchهای ۱۰ تایی)

## 📄 لایسنس

MIT License
