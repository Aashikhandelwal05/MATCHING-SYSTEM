"""Application configuration via environment variables and .env file."""
from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Security
    api_key: str = Field(..., min_length=1, description="API_KEY environment variable is required and cannot be empty.")

    # Database
    database_url: str = "sqlite:///./matching_system.db"

    # Embedding
    embedding_backend: str = "sentence_transformers"
    embedding_model: str = "all-MiniLM-L6-v2"

    # Similarity threshold
    min_similarity: float = 0.30
    outside_category_min_similarity: float = 0.55
    in_category_min_similarity: float = 0.30

    # Ranking weights (must sum to 1.0)
    w_similarity: float = 0.60
    w_price: float = 0.15
    w_location: float = 0.10
    w_rating: float = 0.10
    w_duration: float = 0.05

    # Product ranking weights used only when product specs are requested.
    w_spec_similarity: float = 0.35
    w_spec: float = 0.30
    w_spec_price: float = 0.15
    w_spec_location: float = 0.10
    w_spec_rating: float = 0.10

    # Logging
    log_level: str = "INFO"

    @model_validator(mode="after")
    def validate_weights(self) -> "Settings":
        total = round(self.w_similarity + self.w_price + self.w_location + self.w_rating + self.w_duration, 10)
        if abs(total - 1.0) > 1e-9:
            raise ValueError(
                f"Ranking weights must sum to 1.0 but got {total:.10f}. "
                "Check W_SIMILARITY, W_PRICE, W_LOCATION, W_RATING, W_DURATION."
            )
        product_total = round(self.w_spec_similarity + self.w_spec + self.w_spec_price + self.w_spec_location + self.w_spec_rating, 10)
        if abs(product_total - 1.0) > 1e-9:
            raise ValueError("Product spec ranking weights must sum to 1.0")
        return self


# Singleton – import this everywhere
settings = Settings()
