from typing import Optional

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
  database_url:str
  database_hostname:str
  database_port:str
  database_password:str
  database_name:str
  database_username:str
  secret_key:str
  algorithm:str
  access_token_expire_minutes:int
  judge0_base_url: Optional[str] = None
  judge0_auth_token: Optional[str] = None
  judge0_auth_user: Optional[str] = None
  judge0_timeout: float = 45.0
  judge0_language_ids: Optional[str] = None
  judge0_api_url: str = "https://ce.judge0.com"
  judge0_api_key: Optional[str] = None
  judge0_api_host: Optional[str] = None
  vercel_token: str | None = None
  vercel_team_id: str | None = None
  vercel_project_id: str | None = None
  vercel_gcc_snapshot_id: str | None = None
  
  class Config:
    env_file=".env"
  
settings=Settings()
