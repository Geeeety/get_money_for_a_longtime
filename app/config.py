import logging
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data"
DB_PATH.mkdir(parents=True, exist_ok=True)
DB_FILE = Path(os.environ.get("LOCAL_AI_DB_FILE", str(DB_PATH / "app.db")))
DB_FILE.parent.mkdir(parents=True, exist_ok=True)
FRONTEND_PATH = BASE_DIR / "index.html"
STATIC_PATH = BASE_DIR / "static"

RUN_HOST = "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("PORT", "8000"))
DEFAULT_AI_PROVIDER = "deepseek"
DEFAULT_AI_MODEL = "deepseek-v4-pro"
DEFAULT_AI_BASE_URL = "https://api.deepseek.com"
DEFAULT_REASONING_EFFORT = "high"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("test")
