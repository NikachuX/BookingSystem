from auth_service.repositories.users import UserRepository
from auth_service.schemas import UserRegister, UserLogin, UserResponse, TokenResponse
from auth_service.security.passwords import create_password_hash, verify_password
from auth_service.security.tokens import create_jwt_token
from auth_service.errors import UserAlreadyExistsError, UserNotFound, InvalidPassword


class AuthService:
    def __init__(self, repo: UserRepository):
        self.repo = repo

    async def register_user(self, data: UserRegister) -> UserResponse:
        usr = await self.repo.get_user_by_email(data.email)
        if usr is not None:
            raise UserAlreadyExistsError("Пользователь с таким email уже существует")
        created_user = await self.repo.create_user(UserRegister(
            email=data.email,
            full_name=data.full_name,
            password=create_password_hash(data.password)
        ))
        return UserResponse.model_validate(created_user)

    async def login_user(self, data: UserLogin) -> TokenResponse:
        usr = await self.repo.get_user_by_email(data.email)
        if not usr:
            raise UserNotFound("Пользователь не найден")
        if not verify_password(usr.password, data.password):
            raise InvalidPassword("Неверный пароль")

        token = create_jwt_token({
            "id": usr.id,
            "email": usr.email,
            "role": usr.role.value
        })

        return TokenResponse(token=token, token_type="bearer")

    async def get_user(self, email: str) -> UserResponse:
        usr = await self.repo.get_user_by_email(email)
        if not usr:
            raise UserNotFound("Пользователь не найден")

        return UserResponse.model_validate(usr)
