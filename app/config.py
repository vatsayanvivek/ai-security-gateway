"""
Central configuration for the AI Security Gateway.

Everything here is read from environment variables (see .env.example).
Defaults are chosen so the project runs locally with zero external
dependencies and zero cloud cost.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Storage
    database_url: str = "sqlite:///./gateway.db"

    # Bootstrap admin key. If left blank, one is generated at startup and
    # printed to the console once — copy it from the logs.
    admin_master_key: str = ""

    # Local model backend
    ollama_base_url: str = "http://localhost:11434"
    ollama_default_model: str = "llama3.2"

    # Cloud provider adapter
    bedrock_mode: str = "mock"  # "mock" or "live"
    aws_region: str = "us-east-1"

    # Security tuning
    injection_block_threshold: int = 70
    injection_flag_threshold: int = 35
    default_rate_limit_rpm: int = 30
    default_budget_usd: float = 5.00


settings = Settings()
