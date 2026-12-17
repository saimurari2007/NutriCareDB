import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Production database: Supabase PostgreSQL, read from the DATABASE_URL env var.
DATABASE_URL = os.environ.get("DATABASE_URL")

# Local fallback (dev / tests) only used when DATABASE_URL is not set.
DATABASE_PATH = BASE_DIR / "database" / "nutricare.db"


class Config:
    SECRET_KEY = os.environ.get("NUTRICARE_SECRET_KEY", "nutricare-local-prototype-dev-key")
    DATABASE_URL = DATABASE_URL
    DATABASE = str(DATABASE_PATH)
    JSON_AS_ASCII = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max for backup JSON restore
