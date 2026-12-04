from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore", hide_input_in_errors=True
    )
    database_url: SecretStr = SecretStr("postgresql+asyncpg://mesto:mesto-demo-password@db:5432/mesto")
    secret_key: SecretStr = SecretStr("local-demo-key-change-before-publishing-mesto-2026")
    algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=120, gt=0, le=1440)
    sql_echo: bool = False
    admin_email: str = "admin@example.com"
    admin_password: SecretStr = SecretStr("AdminDemo123!")
    admin_name: str = "Администратор"
    demo_data: bool = True
    smtp_host: str = "mailpit"
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_starttls: bool = False
    smtp_ssl: bool = False
    smtp_timeout: float = Field(default=5, gt=0, le=30)
    mail_from: str = "Место <meetings@example.com>"
    app_base_url: str = "http://localhost:8080"
    notification_worker_enabled: bool = True
    notification_poll_seconds: float = Field(default=1, gt=0, le=60)
    notification_max_attempts: int = Field(default=8, ge=1, le=30)
    notification_lease_seconds: int = Field(default=180, ge=120, le=3600)

    @property
    def jwt_secret_key(self):
        return self.secret_key

    @property
    def jwt_algorithm(self):
        return self.algorithm

    @model_validator(mode="after")
    def validate_settings(self):
        if not self.database_url.get_secret_value().startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL должен использовать postgresql+asyncpg://")
        if len(self.secret_key.get_secret_value()) < 32:
            raise ValueError("SECRET_KEY должен содержать не менее 32 символов")
        if self.smtp_ssl and self.smtp_starttls:
            raise ValueError("Выберите SMTP_SSL или SMTP_STARTTLS")
        if self.notification_lease_seconds < self.smtp_timeout * 12 + 15:
            raise ValueError("Срок захвата задания должен превышать SMTP_TIMEOUT * 12 + 15 секунд")
        if "\r" in self.mail_from or "\n" in self.mail_from:
            raise ValueError("Некорректный MAIL_FROM")
        return self


@lru_cache
def get_settings():
    return Settings()
