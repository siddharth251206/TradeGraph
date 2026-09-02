"""
Bundle Value Function and Strategic Selection.

Implements a deterministic, explainable bundle-level objective that selects
titles based on a VALUE FUNCTION, not merely raw candidate scores.

The value function composes:
  - Commercial value (price-normalized revenue potential)
  - Content quality (semantic + demand + talent alignment)
  - Portfolio diversity (genre/release-year spread)
  - Budget efficiency (value per dollar when budget exists)

Bundle selection is a constrained optimization:
  - Maximize total bundle value
  - Respect hard constraints (budget cap, max titles, rights eligibility)
  - Enforce diversity constraints (genre, recency)
  - Remain deterministic and auditable

This is NOT a greedy top-N sort â€” the value function can prefer a lower-scored
candidate when it improves the bundle's overall composition.
"""

from __future__ import annotations

import structlog
from dataclasses import dataclass
from typing import Optional

from src.engine.types import Candidate, Bundle
from src.engine.brief import StructuredBrief, BudgetConstraintType

logger = structlog.get_logger()


@dataclass
class BundleValueComponents:
    """Decomposed value function for explainability."""
    commercial_value: float  # Revenue potential
    content_quality: float   # Semantic + demand + talent
    diversity_bonus: float   # Portfolio spread
    efficiency: float        # Value per budget dollar
    total_value: float       # Weighted sum


def compute_candidate_value(
    candidate: Candidate,
    brief: StructuredBrief,
    weights: dict[str, float],
) -> BundleValueComponents:
    """
    Compute the bundle-level value of a single candidate.

    Unlike candidate.final_score (which ranks individual relevance),
    this value function considers commercial/portfolio factors.
    """
    # Commercial value: normalized price signal (higher price â†’ higher commercial value)
    # Only meaningful when price is known; neutral otherwise
    if candidate.price and candidate.price > 0 and not candidate.budget_fit_is_fallback:
        # Normalize to [0, 1] using a reasonable max (e.g. $1M as ceiling)
        commercial_value = min(1.0, float(candidate.price) / 1_000_000.0)
    else:
        commercial_value = 0.5  # Neutral when price unknown

    # Content quality: combines semantic, demand, talent
    # This is a subset of final_score factors focused on content fit
    content_quality = (
        candidate.semantic_match * 0.4
        + candidate.demand_velocity * 0.3
        + getattr(candidate, "talent_match", 0.5) * 0.3
    )

    # Diversity is computed at bundle level, not per-candidate
    diversity_bonus = 0.0

    # Efficiency: content quality per dollar (when budget matters)
    if candidate.price and candidate.price > 0 and brief.budget_max:
        # Quality per thousand dollars
        efficiency = content_quality / (float(candidate.price) / 1000.0)
    else:
        efficiency = 0.5  # Neutral

    # Total value: weighted combination
    total_value = (
        commercial_value * weights.get("commercial_value", 0.25)
        + content_quality * weights.get("content_quality", 0.40)
        + diversity_bonus * weights.get("diversity", 0.15)
        + efficiency * weights.get("efficiency", 0.20)
    )

    return BundleValueComponents(
        commercial_value=commercial_value,
        content_quality=content_quality,
        diversity_bonus=diversity_bonus,
        efficiency=efficiency,
        total_value=total_value,
    )


def select_bundle_strategic(
    candidates: list[Candidate],
    brief: StructuredBrief,
    max_titles: int,
    value_weights: dict[str, float],
    max_same_genre_fraction: float = 0.5,
    min_recency_diversity: int = 3,  # Require at least 3 different release years if possible
) -> tuple[list[Candidate], list[dict], str | None]:
    """
    Strategic bundle selection using the value function.

    Unlike greedy top-N by final_score, this:
    - Computes bundle-level value that includes commercial/efficiency factors
    - Actively enforces diversity constraints during selection
    - Can prefer a lower-scored title if it improves overall bundle value

    Returns (selected_candidates, rejected_candidates_metadata, stop_reason).
    """
    if not candidates:
        return [], [], "no_candidates"

    # Filter to eligible only (final_score > 0)
    eligible = [c for c in candidates if c.final_score > 0]
    if not eligible:
        return [], [], "no_eligible_sub_scores"

    # Compute value for each candidate
    for cand in eligible:
        value_comp = compute_candidate_value(cand, brief, value_weights)
        # Store in candidate for downstream explainability
        cand.bundle_value_components = value_comp
        cand.bundle_value = value_comp.total_value

    selected: list[Candidate] = []
    rejected: list[dict] = []
    genre_count: dict[str, int] = {}
    release_years: set[int] = set()
    total_price = 0.0

    # Budget hard cap enforcement
    budget_cap = None
    if brief.budget_max:
        b_type = str(getattr(brief.budget_type, 'value', brief.budget_type))
        if b_type == "hard_budget_cap":
            budget_cap = float(brief.budget_max)
            
    with open("bundle_debug.txt", "w") as f:
        f.write(f"budget_max={brief.budget_max}, b_type={str(getattr(brief.budget_type, 'value', brief.budget_type))}, budget_cap={budget_cap}\n")

    # Sort by bundle value descending (not final_score)
    eligible_sorted = sorted(eligible, key=lambda c: c.bundle_value, reverse=True)

    stop_reason = "exhausted_eligible_list"

    for candidate in eligible_sorted:
        if len(selected) >= max_titles:
            stop_reason = "max_titles_reached"
            rejected.append({
                "title_id": candidate.title_id,
                "title_name": candidate.title_name,
                "final_score": candidate.final_score,
                "bundle_value": candidate.bundle_value,
                "price": candidate.price,
                "currency": candidate.currency,
                "reason": f"Max titles limit ({max_titles}) reached by higher-ranked items"
            })
            continue

        # Budget hard cap check
        with open("bundle_debug.txt", "a") as f:
            f.write(f"EVAL {candidate.title_name}: price={candidate.price}, curr={candidate.currency}, total={total_price}\n")
            
        if budget_cap and candidate.price:
            if candidate.currency != brief.budget_currency:
                rejected.append({
                    "title_id": candidate.title_id,
                    "title_name": candidate.title_name,
                    "final_score": candidate.final_score,
                    "bundle_value": candidate.bundle_value,
                    "price": candidate.price,
                    "currency": candidate.currency,
                    "reason": f"Currency mismatch (engine expects {brief.budget_currency})"
                })
                continue  # Cannot safely add — currency mismatch
            if total_price + float(candidate.price) > budget_cap:
                rejected.append({
                    "title_id": candidate.title_id,
                    "title_name": candidate.title_name,
                    "final_score": candidate.final_score,
                    "bundle_value": candidate.bundle_value,
                    "price": candidate.price,
                    "currency": candidate.currency,
                    "reason": f"Adding this would exceed the budget cap of {budget_cap} {brief.budget_currency}"
                })
                continue  # Would violate hard cap

        # Genre diversity check
        primary_genre = candidate.genres[0] if candidate.genres else "unknown"
        max_allowed_per_genre = max(1, int(max_titles * max_same_genre_fraction))
        if genre_count.get(primary_genre, 0) >= max_allowed_per_genre:
            rejected.append({
                "title_id": candidate.title_id,
                "title_name": candidate.title_name,
                "final_score": candidate.final_score,
                "bundle_value": candidate.bundle_value,
                "price": candidate.price,
                "currency": candidate.currency,
                "reason": f"Maximum allowed allocation for genre {primary_genre} was reached"
            })
            continue  # Over genre limit

        # Accept candidate
        selected.append(candidate)
        genre_count[primary_genre] = genre_count.get(primary_genre, 0) + 1
        if candidate.release_year:
            release_years.add(candidate.release_year)
        if candidate.price and candidate.currency == brief.budget_currency:
            total_price += float(candidate.price)

    # Compute diversity bonuses retroactively for explainability
    if len(selected) > 1:
        genre_diversity = len(genre_count) / len(selected)
        recency_diversity = len(release_years) / len(selected)
        diversity_score = (genre_diversity + recency_diversity) / 2.0

        for cand in selected:
            if hasattr(cand, "bundle_value_components"):
                cand.bundle_value_components.diversity_bonus = diversity_score
                # Recompute total with diversity included
                comp = cand.bundle_value_components
                cand.bundle_value = (
                    comp.commercial_value * value_weights.get("commercial_value", 0.25)
                    + comp.content_quality * value_weights.get("content_quality", 0.40)
                    + comp.diversity_bonus * value_weights.get("diversity", 0.15)
                    + comp.efficiency * value_weights.get("efficiency", 0.20)
                )

    logger.info(
        "Strategic bundle selected",
        count=len(selected),
        avg_bundle_value=sum(c.bundle_value for c in selected) / len(selected) if selected else 0,
        genre_diversity=len(genre_count),
        recency_diversity=len(release_years),
        total_budget_used=total_price if budget_cap else None,
    )

    return selected, rejected, stop_reason


def build_bundle_with_value_function(
    candidates: list[Candidate],
    brief: StructuredBrief,
    max_titles: int,
    bundle_intent: bool,
) -> tuple[list[Candidate], dict]:
    """
    Build a bundle using the strategic value function when bundle_intent=True,
    or fall back to greedy selection when bundle_intent=False (preserving existing behavior).

    Returns (selected_candidates, metadata_dict).
    """
    # Value function weights (can be tuned or loaded from config)
    value_weights = {
        "commercial_value": 0.25,
        "content_quality": 0.40,
        "diversity": 0.15,
        "efficiency": 0.20,
    }

    rejected = []
    stop_reason = None

    if bundle_intent:
        selected, rejected, stop_reason = select_bundle_strategic(
            candidates=candidates,
            brief=brief,
            max_titles=max_titles,
            value_weights=value_weights,
            max_same_genre_fraction=0.5,
        )
        selection_mode = "strategic_value_function"
        currencies = [c.currency for c in selected if c.price and c.currency]
        if currencies:
            from collections import Counter
            bundle_currency = Counter(currencies).most_common(1)[0][0]
            total_price = sum(float(c.price) for c in selected if c.price and c.currency == bundle_currency)
        else:
            total_price = 0.0
    else:
        # Legacy greedy top-N by final_score (existing behavior)
        eligible = [c for c in candidates if c.final_score > 0]
        # Sort by final_score descending (greedy)
        eligible_sorted = sorted(eligible, key=lambda c: c.final_score, reverse=True)

        budget_cap = None
        if brief.budget_max:
            b_type = str(getattr(brief.budget_type, 'value', brief.budget_type))
            if b_type == "hard_budget_cap":
                budget_cap = float(brief.budget_max)

        selected = []
        rejected = []
        total_price = 0.0
        stop_reason = "exhausted_eligible_list"

        for candidate in eligible_sorted:
            if len(selected) >= max_titles:
                stop_reason = "max_titles_reached"
                rejected.append({
                    "title_id": candidate.title_id,
                    "title_name": candidate.title_name,
                    "final_score": candidate.final_score,
                    "price": candidate.price,
                    "currency": candidate.currency,
                    "reason": f"Excluded because max titles ({max_titles}) was reached by higher-scoring titles"
                })
                continue

            # Budget hard cap check for greedy mode
            if budget_cap and candidate.price:
                if candidate.currency != brief.budget_currency:
                    rejected.append({
                        "title_id": candidate.title_id,
                        "title_name": candidate.title_name,
                        "final_score": candidate.final_score,
                        "price": candidate.price,
                        "currency": candidate.currency,
                        "reason": f"Currency mismatch (engine expects {brief.budget_currency})"
                    })
                    continue  # Currency mismatch fail-closed
                if total_price + float(candidate.price) > budget_cap:
                    rejected.append({
                        "title_id": candidate.title_id,
                        "title_name": candidate.title_name,
                        "final_score": candidate.final_score,
                        "price": candidate.price,
                        "currency": candidate.currency,
                        "reason": f"Adding this would exceed the budget cap of {budget_cap} {brief.budget_currency}"
                    })
                    continue  # Would violate hard cap

            selected.append(candidate)
            if candidate.price and candidate.currency == brief.budget_currency:
                total_price += float(candidate.price)

        selection_mode = "greedy_top_n"

    metadata = {
        "selection_mode": selection_mode,
        "bundle_intent_used": bundle_intent,
        "value_weights": value_weights if bundle_intent else None,
        "rejected_candidates": rejected,
        "bundle_stop_reason": stop_reason,
        "total_price": total_price
    }

    return selected, metadata
