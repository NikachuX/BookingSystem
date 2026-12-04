from app.modules.users.errors import AuthError


class DirectoryService:
    def __init__(self, repository):
        self.repository = repository

    async def resolve(self, ids):
        if not ids:
            return []
        users = await self.repository.lookup(ids)
        if {str(u.id) for u in users} != {str(i) for i in ids}:
            raise AuthError(
                "unknown_participants", "Один или несколько участников не найдены в справочнике.", 422
            )
        return users
