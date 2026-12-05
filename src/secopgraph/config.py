"""Validated environment configuration."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings; secrets are supplied through the environment."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    socrata_app_token: str | None = None
    natural_person_salt: str = ""
    region_department: str = "Atlántico"
    start_year: int = 2019
    postgres_dsn: str = "postgresql+psycopg://secop:secop@localhost:5432/secop"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "change-me"
    socrata_page_size: int = 50_000
    data_dir: str = "data"


settings = Settings()
