from contextlib import asynccontextmanager

from fastapi import FastAPI

from auth_service.api.auth import router as auth_router
from auth_service.api.users import router as users_router
from auth_service.db.init_db import create_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_tables()
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(auth_router)
app.include_router(users_router)
