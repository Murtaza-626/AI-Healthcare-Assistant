"""
config.py
Centralised application configuration.

Values are read from environment variables or from a local .env file.
get_settings() is called once during application startup, see the lifespan
handler in backend.py, so a missing key produces one readable error at boot
instead of an exception deep inside a request.
"""
import os
from functools import lru_cache

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Port 5173 is the default Vite dev server port used by the React frontend
DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    DATABASE_URL: str

    # Cloud AI services
    GEMINI_API_KEY: str
    GROQ_API_KEY: str
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_WHISPER_MODEL: str = "whisper-large-v3"

    # Seconds before an external cloud call is abandoned. The asynchronous
    # facade of Section 4.3 depends on external latency being bounded.
    CLOUD_TIMEOUT_SECONDS: float = 30.0

    # Largest audio clip accepted by /transcribe, in megabytes. A browser
    # recording of a spoken symptom list is far smaller than this.
    AUDIO_MAX_MB: float = 10.0

    # Browser origins allowed to call this API, comma separated
    CORS_ORIGINS: str = DEFAULT_CORS_ORIGINS


@lru_cache
def get_settings() -> Settings:
    """Return the validated settings, building them only on the first call."""
    return Settings()


def get_cors_origins() -> list[str]:
    """Allowed browser origins, read without triggering full validation.

    CORSMiddleware has to be registered while the module is imported, which is
    before the startup check runs, so this reads the single variable it needs
    instead of building the whole Settings object.
    """
    load_dotenv()
    raw = os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]
