# ==============================================================================
# MODULE: CONFIGURATION & ENVIRONMENT SETTINGS
# ==============================================================================
# Loads application environment variables and establishes global configuration.
# ==============================================================================

import os
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# ------------------------------------------------------------------------------
# Task 1: Environment File Loading
# ------------------------------------------------------------------------------
load_dotenv()


# ------------------------------------------------------------------------------
# Task 2: Application Settings Schema & Properties
# ------------------------------------------------------------------------------
class Settings(BaseSettings):
    SECRET_KEY: str = os.getenv("SECRET_KEY", "agrismart-secret-key-change-in-production-2026")
    DEBUG: bool = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")
    
    # Database connection parameters
    DB_NAME: str = os.getenv("DB_NAME", "agrismart")
    DB_USER: str = os.getenv("DB_USER", "postgres")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: str = os.getenv("DB_PORT", "5432")
    
    # Direct database URL override (optional, takes precedence if set, e.g. for Render/Railway/Heroku/Docker)
    DATABASE_URL_OVERRIDE: str = os.getenv("DATABASE_URL", "")

    # Mandi data provider credentials
    ENABLE_LIVE_MANDI_API: bool = os.getenv("ENABLE_LIVE_MANDI_API", "false").lower() in ("true", "1", "yes")
    DHARUN_API_KEY: str = os.getenv("DHARUN_API_KEY", "")
    DATAGOV_API_KEY: str = os.getenv("DATAGOV_API_KEY", "")
    MANDI_RESOURCE_ID: str = os.getenv("MANDI_RESOURCE_ID", "35985678-0d79-46b4-9ed6-6f13308a1d24")
    
    @property
    def DATABASE_URL(self) -> str:
        """Constructs the standard PostgreSQL connection URI string."""
        if self.DATABASE_URL_OVERRIDE:
            url = self.DATABASE_URL_OVERRIDE
            # Fix postgres:// legacy prefixes often provided by hosting platforms like Render/Heroku
            if url.startswith("postgres://"):
                url = url.replace("postgres://", "postgresql://", 1)
            return url
        if self.DB_PASSWORD:
            return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        return f"postgresql://{self.DB_USER}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"


# ------------------------------------------------------------------------------
# Task 3: Global Settings Instance Initialization
# ------------------------------------------------------------------------------
settings = Settings()
