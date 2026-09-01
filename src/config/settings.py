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
    embedding_model: str = "answerdotai/answerai-colbert-small-v1"
    embedding_dim: int = 384

    # --- Adapter API Keys ---
    tmdb_api_key: str = ""
    youtube_api_key: str = ""

    # --- Rights Configuration ---
    rights_staleness_threshold_hours: int = 720  # 30 days
    rights_bitmap_refresh_seconds: int = 60

    # --- Rights Timing (Iteration 2) ---
    # Number of days before expiry at which a title is considered "expiring soon".
    # Used by rights intelligence to flag titles for urgency-aware recommendations.
    rights_expiry_soon_days: int = 90
    # Maximum number of days into the future to consider for future availability.
    # Titles with rights starting beyond this window are not surfaced even when
    # future_availability_ok=True.
    rights_future_max_days: int = 365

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
    openai_api_key: str = ""
    omniroute_api_key: str = ""
    buyer_intelligence_model: str = "gemini-1.5-flash"
    buyer_intelligence_timeout_seconds: int = 15
    # Max tokens for extraction context window
    buyer_intelligence_max_tokens: int = 4096
    
    # --- Local LLM Config (Ollama) ---
    llm_provider: str = "ollama"  # "ollama" or "gemini" or "rule_based"
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "llama3.1"  # Or another model deployed to Ollama

    # --- Hybrid Escalation ---
    # Iteration 1: llm_first_extraction=True makes LLM the primary semantic interpreter.
    # When True, LLM is called first for all requests (not only on escalation).
    # Rule-based extractor is kept strictly as an emergency offline fallback.
    # Set to False to revert to the old hybrid (rule-based first + LLM escalation).
    llm_first_extraction: bool = True

    # When llm_escalation_enabled=True AND llm_first_extraction=False (legacy mode),
    # rule-based runs first and LLM is only called when escalation is triggered.
    llm_escalation_enabled: bool = True
    # Minimum rule-based confidence below which LLM escalation is triggered (one of many triggers)
    llm_fallback_threshold: float = 0.50

    # --- UI Diagnostics ---
    enable_engine_diagnostics: bool = False



# Singleton instance
settings = Settings()
