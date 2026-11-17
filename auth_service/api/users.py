"""HTTP-контроллер получения текущего пользователя."""

from fastapi import APIRouter, Depends, HTTPException

from auth_service.api.dependencies import get_user_from_token, get_user_service
from auth_service.errors import UserNotFound
from auth_service.schemas import UserResponse
from auth_service.services.auth import AuthService


router = APIRouter(tags=["users"])


@router.get("/user")
async def get_user(
    email: str = Depends(get_user_from_token),
    service: AuthService = Depends(get_user_service),
) -> UserResponse:
    try:
        usr = await service.get_user(email)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return usr
