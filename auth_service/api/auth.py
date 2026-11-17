from fastapi import APIRouter, Depends, HTTPException

from auth_service.api.dependencies import get_user_service
from auth_service.errors import InvalidPassword, UserAlreadyExistsError, UserNotFound
from auth_service.schemas import TokenResponse, UserLogin, UserRegister, UserResponse
from auth_service.services.auth import AuthService


router = APIRouter(tags=["auth"])


@router.post("/register")
async def register(
    user: UserRegister,
    service: AuthService = Depends(get_user_service),
) -> UserResponse:
    try:
        usr = await service.register_user(user)
    except UserAlreadyExistsError:
        raise HTTPException(
            status_code=409,
            detail="Пользователь с таким email уже существует",
        )
    return usr


@router.post("/login")
async def login(
    user: UserLogin,
    service: AuthService = Depends(get_user_service),
) -> TokenResponse:
    try:
        token = await service.login_user(user)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    except InvalidPassword:
        raise HTTPException(status_code=401, detail="Неверный пароль")
    return token
