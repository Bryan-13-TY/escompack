"""Configuración general de la aplicación, leída del entorno."""

from functools import cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Variables `ESCOMPACK_*` (o su valor por defecto)."""

    model_config = SettingsConfigDict(
        env_prefix="ESCOMPACK_", env_file=".env", extra="ignore"
    )

    captures_dir: Path = Path("captures")
    mongo_url: str = "mongodb://mongodb:27017"


@cache
def get_app_settings() -> AppSettings:
    """Devuelve la configuración, creada una sola vez."""
    return AppSettings()
