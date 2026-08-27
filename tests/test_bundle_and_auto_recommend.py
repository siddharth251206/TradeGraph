import pytest
from uuid import uuid4
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
from src.engine.types import Bundle
from src.db.session import SessionLocal

def test_recommend_now_returns_bundle():
    db = SessionLocal()
    pipeline = RecommendationPipeline(db_session=db)

    brief = StructuredBrief(
        raw_text="I want action movies for US SVOD",
        territory="US",
        platform="SVOD",
        genres=["Action"],
        include_buyer_history=False
    )

    result = pipeline.recommend_now(brief=brief)

    assert result.slate is not None
    assert result.slate.bundle is not None
    assert isinstance(result.slate.bundle, Bundle)
    assert result.slate.bundle.bundle_name == "Recommended Bundle"
    # Bundle rationale should exist (may be empty-state message)
    assert result.slate.bundle.rationale
    assert len(result.slate.bundle.titles) <= brief.max_titles
    db.close()

def test_auto_recommend_contract():
    db = SessionLocal()
    pipeline = RecommendationPipeline(db_session=db)
    
    res = pipeline.auto_recommend(buyer_account_id=123, triggers=["New action movies available"])
    assert "Auto-recommendation queued" in res
    assert "123" in res
    db.close()

def test_buyer_history_is_explicit_only():
    db = SessionLocal()
    pipeline = RecommendationPipeline(db_session=db)
    
    # We simulate an LLM trying to inject include_buyer_history = True
    # The Pydantic model itself defaults to False if not explicitly provided by seller input.
    brief = StructuredBrief(
        raw_text="Show me action movies based on my previous purchases.",
        territory="US",
        platform="SVOD",
        genres=["Action"]
        # Notice we omit include_buyer_history; it should NOT automatically become True.
    )
    assert brief.include_buyer_history is False
    
    result = pipeline.recommend_now(brief=brief)
    # The pipeline should not have loaded history or used buyer_fit for any title
    for title in result.slate.bundle.titles:
        assert getattr(title, "buyer_fit_is_fallback", False) is True
    db.close()

def test_explainability_conciseness():
    db = SessionLocal()
    pipeline = RecommendationPipeline(db_session=db)

    brief = StructuredBrief(
        raw_text="action movies",
        territory="US",
        platform="SVOD",
        genres=["Action"]
    )
    result = pipeline.recommend_now(brief=brief)

    if not result.slate.titles:
        # Empty slate case — no titles to explain
        db.close()
        return

    # We grab the first title in the slate
    first_title = result.slate.titles[0]

    # Explanations are already generated in the pipeline
    assert first_title.explanations, "Expected explanations to be populated"

    # Check that there is a synthesized main statement
    assert any("Eligible title" in r or "Strong fit" in r or "Good fit" in r or "fit" in r.lower() for r in first_title.explanations)
    db.close()
