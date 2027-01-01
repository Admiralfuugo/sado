import os
from pathlib import Path

from dotenv import load_dotenv

# Loyiha ildizidagi .env (lokal ishga tushirish uchun). Docker'da compose o'zi uzatadi.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin").strip() or "admin"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/app.db")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
PUBLIC_URL = os.getenv("PUBLIC_URL", "").rstrip("/")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).resolve()
MEDIA_DIR = DATA_DIR / "media"
LOGO_PATH = DATA_DIR / "logo.png"

MEDIA_DIR.mkdir(parents=True, exist_ok=True)
