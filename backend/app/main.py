import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .admin import router as admin_router
from .api import router
from .onboarding import router as onboarding_router
from .config import CORS_ORIGINS, MEDIA_DIR
from .db import init_db
from .scheduler import start_scheduler, stop_scheduler
from .telegram import managers, start_all, stop_all, webhook_secret

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await start_all()
    start_scheduler()
    yield
    stop_scheduler()
    await stop_all()


app = FastAPI(title="Kanal boshqaruvi", lifespan=lifespan)
if CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                       allow_methods=["*"], allow_headers=["*"])
app.include_router(router)
app.include_router(onboarding_router)
app.include_router(admin_router)


_tasks: set = set()


@app.post("/tg/{user_id}")
async def telegram_webhook(user_id: int, request: Request,
                           x_telegram_bot_api_secret_token: str = Header(default="")):
    """Foydalanuvchi botiga kelgan yangilanish. Javobni kutmasdan qaytamiz, ish fonda davom etadi."""
    m = managers.get(user_id)
    if not m or not hmac.compare_digest(x_telegram_bot_api_secret_token, webhook_secret(user_id)):
        raise HTTPException(403)
    task = asyncio.create_task(m.feed(await request.json()))
    _tasks.add(task)  # vazifa tugaguncha havola saqlanadi
    task.add_done_callback(_tasks.discard)
    return {"ok": True}
app.mount("/api/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")
