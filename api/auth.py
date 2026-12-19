from fastapi import APIRouter, Depends, HTTPException, status
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.deps import get_current_user
from core.security import decode_token
from core.sessions import get_db
from models.users import Users
from schemas.user import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
)
from crud.user import authenticate_user, issue_token_pair, register_user

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> Users:
    return await register_user(db, payload.email, payload.password)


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