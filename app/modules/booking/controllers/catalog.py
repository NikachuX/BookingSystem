from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import AwareDatetime

from app.core.dependencies import PageDep, UserDep
from app.modules.booking.controllers.dependencies import CatalogDep
from app.modules.booking.schemas.catalog import (
    OfficeCreate,
    OfficeResponse,
    RoomCreate,
    RoomPatch,
    RoomResponse,
)
from app.modules.booking.schemas.meetings import BusyInterval

router = APIRouter(tags=["Каталог"])


@router.get("/offices", response_model=list[OfficeResponse])
async def list_offices(user: UserDep, service: CatalogDep, page: PageDep):
    return await service.list_offices(page.limit, page.offset)


@router.post("/offices", response_model=OfficeResponse, status_code=201)
async def create_office(data: OfficeCreate, user: UserDep, service: CatalogDep):
    return await service.create_office(data, user)


@router.get("/rooms", response_model=list[RoomResponse])
async def list_rooms(
    user: UserDep,
    service: CatalogDep,
    page: PageDep,
    office_id: UUID | None = None,
    include_inactive: bool = False,
):
    return await service.list_rooms(
        user,
        office_id=office_id,
        include_inactive=include_inactive,
        limit=page.limit,
        offset=page.offset,
    )


@router.post("/rooms", response_model=RoomResponse, status_code=201)
async def create_room(data: RoomCreate, user: UserDep, service: CatalogDep):
    return await service.create_room(data, user)


# Статический путь объявлен раньше /rooms/{room_id}.
@router.get("/rooms/available", response_model=list[RoomResponse])
async def available_rooms(
    office_id: UUID,
    starts_at: AwareDatetime,
    ends_at: AwareDatetime,
    user: UserDep,
    service: CatalogDep,
    page: PageDep,
    min_capacity: Annotated[int, Query(ge=1, le=10000)] = 1,
    equipment: Annotated[list[str] | None, Query(max_length=100)] = None,
):
    return await service.available(
        office_id=office_id,
        starts_at=starts_at,
        ends_at=ends_at,
        min_capacity=min_capacity,
        equipment=equipment or [],
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/rooms/{room_id}", response_model=RoomResponse)
async def get_room(room_id: UUID, user: UserDep, service: CatalogDep):
    return await service.get_room(room_id)


@router.patch("/rooms/{room_id}", response_model=RoomResponse)
async def update_room(room_id: UUID, data: RoomPatch, user: UserDep, service: CatalogDep):
    return await service.update_room(room_id, data, user)


@router.get("/rooms/{room_id}/schedule", response_model=list[BusyInterval])
async def room_schedule(
    room_id: UUID,
    user: UserDep,
    service: CatalogDep,
    from_: Annotated[AwareDatetime, Query(alias="from")],
    to: Annotated[AwareDatetime, Query()],
):
    return await service.schedule(room_id, from_, to)
