from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app.config import FRONTEND_PATH


router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def serve_frontend():
    if FRONTEND_PATH.exists():
        return HTMLResponse(FRONTEND_PATH.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>缺少 index.html</h1><p>请将 index.html 放在与 main.py 相同的目录中。</p>")
