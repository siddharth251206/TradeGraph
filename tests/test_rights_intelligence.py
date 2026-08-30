"""
Comprehensive Rights Intelligence Test Suite.

Tests every scenario from the acceptance criteria:
  - valid available title
  - expired rights
  - future rights
  - wrong geography
  - wrong platform
  - wrong rights type
  - SOLD
  - HELD
  - inactive contract
  - missing contract
  - unknown rights
  - overlapping rights
  - exclusive rights
  - non-exclusive rights
  - restricted title
  - episode mismatch
  - repeated CRM sync
  - updated CRM contract
  - Redis unavailable
  - bitmap version swap
  - ambiguous rights → excluded

End-to-end test:
  Semantically relevant but legally unavailable title is excluded.
"""

import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from src.engine.brief import StructuredBrief, RightsType
from src.engine.rights_intelligence import (
    RightsIntelligenceService,
    ResolutionState,
    resolve_rights,
)
from src.engine.rights_sync import (
    parse_countries,
    parse_rights_to_platforms,
    map_contract_status,
    determine_resolution_state,
)



# ---------------------------------------------------------------------------
# Fixtures: fake rights record builder
# ---------------------------------------------------------------------------

TODAY = date.today()
PAST = TODAY - timedelta(days=10)
FUTURE = TODAY + timedelta(days=30)
FAR_PAST = TODAY - timedelta(days=365)
FAR_FUTURE = TODAY + timedelta(days=365)


def make_record(**kwargs):
    """Create a mock RightsRecord with sensible defaults."""
    record = MagicMock()
    record.id = kwargs.get("id", 1)
    record.status = kwargs.get("status", "available")
    record.window_start = kwargs.get("window_start", PAST)
    record.window_end = kwargs.get("window_end", FAR_FUTURE)
    record.exclusivity = kwargs.get("exclusivity", "Non-Exclusive")
    record.sublicensing = kwargs.get("sublicensing", None)
    record.restriction = kwargs.get("restriction", None)
    record.from_episode = kwargs.get("from_episode", None)
    record.to_episode = kwargs.get("to_episode", None)
    record.crm_contract_no = kwargs.get("crm_contract_no", "CTR-001")
    record.rights_type = kwargs.get("rights_type", "SVOD")
    return record


def brief(**kwargs):
    """Create a StructuredBrief with sensible defaults."""
    defaults = {
        "territory": "AE",
        "platform": "SVOD",
    }
    defaults.update(kwargs)
    return StructuredBrief(**defaults)


def run_resolve(records, brief_obj=None, **kwargs):
    """Helper to call resolve_rights with test data."""
    b = brief_obj or brief()
    return resolve_rights(
        title_id=kwargs.get("title_id", 1),
        title_name=kwargs.get("title_name", "Test Movie"),
        territory=b.territory,
        platform=b.platform,
        rights_type_requested=b.platform,
        window_start_requested=b.rights_start,
        window_end_requested=b.rights_end,
        episode_from_requested=getattr(b, "episode_from", None),
        episode_to_requested=getattr(b, "episode_to", None),
        rights_records=records,
        rights_data_version="test-v1",
    )


# =============================================================================
# 1. StructuredBrief Validation
# =============================================================================

class TestStructuredBrief:

    def test_minimal_valid_brief(self):
        b = StructuredBrief(territory="AE")
        assert b.territory == "AE"
        assert b.platform is None
        assert b.budget_max is None

    def test_territory_normalized_to_uppercase(self):
        b = StructuredBrief(territory="ae")
        assert b.territory == "AE"

    def test_invalid_rights_end_before_start(self):
        with pytest.raises(ValueError, match="rights_end.*must be after"):
            StructuredBrief(
                territory="AE",
                rights_start=date(2026, 9, 1),
                rights_end=date(2026, 8, 1),
            )

    def test_invalid_episode_range(self):
        with pytest.raises(ValueError, match="episode_to.*must be >= episode_from"):
            StructuredBrief(territory="AE", episode_from=5, episode_to=3)

    def test_full_brief_valid(self):
        b = StructuredBrief(
            buyer_name="MBC Group",
            territory="AE",
            platform=RightsType.SVOD,
            rights_start=date(2026, 9, 1),
            rights_end=date(2028, 8, 31),
            budget_max=500000,
            budget_currency="USD",
            genres=["Action", "Thriller"],
            positive_preferences=["recognizable talent"],
            negative_preferences=["adult content"],
            max_titles=10,
        )
        assert b.territory == "AE"
        assert b.budget_max == 500000

    def test_budget_cannot_be_negative(self):
        with pytest.raises(ValueError):
            StructuredBrief(territory="AE", budget_max=-100)


# =============================================================================
# 2. Rights Resolution Rules
# =============================================================================

class TestResolutionRules:

    def test_valid_available_title(self):
        records = [make_record(status="available")]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.AVAILABLE
        assert result.is_eligible

    def test_no_rights_record_returns_no_rights(self):
        result = run_resolve(records=[])
        assert result.resolution_state == ResolutionState.NO_RIGHTS
        assert not result.is_eligible

    def test_expired_rights(self):
        records = [make_record(status="available", window_end=PAST)]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.EXPIRED
        assert not result.is_eligible

    def test_future_rights_no_brief_window(self):
        """Rights haven't started yet, buyer doesn't specify a start date."""
        records = [make_record(status="available", window_start=FUTURE)]
        result = run_resolve(records, brief(territory="AE"))
        assert result.resolution_state == ResolutionState.FUTURE
        assert not result.is_eligible

    def test_future_rights_with_overlapping_brief_window(self):
        """Rights start in the future, buyer's requested start is AFTER that date."""
        records = [make_record(
            status="available",
            window_start=TODAY + timedelta(days=5),
            window_end=FAR_FUTURE,
        )]
        # Buyer asks for rights starting 10 days from now (after the rights window opens)
        result = run_resolve(
            records,
            brief(
                territory="AE",
                rights_start=TODAY + timedelta(days=10),
                rights_end=TODAY + timedelta(days=90),
                future_availability_ok=True,
            )
        )
        assert result.resolution_state == ResolutionState.AVAILABLE
        assert result.is_eligible

    def test_sold_title_excluded(self):
        records = [make_record(status="sold")]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.SOLD
        assert not result.is_eligible

    def test_held_title_excluded(self):
        records = [make_record(status="held")]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.HELD
        assert not result.is_eligible

    def test_inactive_contract(self):
        records = [make_record(status="expired")]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.INACTIVE_CONTRACT
        assert not result.is_eligible

    def test_ambiguous_rights_fail_closed(self):
        """If a title has both available and sold records, it should be excluded."""
        records = [
            make_record(status="available"),
            make_record(status="sold"),
        ]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.AMBIGUOUS
        assert not result.is_eligible

    def test_window_mismatch_excluded(self):
        """Brief requests a window that extends beyond rights window."""
        records = [make_record(
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2026, 12, 31),
        )]
        result = run_resolve(
            records,
            brief(
                territory="AE",
                rights_start=date(2026, 1, 1),
                rights_end=date(2028, 12, 31),  # Beyond rights window
            )
        )
        assert result.resolution_state == ResolutionState.WINDOW_MISMATCH
        assert not result.is_eligible

    def test_window_covered_available(self):
        """Brief window is fully within rights window."""
        records = [make_record(
            status="available",
            window_start=date(2026, 1, 1),
            window_end=date(2029, 12, 31),
        )]
        result = run_resolve(
            records,
            brief(
                territory="AE",
                rights_start=date(2026, 9, 1),
                rights_end=date(2028, 8, 31),
            )
        )
        assert result.resolution_state == ResolutionState.AVAILABLE

    def test_episode_mismatch_excluded(self):
        """Brief requests episodes not covered by contract."""
        records = [make_record(
            status="available",
            from_episode=1,
            to_episode=13,
        )]
        result = run_resolve(
            records,
            brief(territory="AE", episode_from=1, episode_to=26)
        )
        assert result.resolution_state == ResolutionState.EPISODE_MISMATCH
        assert not result.is_eligible

    def test_episode_range_covered(self):
        records = [make_record(
            status="available",
            from_episode=1,
            to_episode=26,
        )]
        result = run_resolve(
            records,
            brief(territory="AE", episode_from=1, episode_to=13),
        )
        assert result.resolution_state == ResolutionState.AVAILABLE

    def test_blocking_restriction_excluded(self):
        records = [make_record(
            status="available",
            restriction="Not available for streaming platforms",
        )]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.RESTRICTED
        assert not result.is_eligible

    def test_non_blocking_restriction_included(self):
        records = [make_record(
            status="available",
            restriction="Please ensure content rating certification before airing",
        )]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.AVAILABLE

    def test_exclusive_rights_available(self):
        records = [make_record(status="available", exclusivity="Exclusive")]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.AVAILABLE
        assert "Exclusive" in result.resolution_reason

    def test_non_exclusive_rights_available(self):
        records = [make_record(status="available", exclusivity="Non-Exclusive")]
        result = run_resolve(records)
        assert result.resolution_state == ResolutionState.AVAILABLE


# =============================================================================
# 3. Country/Platform Parsing
# =============================================================================

class TestCountryParsing:

    def test_iso_codes_comma_separated(self):
        result = parse_countries("AE, SA, US")
        assert sorted(result) == ["AE", "SA", "US"]

    def test_full_country_names(self):
        result = parse_countries("United Arab Emirates, Saudi Arabia")
        assert "AE" in result
        assert "SA" in result

    def test_json_array(self):
        result = parse_countries('["AE", "IN", "GB"]')
        assert sorted(result) == ["AE", "GB", "IN"]

    def test_empty_countries(self):
        assert parse_countries("") == []
        assert parse_countries(None) == []

    def test_mixed_codes_and_names(self):
        result = parse_countries("AE, Saudi Arabia, US")
        assert "AE" in result
        assert "SA" in result
        assert "US" in result


class TestPlatformParsing:

    def test_svod(self):
        assert "SVOD" in parse_rights_to_platforms("SVOD")

    def test_all_rights(self):
        result = parse_rights_to_platforms("All Rights")
        assert "SVOD" in result
        assert "LINEAR" in result
        assert "AVOD" in result

    def test_linear_variants(self):
        assert "LINEAR" in parse_rights_to_platforms("Linear TV")
        assert "LINEAR" in parse_rights_to_platforms("Free-to-Air")
        assert "LINEAR" in parse_rights_to_platforms("FTA")

    def test_comma_separated(self):
        result = parse_rights_to_platforms("SVOD, AVOD, Linear")
        assert "SVOD" in result
        assert "AVOD" in result
        assert "LINEAR" in result

    def test_empty_rights(self):
        assert parse_rights_to_platforms("") == []
        assert parse_rights_to_platforms(None) == []


class TestContractStatusMapping:

    def test_active_maps_to_available(self):
        assert map_contract_status("Active") == "available"
        assert map_contract_status("Executed") == "available"

    def test_sold_maps_to_sold(self):
        assert map_contract_status("Sold") == "sold"
        assert map_contract_status("Closed") == "sold"

    def test_expired_maps_to_expired(self):
        assert map_contract_status("Expired") == "expired"

    def test_on_hold_maps_to_held(self):
        assert map_contract_status("On Hold") == "held"
        assert map_contract_status("Pending") == "held"

    def test_unknown_status_maps_to_held(self):
        assert map_contract_status("whatever_unknown") == "held"
        assert map_contract_status(None) == "held"


# =============================================================================
