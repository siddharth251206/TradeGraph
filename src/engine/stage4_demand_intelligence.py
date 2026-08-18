"""
Stage 4 — Demand Intelligence: Multi-factor scoring.

Answers TWO questions (in parallel with Stage 3):
  Q1. "What is wanted WHERE?" — territory-specific demand
  Q2. "What is wanted NOW?" — current demand velocity

Scoring factors (6 for MVP):
  1. semantic_match   — from Stage 3 (content intelligence output)
  2. demand_velocity  — composite EWMA-smoothed demand signal
  3. star_power       — territory-aware cast recognition
  4. asset_readiness  — technical delivery readiness
  5. buyer_fit        — historical buyer preference alignment
  6. budget_fit       — price/budget alignment

All factor scores are in [0, 1].
Final score = weighted sum of factor scores.
Weights are loaded from scoring_weights.yaml (versioned for audit).
"""

from __future__ import annotations

import math
import yaml
import structlog

from src.engine.types import BuyerBrief, Candidate

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Scoring weights (loaded from YAML)
# ---------------------------------------------------------------------------

class ScoringConfig:
    """Versioned scoring configuration loaded from YAML."""

    def __init__(self, yaml_path: str = "src/config/scoring_weights.yaml"):
        with open(yaml_path) as f:
            data = yaml.safe_load(f)

        self.version: str = data.get("version", "unknown")
        w = data.get("weights", {})
        self.weights: dict[str, float] = {
            "semantic_match":  w.get("semantic_match", 0.15),
            "genre_match":     w.get("genre_match", 0.10),
            "language_match":  w.get("language_match", 0.05),
            "demand_velocity": w.get("demand_velocity", 0.10),
            "talent_match":    w.get("talent_match", 0.15),
            "star_power":      w.get("star_power", 0.15),
            "asset_readiness": w.get("asset_readiness", 0.10),
            "buyer_fit":       w.get("buyer_fit", 0.10),
            "budget_fit":      w.get("budget_fit", 0.10),
        }

        t = data.get("thresholds", {})
        self.min_semantic_score: float = t.get("semantic_match", {}).get("min_score", 0.20)
        self.over_budget_decay: float = t.get("budget_fit", {}).get("over_budget_decay", 0.5)
        self.over_budget_max: float = t.get("budget_fit", {}).get("over_budget_max", 1.5)

        r = data.get("slate", {}).get("roles", {})
        self.semantic_direct_match: float = r.get("semantic_direct_match", 0.60)
        self.semantic_partial_match: float = r.get("semantic_partial_match", 0.40)
        self.genre_direct_match: float = r.get("genre_direct_match", 0.80)
        self.genre_partial_match: float = r.get("genre_partial_match", 0.01)

    def compute_final_score(self, candidate: Candidate) -> float:
        """Weighted sum of all factor scores."""
        return (
            self.weights["semantic_match"]  * candidate.semantic_match
            + self.weights["genre_match"]     * candidate.genre_match
            + self.weights["language_match"]  * candidate.language_match
            + self.weights["demand_velocity"] * candidate.demand_velocity
            + self.weights["talent_match"]    * getattr(candidate, "talent_match", 0.5)
            + self.weights["star_power"]      * candidate.star_power
            + self.weights["asset_readiness"] * candidate.asset_readiness
            + self.weights["buyer_fit"]       * candidate.buyer_fit
            + self.weights["budget_fit"]      * candidate.budget_fit
        )


# ---------------------------------------------------------------------------
# Individual scoring factors
# ---------------------------------------------------------------------------

def score_talent_match(
    requested_talent: list[str],
    title_cast: list[str],
    title_directors: list[str],
    match_type: str = "ALL",
) -> tuple[float, list[str]]:
    """Score exact normalized match between requested talent and title cast/directors."""
    from src.engine.talent_matching import match_requested_talent
    score, matched_names = match_requested_talent(requested_talent, title_cast, title_directors, match_type)
    return score, matched_names


def score_demand_velocity(
    title_id: int,
    territory: str,
    demand_features: dict,  # {(title_id, territory_code): DemandFeatureRow}
) -> float:
    """Score demand velocity for (title, territory).

    Returns composite_demand_score from materialized features.
    Falls back to 0.5 (neutral) if no demand data available.
    """
    key = (title_id, territory.upper())
    features = demand_features.get(key)

    if features is None:
        return 0.5  # Neutral — no data

    score = features.get("composite_demand_score")
    if score is None:
        return 0.5

    # Clamp to [0, 1]
    return max(0.0, min(1.0, float(score)))


def score_star_power(
    title_id: int,
    title_metadata: dict,  # {title_id: {star_power_global, genres, ...}}
) -> float:
    """Score star power for a title.

    Uses global star power index (territory-specific index is Phase 6+).
    Falls back to 0.3 (below average) if no data.
    """
    meta = title_metadata.get(title_id, {})
    score = meta.get("star_power_global", 0.3)
    return max(0.0, min(1.0, float(score)))


def score_asset_readiness(
    title_id: int,
    title_metadata: dict,
    brief: BuyerBrief,
) -> float:
    """Score technical asset readiness.

    Checks if the required subtitles/dubbing exist for this title.
    Full score = 1.0 (all requested assets ready, or none requested and some exist)
    Partial = 0.7 (some requested assets ready)
    None = 0.3 (no requested localized assets)
    """
    meta = title_metadata.get(title_id, {})
    has_subs = meta.get("has_subtitles", False)
    has_dub = meta.get("has_dubbing", False)
    sub_langs = {lang.lower() for lang in meta.get("subtitle_languages", [])}
    dub_langs = {lang.lower() for lang in meta.get("dubbing_languages", [])}

    req_subs = {lang.lower() for lang in getattr(brief, "subtitles_required", [])}
    req_dubs = {lang.lower() for lang in getattr(brief, "dubbing_required", [])}
    
    if not req_subs and not req_dubs:
        # Legacy fallback when no explicit requirement is made
        if has_subs and has_dub:
            return 1.0
        elif has_subs or has_dub:
            return 0.7
        else:
            return 0.3
            
    # Check explicitly requested languages
    subs_match = all(req in sub_langs for req in req_subs) if req_subs else True
    dubs_match = all(req in dub_langs for req in req_dubs) if req_dubs else True
    
    subs_partial = any(req in sub_langs for req in req_subs) if req_subs else False
    dubs_partial = any(req in dub_langs for req in req_dubs) if req_dubs else False
    
    if subs_match and dubs_match:
        return 1.0
    elif subs_partial or dubs_partial:
        return 0.7
    else:
        return 0.0


def score_buyer_fit(
    title_id: int,
    buyer_profile: dict | None,
    title_genres: list[str],
    cold_start_score: float = 0.5,
) -> float:
    """Score how well a title fits the buyer's historical preferences.

    If buyer has no profile (cold start) → return neutral 0.5.
    Otherwise, check the buyer's historical genre_preferences.
    """
    if buyer_profile is None or not buyer_profile.get("genre_preferences"):
        return cold_start_score

    genre_prefs = buyer_profile["genre_preferences"]
    if not title_genres:
        return cold_start_score

    # Find the maximum preference score among the candidate's genres
    max_pref = 0.0
    for g in title_genres:
        pref = genre_prefs.get(g, 0.0)
        if pref > max_pref:
            max_pref = pref

    # Scale the max preference (which is typically a frequency proportion)
    # A buyer who buys 50% action movies has pref=0.5 for Action. 
    # Let's map it: if max_pref > 0, it means there's a historical purchase.
    # If they buy it frequently (e.g., > 20%), score high.
    if max_pref == 0.0:
        return 0.3  # known buyer, but no history with this genre (slight penalty)
    elif max_pref > 0.20:
        return 0.9  # core historical genre
    elif max_pref > 0.10:
        return 0.7  # secondary historical genre
    else:
        return 0.6  # marginal historical genre


def score_budget_fit(
    price: float | None,
    budget_max: float | None,
    over_budget_decay: float = 0.5,
    over_budget_max: float = 1.5,
) -> float:
    """Score price/budget alignment.

    REQUIRES BUSINESS VALIDATION:
    The `over_budget_max` (currently 1.5x) and linear decay are algorithmic fallbacks
    for when the budget is a SOFT_TARGET. The business must validate how much flexibility
    is typically acceptable in soft negotiations.

    - No budget specified → 0.8 (slight preference for priced content)
    - No price data → 0.5 (neutral)
    - Under budget → 1.0
    - Over budget up to 1.5x → decays linearly
    - Over budget > 1.5x → 0.0
    """
    if budget_max is None:
        return 0.8
    if price is None:
        return 0.5

    ratio = price / budget_max
    if ratio <= 1.0:
        return 1.0  # Under budget

    if ratio >= over_budget_max:
        return 0.0  # Way over budget

    # Linear decay from 1.0 to 0.0 between 1.0x and over_budget_max
    return 1.0 - ((ratio - 1.0) / (over_budget_max - 1.0))


def score_genre_match(brief_genres: list[str], title_genres: list[str]) -> float:
    """Score structured genre overlap using Jaccard-like similarity.
    
    If no genres requested, returns neutral 0.5.
    If match found, returns [0, 1] based on overlap size.
    """
    if not brief_genres:
        return 0.5
    if not title_genres:
        return 0.0
    
    b_genres = {g.lower() for g in brief_genres}
    t_genres = {g.lower() for g in title_genres}
    
    # Substring match (e.g. "Action Thriller" matches "Action")
    overlap = 0
    for bg in b_genres:
        if any(bg in tg or tg in bg for tg in t_genres):
            overlap += 1
            
    return min(1.0, overlap / len(b_genres))


def score_language_match(
    brief_language: str | None, 
    title_language: str | None, 
    subtitle_languages: list[str], 
    dubbing_languages: list[str]
) -> float:
    """Score primary language match with graceful degradation for localization."""
    if not brief_language:
        return 0.5
        
    req_lang = brief_language.lower()
    t_lang = title_language.lower() if title_language else ""
    
    if req_lang in t_lang or t_lang in req_lang:
        return 1.0
    
    sub_langs = {lang.lower() for lang in subtitle_languages}
    dub_langs = {lang.lower() for lang in dubbing_languages}
    
    if req_lang in dub_langs:
        return 0.8
    if req_lang in sub_langs:
        return 0.6
        
    return 0.0


# ---------------------------------------------------------------------------
# Full demand intelligence scoring pass
# ---------------------------------------------------------------------------

def score_candidates(
    candidates: list[Candidate],
    brief: BuyerBrief,
    demand_features: dict,
    title_metadata: dict,
    buyer_profile: dict | None,
    title_embeddings: dict,
    scoring_config: ScoringConfig,
) -> list[Candidate]:
    """Score all candidates and compute final scores.

    Mutates candidates in-place (adds scores), then sorts by final_score desc.

    This is the Demand Intelligence stage — combines:
    - Demand signals (what is wanted WHERE & NOW)
    - Star power (regional recognition)
    - Asset readiness (delivery feasibility)
    - Buyer fit (historical preference)
    - Budget fit (commercial alignment)

    The semantic_match score comes from Stage 3 (Content Intelligence)
    and is already present on each Candidate.
    """
    for candidate in candidates:
        # Stage 4: Demand Intelligence factors
        req_talent = getattr(brief, "requested_talent", [])
        match_type = getattr(brief, "talent_match_type", "ALL")
        score_tm, matched_names = score_talent_match(
            req_talent,
            title_metadata.get(candidate.title_id, {}).get("cast_names", []),
            title_metadata.get(candidate.title_id, {}).get("director_names", []),
            match_type=match_type,
        )
        candidate.talent_match = score_tm
        candidate.matched_talent = matched_names
        candidate.unmatched_talent = [t for t in req_talent if t not in matched_names]
        
        # Apply the explicit hard gate only when talent is requested
        if req_talent:
            # We determine eligibility strictly based on match_type and matched/unmatched talent
            if match_type == "ALL":
                candidate.talent_eligible = len(candidate.unmatched_talent) == 0
            else:  # ANY
                candidate.talent_eligible = len(candidate.matched_talent) > 0
        else:
            candidate.talent_eligible = True
        candidate.genre_match = score_genre_match(
            brief.genres, candidate.genres
        )
        candidate.language_match = score_language_match(
            brief.language if hasattr(brief, 'language') else None,
            title_metadata.get(candidate.title_id, {}).get("language"),
            title_metadata.get(candidate.title_id, {}).get("has_subtitles", False),
            title_metadata.get(candidate.title_id, {}).get("has_dubbing", False),
        )
        candidate.demand_velocity = score_demand_velocity(
            candidate.title_id, brief.territory, demand_features
        )
        candidate.star_power = score_star_power(
            candidate.title_id, title_metadata
        )
        candidate.asset_readiness = score_asset_readiness(
            candidate.title_id, title_metadata, brief
        )
        candidate.buyer_fit = score_buyer_fit(
            candidate.title_id,
            brief_embedding=None,  # passed in from Stage 3
            buyer_profile=buyer_profile,
            title_embedding=title_embeddings.get(candidate.title_id, []),
        )
        candidate.budget_fit = score_budget_fit(
            price=candidate.price,
            budget_max=brief.budget_max,
            over_budget_decay=scoring_config.over_budget_decay,
            over_budget_max=scoring_config.over_budget_max,
        )

        # Filter by minimum semantic score or budget blowout
        if candidate.semantic_match < scoring_config.min_semantic_score:
            candidate.final_score = 0.0
        elif candidate.budget_fit == 0.0 and brief.budget_max is not None:
            # Hard filter: if budget_fit is exactly 0.0 (way over budget), drop it
            candidate.final_score = 0.0
        else:
            candidate.final_score = scoring_config.compute_final_score(candidate)

    # Sort by final_score descending
    candidates.sort(key=lambda c: c.final_score, reverse=True)
    return candidates
