import os
import secrets


class Settings:
    APP_NAME = "Meridian Retail"
    APP_VERSION = "1.4.2"

    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./meridian.db")

    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)

    STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "")

    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY", "")

    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")

    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")

    DEBUG = True
    CORS_ORIGINS = ["*"]
    UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
    MAX_UPLOAD_SIZE_MB = 50

    DEFAULT_TAX_RATE = 0.2
    EXPRESS_SHIPPING_FEE = 9.99
    STANDARD_SHIPPING_FEE = 3.99
    FREE_SHIPPING_THRESHOLD = 50.0


settings = Settings()