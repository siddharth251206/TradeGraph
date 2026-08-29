import re

with open("src/engine/bundle_optimizer.py", "r") as f:
    content = f.read()

# Replace select_bundle_strategic
new_func1 = """def select_bundle_strategic(
    candidates: list[Candidate],
    brief: StructuredBrief,
    max_titles: int,
    value_weights: dict[str, float],
    max_same_genre_fraction: float = 0.5,
    min_recency_diversity: int = 3,  # Require at least 3 different release years if possible
) -> tuple[list[Candidate], list[dict], str | None]:
    \"\"\"
    Strategic bundle selection using the value function.

    Unlike greedy top-N by final_score, this:
    - Computes bundle-level value that includes commercial/efficiency factors
    - Actively enforces diversity constraints during selection
    - Can prefer a lower-scored title if it improves overall bundle value

    Returns (selected_candidates, rejected_candidates_metadata, stop_reason).
    \"\"\"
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
    if brief.budget_type == BudgetConstraintType.HARD_CAP and brief.budget_max:
        budget_cap = brief.budget_max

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
                "reason": "max_titles_reached"
            })
            continue

        # Budget hard cap check
        if budget_cap and candidate.price:
            if candidate.currency != brief.budget_currency:
                rejected.append({
                    "title_id": candidate.title_id,
                    "title_name": candidate.title_name,
                    "final_score": candidate.final_score,
                    "bundle_value": candidate.bundle_value,
                    "price": candidate.price,
                    "currency": candidate.currency,
                    "reason": "currency_mismatch"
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
                    "reason": "aggregate HARD_CAP exceeded"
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
                "reason": "genre_limit_exceeded"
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
"""

new_func2 = """def build_bundle_with_value_function(
    candidates: list[Candidate],
    brief: StructuredBrief,
    max_titles: int,
    bundle_intent: bool,
) -> tuple[list[Candidate], dict]:
    \"\"\"
    Build a bundle using the strategic value function when bundle_intent=True,
    or fall back to greedy selection when bundle_intent=False (preserving existing behavior).

    Returns (selected_candidates, metadata_dict).
    \"\"\"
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
    else:
        # Legacy greedy top-N by final_score (existing behavior)
        eligible = [c for c in candidates if c.final_score > 0]
        # Sort by final_score descending (greedy)
        eligible_sorted = sorted(eligible, key=lambda c: c.final_score, reverse=True)

        budget_cap = None
        if brief.budget_type == BudgetConstraintType.HARD_CAP and brief.budget_max:
            budget_cap = brief.budget_max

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
                    "reason": "lower ranking"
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
                        "reason": "currency_mismatch"
                    })
                    continue  # Currency mismatch fail-closed
                if total_price + float(candidate.price) > budget_cap:
                    rejected.append({
                        "title_id": candidate.title_id,
                        "title_name": candidate.title_name,
                        "final_score": candidate.final_score,
                        "price": candidate.price,
                        "currency": candidate.currency,
                        "reason": "aggregate HARD_CAP exceeded"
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
        "bundle_stop_reason": stop_reason
    }

    return selected, metadata
"""

start_idx1 = content.find("def select_bundle_strategic(")
end_idx1 = content.find("def build_bundle_with_value_function(")
if start_idx1 == -1 or end_idx1 == -1:
    print("Could not find functions")
else:
    content = content[:start_idx1] + new_func1 + "\n\n" + content[end_idx1:]

start_idx2 = content.find("def build_bundle_with_value_function(")
if start_idx2 != -1:
    content = content[:start_idx2] + new_func2

with open("src/engine/bundle_optimizer.py", "w") as f:
    f.write(content)

print("Patched bundle_optimizer")
