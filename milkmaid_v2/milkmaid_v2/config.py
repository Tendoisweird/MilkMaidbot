from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    BOT_TOKEN: str
    OWNER_ID: int
    CHANNEL_ID: str

    DATABASE_URL: str
    TIMEZONE: str = "Africa/Johannesburg"

    SUBSCRIPTION_7_DAY_STARS: int = 100
    SUBSCRIPTION_30_DAY_STARS: int = 300


settings = Settings()
