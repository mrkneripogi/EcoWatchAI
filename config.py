"""
config.py
Central configuration for EcoWatch AI.
Reads values from environment variables (.env) with sensible defaults so the
app still starts during local development.
"""
import os
from dotenv import load_dotenv

# Load variables from a local .env file if present
load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # --- Core Flask ---
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")

    # --- Database (MySQL via PyMySQL) ---
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_NAME = os.getenv("DB_NAME", "ecowatch_ai")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "alferez1515")

    # Allow a full override via DATABASE_URL, otherwise build a PyMySQL URI.
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,   # re-validate stale MySQL connections
        "pool_recycle": 280,
    }

    # --- Uploads ---
    # Stored inside the app package so url_for('static', ...) can serve them.
    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER", os.path.join(BASE_DIR, "app", "static", "uploads")
    )
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))  # 5 MB

    # --- AI model ---
    MODEL_PATH = os.getenv(
        "MODEL_PATH", os.path.join(BASE_DIR, "models", "waste_classifier.h5")
    )
