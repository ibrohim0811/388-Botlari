import json
import os
import secrets

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
import jwt
import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.deps import get_current_user
from core.security import decode_token, hash_password
from core.sessions import get_db
from crud.user import authenticate_user, issue_token_pair, register_user
from models.users import Users
from schemas.user import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
    VerifyRegisterRequest,
)
from tasks.email_task import send_otp_email

load_dotenv()

router = APIRouter(prefix="/auth", tags=["Auth"])
REDIS_OTP_URL = os.getenv("REDIS_OTP_URL", "redis://127.0.0.1:6379/1")
redis_client = aioredis.from_url(REDIS_OTP_URL, decode_responses=True)

OTP_TTL = 300        # 5 daqiqa
MAX_ATTEMPTS = 5     # noto'g'ri urinishlar limiti


@router.post("/register")
async def register_pending(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower()
    username = payload.username.strip().lower()

    # 1. Email va username band emasligini tekshirish
    if await db.scalar(select(Users).where(Users.email == email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu email allaqachon ro'yxatdan o'tgan",
        )
    if await db.scalar(select(Users).where(Users.username == username)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu username allaqachon band",
        )

    # 2. Cooldown tekshiruvi
    cooldown_key = f"otp_cooldown:{email}"
    if await redis_client.exists(cooldown_key):
        raise HTTPException(status_code=429, detail="1 daqiqadan keyin qayta urinib ko'ring")

    # 3. Parolni hash qilish va OTP yaratish
    password_hash = hash_password(payload.password)
    code = f"{secrets.randbelow(1_000_000):06d}"

    pending_data = {
        "email": email,
        "username": username,
        "password_hash": password_hash,
        "code": code,
        "attempts": 0,
    }

    await redis_client.setex(f"pending_reg:{email}", OTP_TTL, json.dumps(pending_data))
    await redis_client.setex(cooldown_key, 60, "1")

    # 5. Celery orqali Resend bilan email yuborish
    send_otp_email.delay(email, code)

    return {"message": "Tasdiqlash kodi emailingizga yuborildi", "expires_in": OTP_TTL}


@router.post("/verify-register")
async def verify_and_create_user(payload: VerifyRegisterRequest, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower()
    key = f"pending_reg:{email}"

    raw = await redis_client.get(key)
    if not raw:
        raise HTTPException(status_code=400, detail="Kod muddati tugagan yoki so'rov topilmadi")

    data = json.loads(raw)

    if data["attempts"] >= MAX_ATTEMPTS:
        await redis_client.delete(key)
        raise HTTPException(status_code=429, detail="Urinishlar limiti tugadi, qaytadan ro'yxatdan o'ting")

    # Constant-time solishtirish
    if not secrets.compare_digest(data["code"], payload.code.strip()):
        data["attempts"] += 1
        if data["attempts"] >= MAX_ATTEMPTS:
            await redis_client.delete(key)
            raise HTTPException(status_code=429, detail="Urinishlar limiti tugadi, qaytadan ro'yxatdan o'ting")
        ttl = await redis_client.ttl(key)
        if ttl > 0:
            await redis_client.setex(key, ttl, json.dumps(data))
        raise HTTPException(status_code=400, detail="Noto'g'ri tasdiqlash kodi")

    # DB'ga saqlash (race condition uchun DB'da unique constraint ham bo'lsin)
    try:
        user = await register_user(
            db,
            email=data["email"],
            username=data["username"],
            password_hash=data["password_hash"],
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Email yoki username allaqachon ro'yxatdan o'tgan")

    # Muvaffaqiyatli yaratilgach Redis'dagi vaqtinchalik yozuvni o'chiramiz
    await redis_client.delete(key)
    await redis_client.delete(f"otp_cooldown:{email}")

    return {"id": user.id, "email": user.email, "username": user.username, "status": "created"}


@router.post("/login", response_model=TokenPairResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    user = await authenticate_user(db, payload.email, payload.password)
    return issue_token_pair(user.id)


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh_tokens(payload: RefreshRequest, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Refresh token noto'g'ri yoki muddati tugagan",
    )

    try:
        data = decode_token(payload.refresh_token)
    except jwt.PyJWTError:
        raise unauthorized from None

    if data.get("type") != "refresh":
        raise unauthorized

    sub = data.get("sub")
    if not sub or not str(sub).isdigit():
        raise unauthorized

    user = await db.scalar(select(Users).where(Users.id == int(sub)))
    if user is None or not user.is_active:
        raise unauthorized

    return issue_token_pair(user.id)


@router.get("/me", response_model=UserResponse)
async def me(current_user: Users = Depends(get_current_user)) -> Users:
    return current_user