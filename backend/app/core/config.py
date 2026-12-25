"""Central configuration. Every secret/tunable comes from environment variables."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./twiggy.db"
    # Business rules
    confirmation_ttl_seconds: int = 600
    high_value_threshold: int = 2000
    token_ttl_days: int = 30
    eval_token_ttl_days: int = 7
    free_delivery_subtotal: int = 400
    max_item_quantity: int = 50
    # Delivery model: travel = road_factor * haversine_km / speed_kmph * 60 + handoff
    courier_speed_kmph: float = 20.0
    road_factor: float = 1.3
    handoff_minutes: int = 5
    # Order simulator: real seconds per simulated minute = 60 / sim_speed
    sim_speed: float = 10.0
    sim_accept_after_seconds: int = 30
    sim_prepare_after_seconds: int = 90
    sim_background_interval_seconds: float = 5.0
    # LLM (provider independent; key only needed by the agent)
    llm_provider: str = "gemini"
    gemini_api_key: str | None = Field(default=None)
    gemini_model: str = "gemini-3.8-flash"
    # Agent talks to MCP over HTTP; if unset the app mounts itself (loopback).
    mcp_internal_url: str | None = None
    cors_origins: str = "http://localhost:3000"
    dataset_dir: str = "../dataset"
    log_level: str = "INFO"

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
