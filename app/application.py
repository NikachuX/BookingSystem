import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import models  # noqa: F401 -- регистрация метаданных
from app.core.config import Settings, get_settings
from app.core.database import database
from app.core.dependencies import SessionDep
from app.core.errors import DomainError
from app.modules.booking.controllers.catalog import router as catalog_router
from app.modules.booking.controllers.handlers import register_handlers
from app.modules.booking.controllers.meetings import router as meetings_router
from app.modules.notifications.adapters.smtp import SMTPAdapter
from app.modules.notifications.controllers.routes import router as notifications_router
from app.modules.notifications.services.delivery import DeliveryService
from app.modules.users.controllers.routes import router as users_router
from app.modules.users.errors import AuthError

ROOT = Path(__file__).resolve().parents[1]


def create_app(settings: Settings | None = None):
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app):
        async with database(settings) as sessions:
            app.state.settings = settings
            app.state.session_factory = sessions
            stop = asyncio.Event()
            app.state.delivery = DeliveryService(sessions, settings, SMTPAdapter(settings))
            task = (
                asyncio.create_task(app.state.delivery.run(stop))
                if settings.notification_worker_enabled
                else None
            )
            try:
                yield
            finally:
                stop.set()
                if task:
                    await task

    app = FastAPI(title="Место", version="2.0.0", lifespan=lifespan)
    register_handlers(app)

    @app.exception_handler(AuthError)
    async def auth_error(request: Request, exc: AuthError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
            headers={"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None,
        )

    app.include_router(users_router, prefix="/api/auth")
    app.include_router(catalog_router, prefix="/api/booking")
    app.include_router(meetings_router, prefix="/api/booking")
    app.include_router(notifications_router, prefix="/api/notifications")

    @app.get("/health", include_in_schema=False)
    @app.get("/api/auth/health/live", include_in_schema=False)
    @app.get("/api/booking/health/live", include_in_schema=False)
    @app.get("/health/live", tags=["Состояние"])
    async def live():
        return {"status": "ok"}

    @app.get("/api/auth/health/ready", include_in_schema=False)
    @app.get("/api/booking/health/ready", include_in_schema=False)
    @app.get("/health/ready", tags=["Состояние"])
    async def ready(session: SessionDep):
        try:
            await session.execute(text("SELECT 1"))
        except Exception:
            raise DomainError("database_unavailable", "База данных недоступна.", 503) from None
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(ROOT / "frontend/index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/favicon.svg", include_in_schema=False)
    async def favicon():
        return FileResponse(ROOT / "frontend/favicon.svg")

    app.mount("/static", StaticFiles(directory=ROOT / "frontend"), name="static")
    return app
