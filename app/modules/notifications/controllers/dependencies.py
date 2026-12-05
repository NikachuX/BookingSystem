from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.modules.notifications.services.management import NotificationApplicationService


def notification_service(session: SessionDep):
    return NotificationApplicationService(session)


NotificationDep = Annotated[NotificationApplicationService, Depends(notification_service)]
