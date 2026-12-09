
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")

except ImportError:
    pass


FRONTEND_DIR = Path(__file__).resolve().parent.parent


class Settings:
    APP_NAME = "Security Scan Centre"

    DATABASE_URL = os.getenv(
        "SCAN_CENTRE_DB",
        f"sqlite:///{(FRONTEND_DIR / 'scan_centre.db').as_posix()}"
    )

    REPOS_DIR = (
        FRONTEND_DIR / os.getenv("REPOS_DIR", "repos")
    ).resolve()

    SNYK_TOKEN = os.getenv("SNYK_TOKEN", "")

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

    GEMINI_MODEL = os.getenv(
        "GEMINI_MODEL",
        "gemini-3.5-flash-lite"
    )

    OPEN_AI_API_KEY = os.getenv("OPEN_AI_API_KEY", "")

    OPEN_AI_MODEL = os.getenv("OPEN_AI_MODEL", "gpt-6")

    AI_TIMEOUT_SECONDS = 60

    AI_MAX_RETRIES = 1

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://localhost:5173"
        ).split(",")
        if origin.strip()
    ]


settings = Settings()
