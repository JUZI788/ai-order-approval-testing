from functools import lru_cache
from pathlib import Path
import os


class Settings:
    app_name = "AI Order Approval Testing API"
    api_v1_prefix = "/api/v1"
    token_secret = os.getenv("TOKEN_SECRET", "dev-secret-change-me")
    token_expires_seconds = int(os.getenv("TOKEN_EXPIRES_SECONDS", "7200"))
    project_root = Path(__file__).resolve().parents[2]
    database_path = Path(os.getenv("DATABASE_PATH", project_root / "data" / "app.db"))
    cors_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
