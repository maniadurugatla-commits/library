import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Uses your Mani@1122 key from .env
    SECRET_KEY = os.getenv("SECRET_KEY", "fallback_if_env_fails")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = False  # Set to True if using HTTPS
    SESSION_COOKIE_SAMESITE = "Lax"