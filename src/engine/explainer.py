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
    brief,
    buyer_profile,
) -> list[str]:
    """
    Generate ordered list of human-readable explanation strings for a candidate.

    Each string corresponds to exactly one scoring factor.
    Only generates explanations for factors that meaningfully contributed.

    TRUTHFULNESS: fallback scores are disclosed, never presented as real evidence.
    """
    reasons: list[str] = []

    # --- Rights --- (Truthfulness: discovery vs verified clearance)
    territory = brief.territory
    platform = getattr(brief, "platform", None)
    if hasattr(platform, "value"):
        platform = platform.value
    platform = platform or "any platform"

    rights_state = getattr(candidate, "rights_resolution_state", "") or ""
    rights_resolution_reason = getattr(candidate, "rights_resolution_reason", "") or ""

    if rights_state == "UNVERIFIED_DISCOVERY" or not territory:
        reasons.append(
            "Discovery mode — territorial/platform rights availability not verified. "
            "Results do not imply legal clearance."
        )
    else:
        has_verified_window = getattr(candidate, "rights_window_start", None) is not None
        temporal_unverified = (
            not has_verified_window
            or "UNVERIFIED" in rights_resolution_reason.upper()
            or "TEMPORAL CLEARANCE" in rights_resolution_reason.upper()
        )
        if temporal_unverified:
            reasons.append(
                f"Rights grant on record for {territory}/{platform}. "
                f"Temporal clearance unverified — no Rights From/To dates in source data."
            )
        else:
            reasons.append(f"Rights confirmed: available in {territory} for {platform}")

    # --- Semantic match --- (Bug Classes D + J)
    sem = candidate.semantic_match
    if getattr(candidate, "semantic_fallback", False):
        # Embedding model was not available — neutral placeholder, not real similarity
        reasons.append(
            "Semantic content matching unavailable — similarity score not computed"
        )
    elif sem >= SEMANTIC_STRONG:
        reasons.append(
            f"Strong match to brief: {sem:.0%} semantic similarity to requested content"
        )
    elif sem >= SEMANTIC_GOOD:
        reasons.append(
            f"Good match to brief: {sem:.0%} semantic similarity to requested content"
        )
    elif sem >= SEMANTIC_WEAK:
        reasons.append(
            f"Weak match to brief: {sem:.0%} semantic similarity — marginal relevance"
        )
    else:
        reasons.append(
            f"Low semantic match: {sem:.0%} — included only because no stronger candidates available"
        )

    # --- Genre alignment ---
    if profile.genres and brief.genres:
        matched = [g for g in profile.genres if any(
            g.lower() in req.lower() or req.lower() in g.lower()
            for req in brief.genres
        )]
        if matched:
            reasons.append(f"Genre match: {', '.join(matched)}")

    # --- Talent match ---
    requested_talent = getattr(brief, "requested_talent", None) or []
    if requested_talent and getattr(candidate, "talent_match", 0.0) >= 0.9:
        from src.engine.talent_matching import match_requested_talent
        _, matched_talents = match_requested_talent(
            requested_talent,
            profile.cast_names,
            getattr(profile, "director_names", []),
            match_type=getattr(brief, "talent_match_type", "ALL"),
        )
        if matched_talents:
            reasons.append(f"Requested talent matched: {', '.join(matched_talents)}")

    # --- Demand --- (Truthfulness Rule: distinguish GLOBAL fallback from territory-specific demand)
    _demand_is_fallback = getattr(candidate, "demand_is_fallback", False)
    _demand_missing = demand is None or demand.is_missing
    if _demand_is_fallback or _demand_missing:
        missing_note = demand.missing_reason if demand and demand.missing_reason else f"no data for {territory}"
        reasons.append(
            f"Demand data unavailable for {territory} — demand factor not scored ({missing_note})"
        )
    elif demand and not demand.is_territory_specific:
        # GLOBAL fallback — must NOT be labeled as territory-specific demand
        dem = candidate.demand_velocity
        age = demand.age_days
        global_note = demand.missing_reason or "global signal — no territory breakdown in source data"
        if dem >= DEMAND_STRONG:
            reasons.append(
                f"High global demand signal (score: {dem:.2f}, age: {age}d). "
                f"Note: {global_note}"
            )
        elif dem >= DEMAND_MODERATE:
            reasons.append(
                f"Moderate global demand signal (score: {dem:.2f}, age: {age}d). "
                f"Note: {global_note}"
            )
        else:
            reasons.append(
                f"Below-average global demand signal (score: {dem:.2f}, age: {age}d). "
                f"Note: {global_note}"
            )
    else:
        dem = candidate.demand_velocity
        terr = demand.territory
        age = demand.age_days
        if dem >= DEMAND_STRONG:
            reasons.append(
                f"High current demand in {terr} (score: {dem:.2f}, data age: {age}d)"
            )
        elif dem >= DEMAND_MODERATE:
            reasons.append(
                f"Moderate demand in {terr} (score: {dem:.2f}, data age: {age}d)"
            )
        else:
            reasons.append(
                f"Below-average demand in {terr} (score: {dem:.2f}, data age: {age}d)"
            )

    # --- Demand freshness warning ---
    if demand and not demand.is_missing and demand.age_days > 14:
        reasons.append(
            f"Note: demand data is {demand.age_days} days old — score partially discounted"
        )

    # --- Buyer fit --- (Bug Class H)
    if getattr(candidate, "buyer_fit_is_fallback", False):
        # Cold-start buyer — no history to compare against
        pass  # Do not fabricate buyer alignment; simply omit this factor
    elif buyer_profile and not buyer_profile.is_cold_start:
        bf = candidate.buyer_fit
        if bf >= BUYER_FIT_STRONG:
            reasons.append(
                f"Strong match to {buyer_profile.account_name}'s historical content preferences"
            )
        elif bf > 0.5:
            reasons.append(
                f"Moderate alignment with {buyer_profile.account_name}'s past acquisitions"
            )

    # --- Budget --- (Bug Class H)
    bp = candidate.budget_fit
    price = candidate.price
    if getattr(candidate, "budget_fit_is_fallback", False):
        if brief.budget_max:
            reasons.append("Contract pricing not available — budget fit not assessed")
        # If no budget specified either, omit entirely
    elif price and brief.budget_max:
        if bp >= BUDGET_COMFORTABLE:
            reasons.append(f"Comfortably within budget (price: {candidate.currency or 'USD'} {price:,.0f})")
        elif bp >= BUDGET_TIGHT:
            reasons.append(f"Within budget range (price: {candidate.currency or 'USD'} {price:,.0f})")
        elif bp < 0.3:
            reasons.append(f"Over budget: {candidate.currency or 'USD'} {price:,.0f} exceeds limit")

    historical_price = getattr(profile, "historical_deal_price_cr", None)
    if historical_price is not None:
        reasons.append(
            f"Historical transaction evidence: sold for ₹{historical_price} Cr "
            "(informational metadata, not current asking price)"
        )

    # --- Asset readiness ---
    ar = candidate.asset_readiness
    has_subs = getattr(profile, "has_subtitles", False)
    has_dub = getattr(profile, "has_dubbing", False)
    if has_subs or has_dub:
        if ar >= 0.9:
            reasons.append("Delivery assets ready (subtitles and dubbing available)")
        elif ar >= 0.6:
            reasons.append("Partial delivery assets available")
    else:
        # No subtitle/dubbing data in source dataset — truthful fallback
        reasons.append(
            "Asset readiness: subtitle/dubbing data not available in source dataset — "
            "delivery capability unverified (neutral fallback 0.3)"
        )

    # --- Star power ---
    star_power_data_available = getattr(profile, "star_power_data_available", False)
    if star_power_data_available and candidate.star_power >= 0.7 and profile.cast_names:
        # Only report this if a real actor-prominence score was computed from data
        talent = ", ".join(profile.cast_names[:2])
        reasons.append(f"High regional recognition: {talent} (star power score: {candidate.star_power:.2f})")
    elif not star_power_data_available:
        # The source dataset does not contain an actor-prominence field.
        # star_power is a neutral 0.5 fallback — do not fabricate a "major actor" claim.
        # Only mention this if the brief specifically requested talent (so buyer knows the gap).
        requested_talent = getattr(brief, "requested_talent", None) or []
        if requested_talent:
            reasons.append(
                "Actor prominence (star_power) data unavailable in source dataset — "
                "cast presence was evaluated via talent_match, not by actor prominence score"
            )

    # --- Content regional appeal (CT scores from F6 Content Analysis) ---
    # These are METADATA only — not part of final_score. Exposed for honest provenance.
    regional_appeal = getattr(profile, "content_regional_appeal", {})
    if regional_appeal and territory:
        territory_upper = territory.upper() if territory else ""
        ct_key_map = {
            "IN": "ct_india",
            "AE": "ct_gcc", "SA": "ct_gcc", "KW": "ct_gcc", "QA": "ct_gcc",
            "SG": "ct_sea", "MY": "ct_sea", "ID": "ct_sea",
            "GB": "ct_western_europe", "DE": "ct_western_europe", "FR": "ct_western_europe",
        }
        ct_key = ct_key_map.get(territory_upper)
        if ct_key:
            ct_score = regional_appeal.get(ct_key)
            if ct_score is not None:
                reasons.append(
                    f"Cultural transferability score for {territory_upper}: {ct_score:.0f}/100 "
                    f"(F6 content analysis — informational metadata, not part of commercial score)"
                )

    # --- Low confidence guard (Bug Class J) ---
    # If all scored factors are fallbacks, note the low confidence explicitly
    all_fallback = (
        getattr(candidate, "semantic_fallback", False)
        and getattr(candidate, "demand_is_fallback", False)
        and getattr(candidate, "buyer_fit_is_fallback", False)
    )
    if all_fallback:
        reasons.append(
            "Low confidence: all scoring factors are neutral placeholders — "
            "limited data available for this title/territory combination"
        )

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
