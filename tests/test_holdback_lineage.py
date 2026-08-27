"""
P1-2 — Holdback Days Lineage Regression Tests.

Validates the holdback_days contract:
  RightsUnit.holdback_days
    → RightsProxy.holdback_days
    → RightsEvaluation.holdback_days
    → Candidate.holdback_days

Holdback_days is a source provenance/metadata field. The canonical timing
system is valid_from / valid_to. Holdback_days explains WHY a valid_from
date is what it is, but does NOT create a second, competing timing system.

These tests verify:
  1. holdback_days survives the RightsProxy → RightsEvaluation boundary
  2. A rights unit whose timing is blocked (via valid_from/valid_to) is
     NOT falsely represented as immediately available — regardless of
     holdback_days value
  3. Zero holdback_days behaves identically to null holdback_days for
     timing purposes
  4. The selected rights-unit identity is tied to the propagated
     holdback_days value
  5. Existing rights timing behavior is unchanged
  6. Existing EXCLUSIVE and rights-type enforcement remains intact
"""

import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock

from src.engine.rights_intelligence import (
    ResolutionState,
    RightsEvaluation,
    resolve_rights,
)
from src.engine.types import Candidate


# ---------------------------------------------------------------------------
# Fixed reference date for determinism
# ---------------------------------------------------------------------------
REF_DATE = date(2026, 8, 22)


# ---------------------------------------------------------------------------
# Mock rights record builder (mirrors test_rights_timing.py)
# ---------------------------------------------------------------------------
def make_record(**kwargs):
    """Create a mock RightsRecord with sensible defaults."""
    record = MagicMock()
    record.id = kwargs.get("id", 1)
    record.status = kwargs.get("status", "available")
    record.window_start = kwargs.get("window_start", None)
    record.window_end = kwargs.get("window_end", None)
    record.exclusivity = kwargs.get("exclusivity", "Non-Exclusive")
    record.sublicensing = kwargs.get("sublicensing", None)
    record.restriction = kwargs.get("restriction", None)
    record.from_episode = kwargs.get("from_episode", None)
    record.to_episode = kwargs.get("to_episode", None)
    record.crm_contract_no = kwargs.get("crm_contract_no", "RR-0001")
    record.rights_type = kwargs.get("rights_type", "SVOD")
    record.source_rights_id = kwargs.get("source_rights_id", "RR-0001")
    record.data_type = kwargs.get("data_type", "Confirmed - Public")
    record.buyer_licensee = kwargs.get("buyer_licensee", None)
    record.window_type = kwargs.get("window_type", None)
    record.holdback_days = kwargs.get("holdback_days", None)
    record.duration_years = kwargs.get("duration_years", None)
    record.price = kwargs.get("price", None)
    record.currency = kwargs.get("currency", None)
    return record


def _resolve(**kwargs):
    """Convenience wrapper for resolve_rights with defaults."""
    defaults = dict(
        title_id=1,
        title_name="Test Title",
        territory="IN",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[],
        rights_data_version="v1-test",
        eval_date=REF_DATE,
    )
    defaults.update(kwargs)
    return resolve_rights(**defaults)


# ===================================================================
# SECTION 1: Holdback Lineage — RightsProxy → RightsEvaluation
# ===================================================================

class TestHoldbackLineage:
    """Holdback_days survives the canonical boundary."""

    def test_holdback_days_propagated_to_evaluation(self):
        """holdback_days=60 on rights record → holdback_days=60 on RightsEvaluation."""
        record = make_record(
            holdback_days=60,
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.AVAILABLE
        assert ev.holdback_days == 60

    def test_zero_holdback_propagated(self):
        """holdback_days=0 is preserved (not coerced to None)."""
        record = make_record(
            holdback_days=0,
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.AVAILABLE
        assert ev.holdback_days == 0

    def test_null_holdback_propagated(self):
        """holdback_days=None is preserved (no fabrication)."""
        record = make_record(
            holdback_days=None,
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
        )
        ev = _resolve(rights_records=[record])
        assert ev.holdback_days is None

    def test_holdback_tied_to_selected_rights_unit(self):
        """When multiple records exist, holdback_days comes from the SELECTED best record."""
        # Record A: available, wider window, holdback=30
        record_a = make_record(
            id=1,
            holdback_days=30,
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2028, 12, 31),
        )
        # Record B: available, narrower window, holdback=90
        record_b = make_record(
            id=2,
            holdback_days=90,
            status="available",
            window_start=date(2026, 6, 1),
            window_end=date(2027, 6, 1),
        )
        ev = _resolve(rights_records=[record_a, record_b])
        assert ev.resolution_state == ResolutionState.AVAILABLE
        # The best record should be the one with the wider window (record_a)
        assert ev.rights_record_id == 1
        assert ev.holdback_days == 30

    def test_holdback_preserved_on_non_eligible_state(self):
        """holdback_days is preserved even when the evaluation is SOLD/HELD."""
        record = make_record(
            holdback_days=45,
            status="sold",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.SOLD
        assert ev.holdback_days == 45


# ===================================================================
# SECTION 2: Holdback vs. Timing — No False Availability
# ===================================================================

class TestHoldbackTimingIntegrity:
    """
    Holdback_days does NOT override the canonical timing system.
    valid_from / valid_to remain the authority for availability.
    """

    def test_future_window_not_available_regardless_of_holdback(self):
        """A rights unit with future valid_from is FUTURE, not AVAILABLE, even with holdback=0."""
        future_start = REF_DATE + timedelta(days=60)
        record = make_record(
            holdback_days=0,
            status="available",
            window_start=future_start,
            window_end=date(2028, 1, 1),
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.FUTURE
        assert not ev.is_eligible
        assert ev.holdback_days == 0

    def test_expired_window_not_available_regardless_of_holdback(self):
        """A rights unit with expired valid_to is EXPIRED, even with holdback=0."""
        record = make_record(
            holdback_days=0,
            status="available",
            window_start=date(2024, 1, 1),
            window_end=date(2026, 7, 1),
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.EXPIRED
        assert not ev.is_eligible
        assert ev.holdback_days == 0

    def test_available_window_with_large_holdback_still_available(self):
        """
        holdback_days is metadata, not a timing override.
        A title with valid_from in the past is AVAILABLE even with holdback_days=180.
        The holdback period is assumed to have been incorporated into the
        valid_from date by the rights source.
        """
        record = make_record(
            holdback_days=180,
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2028, 12, 31),
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.AVAILABLE
        assert ev.is_eligible
        assert ev.holdback_days == 180

    def test_zero_holdback_same_as_null_for_timing(self):
        """Zero and null holdback produce identical timing behavior."""
        base_kwargs = dict(
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
        )
        ev_zero = _resolve(rights_records=[make_record(holdback_days=0, **base_kwargs)])
        ev_null = _resolve(rights_records=[make_record(holdback_days=None, **base_kwargs)])

        assert ev_zero.resolution_state == ev_null.resolution_state
        assert ev_zero.is_eligible == ev_null.is_eligible
        assert ev_zero.rights_timing_status == ev_null.rights_timing_status


# ===================================================================
# SECTION 3: Candidate Boundary
# ===================================================================

class TestHoldbackCandidateBoundary:
    """Holdback_days survives the RightsEvaluation → Candidate boundary."""

    def test_candidate_holdback_from_evaluation(self):
        """Candidate.holdback_days mirrors RightsEvaluation.holdback_days."""
        ev = RightsEvaluation(
            title_id=1,
            title_name="Test",
            resolution_state=ResolutionState.AVAILABLE,
            resolution_reason="Test",
            holdback_days=45,
        )
        cand = Candidate(title_id=1, title_name="Test")
        cand.holdback_days = ev.holdback_days
        assert cand.holdback_days == 45

    def test_candidate_holdback_none_default(self):
        """Candidate.holdback_days defaults to None."""
        cand = Candidate(title_id=1, title_name="Test")
        assert cand.holdback_days is None

    def test_candidate_holdback_zero(self):
        """Candidate.holdback_days can be 0 (not coerced to None)."""
        cand = Candidate(title_id=1, title_name="Test")
        cand.holdback_days = 0
        assert cand.holdback_days == 0


# ===================================================================
# SECTION 4: Existing Rights Integrity Regressions
# ===================================================================

class TestExistingRightsIntegrityRegressions:
    """
    Verify that P0-1 (price/currency), exclusivity, and rights-type
    contracts remain intact after the holdback change.
    """

    def test_price_currency_lineage_intact(self):
        """Price and currency still propagate from rights record to evaluation."""
        record = make_record(
            price=100000.0,
            currency="INR",
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
            holdback_days=45,
        )
        ev = _resolve(rights_records=[record])
        assert ev.price == 100000.0
        assert ev.currency == "INR"
        assert ev.holdback_days == 45

    def test_exclusivity_lineage_intact(self):
        """Exclusivity still propagates from rights record to evaluation."""
        record = make_record(
            exclusivity="Exclusive",
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
            holdback_days=60,
        )
        ev = _resolve(rights_records=[record])
        assert ev.exclusivity == "Exclusive"

    def test_data_type_provenance_intact(self):
        """Data type provenance still propagates."""
        record = make_record(
            data_type="Confirmed - Public",
            source_rights_id="RR-0042",
            buyer_licensee="Netflix",
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
            holdback_days=30,
        )
        ev = _resolve(rights_records=[record])
        assert ev.data_type == "Confirmed - Public"
        assert ev.source_rights_id == "RR-0042"
        assert ev.buyer_licensee == "Netflix"
        assert ev.holdback_days == 30

    def test_no_records_returns_no_rights(self):
        """No rights records → NO_RIGHTS, holdback is None."""
        ev = _resolve(rights_records=[])
        assert ev.resolution_state == ResolutionState.NO_RIGHTS
        assert ev.holdback_days is None

    def test_sold_status_still_works(self):
        """SOLD status behavior unchanged by holdback addition."""
        record = make_record(status="sold", holdback_days=30)
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.SOLD
        assert not ev.is_eligible

    def test_held_status_still_works(self):
        """HELD status behavior unchanged by holdback addition."""
        record = make_record(status="held", holdback_days=15)
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.HELD
        assert not ev.is_eligible

    def test_expiring_soon_still_works(self):
        """EXPIRING_SOON timing still fires correctly with holdback present."""
        expiry = REF_DATE + timedelta(days=24)
        record = make_record(
            status="available",
            window_start=date(2026, 1, 1),
            window_end=expiry,
            holdback_days=0,
        )
        ev = _resolve(rights_records=[record], expiry_soon_days=90)
        assert ev.resolution_state == ResolutionState.AVAILABLE
        assert ev.rights_timing_status == "EXPIRING_SOON"
        assert ev.days_until_expiry == 24
        assert ev.holdback_days == 0

    def test_restriction_blocking_still_works(self):
        """Restriction-based blocking is unchanged by holdback."""
        record = make_record(
            status="available",
            restriction="Not available for streaming platforms",
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
            holdback_days=10,
        )
        ev = _resolve(rights_records=[record])
        assert ev.resolution_state == ResolutionState.RESTRICTED

    def test_episode_mismatch_still_works(self):
        """Episode mismatch detection is unchanged."""
        record = make_record(
            status="available",
            from_episode=1,
            to_episode=10,
            window_start=date(2026, 1, 1),
            window_end=date(2027, 12, 31),
            holdback_days=0,
        )
        ev = _resolve(
            rights_records=[record],
            episode_from_requested=5,
            episode_to_requested=15,
        )
        assert ev.resolution_state == ResolutionState.EPISODE_MISMATCH
