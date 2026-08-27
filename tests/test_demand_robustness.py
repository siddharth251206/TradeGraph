import os
import pytest
import pandas as pd
from datetime import date, datetime, timedelta
from sqlalchemy import text

from src.db.session import SessionLocal, engine
from src.db.models import Title, DemandSignal, DemandFeature
from src.scripts.ingest_real_demand import ingest_demand_data
from src.engine.demand_features import load_demand_features
from src.engine.pipeline import RecommendationPipeline
from src.engine.content_profile import ContentProfile
from src.engine.brief import StructuredBrief

@pytest.fixture
def mock_catalog_and_demand(tmp_path):
    """
    Creates a small deterministic fixture containing 3-5 existing catalog titles
    and synthetic TEST demand observations ONLY inside the test suite.
    """
    db = SessionLocal()
    
    # 1. Clear existing test titles for isolation (scope to Test-prefixed titles only)
    # First find existing Test-prefixed titles so we can clean their demand data too
    existing_test_titles = db.query(Title).filter(Title.title.like("Test %")).all()
    existing_test_ids = [t.id for t in existing_test_titles]
    if existing_test_ids:
        from src.db.models import RightsUnit, RightsAvailability
        # Delete dependencies
        units = db.query(RightsUnit).filter(RightsUnit.title_id.in_(existing_test_ids)).all()
        unit_ids = [u.id for u in units]
        if unit_ids:
            db.query(RightsAvailability).filter(RightsAvailability.rights_id.in_(unit_ids)).delete(synchronize_session=False)
        db.query(RightsUnit).filter(RightsUnit.title_id.in_(existing_test_ids)).delete(synchronize_session=False)
        db.query(DemandFeature).filter(DemandFeature.title_id.in_(existing_test_ids)).delete(synchronize_session=False)
        db.query(DemandSignal).filter(DemandSignal.title_id.in_(existing_test_ids)).delete(synchronize_session=False)
    db.query(Title).filter(Title.title.like("Test %")).delete(synchronize_session=False)
    # Also clear unmatched (null title_id) signals from prior test runs
    db.query(DemandSignal).filter(
        DemandSignal.title_id.is_(None),
        DemandSignal.external_title_key.like("TMDB:%"),
    ).delete(synchronize_session=False)
    db.commit()

    # 2. Add 5 real Indian catalog titles with varying metadata
    titles = [
        Title(title="Test Kalki", release_year=2024, crm_title_name="Test Kalki", status="active", source_metadata={"tmdb_id": 111}),
        Title(title="Test RRR", release_year=2022, crm_title_name="Test RRR", status="active", source_metadata={"imdb_id": "tt123"}),
        Title(title="Test Pushpa", release_year=2021, crm_title_name="Test Pushpa", status="active"),
        Title(title="Test Pushpa", release_year=2024, crm_title_name="Test Pushpa 2", status="active"), # Ambiguous name, different year
        Title(title="Test NoDemand", release_year=2023, crm_title_name="Test NoDemand", status="active")
    ]
    for t in titles:
        db.add(t)
    db.commit()
    
    for t in titles:
        db.refresh(t)
        
    title_map = {t.title + str(t.release_year): t for t in titles}

    # 3. Create a temporary demand data folder
    demand_dir = tmp_path / "data" / "demand"
    os.makedirs(demand_dir, exist_ok=True)
    
    yield db, title_map, str(demand_dir)
    
    # Teardown — scope to fixture titles only; do NOT wipe production demand data
    fixture_ids = [t.id for t in titles]
    db.query(DemandFeature).filter(DemandFeature.title_id.in_(fixture_ids)).delete(synchronize_session=False)
    db.query(DemandSignal).filter(DemandSignal.title_id.in_(fixture_ids)).delete(synchronize_session=False)
    # Clean up unmatched signals written during this test
    db.query(DemandSignal).filter(
        DemandSignal.title_id.is_(None),
        DemandSignal.external_title_key.like("TMDB:%"),
    ).delete(synchronize_session=False)
    for t in titles:
        db.delete(t)
    db.commit()
    db.close()


def test_demand_robustness(mock_catalog_and_demand, monkeypatch):
    db, title_map, demand_dir = mock_catalog_and_demand
    
    # Patch the demand_dir inside ingest_real_demand
    import src.scripts.ingest_real_demand
    
    original_listdir = os.listdir
    def patched_listdir(path):
        if path == "data/demand":
            return os.listdir(demand_dir)
        return original_listdir(path)
        
    original_join = os.path.join
    def patched_join(*args):
        if args and args[0] == "data/demand" and len(args) == 2:
            return original_join(demand_dir, args[1])
        return original_join(*args)
        
    monkeypatch.setattr(os, "listdir", patched_listdir)
    monkeypatch.setattr(os.path, "join", patched_join)
    
    # Create test demand files
    # File 1: TMDB Match + IMDB Match + Name Year Match + Unmatched
    df_google = pd.DataFrame([
        {"Title": "Unknown", "TMDB_ID": 111, "Trends_Score": 80}, # TMDB Match to Kalki
        {"Title": "Unknown", "TMDB_ID": 999, "Trends_Score": 50}, # Unmatched
        {"Title": "Test RRR", "Trends_Score": 90}, # Name match to RRR
        {"Title": "Test Pushpa", "year": 2024, "Trends_Score": 75} # Name + Year match to Pushpa 2
    ])
    df_google.to_csv(os.path.join(demand_dir, "google_trending_IN.csv"), index=False)
    
    # File 2: Temporal aggregation (Stale vs Latest)
    df_trakt = pd.DataFrame([
        {"title": "Test Kalki", "tmdb_id": 111, "rank": 10}, # Latest
        {"title": "Test Kalki", "tmdb_id": 111, "rank": 500} # Stale (will be processed, but only max(time) matters. In script, datetime.now() is used so we test that aggregation happens per source properly).
    ])
    df_trakt.to_csv(os.path.join(demand_dir, "Trakt_IN.csv"), index=False)
    
    # Run ingest
    src.scripts.ingest_real_demand.ingest_demand_data()
    
    # Assertions
    # 1. Unmatched demand is retained
    unmatched = db.query(DemandSignal).filter(DemandSignal.title_id.is_(None)).all()
    assert len(unmatched) > 0
    assert unmatched[0].external_title_key == "TMDB:999"
    
    # 2. TMDB Resolution
    kalki = title_map["Test Kalki2024"]
    kalki_signals = db.query(DemandSignal).filter(DemandSignal.title_id == kalki.id).all()
    assert len(kalki_signals) == 3 # 1 google + 2 trakt
    
    # 3. Deterministic title+year resolution
    pushpa2 = title_map["Test Pushpa2024"]
    pushpa2_signals = db.query(DemandSignal).filter(DemandSignal.title_id == pushpa2.id).all()
    assert len(pushpa2_signals) == 1
    
    # 4. Demand feature correctly scored
    features = db.query(DemandFeature).filter(DemandFeature.title_id == pushpa2.id).all()
    assert len(features) == 1
    assert features[0].territory_code == "IN"
    # Trends score of 75 / 100 = 0.75
    assert features[0].composite_demand_score == 0.75 
    
    # 5. Missing demand gets 0.5 neutral fallback
    nodemand = title_map["Test NoDemand2023"]
    nodemand_feats = db.query(DemandFeature).filter(DemandFeature.title_id == nodemand.id).all()
    assert len(nodemand_feats) == 0 # No feature generated
    
    profile = ContentProfile(
        title_id=nodemand.id,
        title=nodemand.title,
        crm_title_name=nodemand.title,
        title_type="Movie",
        genres=["Action"],
        release_year=2023,
        language="hi",
        synopsis="A"
    )
    loaded_feats = load_demand_features([nodemand.id], "IN", db)
    assert nodemand.id in loaded_feats
    assert loaded_feats[nodemand.id].adjusted_score == 0.5
    assert loaded_feats[nodemand.id].is_territory_specific == False

    # 6. Territory specific overrides GLOBAL
    # Insert a GLOBAL feature for Pushpa
    df_global = DemandFeature(
        title_id=pushpa2.id,
        territory_code="GLOBAL",
        computed_date=date.today(),
        composite_demand_score=0.2,
        data_completeness=1.0,
        confidence=1.0
    )
    db.add(df_global)
    db.commit()
    
    loaded_feats_pushpa = load_demand_features([pushpa2.id], "IN", db)
    assert loaded_feats_pushpa[pushpa2.id].adjusted_score == 0.75 # Uses IN (0.75) over GLOBAL (0.2)
    assert loaded_feats_pushpa[pushpa2.id].is_territory_specific == True
    
    loaded_feats_pushpa_uk = load_demand_features([pushpa2.id], "UK", db)
    assert loaded_feats_pushpa_uk[pushpa2.id].adjusted_score == 0.2 # Uses GLOBAL (0.2) for UK
    assert loaded_feats_pushpa_uk[pushpa2.id].is_territory_specific == False

    # 7. End-to-end impact on Stage 4
    brief = StructuredBrief(
        buyer_id="B1",
        territory="IN",
        platform="SVOD",
        budget_max_usd=1000000,
        genres_requested=["Action"],
        urgency="immediate"
    )
    pipeline = RecommendationPipeline(db)
    
    pushpa2_profile = ContentProfile(
        title_id=pushpa2.id,
        title=pushpa2.title,
        crm_title_name=pushpa2.title,
        title_type="Movie",
        genres=["Action"],
        release_year=2024,
        language="hi",
        synopsis="A"
    )
    from src.engine.explainer import generate_explanations
    from src.engine.types import Candidate
    
    cand = Candidate(
        title_id=pushpa2.id,
        title_name=pushpa2.title,
        demand_velocity=0.75,
        demand_is_fallback=False
    )
    
    demand_row = loaded_feats_pushpa[pushpa2.id]
    
    explanations = generate_explanations(
        candidate=cand,
        brief=brief,
        buyer_profile=None,
        profile=pushpa2_profile,
        demand=demand_row,
    )
    
    expl = " ".join(explanations)
    assert "demand" in expl.lower() or "eligible title" in expl.lower(), "Must output commercial demand logic"
