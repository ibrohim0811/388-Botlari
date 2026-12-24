# FastAPI + Celery + Redis + Resend: Email OTP ro'yxatdan o'tish

Ushbu qo'llanma **Docker'siz** (lokal/Fedora Linux muhitida) **FastAPI** loyihasiga **Redis**, **Celery** va **Resend** orqali **Email OTP (pending registration)** oqimini ulash bo'yicha tayyorlangan. Foydalanuvchi OTP kodni tasdiqlamaguncha ma'lumotlar bazasiga (`users` jadvaliga) yozilmaydi.

## Arxitektura va oqim

1. **`POST /auth/register`**:
   - Email, username va parol qabul qilinadi.
   - Parol hashlanadi (`password_hash`), 6 xonali OTP kod generatsiya qilinadi.
   - `email`, `username`, `password_hash`, `code` va `attempts` faqat **Redis (`db=1`)**'ga TTL (masalan, 300 soniya) bilan yoziladi.
   - `otp_cooldown:{email}` (60s) orqali qayta yuborish cheklanadi.
   - **Celery (`db=0`)** navbatiga `send_otp_email` vazifasi yuboriladi.
2. **Celery Worker + Resend**:
   - Navbatdagi vazifani olib, Resend API orqali tasdiqlash kodini yuboradi.
   - `ValidationError` (masalan, verify qilinmagan domen) holatida qayta urinish qilinmaydi; vaqtinchalik tarmoq/API xatolarida `retry` ishlaydi.
3. **`POST /auth/verify-register`**:
   - Redis'dagi `pending_reg:{email}` tekshiriladi va urinishlar limiti nazorat qilinadi.
   - Kod mos kelsa, foydalanuvchi **PostgreSQL / SQLAlchemy** orqali `users` jadvaliga saqlanadi (`UNIQUE` constraint bilan) va Redis'dagi vaqtinchalik kalitlar o'chiriladi.

## Loyiha strukturasi (`nbPro-388`)

```text
nbPro-388/
├── api/
│   └── auth.py            # /auth/register va /auth/verify-register endpointlar
├── core/
│   └── celery_app.py      # Celery broker/backend va include sozlamalari
├── tasks/
│   └── email_task.py      # Resend orqali OTP yuboruvchi Celery task
├── main.py                # FastAPI ilovasi
└── .env                   # Muhit o'zgaruvchilari