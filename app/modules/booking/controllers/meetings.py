from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import AwareDatetime

from app.core.dependencies import PageDep, UserDep
from app.modules.booking.controllers.dependencies import MeetingDep
from app.modules.booking.enums import MeetingStatus
from app.modules.booking.schemas.meetings import MeetingCreate, MeetingPatch, MeetingResponse

router = APIRouter(prefix="/meetings", tags=["Встречи"])


@router.post("", response_model=MeetingResponse, status_code=201)
async def create_meeting(data: MeetingCreate, user: UserDep, service: MeetingDep, response: Response):
    meeting = await service.create(data, user)
    response.headers["Location"] = f"/api/booking/meetings/{meeting.id}"
    return meeting


@router.get("/me", response_model=list[MeetingResponse])
async def my_meetings(
    user: UserDep,
    service: MeetingDep,
    page: PageDep,
    from_: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    to: AwareDatetime | None = None,
    status: MeetingStatus | None = None,
):
    return await service.list_mine(
        user, starts_at=from_, ends_at=to, status=status, limit=page.limit, offset=page.offset
    )


@router.get("/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(meeting_id: UUID, user: UserDep, service: MeetingDep):
    return await service.get(meeting_id, user)


@router.patch("/{meeting_id}", response_model=MeetingResponse)
async def update_meeting(meeting_id: UUID, data: MeetingPatch, user: UserDep, service: MeetingDep):
    return await service.update(meeting_id, data, user)


@router.post("/{meeting_id}/cancel", status_code=204, response_class=Response)
async def cancel_meeting(meeting_id: UUID, user: UserDep, service: MeetingDep) -> Response:
    await service.cancel(meeting_id, user)
    return Response(status_code=204)
