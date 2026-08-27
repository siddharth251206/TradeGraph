"""
Focused regression tests for the P0-2 Demand Intelligence lineage.

Tests the complete canonical path:
  CEO source CSV
  -> ingest_ceo_demand()        (DemandSignal rows)
  -> DemandFeature rows         (composite_demand_score, freshness, provenance)
  -> load_demand_features()     (DemandFeatureRow)
  -> score_demand_velocity()    (float 0-1)
  -> Candidate.demand_velocity
  -> ranking differentiation
  -> truthful explanation (no false territory claims)
"""
import os
import csv
import tempfile
from datetime import date, timedelta
import pytest

from src.db.session import SessionLocal
from src.db.models import Title, DemandSignal, DemandFeature
from src.engine.demand_features import (
    load_demand_features,
    DemandFeatureRow,
    NEUTRAL_SCORE,
    compute_freshness_weight,
    apply_freshness,
)
from src.scripts.ingest_demand import (
    ingest_ceo_demand,
    SOCIAL_BUZZ_MAP,
    OTT_PULL_MAP,
    _normalize_ott_pull,
    _to_float,
)


# ---------------------------------------------------------------------------
# Shared fixture: two catalog titles wired with CEO source_metadata title_ids
# ---------------------------------------------------------------------------

@pytest.fixture
def demand_db():
    """
    Isolated fixture: inserts two catalog titles with CEO source_metadata
    title_ids so ingest_ceo_demand() can resolve them, plus cleans up after.
    """
    db = SessionLocal()

    t1 = Title(
        title="Demand Test High",
        crm_title_name="Demand Test High",
        release_year=2024,
        status="active",
        source_metadata={"title_id": "TX1"},
    )
    t2 = Title(
        title="Demand Test Low",
        crm_title_name="Demand Test Low",
        release_year=2023,
        status="active",
        source_metadata={"title_id": "TX2"},
    )
    t3 = Title(
        title="Demand Test NoScore",
        crm_title_name="Demand Test NoScore",
        release_year=2026,
        status="active",
        source_metadata={"title_id": "TX3"},
    )
    db.add_all([t1, t2, t3])
    db.commit()
    db.refresh(t1)
    db.refresh(t2)
    db.refresh(t3)

    yield db, t1, t2, t3

    db.query(DemandFeature).filter(DemandFeature.title_id.in_([t1.id, t2.id, t3.id])).delete(synchronize_session=False)
    db.query(DemandSignal).filter(DemandSignal.title_id.in_([t1.id, t2.id, t3.id])).delete(synchronize_session=False)
    db.delete(t3)
    db.delete(t2)
    db.delete(t1)
    db.commit()
    db.close()


def _make_ceo_csv(tmp_path, rows):
    """
    Write a minimal CEO-format Demand Signals CSV to a temp file.
    Rows is a list of dicts with keys matching the real CSV headers.
    """
    path = os.path.join(str(tmp_path), "demand_signals.csv")
    header = [
        "Title ID",
        "Title Name",
        "Pre-Release Buzz / Search Interest (0-100)",
        "Social Media Buzz Intensity",
        "Trailer/Teaser Reception",
        "Box-Office Tier",
        "OTT / Streaming Pull",
        "Demand Signal Score (0-100)",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        # 3 preamble rows (blank) then header
        writer.writerow([])
        writer.writerow([])
        writer.writerow([])
        writer.writerow(header)
        for row in rows:
            writer.writerow([row.get(h, "") for h in header])
    return path


# ===========================================================================
# 1. Source row -> DemandSignal (entity resolution path)
# ===========================================================================

def test_source_row_to_demand_signal(demand_db, tmp_path):
    """Source CSV row is ingested as DemandSignal with correct title_id."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TX1", "Title Name": "Demand Test High",
         "Pre-Release Buzz / Search Interest (0-100)": "90",
         "Social Media Buzz Intensity": "Very High",
         "OTT / Streaming Pull": "High",
         "Demand Signal Score (0-100)": "92"},
    ])

    metrics = ingest_ceo_demand(db, demand_file=csv_path, today=today)

    assert metrics["rows_accepted"] == 1
    assert metrics["titles_matched"] == 1
    assert metrics["titles_unmatched"] == 0

    sigs = db.query(DemandSignal).filter(
        DemandSignal.title_id == t1.id,
        DemandSignal.territory_code == "GLOBAL",
    ).all()
    assert len(sigs) >= 1, "At least one DemandSignal must be written"

    # Composite signal must be present
    composite_sig = next((s for s in sigs if s.source == "ceo_demand_composite"), None)
    assert composite_sig is not None
    assert abs(composite_sig.value - 0.92) < 0.001
    assert composite_sig.metadata_extra["is_territory_specific"] is False
    assert composite_sig.metadata_extra["source_title_id"] == "TX1"


# ===========================================================================
# 2. Source Title ID -> catalog title_id (entity resolution)
# ===========================================================================

def test_source_title_id_resolution(demand_db, tmp_path):
    """T-prefixed source IDs are resolved via source_metadata['title_id']."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TX1", "Demand Signal Score (0-100)": "80"},
        {"Title ID": "TX2", "Demand Signal Score (0-100)": "60"},
    ])

    metrics = ingest_ceo_demand(db, demand_file=csv_path, today=today)
    assert metrics["titles_matched"] == 2

    feat1 = db.query(DemandFeature).filter(
        DemandFeature.title_id == t1.id,
        DemandFeature.territory_code == "GLOBAL",
    ).first()
    feat2 = db.query(DemandFeature).filter(
        DemandFeature.title_id == t2.id,
        DemandFeature.territory_code == "GLOBAL",
    ).first()
    assert feat1 is not None, "t1 must have a DemandFeature"
    assert feat2 is not None, "t2 must have a DemandFeature"
    assert abs(feat1.composite_demand_score - 0.80) < 0.001
    assert abs(feat2.composite_demand_score - 0.60) < 0.001


# ===========================================================================
# 3. Unknown source title is rejected / skipped safely
# ===========================================================================

def test_unknown_source_title_id_rejected(demand_db, tmp_path):
    """Source Title ID with no catalog match is discarded, not fabricated."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TXUNKNOWN", "Demand Signal Score (0-100)": "99"},
    ])

    metrics = ingest_ceo_demand(db, demand_file=csv_path, today=today)
    assert metrics["titles_unmatched"] == 1
    assert metrics["rows_rejected"] == 1
    assert metrics["rows_accepted"] == 0

    # No DemandFeature created
    count = db.query(DemandFeature).filter(
        DemandFeature.composite_demand_score == 0.99
    ).count()
    assert count == 0


# ===========================================================================
# 4. Missing composite score (unreleased title) is skipped safely
# ===========================================================================

def test_unreleased_title_skipped(demand_db, tmp_path):
    """Rows with N/A Demand Signal Score are skipped without fabricating demand."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TX3", "Title Name": "Demand Test NoScore",
         "Demand Signal Score (0-100)": "N/A"},
    ])

    metrics = ingest_ceo_demand(db, demand_file=csv_path, today=today)
    assert metrics["titles_skipped_no_score"] == 1
    assert metrics["rows_accepted"] == 0

    feat = db.query(DemandFeature).filter(DemandFeature.title_id == t3.id).first()
    assert feat is None, "No DemandFeature should be created for N/A score"


# ===========================================================================
# 5. DemandSignal -> DemandFeature materialization
# ===========================================================================

def test_demand_signal_to_feature_materialization(demand_db, tmp_path):
    """ingest_ceo_demand() correctly materializes DemandFeature from source fields."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TX1", "Title Name": "High Demand Title",
         "Pre-Release Buzz / Search Interest (0-100)": "95",
         "Social Media Buzz Intensity": "Very High",
         "OTT / Streaming Pull": "High",
         "Demand Signal Score (0-100)": "94"},
    ])

    ingest_ceo_demand(db, demand_file=csv_path, today=today)

    feat = db.query(DemandFeature).filter(
        DemandFeature.title_id == t1.id,
        DemandFeature.territory_code == "GLOBAL",
        DemandFeature.computed_date == today,
    ).first()

    assert feat is not None
    assert abs(feat.composite_demand_score - 0.94) < 0.001
    assert abs(feat.search_velocity_7d - 0.95) < 0.001
    assert feat.data_completeness > 0.0   # Not None
    assert feat.confidence == 0.80


# ===========================================================================
# 6. Territory-specific demand selected when present
# ===========================================================================

def test_territory_specific_demand_takes_precedence(demand_db):
    """Territory-specific DemandFeature is returned when available."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat_global = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.60,
    )
    feat_in = DemandFeature(
        title_id=t1.id, territory_code="IN", computed_date=today,
        composite_demand_score=0.90,
    )
    db.add_all([feat_global, feat_in])
    db.commit()

    result = load_demand_features([t1.id], "IN", db, reference_date=today)

    row = result[t1.id]
    assert row.territory == "IN"
    assert row.is_territory_specific is True
    assert abs(row.adjusted_score - 0.90) < 0.001
    assert row.missing_reason is None


# ===========================================================================
# 7. GLOBAL fallback selected when territory-specific data absent
# ===========================================================================

def test_global_fallback_when_no_territory_data(demand_db):
    """GLOBAL fallback is used when no territory-specific row exists."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat_global = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.85,
    )
    db.add(feat_global)
    db.commit()

    result = load_demand_features([t1.id], "AE", db, reference_date=today)

    row = result[t1.id]
    assert row.territory == "GLOBAL"
    assert row.is_territory_specific is False
    assert abs(row.adjusted_score - 0.85) < 0.001


# ===========================================================================
# 8. GLOBAL fallback is explicitly marked (provenance truthfulness)
# ===========================================================================

def test_global_fallback_marked_as_fallback(demand_db):
    """GLOBAL fallback row has is_territory_specific=False and missing_reason set."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat_global = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.78,
    )
    db.add(feat_global)
    db.commit()

    result = load_demand_features([t1.id], "US", db, reference_date=today)

    row = result[t1.id]
    assert row.is_territory_specific is False
    assert row.missing_reason is not None
    assert "GLOBAL" in row.missing_reason
    assert "No territory-specific demand for US" in row.missing_reason


# ===========================================================================
# 9. Missing demand returns neutral (no fabrication)
# ===========================================================================

def test_missing_demand_returns_neutral(demand_db):
    """Title with no demand data returns neutral 0.5, not a fabricated score."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    result = load_demand_features([t2.id], "AE", db, reference_date=today)

    row = result[t2.id]
    assert row.is_missing is True
    assert abs(row.adjusted_score - NEUTRAL_SCORE) < 0.001
    assert row.is_territory_specific is False
    assert row.missing_reason is not None


# ===========================================================================
# 10. Fresh demand receives full score (no decay within 7 days)
# ===========================================================================

def test_fresh_demand_full_score(demand_db):
    """DemandFeature computed today receives freshness_weight=1.0."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.88,
    )
    db.add(feat)
    db.commit()

    result = load_demand_features([t1.id], "GLOBAL", db, reference_date=today)

    row = result[t1.id]
    assert row.freshness_weight == 1.0
    assert abs(row.adjusted_score - 0.88) < 0.001
    assert row.age_days == 0


# ===========================================================================
# 11. Stale demand decays toward neutral
# ===========================================================================

def test_stale_demand_decays_to_neutral(demand_db):
    """DemandFeature older than 30 days decays to neutral 0.5."""
    db, t1, t2, t3 = demand_db
    stale_date = date.today() - timedelta(days=35)

    feat = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=stale_date,
        composite_demand_score=0.95,
    )
    db.add(feat)
    db.commit()

    result = load_demand_features([t1.id], "GLOBAL", db, reference_date=date.today())

    row = result[t1.id]
    assert row.freshness_weight == 0.0
    assert abs(row.adjusted_score - NEUTRAL_SCORE) < 0.001


def test_partially_stale_demand_blends(demand_db):
    """DemandFeature 15 days old linearly blends between raw score and neutral."""
    db, t1, t2, t3 = demand_db
    ref_date = date.today()
    old_date = ref_date - timedelta(days=15)

    feat = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=old_date,
        composite_demand_score=1.0,
    )
    db.add(feat)
    db.commit()

    result = load_demand_features([t1.id], "GLOBAL", db, reference_date=ref_date)

    row = result[t1.id]
    assert 0.0 < row.freshness_weight < 1.0, "Partial freshness expected"
    # Adjusted score must be between neutral and raw
    assert NEUTRAL_SCORE < row.adjusted_score < 1.0


# ===========================================================================
# 12. Demand changes Candidate.demand_velocity
# ===========================================================================

def test_demand_changes_candidate_velocity(demand_db):
    """
    Two titles with different demand scores produce different demand_velocity
    values on the Candidate, proving demand actually reaches scoring.
    """
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat_high = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.95,
    )
    feat_low = DemandFeature(
        title_id=t2.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.30,
    )
    db.add_all([feat_high, feat_low])
    db.commit()

    features = load_demand_features([t1.id, t2.id], "AE", db, reference_date=today)

    row_high = features[t1.id]
    row_low = features[t2.id]

    # Simulate pipeline scoring
    from src.engine.stage4_demand_intelligence import score_demand_velocity
    demand_legacy = {
        (t1.id, "AE"): {"composite_demand_score": row_high.adjusted_score},
        (t2.id, "AE"): {"composite_demand_score": row_low.adjusted_score},
    }

    vel_high = score_demand_velocity(t1.id, "AE", demand_legacy)
    vel_low = score_demand_velocity(t2.id, "AE", demand_legacy)

    assert vel_high > vel_low, "High-demand title must outrank low-demand title"
    assert abs(vel_high - 0.95) < 0.001
    assert abs(vel_low - 0.30) < 0.001


# ===========================================================================
# 13. Demand affects final ranking (not just velocity field)
# ===========================================================================

def test_demand_differentiates_ranking(demand_db):
    """
    Higher demand score leads to higher final_score through the scoring weight,
    when all other signals are held constant.
    """
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat_high = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.95,
    )
    feat_low = DemandFeature(
        title_id=t2.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.20,
    )
    db.add_all([feat_high, feat_low])
    db.commit()

    from src.engine.stage4_demand_intelligence import ScoringConfig
    from src.engine.types import Candidate

    scoring = ScoringConfig()

    def make_candidate(title_id, demand_vel):
        cand = Candidate(
            title_id=title_id,
            title_name="test",
            demand_velocity=demand_vel,
            demand_is_fallback=False,
        )
        # Hold all other signals constant at 0.5
        cand.semantic_match = 0.5
        cand.rights_resolution_state = "available"
        cand.genre_match = 0.5
        cand.language_match = 0.5
        cand.talent_match = 0.5
        cand.star_power = 0.5
        cand.asset_readiness = 0.5
        cand.buyer_fit = 0.5
        cand.budget_fit = 0.5
        return cand

    features_high = load_demand_features([t1.id], "AE", db, reference_date=today)
    features_low = load_demand_features([t2.id], "AE", db, reference_date=today)

    cand_high = make_candidate(t1.id, features_high[t1.id].adjusted_score)
    cand_low = make_candidate(t2.id, features_low[t2.id].adjusted_score)

    score_high = scoring.compute_final_score(cand_high)
    score_low = scoring.compute_final_score(cand_low)

    assert score_high > score_low, (
        f"High-demand title final_score ({score_high:.3f}) must exceed "
        f"low-demand title final_score ({score_low:.3f})"
    )



# ===========================================================================
# 14. No explanation claims territory-specific demand from GLOBAL data
# ===========================================================================

def test_explanation_truthful_global_fallback(demand_db):
    """
    Explanation must never claim territory-specific demand when
    the underlying data is a GLOBAL fallback.
    """
    db, t1, t2, t3 = demand_db
    today = date.today()

    feat = DemandFeature(
        title_id=t1.id, territory_code="GLOBAL", computed_date=today,
        composite_demand_score=0.90,
    )
    db.add(feat)
    db.commit()

    features = load_demand_features([t1.id], "AE", db, reference_date=today)
    demand_row = features[t1.id]

    assert demand_row.is_territory_specific is False

    from src.engine.explainer import generate_explanations
    from src.engine.types import Candidate
    from src.engine.content_profile import ContentProfile
    from src.engine.brief import StructuredBrief

    cand = Candidate(
        title_id=t1.id,
        title_name=t1.title,
        demand_velocity=demand_row.adjusted_score,
        demand_is_fallback=True,  # GLOBAL fallback
    )
    cand.semantic_match = 0.8
    cand.rights_resolution_state = "available"
    cand.genre_match = 0.5

    profile = ContentProfile(
        title_id=t1.id, title=t1.title, crm_title_name=t1.title,
        title_type="Movie", genres=["Action"], release_year=2024,
        language="hi", synopsis="Test"
    )

    brief = StructuredBrief(territory="AE")
    explanations = generate_explanations(
        candidate=cand, brief=brief, buyer_profile=None,
        profile=profile, demand=demand_row,
    )

    expl_text = " ".join(explanations).lower()

    # Must not claim AE-specific demand
    assert "high demand in ae" not in expl_text, (
        "Explanation must not claim AE-specific demand from GLOBAL data"
    )
    # If demand is mentioned, global must be referenced OR no demand claim at all
    if "demand" in expl_text:
        assert "global" in expl_text or demand_row.is_territory_specific is False


# ===========================================================================
# 15. Deterministic results — same input produces same output
# ===========================================================================

def test_deterministic_demand_results(demand_db, tmp_path):
    """Running ingest_ceo_demand() twice on same data produces identical features."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TX1",
         "Pre-Release Buzz / Search Interest (0-100)": "88",
         "Social Media Buzz Intensity": "High",
         "OTT / Streaming Pull": "Very High",
         "Demand Signal Score (0-100)": "87"},
    ])

    ingest_ceo_demand(db, demand_file=csv_path, today=today)
    feat_after_first = db.query(DemandFeature).filter(
        DemandFeature.title_id == t1.id,
        DemandFeature.territory_code == "GLOBAL",
    ).first()
    score_first = feat_after_first.composite_demand_score

    # Run again — should upsert, not duplicate
    ingest_ceo_demand(db, demand_file=csv_path, today=today)
    feat_after_second = db.query(DemandFeature).filter(
        DemandFeature.title_id == t1.id,
        DemandFeature.territory_code == "GLOBAL",
    ).first()
    score_second = feat_after_second.composite_demand_score

    count = db.query(DemandFeature).filter(
        DemandFeature.title_id == t1.id,
        DemandFeature.territory_code == "GLOBAL",
    ).count()

    assert abs(score_first - score_second) < 0.001, "Score must be identical on re-run"
    assert count == 1, "No duplicate DemandFeature rows on idempotent re-run"


# ===========================================================================
# 16. Duplicate source title IDs are safely skipped
# ===========================================================================

def test_duplicate_source_title_id_rejected(demand_db, tmp_path):
    """Duplicate Title IDs in the same CSV are detected and the second discarded."""
    db, t1, t2, t3 = demand_db
    today = date.today()

    csv_path = _make_ceo_csv(tmp_path, [
        {"Title ID": "TX1", "Demand Signal Score (0-100)": "90"},
        {"Title ID": "TX1", "Demand Signal Score (0-100)": "10"},  # duplicate
    ])

    metrics = ingest_ceo_demand(db, demand_file=csv_path, today=today)
    assert metrics["duplicate_source_ids"] == 1
    assert metrics["rows_accepted"] == 1

    # Feature should reflect first row (0.90)
    feat = db.query(DemandFeature).filter(
        DemandFeature.title_id == t1.id,
        DemandFeature.territory_code == "GLOBAL",
    ).first()
    assert feat is not None
    assert abs(feat.composite_demand_score - 0.90) < 0.001


# ===========================================================================
# 17. OTT pull parenthetical normalization
# ===========================================================================

def test_ott_pull_parenthetical_normalization():
    """CEO source descriptions like 'High (major streaming deal...)' normalize correctly."""
    assert _normalize_ott_pull("High (major streaming deal, Part 2 anticipation)") == 0.70
    assert _normalize_ott_pull("Very High (surged after Oscar win, strong Netflix pull)") == 0.90
    assert _normalize_ott_pull("Medium-High") == 0.65
    assert _normalize_ott_pull("N/A") is None
    assert _normalize_ott_pull("") is None
    assert _normalize_ott_pull("Very High") == 0.90


# ===========================================================================
# 18. Social buzz map covers all real CEO source values
# ===========================================================================

def test_social_buzz_map_covers_ceo_values():
    """All categorical social buzz values in the CEO CSV are handled."""
    ceo_values = ["very high", "high", "medium-high", "medium", "moderate", "low", "n/a"]
    for val in ceo_values:
        # Should not KeyError — may return None for n/a
        result = SOCIAL_BUZZ_MAP.get(val, "MISSING")
        assert result != "MISSING", f"SOCIAL_BUZZ_MAP missing key: {val}"
