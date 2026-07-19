"""
Global Configuration variables and settings loaders.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# App Sizing & Core
APP_NAME = "Enterprise Decision Intelligence Platform"
ENV = os.getenv("ENV", "development")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///decision_platform.db")

# Authentication Settings
SECRET_KEY = os.getenv("SECRET_KEY", "super-secret-enterprise-key-change-in-prod")
TOKEN_EXPIRY_MINUTES = int(os.getenv("TOKEN_EXPIRY_MINUTES", "120"))

# File Ingestion Limits
MAX_UPLOAD_SIZE_MB = 50
UPLOAD_DIR = "uploads"
CLEANED_DIR = os.path.join("data", "cleaned")
MODELS_DIR = os.path.join("data", "models")

# Ensure required folders exist
for folder in [UPLOAD_DIR, CLEANED_DIR, MODELS_DIR]:
    os.makedirs(folder, exist_ok=True)
