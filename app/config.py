from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str

    # Authentication
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # CORS: comma-separated frontend origins
    frontend_origins: str = "http://localhost:5173"

    # Judge0 (legacy configuration; preserved)
    judge0_base_url: str | None = None
    judge0_auth_token: str | None = None
    judge0_auth_user: str | None = None
    judge0_timeout: float = 45.0
    judge0_language_ids: str | None = None
    judge0_api_url: str = "https://ce.judge0.com"
    judge0_api_key: str | None = None
    judge0_api_host: str | None = None

    # Vercel Sandbox
    vercel_token: str | None = None
    vercel_team_id: str | None = None
    vercel_project_id: str | None = None
    vercel_gcc_snapshot_id: str | None = None

    # Keep the existing provider active unless the deployment opts into OnlineCompiler.
    execution_provider: Literal["vercel", "onlinecompiler"] = "vercel"
    onlinecompiler_api_key: str | None = None
    onlinecompiler_base_url: str = "https://api.onlinecompiler.io"


settings = Settings()