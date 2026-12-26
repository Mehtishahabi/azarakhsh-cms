# راهنمای دیپلوی روی لیارا (Docker)

این پروژه به‌صورت یک کانتینر واحد روی پلتفرم **Docker** لیارا اجرا می‌شود.
فایل‌های استاتیک با WhiteNoise و فایل‌های آپلودی روی لیارا با Nginx سرو می‌شوند تا ویدیوها از درخواست‌های محدوده‌ای پشتیبانی کنند و پردازش‌های Django را مشغول نکنند.

## فایل‌های مرتبط
| فایل | کاربرد |
|---|---|
| `Dockerfile` | ساخت ایمیج (Python 3.12، collectstatic، کاربر غیر root) |
| `scripts/docker-entrypoint.sh` | اجرای migrate، `init_site`، زمان‌بند انتشار و gunicorn |
| `liara.json` | تنظیمات لیارا: پلتفرم docker، پورت 8000، دیسک‌ها |
| `.dockerignore` | جلوگیری از ورود `.env`، دیتابیس و مدیا به ایمیج |
| `docker-compose.yml` | فقط برای سرور شخصی (Postgres + Redis + Nginx)؛ در لیارا استفاده نمی‌شود |

## ۱. پیش‌نیازها
- حساب لیارا و Node.js روی سیستم
- نصب CLI:
  ```bash
  npm i -g @liara/cli
  liara login
  ```

## ۲. ساخت سرویس‌ها در پنل لیارا
1. **برنامه** با پلتفرم **Docker** و شناسه `horshid` (اگر نام دیگری گذاشتید، `app` را در `liara.json` عوض کنید).
2. **دیتابیس PostgreSQL** — اطلاعات اتصال (host، port، user، password، نام دیتابیس) را یادداشت کنید.
   ترجیحاً از «شبکه خصوصی» استفاده کنید تا دیتابیس از اینترنت در دسترس نباشد.
3. **دو دیسک** در بخش «دیسک‌ها»ی برنامه:
   - `media` ← در `/app/media` مونت می‌شود (تصاویر و فایل‌های عمومی)
   - `private` ← در `/app/private_media` مونت می‌شود (رزومه‌ها؛ هرگز مستقیم سرو نمی‌شود)
4. (اختیاری) **Redis** برای کش؛ آدرسش را در `REDIS_URL` بگذارید.

> بدون دیسک، هر بار دیپلوی همه‌ی فایل‌های آپلودی پاک می‌شوند.

## ۳. متغیرهای محیطی
در پنل برنامه ← «متغیرهای محیطی» این مقادیر را وارد کنید (فایل `.env` آپلود نمی‌شود):

```env
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_SECRET_KEY=<کلید تصادفی بلند>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=horshid.liara.run,yourdomain.ir,www.yourdomain.ir
CSRF_TRUSTED_ORIGINS=https://horshid.liara.run,https://yourdomain.ir,https://www.yourdomain.ir
SITE_URL=https://yourdomain.ir
TIME_ZONE=Asia/Tehran
DJANGO_ADMIN_URL=secret-admin-x7k2/

DB_NAME=<نام دیتابیس>
DB_USER=<کاربر>
DB_PASSWORD=<رمز>
DB_HOST=<هاست دیتابیس>
DB_PORT=<پورت>
DB_CONN_MAX_AGE=60
USE_SQLITE=False

SERVE_MEDIA=True
USE_MEDIA_PROXY=True
RUN_SCHEDULER=True
GUNICORN_WORKERS=2
MEDIA_ROOT=/app/media
PRIVATE_MEDIA_ROOT=/app/private_media
MEDIA_STORAGE_BACKEND=local

SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_PRELOAD=False

REDIS_URL=

EMAIL_HOST=
EMAIL_PORT=587
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
DEFAULT_FROM_EMAIL=no-reply@yourdomain.ir
```

ساخت کلید امن:
```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

| متغیر | توضیح |
|---|---|
| `USE_MEDIA_PROXY` | Nginx داخل کانتینر فایل‌های عمومی `/media/` را سرو می‌کند |
| `SERVE_MEDIA` | مسیر جایگزین Django برای رسانه در محیط‌های بدون پروکسی |
| `RUN_SCHEDULER` | هر ۶۰ ثانیه `publish_scheduled` را داخل کانتینر اجرا می‌کند |
| `GUNICORN_WORKERS` | متناسب با منابع پلن (۲ برای پلن‌های کوچک) |
| `DJANGO_ADMIN_URL` | مسیر غیرقابل‌حدس برای ادمین پشتیبان Django |

## ۴. دیپلوی
در ریشه‌ی پروژه:
```bash
liara deploy
```
لیارا با `liara.json` ایمیج را از `Dockerfile` می‌سازد. در هر بار اجرا، کانتینر به‌ترتیب:
`migrate` ← `init_site` ← زمان‌بند (اختیاری) ← `gunicorn` روی پورت 8000.

## ۵. بعد از اولین دیپلوی
```bash
liara shell --app horshid
python manage.py createsuperuser
```
سپس وارد `https://<دامنه>/accounts/login/` شوید.

## ۶. دامنه و SSL
نشانی اولیهٔ این برنامه `https://horshid.liara.run` است. زیردامنهٔ پیش‌فرض لیارا محدودیت زمانی دارد؛ برای دسترسی پایدار دامنهٔ اختصاصی را متصل کنید.
1. در پنل برنامه ← «دامنه‌ها» دامنه را اضافه و رکوردهای DNS را طبق راهنمای لیارا تنظیم کنید.
2. SSL رایگان را فعال کنید.
3. دامنه را در `DJANGO_ALLOWED_HOSTS` و `CSRF_TRUSTED_ORIGINS` (با `https://`) اضافه و برنامه را ری‌استارت کنید.

## ۷. عیب‌یابی
| مشکل | راه‌حل |
|---|---|
| `Bad Request (400)` | دامنه در `DJANGO_ALLOWED_HOSTS` نیست |
| خطای CSRF هنگام ورود | آدرس کامل با `https://` در `CSRF_TRUSTED_ORIGINS` نیست |
| `DJANGO_SECRET_KEY must be a long random value` | کلید کمتر از ۴۰ کاراکتر یا `CHANGE_ME` است |
| حلقه‌ی ریدایرکت | مطمئن شوید از طریق HTTPS لیارا وارد می‌شوید؛ در صورت نیاز موقتاً `SECURE_SSL_REDIRECT=False` |
| تصاویر بعد از دیپلوی ناپدید می‌شوند | دیسک `media` ساخته یا مونت نشده |
| آپلود ویدیوی بزرگ شکست می‌خورد | محدودیت حجم درخواست لیارا؛ `MAX_VIDEO_UPLOAD_SIZE` را کم کنید یا از ذخیره‌ساز ابری استفاده کنید |
| اتصال به دیتابیس برقرار نمی‌شود | `DB_HOST`/`DB_PORT` را با پنل دیتابیس چک کنید |

لاگ‌ها:
```bash
liara logs --app horshid
```
وضعیت سلامت: `https://<دامنه>/health/`

## ۸. بکاپ
- دیتابیس: از بخش «بکاپ» دیتابیس در پنل لیارا.
- فایل‌ها: از بخش دیسک‌ها، بکاپ دیسک‌های `media` و `private`.

## ۹. تست محلی ایمیج (اختیاری)
```bash
docker build -t horsheed .
docker run --rm -p 8000:8000 --env-file .env -e SECURE_SSL_REDIRECT=False horsheed
```
