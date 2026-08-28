"""
Tests for strategic bundle selection with value function.

Verifies:
- Bundle selection is not simply equivalent to raw candidate-score top-N
- bundle_intent actually reaches and affects Stage 5
- Hard-ineligible candidates cannot enter a bundle
- Budget/value limits are respected
- Selection is deterministic
- Explanation reflects the actual value function
"""

import pytest
from uuid import uuid4

from src.engine.brief import StructuredBrief, BudgetConstraintType
from src.engine.types import Candidate, Slate
from src.engine.stage5_recommendation_engine import build_slate
from src.engine.stage4_demand_intelligence import ScoringConfig
from src.engine.bundle_optimizer import (
    compute_candidate_value,
    select_bundle_strategic,
    build_bundle_with_value_function,
)


def make_candidate(
    title_id: int,
    title_name: str,
    final_score: float,
    price: float | None = None,
    currency: str = "USD",
    genres: list[str] | None = None,
    release_year: int | None = None,
    semantic_match: float = 0.5,
    demand_velocity: float = 0.5,
    talent_match: float = 0.5,
) -> Candidate:
    """Helper to create test candidates."""
    return Candidate(
        title_id=title_id,
        title_name=title_name,
        final_score=final_score,
        price=price,
        currency=currency,
        genres=genres or ["Action"],
        release_year=release_year or 2023,
        semantic_match=semantic_match,
        demand_velocity=demand_velocity,
        talent_match=talent_match,
        budget_fit_is_fallback=(price is None),
    )


def test_value_function_differs_from_final_score():
    """Bundle value should incorporate commercial/efficiency factors, not just final_score."""
    brief = StructuredBrief(territory="US", budget_max=50000.0, budget_currency="USD")

    # High final_score but low commercial value (cheap title)
    cheap = make_candidate(1, "Cheap Hit", final_score=0.9, price=5000.0, semantic_match=0.9, demand_velocity=0.9)

    # Medium final_score but high commercial value (expensive premium title)
    expensive = make_candidate(2, "Premium Title", final_score=0.7, price=45000.0, semantic_match=0.7, demand_velocity=0.7)

    weights = {"commercial_value": 0.25, "content_quality": 0.40, "diversity": 0.15, "efficiency": 0.20}

    cheap_value = compute_candidate_value(cheap, brief, weights)
    expensive_value = compute_candidate_value(expensive, brief, weights)

    # Efficiency should favor cheap (high quality per dollar)
    assert cheap_value.efficiency > expensive_value.efficiency

    # Commercial value should favor expensive (higher absolute price)
    assert expensive_value.commercial_value > cheap_value.commercial_value

    # Total value may differ from final_score ranking depending on weights
    # (This is the key property: bundle value ≠ final_score)


def test_bundle_intent_enables_strategic_selection():
    """When bundle_intent=True, selection uses value function instead of greedy."""
    brief_no_intent = StructuredBrief(territory="US", bundle_intent=False, max_titles=3)
    brief_with_intent = StructuredBrief(territory="US", bundle_intent=True, max_titles=3)

    candidates = [
        make_candidate(1, "A", 0.9, price=10000.0, semantic_match=0.9, demand_velocity=0.8),
        make_candidate(2, "B", 0.8, price=40000.0, semantic_match=0.8, demand_velocity=0.7, genres=["Drama"]),
        make_candidate(3, "C", 0.85, price=15000.0, semantic_match=0.85, demand_velocity=0.75, genres=["Thriller"]),
    ]

    # Without bundle_intent: greedy top-N by final_score
    selected_greedy, meta_greedy = build_bundle_with_value_function(
        candidates, brief_no_intent, max_titles=3, bundle_intent=False
    )
    assert meta_greedy["selection_mode"] == "greedy_top_n"
    assert meta_greedy["bundle_intent_used"] is False
    # Order: A(0.9), C(0.85), B(0.8)
    assert [c.title_id for c in selected_greedy] == [1, 3, 2]

    # With bundle_intent: strategic value function
    selected_strategic, meta_strategic = build_bundle_with_value_function(
        candidates, brief_with_intent, max_titles=3, bundle_intent=True
    )
    assert meta_strategic["selection_mode"] == "strategic_value_function"
    assert meta_strategic["bundle_intent_used"] is True

    # All should have bundle_value computed
    for cand in selected_strategic:
        assert hasattr(cand, "bundle_value")
        assert cand.bundle_value > 0


def test_hard_ineligible_candidates_excluded():
    """Candidates with final_score=0 (hard constraint failures) cannot enter bundle."""
    brief = StructuredBrief(territory="US", bundle_intent=True, max_titles=5)

    candidates = [
        make_candidate(1, "Eligible A", 0.8, price=10000.0),
        make_candidate(2, "Ineligible", 0.0, price=5000.0),  # final_score=0
        make_candidate(3, "Eligible B", 0.7, price=12000.0),
    ]

    selected, _ = build_bundle_with_value_function(candidates, brief, max_titles=5, bundle_intent=True)

    # Only eligible candidates should be selected
    assert len(selected) == 2
    assert all(c.final_score > 0 for c in selected)
    assert 2 not in [c.title_id for c in selected]


def test_budget_hard_cap_respected():
    """Bundle selection must not exceed budget when budget_type=HARD_CAP."""
    brief = StructuredBrief(
        territory="US",
        bundle_intent=True,
        budget_max=50000.0,
        budget_currency="USD",
        budget_type=BudgetConstraintType.HARD_CAP,
        max_titles=10,
    )

    candidates = [
        make_candidate(1, "A", 0.9, price=30000.0, currency="USD", semantic_match=0.9),
        make_candidate(2, "B", 0.85, price=25000.0, currency="USD", semantic_match=0.85),  # Total would be 55k
        make_candidate(3, "C", 0.8, price=15000.0, currency="USD", semantic_match=0.8),
    ]

    selected, rejected, stop_reason = select_bundle_strategic(
        candidates, brief, max_titles=10,
        value_weights={"commercial_value": 0.25, "content_quality": 0.40, "diversity": 0.15, "efficiency": 0.20}
    )

    total_price = sum(c.price for c in selected if c.price)
    assert total_price <= brief.budget_max, f"Bundle total {total_price} exceeds hard cap {brief.budget_max}"

    # Should select A + C (45k), not A + B (55k)
    assert len(selected) == 2
    assert 1 in [c.title_id for c in selected]
    assert 3 in [c.title_id for c in selected]
    assert 2 not in [c.title_id for c in selected]


def test_selection_is_deterministic():
    """Running the same selection twice should produce identical results."""
    brief = StructuredBrief(territory="US", bundle_intent=True, max_titles=5)

    candidates = [
        make_candidate(i, f"Title{i}", final_score=0.8 - i*0.05, price=10000.0 + i*1000)
        for i in range(10)
    ]

    selected1, _ = build_bundle_with_value_function(candidates, brief, max_titles=5, bundle_intent=True)
    selected2, _ = build_bundle_with_value_function(candidates, brief, max_titles=5, bundle_intent=True)

    assert [c.title_id for c in selected1] == [c.title_id for c in selected2]


def test_genre_diversity_enforced():
    """Bundle should enforce genre diversity limits."""
    brief = StructuredBrief(territory="US", bundle_intent=True, max_titles=6)

    # 5 Action, 1 Drama — max 50% same genre = max 3 Action
    candidates = [
        make_candidate(1, "Action1", 0.9, genres=["Action"]),
        make_candidate(2, "Action2", 0.85, genres=["Action"]),
        make_candidate(3, "Action3", 0.8, genres=["Action"]),
        make_candidate(4, "Action4", 0.75, genres=["Action"]),
        make_candidate(5, "Action5", 0.7, genres=["Action"]),
        make_candidate(6, "Drama1", 0.65, genres=["Drama"]),
    ]

    selected, rejected, stop_reason = select_bundle_strategic(
        candidates, brief, max_titles=6,
        value_weights={"commercial_value": 0.25, "content_quality": 0.40, "diversity": 0.15, "efficiency": 0.20},
        max_same_genre_fraction=0.5,
    )

    action_count = sum(1 for c in selected if "Action" in c.genres)
    assert action_count <= 3, f"Too many Action titles: {action_count}"


def test_build_slate_integrates_bundle_intent():
    """build_slate() should consume bundle_intent from StructuredBrief."""
    brief = StructuredBrief(territory="US", bundle_intent=True, max_titles=3)

    candidates = [
        make_candidate(i, f"Title{i}", final_score=0.8 - i*0.1, price=10000.0 + i*5000)
        for i in range(5)
    ]

    slate = Slate(
        request_id=uuid4(),
        buyer_account_id=None,
        profile_mode="cold_start",
    )

    config = ScoringConfig(yaml_path=None)
    result_slate = build_slate(candidates, brief, slate, config)

    assert result_slate.bundle_selection_mode == "strategic_value_function"
    assert result_slate.bundle_value_weights is not None
    assert len(result_slate.titles) <= brief.max_titles


def test_fallback_to_greedy_when_no_bundle_intent():
    """When bundle_intent=False, should use greedy selection."""
    brief = StructuredBrief(territory="US", bundle_intent=False, max_titles=3)

    candidates = [
        make_candidate(1, "A", 0.9),
        make_candidate(2, "B", 0.7),
        make_candidate(3, "C", 0.85),
    ]

    slate = Slate(request_id=uuid4(), buyer_account_id=None, profile_mode="cold_start")
    config = ScoringConfig(yaml_path=None)
    result_slate = build_slate(candidates, brief, slate, config)

    assert result_slate.bundle_selection_mode == "greedy_top_n"
    # Greedy top-N by final_score: A(0.9), C(0.85), B(0.7)
    assert [c.title_id for c in result_slate.titles] == [1, 3, 2]


def test_value_components_attached_for_explainability():
    """Selected candidates should have bundle_value_components attached."""
    brief = StructuredBrief(territory="US", bundle_intent=True, max_titles=3)

    candidates = [
        make_candidate(i, f"Title{i}", final_score=0.8, price=10000.0 * (i+1))
        for i in range(3)
    ]

    selected, _ = build_bundle_with_value_function(candidates, brief, max_titles=3, bundle_intent=True)

    for cand in selected:
        assert hasattr(cand, "bundle_value_components")
        assert cand.bundle_value_components is not None
        comp = cand.bundle_value_components
        assert hasattr(comp, "commercial_value")
        assert hasattr(comp, "content_quality")
        assert hasattr(comp, "diversity_bonus")
        assert hasattr(comp, "efficiency")
        assert hasattr(comp, "total_value")
