"""
Application settings loaded from environment variables.

Uses Pydantic Settings for type-safe configuration with .env file support.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the recommendation engine.

    All values can be overridden via environment variables or a .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Database ---
    database_url: str = "postgresql://rec_user:changeme@localhost:5432/rec_engine"
    crm_database_url: str = "postgresql://rec_user:changeme@localhost:5432/crm_db"

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"

    # --- API ---
    api_key: str = "dev-api-key"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    log_level: str = "INFO"

    # --- Embedding Model ---
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # --- Adapter API Keys ---
    tmdb_api_key: str = ""
    youtube_api_key: str = ""

    # --- Rights Configuration ---
    rights_staleness_threshold_hours: int = 720  # 30 days
    rights_bitmap_refresh_seconds: int = 60

    # --- Recommendation Engine ---
    stage2_candidate_count: int = 50  # Out of ~100 movies, top-50 is reasonable
    exploration_fraction: float = 0.10
    default_slate_size: int = 10

    # --- Scoring ---
    scoring_weights_path: str = "src/config/scoring_weights.yaml"

    # --- Buyer Intelligence (Stage 1) ---
    # Set GEMINI_API_KEY to enable LLM-based extraction.
    # If unset, the rule-based extractor is used (no external API calls).
    gemini_api_key: str = ""
    buyer_intelligence_model: str = "gemini-1.5-flash"
    buyer_intelligence_timeout_seconds: int = 15
    # Max tokens for extraction context window
    buyer_intelligence_max_tokens: int = 4096
    
    # --- Local LLM Config (Ollama) ---
    llm_provider: str = "ollama"  # "ollama" or "gemini" or "rule_based"
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "llama3.1"  # Or another model deployed to Ollama

    # --- UI Diagnostics ---
    enable_engine_diagnostics: bool = False



# Singleton instance
settings = Settings()
