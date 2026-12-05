from uuid import UUID

from fastapi import APIRouter, Response

from app.core.dependencies import PageDep, UserDep
from app.modules.notifications.controllers.dependencies import NotificationDep
from app.modules.notifications.schemas import JobResponse

router = APIRouter(tags=["Уведомления"])


@router.get("", response_model=list[JobResponse])
async def jobs(user: UserDep, page: PageDep, service: NotificationDep):
    return await service.list(user, page.limit, page.offset)


@router.post("/{job_id}/retry", status_code=204)
async def retry(job_id: UUID, user: UserDep, service: NotificationDep):
    await service.retry(user, job_id)
    return Response(status_code=204)
