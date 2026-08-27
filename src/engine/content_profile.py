"""
Stage 3 — Content Intelligence: Clean content profile for each eligible title.

Answers: "What IS this title?"

ContentProfile is the structured output of Stage 3. It carries:
  - Rich metadata from the titles table
  - The pre-computed embedding (for buyer-fit scoring in Stage 4)
  - Normalized genre list
  - Content DNA fields (language, type, year, synopsis)

The semantic similarity score (brief ↔ title) is computed here and
stored on ContentProfile so Stage 4 can consume it without re-running inference.

IMPORTANT: semantic_search() already does the right thing in the existing
stage3_content_intelligence.py. This module adds the rich metadata wrapper.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import structlog

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Content Profile — Stage 3 output
# ---------------------------------------------------------------------------

@dataclass
class ContentProfile:
    """Rich content representation of a single title.

    Created from the titles ORM row + pre-computed embedding.
    Immutable after creation — cached across pipeline stages.
    """
    title_id: int
    title: str
    crm_title_name: str
    language: Optional[str] = None
    title_type: Optional[str] = None   # 'Movie', 'Series', etc.
    release_year: Optional[int] = None
    genres: list[str] = field(default_factory=list)
    synopsis: Optional[str] = None
    cast_names: list[str] = field(default_factory=list)
    director_names: list[str] = field(default_factory=list)
    star_power_global: float = 0.3     # Pre-computed from CRM/TMDB
    star_power_data_available: bool = False  # True only if a real actor-prominence score exists in source data
    has_subtitles: bool = False
    has_dubbing: bool = False
    subtitle_languages: list[str] = field(default_factory=list)
    dubbing_languages: list[str] = field(default_factory=list)
    price: Optional[float] = None
    currency: Optional[str] = None
    historical_deal_price_cr: Optional[float] = None

    # Cultural Transferability scores from F6 Content Analysis (0-100 scale, stored as-is).
    # These represent how well the content's cultural/commercial appeal transfers to each
    # geography. They are METADATA only — not injected into final_score.
    # Source: F6 "CT: India/GCC/SEA/Western Europe (0-100)" columns.
    # Available for 28/30 titles (T08 and T20 have no F6 row).
    content_regional_appeal: dict = field(default_factory=dict)  # e.g. {"ct_india": 92, "ct_gcc": 70}

    # Embedding (384-dim float32 vector) — used for buyer_fit scoring
    embedding: Optional[np.ndarray] = None

    # Stage 3 score (set after semantic_search)
    semantic_match: float = 0.0
    is_exploration: bool = False


def load_content_profiles(
    eligible_title_ids: list[int],
    db_session,
) -> dict[int, ContentProfile]:
    """
    Load rich content profiles for a set of eligible title IDs.

    Returns dict mapping title_id → ContentProfile.
    Titles not found in DB are silently skipped (should not happen
    post-rights-filter, but defensive).
    """
    from src.db.models import Title
    import json

    if not eligible_title_ids:
        return {}

    rows = db_session.query(Title).filter(
        Title.id.in_(eligible_title_ids)
    ).all()

    profiles: dict[int, ContentProfile] = {}
    for row in rows:
        # Parse genres
        genres: list[str] = []
        if row.genres:
            try:
                genres = json.loads(row.genres) if isinstance(row.genres, str) else row.genres
            except Exception:
                genres = []

        # Parse cast
        cast_names: list[str] = []
        if hasattr(row, "cast_names") and row.cast_names:
            try:
                cast_raw = json.loads(row.cast_names) if isinstance(row.cast_names, str) else row.cast_names
                if isinstance(cast_raw, list) and len(cast_raw) > 0 and isinstance(cast_raw[0], dict):
                    cast_names = [c.get("name", "") for c in cast_raw if isinstance(c, dict)]
                elif isinstance(cast_raw, list):
                    cast_names = [str(c) for c in cast_raw]
            except Exception:
                cast_names = []

        # Parse directors
        director_names: list[str] = []
        if hasattr(row, "director_names") and row.director_names:
            try:
                dir_raw = json.loads(row.director_names) if isinstance(row.director_names, str) else row.director_names
                if isinstance(dir_raw, list) and len(dir_raw) > 0 and isinstance(dir_raw[0], dict):
                    director_names = [d.get("name", "") for d in dir_raw if isinstance(d, dict)]
                elif isinstance(dir_raw, list):
                    director_names = [str(d) for d in dir_raw]
            except Exception:
                director_names = []

        # Parse embedding
        embedding = None
        if row.embedding_json:
            try:
                emb = row.embedding_json if isinstance(row.embedding_json, list) else json.loads(row.embedding_json)
                embedding = np.array(emb, dtype=np.float32)
            except Exception:
                embedding = None

        # Release year
        release_year = row.release_year if hasattr(row, "release_year") else None

        # Cultural Transferability scores from F6 Content Analysis
        # Stored in source_metadata.content_analysis.ct_india/ct_gcc/ct_sea/ct_western_europe
        # These are real data (0-100 scale) for 28/30 titles — T08/T20 have no F6 row.
        content_regional_appeal: dict = {}
        source_meta = row.source_metadata or {}
        ca = source_meta.get("content_analysis", {})
        if ca:
            for ct_key in ("ct_india", "ct_gcc", "ct_sea", "ct_western_europe", "ct_average"):
                val = ca.get(ct_key)
                if val is not None:
                    try:
                        content_regional_appeal[ct_key] = float(val)
                    except (TypeError, ValueError):
                        pass
        
        historical_price = source_meta.get("historical_deal_price_cr")

        profiles[row.id] = ContentProfile(
            title_id=row.id,
            title=row.title,
            crm_title_name=row.crm_title_name or row.title,
            language=getattr(row, "original_language", None) or getattr(row, "master_language", None),
            title_type=getattr(row, "title_type", None) or getattr(row, "content_type", None),
            release_year=release_year,
            genres=genres,
            synopsis=row.synopsis,
            cast_names=cast_names,
            director_names=director_names,
            star_power_global=float(getattr(row, "star_power_global", 0.3) or 0.3),
            star_power_data_available=False,  # No actor-prominence field in the source dataset
            has_subtitles=bool(getattr(row, "has_subtitles", False)),
            has_dubbing=bool(getattr(row, "has_dubbing", False)),
            subtitle_languages=getattr(row, "subtitle_languages", []) or [],
            dubbing_languages=getattr(row, "dubbing_languages", []) or [],
            historical_deal_price_cr=historical_price,
            content_regional_appeal=content_regional_appeal,
            embedding=embedding,
        )

    logger.debug(
        "Content profiles loaded",
        requested=len(eligible_title_ids),
        loaded=len(profiles),
    )
    return profiles


def build_brief_text(brief, raw_text: str | None = None) -> str:
    """
    Construct a rich natural-language query string from a StructuredBrief
    for embedding. Incorporates genres, preferences, and territory context.

    Iteration 1 additions:
      - semantic_intent: thematic/counterfactual meaning that shouldn't be
        taxonomized into genres (e.g. "patriotic feel without patriotic genre").
        Appended directly so the embedding captures the intended vibe.
      - similarity_titles: reference titles used as content anchors
        (e.g. "something like Pathaan"). Appended as "similar to X" phrases.
    """
    parts: list[str] = []

    if raw_text:
        parts.append(raw_text)

    if brief.genres:
        parts.append(f"{' '.join(brief.genres)} movies")

    if hasattr(brief, "content_preferences") and brief.content_preferences:
        parts.append(brief.content_preferences)

    # Iteration 1: semantic intent — thematic/counterfactual meaning
    if hasattr(brief, "semantic_intent") and brief.semantic_intent:
        parts.append(brief.semantic_intent)

    # Iteration 1: similarity/reference titles → enrich embedding query
    if hasattr(brief, "similarity_titles") and brief.similarity_titles:
        similarity_phrase = "similar to " + ", ".join(brief.similarity_titles)
        parts.append(similarity_phrase)

    if hasattr(brief, "positive_preferences") and brief.positive_preferences:
        parts.extend(brief.positive_preferences)

    if hasattr(brief, "requested_talent") and brief.requested_talent:
        parts.extend(brief.requested_talent)

    if hasattr(brief, "negative_preferences") and brief.negative_preferences:
        parts.append("avoid " + ", ".join(brief.negative_preferences))

    if hasattr(brief, "language") and brief.language:
        parts.append(f"{brief.language} language")

    if hasattr(brief, "audience_description") and brief.audience_description:
        parts.append(brief.audience_description)

    if not parts:
        # Fallback: minimal territorial context only — no discriminating content signal
        plat = getattr(brief, "platform", None) or ""
        territory = brief.territory or "UNKNOWN"
        logger.warning(
            "build_brief_text: no structured content signal in brief — "
            "semantic search running on territory/platform context only; "
            "results may not reflect buyer intent",
            territory=territory,
            platform=plat,
        )
        parts.append(f"{plat} content for {territory} market")

    return " ".join(parts)


def apply_semantic_scores(
    profiles: dict[int, ContentProfile],
    search_results: list[tuple[int, float]],
    exploration_set: set[int],
) -> dict[int, ContentProfile]:
    """
    Apply semantic similarity scores from stage3 semantic_search()
    back onto ContentProfile objects.
    """
    score_map = {tid: score for tid, score in search_results}
    for title_id, profile in profiles.items():
        profile.semantic_match = score_map.get(title_id, 0.0)
        profile.is_exploration = title_id in exploration_set
    return profiles
