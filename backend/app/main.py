import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.rooms import router as rooms_router
from app.api.routes.websocket import router as websocket_router
from app.core.config import get_settings
from app.game.game_engine import FIXED_DT, GameEngine
from app.rooms.room_manager import RoomManager

settings = get_settings()


async def _cleanup_rooms(manager: RoomManager) -> None:
    while True:
        await asyncio.sleep(30)
        await manager.cleanup_expired_rooms()


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager = RoomManager()
    app.state.room_manager = manager
    app.state.game_engine = GameEngine()
    app.state.fixed_dt = FIXED_DT
    app.state.room_runtimes = {}
    app.state.room_runtime_lock = asyncio.Lock()
    cleanup_task = asyncio.create_task(_cleanup_rooms(manager), name="room-cleanup")
    try:
        yield
    finally:
        tasks = [cleanup_task]
        tasks.extend(
            runtime.game_task
            for runtime in app.state.room_runtimes.values()
            if runtime.game_task is not None
        )
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health_router)
app.include_router(rooms_router)
app.include_router(websocket_router)
