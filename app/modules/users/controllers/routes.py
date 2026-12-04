from typing import Annotated

from fastapi import APIRouter, Query

from app.modules.users.controllers.dependencies import ServiceDep, UserIdDep
from app.modules.users.schemas import TokenResponse, UserLogin, UserRegister, UserResponse, UsersLookup

router = APIRouter()


@router.post("/register", status_code=201, response_model=UserResponse, tags=["Вход"])
async def register(data: UserRegister, service: ServiceDep):
    return await service.register(data)


@router.post("/login", response_model=TokenResponse, tags=["Вход"])
async def login(data: UserLogin, service: ServiceDep):
    return await service.login(data)


@router.get("/user", response_model=UserResponse, tags=["Сотрудники"])
async def me(user_id: UserIdDep, service: ServiceDep):
    return await service.get_user(user_id)


@router.get("/users", response_model=list[UserResponse], tags=["Сотрудники"])
async def directory(
    user_id: UserIdDep,
    service: ServiceDep,
    search: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await service.directory(search.strip(), limit, offset)


@router.post("/users/lookup", response_model=list[UserResponse], tags=["Сотрудники"])
async def lookup(data: UsersLookup, user_id: UserIdDep, service: ServiceDep):
    return await service.lookup([str(i) for i in data.user_ids])
