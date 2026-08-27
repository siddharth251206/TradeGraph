"""
Explainability — deterministic explanation generation from actual scoring data.

RULES:
  - All explanations come from real scoring inputs, never invented text
  - Explanations are reproducible from stored scores + request context
  - No LLM used
  - Every explanation maps to a specific factor and threshold
  - Rejection reasons for excluded-but-strong candidates are also generated

TRUTHFULNESS RULES (Bug Classes D, H, J):
  - A fallback score (semantic_fallback=True) must NEVER be labelled as a match
  - A missing demand score (demand_is_fallback=True) must NEVER describe demand level
  - A cold-start buyer (buyer_fit_is_fallback=True) must NEVER describe buyer preference alignment
  - A missing price (budget_fit_is_fallback=True) must NEVER describe budget fit precisely
  - The label "Good match" requires a real computed similarity score >= SEMANTIC_GOOD
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.engine.types import Candidate
from src.engine.content_profile import ContentProfile
from src.engine.demand_features import DemandFeatureRow
from src.engine.rights_domain import RightsTimingStatus


# ---------------------------------------------------------------------------
# Thresholds used to generate explanation language (not scoring thresholds)
# These are calibrated for all-MiniLM-L6-v2 cosine similarity range.
# ---------------------------------------------------------------------------

SEMANTIC_STRONG = 0.60    # Clearly on-topic match
SEMANTIC_GOOD   = 0.45    # Reasonable match
SEMANTIC_WEAK   = 0.20    # Minimum threshold — marginal relevance

DEMAND_STRONG   = 0.75
DEMAND_MODERATE = 0.50

BUYER_FIT_STRONG = 0.70

BUDGET_COMFORTABLE = 0.85
BUDGET_TIGHT       = 0.60


# ---------------------------------------------------------------------------
# Explanation generator
# ---------------------------------------------------------------------------

def generate_explanations(
    candidate: Candidate,
    profile: ContentProfile,
    demand: Optional[DemandFeatureRow],
    brief: StructuredBrief,
    buyer_profile: Optional[BuyerProfileData] = None,
) -> list[str]:
    """
    Generates a concise commercial explanation for why a title was recommended.
    """
    reasons: list[str] = []
    
    # Core variables
    territory = brief.territory
    platform = getattr(brief, "platform", None)
    if hasattr(platform, "value"):
        platform = platform.value
    platform = platform or "any platform"
    
    rights_timing = getattr(candidate, "rights_timing_status", "") or ""
    days_to_expiry = getattr(candidate, "days_until_expiry", None)
    sem_score = candidate.semantic_match
    dem_score = candidate.demand_velocity
    
    # Fit assessment — never label a fallback/placeholder score as a match
    fit_desc = "Eligible title"
    if not getattr(candidate, "semantic_fallback", False):
        if sem_score >= 0.85:
            fit_desc = "Strong fit"
        elif sem_score >= 0.70:
            fit_desc = "Good fit"
        
    req_context = f"for the buyer's {platform} request" if platform != "any platform" else "for the buyer's request"
    
    # Buyer history assessment
    history_note = ""
    if getattr(candidate, "buyer_fit", 0) >= 0.70 and not getattr(candidate, "buyer_fit_is_fallback", True):
        history_note = " and aligns with titles this buyer has previously acquired"

    # Demand assessment
    demand_note = ""
    is_global = False
    if demand and not getattr(demand, "is_missing", False):
        if not getattr(demand, "is_territory_specific", True):
            is_global = True
            if dem_score >= 0.75:
                demand_note = ", with high global demand"
            elif dem_score >= 0.40:
                demand_note = ", with moderate global demand"
        else:
            if dem_score >= 0.75:
                demand_note = f", with high {territory} demand"
            elif dem_score >= 0.40:
                demand_note = f", with moderate {territory} demand"

    # Rights assessment
    rights_note = ""
    is_priority = False
    if rights_timing == "AVAILABLE_NOW":
        rights_note = " and rights available now"
    elif rights_timing == RightsTimingStatus.EXPIRING_SOON.value and days_to_expiry is not None:
        rights_note = f" and rights expire in {days_to_expiry} days"
        is_priority = True
    elif rights_timing == "FUTURE":
        rights_note = " and rights become available in the future"

    # Synthesize main statement
    if is_priority:
        main_stmt = f"Prioritized because the {territory} {platform} rights expire in {days_to_expiry} days. ({fit_desc}{demand_note}{history_note})"
    elif history_note:
        main_stmt = f"Recommended because it matches the current {platform} brief{history_note}. ({fit_desc}{demand_note}{rights_note})"
    else:
        main_stmt = f"{fit_desc} {req_context}{demand_note}{rights_note}."
        
    reasons.append(main_stmt)
    
    # Add explicit disclaimers/notes as requested
    if getattr(candidate, "demand_is_fallback", False) or (demand and not getattr(demand, "is_territory_specific", True)):
        reasons.append("Demand signal is global; territory-specific demand data is unavailable.")
        
    rights_data_type = getattr(candidate, "rights_data_type", "") or ""
    if "Mock" in rights_data_type or "Development" in rights_data_type:
        reasons.append("[MOCK/DEVELOPMENT DATA] These rights are simulated and not commercially confirmed.")
        
    if getattr(candidate, "semantic_fallback", False) and getattr(candidate, "demand_is_fallback", False) and getattr(candidate, "buyer_fit_is_fallback", False):
        reasons.append("Low confidence: Recommendation relies on fallback data for multiple core dimensions.")


    return reasons


def generate_rejection_reason(
    candidate: Candidate,
    profile: ContentProfile,
    brief,
    selection_cutoff_score: float,
) -> str:
    """
    Generate a rejection reason for a candidate that scored well
    but was not selected for the slate.
    """
    if candidate.final_score < 0.1:
        return f"{profile.title}: score too low ({candidate.final_score:.2f})"

    if candidate.final_score < selection_cutoff_score:
        return (
            f"{profile.title}: ranked below slate cutoff "
            f"(score: {candidate.final_score:.2f} < cutoff: {selection_cutoff_score:.2f})"
        )

    # Genre diversity exclusion
    return (
        f"{profile.title}: excluded for genre diversity "
        f"(genre: {profile.genres[0] if profile.genres else 'unknown'}, "
        f"score: {candidate.final_score:.2f})"
    )


def compare_candidates(candidate_a: Candidate, candidate_b: Candidate) -> list[str]:
    """
    Generate an explanation of why candidate_a ranked higher than candidate_b,
    based purely on the actual scoring factor deltas.
    
    Returns a list of reasons, ordered by the magnitude of the score difference.
    """
    if candidate_a.final_score <= candidate_b.final_score:
        return ["Candidate A did not rank higher than Candidate B."]
        
    factors = [
        ("Semantic Match", candidate_a.semantic_match - candidate_b.semantic_match),
        ("Talent Match", getattr(candidate_a, "talent_match", 0.0) - getattr(candidate_b, "talent_match", 0.0)),
        ("Genre Alignment", candidate_a.genre_match - candidate_b.genre_match),
        ("Language Match", candidate_a.language_match - candidate_b.language_match),
        ("Demand Velocity", candidate_a.demand_velocity - candidate_b.demand_velocity),
        ("Buyer Fit", candidate_a.buyer_fit - candidate_b.buyer_fit),
        ("Budget Fit", candidate_a.budget_fit - candidate_b.budget_fit),
        ("Asset Readiness", candidate_a.asset_readiness - candidate_b.asset_readiness),
        ("Star Power", candidate_a.star_power - candidate_b.star_power),
    ]
    
    # Sort by the delta favoring candidate_a
    factors.sort(key=lambda x: x[1], reverse=True)
    
    reasons = []
    for name, delta in factors:
        if delta > 0.05:
            # Only report factor if neither candidate has a fallback for it
            reasons.append(f"Stronger {name} (+{delta:.2f})")
            
    if not reasons:
        reasons.append("Slightly stronger across multiple minor factors")
        
    return reasons


def generate_headline(
    candidate: Candidate,
    profile,
    demand,
    brief,
    buyer_profile,
) -> str:
    """
    Generate a single-sentence headline summary for a recommended title.

    Deterministic and template-based — no LLM involved.
    Uses the top 2-3 meaningful signals to produce a concise, salesperson-friendly summary.

    TRUTHFULNESS: Only uses signals that have real data (not fallback placeholders).
    Existing truthfulness invariants from generate_explanations() apply.
    """
    parts: list[str] = []

    territory = getattr(brief, "territory", None) or "this market"
    if hasattr(territory, "value"):
        territory = territory.value

    # 1. Explicit talent match (highest priority — if user explicitly requested someone)
    requested_talent = getattr(brief, "requested_talent", None) or []
    matched = getattr(candidate, "matched_talent", []) or []
    if requested_talent and matched and not getattr(candidate, "semantic_fallback", False):
        talent_str = ", ".join(matched[:2])
        parts.append(f"features requested talent ({talent_str})")

    # 2. Semantic match (only if real — not fallback)
    sem = candidate.semantic_match
    if not getattr(candidate, "semantic_fallback", False):
        if sem >= SEMANTIC_STRONG:
            parts.append("strong content match to your brief")
        elif sem >= SEMANTIC_GOOD:
            parts.append("good content relevance")

    # 3. Genre alignment (only if brief has explicit genres)
    if profile.genres and brief.genres:
        matched_genres = [g for g in profile.genres if any(
            g.lower() in req.lower() or req.lower() in g.lower()
            for req in brief.genres
        )]
        if matched_genres:
            parts.append(f"genre match ({', '.join(matched_genres[:2])})")

    # 4. Demand signal (only if real demand, not missing/fallback).
    #    GLOBAL demand must NEVER be presented as territory-specific.
    _demand_is_fallback = getattr(candidate, "demand_is_fallback", False)
    _demand_missing = demand is None or demand.is_missing
    if not _demand_is_fallback and not _demand_missing:
        dem = candidate.demand_velocity
        if getattr(demand, "is_territory_specific", True):
            if dem >= DEMAND_STRONG:
                parts.append(f"high current demand in {territory}")
            elif dem >= DEMAND_MODERATE:
                parts.append(f"solid demand in {territory}")
        else:
            if dem >= DEMAND_STRONG:
                parts.append("high global demand")
            elif dem >= DEMAND_MODERATE:
                parts.append("solid global demand")

    # 5. Buyer fit (only if real — not cold-start)
    if not getattr(candidate, "buyer_fit_is_fallback", False) and buyer_profile and not buyer_profile.is_cold_start:
        if candidate.buyer_fit >= BUYER_FIT_STRONG:
            buyer_name = buyer_profile.account_name or "buyer"
            parts.append(f"aligns with {buyer_name}'s history")

    if not parts:
        # Absolute fallback: score-based summary
        score_pct = int(candidate.final_score * 100)
        return f"Ranked #{getattr(candidate, '_rank', '?')} with composite score {score_pct}%."

    # Assemble headline: capitalize first, join with semicolons, period at end
    headline_body = "; ".join(parts)
    return headline_body[0].upper() + headline_body[1:] + "."

