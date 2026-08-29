import pytest
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief, BudgetConstraintType, RightsType
from src.db.session import SessionLocal

@pytest.fixture(scope="module")
def db_session():
    db = SessionLocal()
    yield db
    db.close()

def test_aggregate_hard_cap_greedy_mode(db_session):
    """10 titles cannot produce a slate above a $30k HARD_CAP (bundle_intent=False)"""
    pipeline = RecommendationPipeline(db_session)
    brief = StructuredBrief(
        territory='IN',
        platform=RightsType.AVOD,
        genres=['Comedy', 'Family', 'Drama'],
        budget_max=30000.0,
        budget_currency='USD',
        budget_type=BudgetConstraintType.HARD_CAP,
        max_titles=10,
        bundle_intent=False
    )
    result = pipeline.recommend_now(brief)
    
    total_price = sum(float(c.price) for c in result.slate.titles if c.price)
    assert total_price <= 30000.0
    assert len(result.slate.titles) >= 1

def test_aggregate_hard_cap_strategic_mode(db_session):
    """bundle_intent=True also respects HARD_CAP"""
    pipeline = RecommendationPipeline(db_session)
    brief = StructuredBrief(
        territory='IN',
        platform=RightsType.AVOD,
        genres=['Comedy', 'Family', 'Drama'],
        budget_max=30000.0,
        budget_currency='USD',
        budget_type=BudgetConstraintType.HARD_CAP,
        max_titles=10,
        bundle_intent=True
    )
    result = pipeline.recommend_now(brief)
    
    total_price = sum(float(c.price) for c in result.slate.titles if c.price)
    assert total_price <= 30000.0
    assert len(result.slate.titles) >= 1

def test_aggregate_soft_target_not_capped(db_session):
    """SOFT_TARGET behavior must NOT become an aggregate hard cap."""
    pipeline = RecommendationPipeline(db_session)
    brief = StructuredBrief(
        territory='IN',
        platform=RightsType.AVOD,
        genres=['Comedy', 'Family', 'Drama'],
        budget_max=30000.0,
        budget_currency='USD',
        budget_type=BudgetConstraintType.SOFT_TARGET,
        max_titles=10,
        bundle_intent=False
    )
    result = pipeline.recommend_now(brief)
    
    total_price = sum(float(c.price) for c in result.slate.titles if c.price)
    assert total_price > 30000.0
    assert len(result.slate.titles) > 2
