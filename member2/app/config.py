
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "CausalPin"
    APP_ENV: str = "development"
    DEBUG: bool = True

    DATABASE_READONLY_URL: str = ""

    EVIDENCE_HASH_ALGORITHM: str = "sha256"
    SIGNING_ALGORITHM: str = "ed25519"

    EVIDENCE_STORAGE_PATH: str = "./member2/evidence_storage"

    # Secret key used to generate stable masked identifiers.
    CAUSALPIN_MASKING_KEY: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
