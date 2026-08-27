"""
Stage 5 Pre-scoring: Hard Constraints Validator.

Enforces absolute requirements. Any candidate failing these constraints
is assigned a final_score of 0.0 and a rejection reason, completely bypassing
further semantic and demand scoring.

This file establishes a strict boundary between:
- HARD CONSTRAINTS: Must be met (e.g. Rights, Hard Budget Caps, Explicit Exclusions)
- SOFT PREFERENCES: Influence ranking but do not eliminate (e.g. Language targets, Soft Budgets)

Note: Rights are handled entirely in Stage 2 (Rights Intelligence) before reaching this stage.
"""

from typing import Tuple, Optional

from src.engine.brief import StructuredBrief, BudgetConstraintType
from src.engine.types import Candidate
from src.engine.content_profile import ContentProfile
from src.engine.stage4_demand_intelligence import ScoringConfig


def validate_hard_constraints(
    candidate: Candidate,
    profile: ContentProfile,
    brief: StructuredBrief,
    scoring_config: ScoringConfig,
) -> Tuple[bool, Optional[str]]:
    """
    Validate a candidate against all explicit hard constraints.
    Returns (is_eligible, rejection_reason).
    If is_eligible is False, the rejection_reason will contain the explanation.
    """
    # -----------------------------------------------------------------------
    # 1. Budget Hard Cap
    # -----------------------------------------------------------------------
    if brief.budget_type == BudgetConstraintType.HARD_CAP and brief.budget_max is not None:
        if candidate.price is not None:
            if candidate.currency is None or candidate.currency != brief.budget_currency:
                return False, f"Hard budget violation: Candidate currency ({candidate.currency}) does not match budget currency ({brief.budget_currency}). Safe comparison impossible."
            
            # REQUIRES BUSINESS VALIDATION:
            # Does a "hard cap" mean strict mathematical <= budget_max, or is there a 
            # permissible negotiation threshold? We strictly enforce <= budget_max here.
            if candidate.price > brief.budget_max:
                return False, f"Hard budget violation: price {candidate.price} exceeds strict cap of {brief.budget_max}"

    # -----------------------------------------------------------------------
    # 2. Negative Preferences (Explicit Exclusions)
    # -----------------------------------------------------------------------
    if brief.negative_preferences and profile.genres:
        # We only apply exclusion if the negative preference matches a normalized genre.
        # We DO NOT search raw synopsis text (which is prone to false positives).
        for neg_pref in brief.negative_preferences:
            neg_lower = neg_pref.lower()
            for genre in profile.genres:
                g_lower = genre.lower()
                # Exact match or substring on normalized genres
                if neg_lower == g_lower or neg_lower in g_lower or g_lower in neg_lower:
                    return False, f"Explicit exclusion: title genre '{genre}' matches negative preference '{neg_pref}'"

    # -----------------------------------------------------------------------
    # 3. Language Constraints
    # -----------------------------------------------------------------------
    # REQUIRES BUSINESS VALIDATION:
    # We do NOT hard-exclude based on language here. 
    # A buyer asking for "Hindi" might accept English content with Hindi dubs.
    # Therefore, Language is treated purely as a SOFT ranking signal in Stage 4.

    # -----------------------------------------------------------------------
    # 4. Title Requirements / Temporal Constraints
    # -----------------------------------------------------------------------
    if brief.release_year_min is not None and profile.release_year is not None:
        if profile.release_year < brief.release_year_min:
            return False, f"Release year {profile.release_year} is before requested minimum {brief.release_year_min}"
            
    if brief.release_year_max is not None and profile.release_year is not None:
        if profile.release_year > brief.release_year_max:
            return False, f"Release year {profile.release_year} is after requested maximum {brief.release_year_max}"

    return True, None
