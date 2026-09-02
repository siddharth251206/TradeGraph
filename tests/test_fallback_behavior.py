import pytest
from src.engine.pipeline import RecommendationPipeline
from src.db.session import SessionLocal
from src.engine.stage4_demand_intelligence import ScoringConfig
from src.engine.brief import StructuredBrief, BudgetConstraintType, RightsType

@pytest.fixture(scope="module")
def db_session():
    db = SessionLocal()
    yield db
    db.close()

@pytest.fixture(scope="module")
def pipeline(db_session):
    # Skip embedding load to ensure we control semantic scores via fallback/mocking if needed, 
    # but wait, without embeddings it all becomes fallback. 
    # Let's test with default config where semantics are neutral fallback (0.5).
    config = ScoringConfig(yaml_path=None) # Default fallback config
    return RecommendationPipeline(db_session=db_session, scoring_config=config)

def test_no_direct_inventory_returns_commercial_alternative(pipeline):
    brief = StructuredBrief(
        territory="US",
        platform=RightsType.SVOD,
        genres=["True Crime", "Documentary"],
        semantic_intent="True Crime and Documentary",
        budget_max=50000.0,
        budget_currency="USD"
    )
    res = pipeline.recommend_now(brief=brief)
    
    assert len(res.slate.titles) > 0, "Should return commercial fallbacks, not empty slate"
    
    # Because there's no True Crime in DB, all should be commercial_alternative
    for title in res.slate.titles:
        assert title.slate_role == "commercial_alternative", f"Expected commercial_alternative, got {title.slate_role}"
        assert "No direct True Crime + Documentary inventory was available" in title.seller_pitch['why_this_title']

def test_direct_genre_match_returns_direct_or_partial_match(pipeline):
    # Action + Thriller exists in DB (e.g. Pathaan, Tiger 3)
    brief = StructuredBrief(
        territory="IN",
        platform=RightsType.SVOD,
        genres=["Action", "Thriller"],
        semantic_intent="Action thriller",
    )
    res = pipeline.recommend_now(brief=brief)
    
    assert len(res.slate.titles) > 0
    # At least some titles should be partial_match or direct_match because genre matches
    roles = [t.slate_role for t in res.slate.titles]
    assert "partial_match" in roles or "direct_match" in roles, f"Roles found: {roles}"
    
    # WHY THIS for non-fallbacks should not have the fallback string
    for title in res.slate.titles:
        if title.slate_role != "commercial_alternative":
            assert "No direct" not in title.seller_pitch['why_this_title']

def test_rights_ineligible_excluded(pipeline):
    # We know that for US FAST, maybe some titles are excluded?
    # Let's just trust rights engine works as before.
    brief = StructuredBrief(
        territory="US",
        platform=RightsType.SVOD,
        genres=["Action"]
    )
    res = pipeline.recommend_now(brief=brief)
    # Check that Dark Shadow 45 (which we know is blocked in US) is not in the slate
    title_names = [t.title_name for t in res.slate.titles]
    assert "Dark Shadow 45" not in title_names

def test_negative_preference_excluded(pipeline):
    # Exclude Action
    brief = StructuredBrief(
        territory="IN",
        platform=RightsType.SVOD,
        genres=["Drama"],
        negative_preferences=["Action"]
    )
    res = pipeline.recommend_now(brief=brief)
    for t in res.slate.titles:
        genres = [g.lower() for g in t.genres]
        assert "action" not in genres

def test_bundle_behavior_limits(pipeline):
    brief = StructuredBrief(
        territory="IN",
        platform=RightsType.SVOD,
        genres=["Action"],
        max_titles=3
    )
    res = pipeline.recommend_now(brief=brief)
    assert len(res.slate.titles) <= 3
