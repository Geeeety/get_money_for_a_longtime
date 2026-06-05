from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import DB_FILE, DEFAULT_PORT, STATIC_PATH, log
from app.database import init_db
from app.routers import agent, ai, assets, dashboard, decisions, frontend, market, memories, reviews, settings, tags


RUN_PORT = DEFAULT_PORT


def set_runtime_port(port: int):
    global RUN_PORT
    RUN_PORT = port


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info(f"数据库位置: {DB_FILE}")
    log.info(f"启动完成，访问 http://localhost:{RUN_PORT}")
    yield
    log.info("服务停止")


def create_app() -> FastAPI:
    init_db()
    app = FastAPI(title="本地 AI 投资管家", version="0.1.0", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC_PATH), name="static")
    app.include_router(frontend.router)
    app.include_router(dashboard.router)
    app.include_router(assets.router)
    app.include_router(ai.router)
    app.include_router(market.router)
    app.include_router(agent.router)
    app.include_router(decisions.router)
    app.include_router(reviews.router)
    app.include_router(memories.router)
    app.include_router(settings.router)
    app.include_router(tags.router)
    return app


app = create_app()
