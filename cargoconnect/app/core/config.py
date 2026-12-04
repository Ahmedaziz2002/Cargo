from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CargoConnect"
    environment: str = "development"
    database_url: str = "sqlite:///./cargoconnect.db"
    session_secret: str = "change-this-development-session-secret"
    session_cookie_name: str = "cargoconnect_session"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
