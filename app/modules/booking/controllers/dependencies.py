from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.modules.booking.services.catalog import CatalogService
from app.modules.booking.services.meetings import MeetingService
from app.modules.notifications.public import NotificationsFacade
from app.modules.users.public import UsersFacade


def catalog_service(session: SessionDep):
    return CatalogService(session)


def meeting_service(session: SessionDep):
    return MeetingService(session, UsersFacade(session), NotificationsFacade(session))


CatalogDep = Annotated[CatalogService, Depends(catalog_service)]
MeetingDep = Annotated[MeetingService, Depends(meeting_service)]
