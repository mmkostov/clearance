"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Approximate USD cost per 1M tokens for observability reporting.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1-nano": (0.10, 0.40),
}


class Settings(BaseSettings):
    """Runtime settings for Clearance."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Clearance"
    environment: str = "development"

    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_verifier_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "clearance_knowledge"

    sqlite_db_path: str = "./data/clearance.db"
    checkpoint_db_path: str = "./data/checkpoints.db"

    retrieval_top_k: int = 5
    max_retrieval_attempts: int = 2
    graph_recursion_limit: int = 15

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate token cost in USD using the configured pricing table."""
    input_rate, output_rate = MODEL_PRICING_PER_1M.get(model, MODEL_PRICING_PER_1M["gpt-4o-mini"])
    return round((input_tokens / 1_000_000) * input_rate + (output_tokens / 1_000_000) * output_rate, 6)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
