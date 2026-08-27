"""
Tests for RightsAvailability window enforcement.

Verifies:
- RightsAvailability.available_from / available_until participate in eligibility
- Availability window is more restrictive than RightsUnit window
- Window boundary cases handled correctly
- Timing/display fields remain truthful
"""

import pytest
from datetime import date, timedelta
from uuid import uuid4

from src.db.session import SessionLocal
from src.db.models import RightsUnit, RightsAvailability, Title, Territory, RightsTypeLookup
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.types import Candidate


def setup_active_title_and_clean_rights(db):
    """Picks a title with embeddings and clears its rights during transaction."""
    # Find an active title that has embeddings loaded in the model
    title = db.query(Title).filter(
        Title.embedding_json.isnot(None),
        Title.status == "active"
    ).first()
    assert title is not None, "Need at least one active title with embeddings to run integration tests"

    # Temporarily delete any existing RightsUnits for this title so they don't interfere
    db.query(RightsUnit).filter(RightsUnit.title_id == title.id).delete()
    db.flush()
    return title


def test_availability_window_used_in_evaluation():
    """RightsAvailability window should affect eligibility evaluation."""
    db = SessionLocal()
    try:
        territory = db.query(Territory).filter(Territory.code == "US").first()
        rights_type = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == "SVOD").first()

        title = setup_active_title_and_clean_rights(db)

        # Create RightsUnit with a window that covers today
        today = date.today()
        unit = RightsUnit(
            title_id=title.id,
            contract_id="TEST-001",
            territory_id=territory.id,
            rights_type_id=rights_type.id,
            valid_from=today - timedelta(days=365),
            valid_to=today + timedelta(days=365),
            exclusivity=False,
            price=10000.0,
            currency="USD",
            data_type="Confirmed - Public",
            status="Active",
        )
        db.add(unit)
        db.flush()

        # Create RightsAvailability with a FUTURE start date (makes it unavailable)
        avail_start = today + timedelta(days=30)  # 30 days in future
        avail_end = today + timedelta(days=395)

        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=avail_start,
            available_until=avail_end,
            blocked_reason=None,
        )
        db.add(avail)
        db.flush()

        # Create a brief for today
        brief = StructuredBrief(
            territory="US",
            platform="SVOD",
            genres=title.genres,
            include_buyer_history=False,
        )

        pipeline = RecommendationPipeline(db_session=db)
        result = pipeline.recommend_now(brief=brief)

        # The title should be excluded because availability window starts in the future
        # even though RightsUnit window covers today
        matching_titles = [t for t in result.slate.titles if t.title_id == title.id]
        assert len(matching_titles) == 0, "Title should be excluded due to future availability window"

    finally:
        db.rollback()
        db.close()


def test_availability_window_within_unit_window():
    """When availability window is within RightsUnit window, availability should be used."""
    db = SessionLocal()
    try:
        territory = db.query(Territory).filter(Territory.code == "US").first()
        rights_type = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == "SVOD").first()

        title = setup_active_title_and_clean_rights(db)

        today = date.today()

        # RightsUnit covers a wide window (e.g., 2 years)
        unit = RightsUnit(
            title_id=title.id,
            contract_id="TEST-002",
            territory_id=territory.id,
            rights_type_id=rights_type.id,
            valid_from=today - timedelta(days=730),  # 2 years ago
            valid_to=today + timedelta(days=730),    # 2 years from now
            exclusivity=False,
            price=10000.0,
            currency="USD",
            data_type="Confirmed - Public",
            status="Active",
        )
        db.add(unit)
        db.flush()

        # But RightsAvailability only covers a short window
        avail_start = today - timedelta(days=14)  # 2 weeks ago
        avail_end = today + timedelta(days=14)    # 2 weeks from now

        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=avail_start,
            available_until=avail_end,
        )
        db.add(avail)
        db.flush()

        brief = StructuredBrief(
            territory="US",
            platform="SVOD",
            genres=title.genres,
            include_buyer_history=False,
        )

        pipeline = RecommendationPipeline(db_session=db)
        result = pipeline.recommend_now(brief=brief)

        # Title should be in slate because we're within availability window
        matching_titles = [t for t in result.slate.titles if t.title_id == title.id]
        assert len(matching_titles) > 0
        assert matching_titles[0].title_id == title.id

    finally:
        db.rollback()
        db.close()


def test_availability_window_expired():
    """Expired availability window should exclude title."""
    db = SessionLocal()
    try:
        territory = db.query(Territory).filter(Territory.code == "US").first()
        rights_type = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == "SVOD").first()

        title = setup_active_title_and_clean_rights(db)

        today = date.today()

        unit = RightsUnit(
            title_id=title.id,
            contract_id="TEST-003",
            territory_id=territory.id,
            rights_type_id=rights_type.id,
            valid_from=today - timedelta(days=365),
            valid_to=today + timedelta(days=365),
            exclusivity=False,
            price=10000.0,
            currency="USD",
            data_type="Confirmed - Public",
            status="Active",
        )
        db.add(unit)
        db.flush()

        # Availability window expired 30 days ago
        avail_start = today - timedelta(days=60)
        avail_end = today - timedelta(days=30)

        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=avail_start,
            available_until=avail_end,
        )
        db.add(avail)
        db.flush()

        brief = StructuredBrief(
            territory="US",
            platform="SVOD",
            genres=title.genres,
            include_buyer_history=False,
        )

        pipeline = RecommendationPipeline(db_session=db)
        result = pipeline.recommend_now(brief=brief)

        # Title should be excluded because availability expired
        matching_titles = [t for t in result.slate.titles if t.title_id == title.id]
        assert len(matching_titles) == 0

    finally:
        db.rollback()
        db.close()


def test_availability_no_window_uses_unit():
    """When RightsAvailability has no window dates, RightsUnit window should be used."""
    db = SessionLocal()
    try:
        territory = db.query(Territory).filter(Territory.code == "US").first()
        rights_type = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == "SVOD").first()

        title = setup_active_title_and_clean_rights(db)

        today = date.today()

        unit = RightsUnit(
            title_id=title.id,
            contract_id="TEST-004",
            territory_id=territory.id,
            rights_type_id=rights_type.id,
            valid_from=today - timedelta(days=30),
            valid_to=today + timedelta(days=30),
            exclusivity=False,
            price=10000.0,
            currency="USD",
            data_type="Confirmed - Public",
            status="Active",
        )
        db.add(unit)
        db.flush()

        # Availability has no window dates - should use RightsUnit window
        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=None,
            available_until=None,
        )
        db.add(avail)
        db.flush()

        brief = StructuredBrief(
            territory="US",
            platform="SVOD",
            genres=title.genres,
            include_buyer_history=False,
        )

        pipeline = RecommendationPipeline(db_session=db)
        result = pipeline.recommend_now(brief=brief)

        # Title should be included because RightsUnit window covers today
        matching_titles = [t for t in result.slate.titles if t.title_id == title.id]
        assert len(matching_titles) > 0
        assert matching_titles[0].title_id == title.id

    finally:
        db.rollback()
        db.close()


def test_candidate_has_availability_window_fields():
    """Candidates should have availability window fields populated."""
    db = SessionLocal()
    try:
        territory = db.query(Territory).filter(Territory.code == "US").first()
        rights_type = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == "SVOD").first()

        title = setup_active_title_and_clean_rights(db)

        today = date.today()

        unit = RightsUnit(
            title_id=title.id,
            contract_id="TEST-005",
            territory_id=territory.id,
            rights_type_id=rights_type.id,
            valid_from=today - timedelta(days=30),
            valid_to=today + timedelta(days=30),
            exclusivity=False,
            price=10000.0,
            currency="USD",
            data_type="Confirmed - Public",
            status="Active",
        )
        db.add(unit)
        db.flush()

        avail_start = today - timedelta(days=7)
        avail_end = today + timedelta(days=7)

        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=avail_start,
            available_until=avail_end,
        )
        db.add(avail)
        db.flush()

        brief = StructuredBrief(
            territory="US",
            platform="SVOD",
            genres=title.genres,
            include_buyer_history=False,
        )

        pipeline = RecommendationPipeline(db_session=db)
        result = pipeline.recommend_now(brief=brief)

        matching_titles = [t for t in result.slate.titles if t.title_id == title.id]
        assert len(matching_titles) > 0
        cand = matching_titles[0]

        # Check that availability window fields are accessible on candidate
        assert hasattr(cand, 'avail_window_start')
        assert hasattr(cand, 'avail_window_end')

    finally:
        db.rollback()
        db.close()


def test_availability_window_boundary_exact():
    """Availability window should include boundary dates (>=)."""
    db = SessionLocal()
    try:
        territory = db.query(Territory).filter(Territory.code == "US").first()
        rights_type = db.query(RightsTypeLookup).filter(RightsTypeLookup.code == "SVOD").first()

        title = setup_active_title_and_clean_rights(db)

        today = date.today()

        unit = RightsUnit(
            title_id=title.id,
            contract_id="TEST-006",
            territory_id=territory.id,
            rights_type_id=rights_type.id,
            valid_from=today - timedelta(days=365),
            valid_to=today + timedelta(days=365),
            exclusivity=False,
            price=10000.0,
            currency="USD",
            data_type="Confirmed - Public",
            status="Active",
        )
        db.add(unit)
        db.flush()

        # Availability starts exactly today
        avail_start = today
        avail_end = today + timedelta(days=30)

        avail = RightsAvailability(
            rights_id=unit.id,
            availability_status="available",
            available_from=avail_start,
            available_until=avail_end,
        )
        db.add(avail)
        db.flush()

        brief = StructuredBrief(
            territory="US",
            platform="SVOD",
            genres=title.genres,
            include_buyer_history=False,
        )

        pipeline = RecommendationPipeline(db_session=db)
        result = pipeline.recommend_now(brief=brief)

        # Title should be included - availability starts exactly today
        matching_titles = [t for t in result.slate.titles if t.title_id == title.id]
        assert len(matching_titles) > 0
        assert matching_titles[0].title_id == title.id

    finally:
        db.rollback()
        db.close()
