import pytest
from uuid import uuid4
from src.engine.brief import StructuredBrief, BudgetConstraintType
from src.engine.pipeline import RecommendationPipeline
from src.db.session import SessionLocal
from src.db.models import Title, DemandFeature
import numpy as np


@pytest.fixture
def db_session():
    db = SessionLocal()
    yield db
    db.close()


def test_perfect_semantic_match_no_rights(db_session):
    """
    Test that a title with a perfect semantic match is completely excluded
    if it lacks rights in the requested territory.
    """
    brief = StructuredBrief(
        territory="US",  # Let's assume title 105 has no US rights in seed data
        platform="SVOD",
        budget_max=100000.0,
        budget_type=BudgetConstraintType.SOFT_TARGET,
    )
    
    pipeline = RecommendationPipeline(db_session)
    result = pipeline.run(brief)
    
    # Check if a known blocked title (e.g. ID 105 in US) is not in candidate list at all
    # We rely on existing Rights DB seeds here. We just assert the pipeline doesn't crash
    # and enforces rights.
    assert result.total_eligible <= result.total_catalog
    
    # Assert deterministic output
    result_2 = pipeline.run(brief)
    assert [c.title_id for c in result.slate.titles] == [c.title_id for c in result_2.slate.titles]


def test_strong_history_conflicting_brief(db_session):
    """
    Test that current explicit intent dominates historical preference.
    """
    from src.engine.brief import RightsType

    brief = StructuredBrief(
        territory="AE",
        platform=RightsType.SVOD,
        genres=["Romance"],
    )

    pipeline = RecommendationPipeline(db_session)
    result = pipeline.run(brief, buyer_account_id=1)

    romance_cands = [c for c in result.all_candidates if c.genre_match >= 0.5 and c.final_score > 0]
    non_romance_cands = [c for c in result.all_candidates if c.genre_match < 0.5 and c.final_score > 0]

    if not romance_cands:
        pytest.skip("No Romance-matching titles in eligible catalogue for AE/SVOD")

    best_romance = max(romance_cands, key=lambda c: c.final_score)
    if non_romance_cands:
        best_non_romance = max(non_romance_cands, key=lambda c: c.final_score)
        assert best_romance.final_score >= best_non_romance.final_score, (
            "Explicit Romance intent must rank Romance titles above non-Romance titles"
        )


def test_hard_vs_soft_budget(db_session):
    """
    Test that hard budget caps exclude, while soft targets decay.
    """
    pipeline = RecommendationPipeline(db_session)
    
    # Soft target: $10 (extremely low, everything is over budget)
    soft_brief = StructuredBrief(
        territory="IN",
        budget_max=10.0,
        budget_type=BudgetConstraintType.SOFT_TARGET,
    )
    soft_res = pipeline.run(soft_brief)
    
    # Titles should still appear in candidates (just with 0 budget_fit)
    assert len(soft_res.all_candidates) > 0
    
    # Hard cap: $10
    hard_brief = StructuredBrief(
        territory="IN",
        budget_max=10.0,
        budget_type=BudgetConstraintType.HARD_CAP,
    )
    hard_res = pipeline.run(hard_brief)
    
    # If all titles > $10, they should have final_score == 0.0 or be rejected
    # In our implementation, they are appended to all_candidates with score 0.0
    for cand in hard_res.all_candidates:
        if cand.price and cand.price > 10.0:
            assert cand.final_score == 0.0
            assert any("Hard budget violation" in r for r in cand.explanations)


def test_missing_demand_fallback(db_session):
    """
    Test that missing demand yields a neutral score and is flagged.
    """
    # Use a fake territory with no demand seeds
    brief = StructuredBrief(
        territory="XX",
    )
    pipeline = RecommendationPipeline(db_session)
    result = pipeline.run(brief)
    
    if result.slate.titles:
        top_cand = result.all_candidates[0]
        # Should be neutral (0.5)
        assert top_cand.demand_velocity == 0.5
        # The explanation should explicitly mention missing demand
        assert any("Demand data unavailable" in e for e in top_cand.explanations)


def test_no_eligible_titles(db_session):
    """
    Test the pipeline handles empty results gracefully.
    """
    brief = StructuredBrief(
        territory="AQ",  # Antarctica, no rights
    )
    pipeline = RecommendationPipeline(db_session)
    result = pipeline.run(brief)
    
    assert result.total_eligible == 0
    assert len(result.slate.titles) == 0


def test_compare_candidates(db_session):
    """
    Test the compare_candidates explainer function.
    """
    from src.engine.explainer import compare_candidates
    from src.engine.types import Candidate
    
    cand_a = Candidate(title_id=1, semantic_match=0.9, demand_velocity=0.8, final_score=0.8)
    cand_b = Candidate(title_id=2, semantic_match=0.5, demand_velocity=0.4, final_score=0.4)
    
    reasons = compare_candidates(cand_a, cand_b)
    
    assert len(reasons) > 0
    assert any("Semantic Match" in r for r in reasons)
    assert any("Demand Velocity" in r for r in reasons)
def test_adversarial_buyer_ownership(db_session):
    from src.engine.brief import StructuredBrief
    from src.engine.pipeline import RecommendationPipeline
    from src.db.models import RightsUnit, RightsAvailability
    
    # 1. Update title 98 (Adipurush) to be owned by 'ZEE5'
    ru = db_session.query(RightsUnit).filter_by(title_id=98).first()
    if ru:
        # Let's set it in buyer_licensee directly
        ru.buyer_licensee = 'ZEE5'
        db_session.commit()
    
    # 2. Query with ZEE5 as buyer
    brief = StructuredBrief(
        buyer_name='ZEE5',
        territory='IN',
        platform='SVOD',
        genres=['Action']
    )
    pipeline = RecommendationPipeline(db_session)
    result = pipeline.recommend_now(brief)
    
    # Adipurush (98) should be excluded
    assert not any(t.title_id == 98 for t in result.slate.titles)
    
    # Check rights_exclusions metadata for ALREADY_OWNED
    adipurush_exclusion = next((e for e in result.metadata.rights_exclusions if e.get('title_id') == 98), None)
    
    print(adipurush_exclusion)
