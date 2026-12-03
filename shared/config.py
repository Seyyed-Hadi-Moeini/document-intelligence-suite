"""
Configuration Module
Centralized configuration management using Pydantic Settings.
Compatible with both Pydantic v1 and v2.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Any

try:
    # Pydantic v2
    from pydantic import Field
    from pydantic_settings import BaseSettings
    from pydantic import ConfigDict as SettingsConfigDict
    PYDANTIC_V2 = True
except ImportError:
    # Pydantic v1
    from pydantic import BaseSettings, Field
    PYDANTIC_V2 = False


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    if PYDANTIC_V2:
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            case_sensitive=False,
            extra="ignore",
        )
    else:
        class Config:
            env_file = ".env"
            env_file_encoding = "utf-8"
            case_sensitive = False
            extra = "ignore"

    # Application
    app_name: str = "AI_pro"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"  # development, staging, production

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 1
    api_timeout: int = 30

    # CORS
    cors_origins: List[str] = Field(default_factory=lambda: ["*"])
    cors_allow_credentials: bool = True
    cors_allow_methods: List[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: List[str] = Field(default_factory=lambda: ["*"])

    # PDF Analyzer
    pdf_default_backend: str = "pypdf"
    pdf_max_file_size: int = 100 * 1024 * 1024  # 100 MB
    pdf_upload_dir: Path = Path("/tmp/ai_pro_uploads")

    # Automation
    automation_config_path: Path = Path("automation/automation_config.json")
    automation_enabled: bool = True
    automation_max_concurrent_tasks: int = 5

    # GitHub Actions
    github_actions_output_dir: Path = Path(".github/workflows")

    # Logging
    log_level: str = "INFO"
    log_file: Optional[Path] = None
    log_json_format: bool = False

    # Security
    api_key_enabled: bool = False
    api_key: Optional[str] = None

    # Rate limiting
    rate_limit_requests: int = 100
    rate_limit_window: int = 60  # seconds

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment.lower() == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment.lower() == "development"


@lru_cache
def get_settings() -> Settings:
    """
    Get cached settings instance.

    Returns:
        Settings instance loaded from environment
    """
    return Settings()
