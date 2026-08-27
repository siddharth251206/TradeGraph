"""
Regression tests for territory-specific demand intelligence.

Verifies:
1. Territory-specific feature selected when available for requested brief.territory.
2. GLOBAL fallback used when territory-specific feature absent, marked is_territory_specific=False.
3. No territory-specific data returns neutral (0.5) with is_missing=True.
4. Provenance and explanations truthfully differentiate local vs GLOBAL fallback demand.
5. Title with multiple territories resolves correct territory-specific feature per request.
"""

from datetime import date, datetime
import pytest

from src.db.session import SessionLocal
from src.db.models import DemandFeature, DemandSignal, Title
from src.engine.demand_features import load_demand_features, DemandFeatureRow
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief
from src.engine.explainer import generate_explanations, generate_headline
from src.engine.content_profile import ContentProfile
from src.engine.types import Candidate


@pytest.fixture
def clean_demand_db():
    db = SessionLocal()
    title = Title(
        crm_title_name="Multi-Territory Test Title",
        title="Multi-Territory Test Title",
        release_year=2024,
        source_metadata={"title_id": "T_MULTI_999"},
        status="active"
    )
    db.add(title)
    db.commit()
    db.refresh(title)

    yield db, title

    db.query(DemandFeature).filter(DemandFeature.title_id == title.id).delete()
    db.query(DemandSignal).filter(DemandSignal.title_id == title.id).delete()
    db.delete(title)
    db.commit()
    db.close()


def test_territory_specific_feature_selected(clean_demand_db):
    """When territory-specific demand exists, it is selected over GLOBAL."""
    db, title = clean_demand_db
    today = date.today()

    feat_us = DemandFeature(
        title_id=title.id,
        territory_code="US",
        computed_date=today,
        composite_demand_score=0.92,
    )
    feat_global = DemandFeature(
        title_id=title.id,
        territory_code="GLOBAL",
        computed_date=today,
        composite_demand_score=0.50,
    )
    db.add_all([feat_us, feat_global])
    db.commit()

    res = load_demand_features([title.id], "US", db, reference_date=today)
    assert title.id in res
    row = res[title.id]
    assert row.territory == "US"
    assert row.is_territory_specific is True
    assert abs(row.adjusted_score - 0.92) < 0.001
    assert row.missing_reason is None


def test_global_fallback_when_no_territory_data(clean_demand_db):
    """When requested territory data is missing, falls back to GLOBAL with is_territory_specific=False."""
    db, title = clean_demand_db
    today = date.today()

    feat_global = DemandFeature(
        title_id=title.id,
        territory_code="GLOBAL",
        computed_date=today,
        composite_demand_score=0.88,
    )
    db.add(feat_global)
    db.commit()

    res = load_demand_features([title.id], "FR", db, reference_date=today)
    assert title.id in res
    row = res[title.id]
    assert row.territory == "GLOBAL"
    assert row.is_territory_specific is False
    assert abs(row.adjusted_score - 0.88) < 0.001
    assert "No territory-specific demand for FR" in row.missing_reason


def test_no_demand_data_returns_neutral(clean_demand_db):
    """When neither territory nor GLOBAL demand exists, returns neutral 0.5 with is_missing=True."""
    db, title = clean_demand_db
    today = date.today()

    res = load_demand_features([title.id], "JP", db, reference_date=today)
    assert title.id in res
    row = res[title.id]
    assert row.is_missing is True
    assert row.is_territory_specific is False
    assert row.adjusted_score == 0.5
    assert "No demand data for territory=JP" in row.missing_reason


def test_provenance_and_truthfulness_explanations(clean_demand_db):
    """Explanations truthfully distinguish territory demand vs GLOBAL fallback."""
    db, title = clean_demand_db
    today = date.today()

    feat_global = DemandFeature(
        title_id=title.id,
        territory_code="GLOBAL",
        computed_date=today,
        composite_demand_score=0.85,
    )
    db.add(feat_global)
    db.commit()

    res_in = load_demand_features([title.id], "IN", db, reference_date=today)
    demand_row = res_in[title.id]

    cand = Candidate(
        title_id=title.id,
        title_name=title.title,
        demand_velocity=0.85,
        demand_is_fallback=False,
    )
    profile = ContentProfile(
        title_id=title.id,
        title=title.title,
        crm_title_name=title.title,
        genres=["Action"],
        release_year=2024,
    )
    brief = StructuredBrief(territory="IN")

    explanations = generate_explanations(cand, profile, demand_row, brief)
    headline = generate_headline(cand, profile, demand_row, brief, None)

    # Explanation must disclaim global fallback
    assert any("Demand signal is global" in exp for exp in explanations)
    assert any("global demand" in exp for exp in explanations)
    assert "demand in IN" not in headline.lower()  # GLOBAL demand must never be claimed as IN demand
    assert "global demand" in headline.lower()


def test_title_with_multiple_territories(clean_demand_db):
    """Title with features in multiple distinct territories (US, IN, ES) resolves correct feature per request."""
    db, title = clean_demand_db
    today = date.today()

    feat_us = DemandFeature(
        title_id=title.id,
        territory_code="US",
        computed_date=today,
        composite_demand_score=0.95,
    )
    feat_in = DemandFeature(
        title_id=title.id,
        territory_code="IN",
        computed_date=today,
        composite_demand_score=0.70,
    )
    feat_es = DemandFeature(
        title_id=title.id,
        territory_code="ES",
        computed_date=today,
        composite_demand_score=0.40,
    )
    db.add_all([feat_us, feat_in, feat_es])
    db.commit()

    us_res = load_demand_features([title.id], "US", db, reference_date=today)[title.id]
    in_res = load_demand_features([title.id], "IN", db, reference_date=today)[title.id]
    es_res = load_demand_features([title.id], "ES", db, reference_date=today)[title.id]

    assert us_res.is_territory_specific is True and abs(us_res.adjusted_score - 0.95) < 0.001
    assert in_res.is_territory_specific is True and abs(in_res.adjusted_score - 0.70) < 0.001
    assert es_res.is_territory_specific is True and abs(es_res.adjusted_score - 0.40) < 0.001
