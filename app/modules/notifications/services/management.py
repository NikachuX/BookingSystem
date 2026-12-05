from app.core.errors import forbidden
from app.core.roles import Role
from app.core.security import CurrentUser
from app.modules.notifications.repositories.jobs import JobRepository
from app.modules.notifications.schemas import JobResponse
from app.modules.notifications.services.invitations import InvitationService


class NotificationApplicationService:
    def __init__(self, session):
        self.session = session
        self.service = InvitationService(JobRepository(session))

    @staticmethod
    def require_admin(user: CurrentUser):
        if user.role != Role.ADMIN:
            raise forbidden()

    async def list(self, user: CurrentUser, limit, offset):
        self.require_admin(user)
        async with self.session.begin():
            return [JobResponse.model_validate(j) for j in await self.service.repository.list(limit, offset)]

    async def retry(self, user: CurrentUser, job_id):
        self.require_admin(user)
        async with self.session.begin():
            await self.service.retry(job_id)
