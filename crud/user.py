from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import create_access_token, create_refresh_token, verify_password
from models.users import Users


async def register_user(db: AsyncSession, email: str, password_hash: str, username: str) -> Users:
    normalized_email = email.lower()
    normalized_username = username.strip().lower()

    existing_email = await db.scalar(select(Users).where(Users.email == normalized_email))
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu email allaqachon ro'yxatdan o'tgan",
        )

    existing_username = await db.scalar(select(Users).where(Users.username == normalized_username))
    if existing_username is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu username allaqachon band",
        )

    user = Users(
        email=normalized_email,
        username=normalized_username,
        password_hash=password_hash,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Users:
    stmt = select(Users).where(Users.email == email.lower())
    user = await db.scalar(stmt)
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email yoki parol noto'g'ri",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Foydalanuvchi faol emas",
        )
    return user


def issue_token_pair(user_id: int) -> dict[str, str]:
    return {
        "access_token": create_access_token(user_id),
        "refresh_token": create_refresh_token(user_id),
        "token_type": "bearer",
    }