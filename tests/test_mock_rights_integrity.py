from datetime import date
import pytest
from sqlalchemy import orm

from src.db.models import Title, RightsRecord
from src.engine.rights_intelligence import resolve_rights
from src.engine.explainer import generate_explanations
from src.engine.types import Candidate
from src.engine.demand_features import DemandFeatureRow
from src.engine.content_profile import ContentProfile
from src.engine.brief import StructuredBrief

def test_mock_rights_identifiable_and_overridden_by_real():
    # Setup mock records
    mock_record = RightsRecord(
        id=1,
        title_id=100,
        status="available",
        window_start=date(2025, 1, 1),
        window_end=date(2025, 12, 31),
        data_type="Mock/Development",
        crm_contract_no="MOCK-1"
    )
    
    real_record = RightsRecord(
        id=2,
        title_id=100,
        status="available",
        window_start=date(2025, 1, 1),
        window_end=date(2025, 12, 31),
        data_type="Confirmed - Public",
        crm_contract_no="REAL-1"
    )
    
    # When both exist, real should override mock
    result_both = resolve_rights(
        title_id=100,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested=None,
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[mock_record, real_record],
        rights_data_version="1.0"
    )
    assert result_both.rights_record_id == 2
    assert result_both.crm_contract_no == "REAL-1"
    assert result_both.data_type == "Confirmed - Public"
    
    # When only mock exists, mock should be selected
    result_mock = resolve_rights(
        title_id=100,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested=None,
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[mock_record],
        rights_data_version="1.0"
    )
    assert result_mock.rights_record_id == 1
    assert result_mock.crm_contract_no == "MOCK-1"
    assert result_mock.data_type == "Mock/Development"


def test_mock_rights_priority_preservation():
    # Setup mock record that is AVAILABLE
    mock_available = RightsRecord(
        id=1,
        title_id=100,
        status="available",
        window_start=date(2025, 1, 1),
        window_end=date(2025, 12, 31),
        data_type="Mock/Development",
        crm_contract_no="MOCK-AVAIL"
    )
    
    # Setup real record that is HELD (lower priority status)
    real_held = RightsRecord(
        id=2,
        title_id=100,
        status="held",
        window_start=date(2025, 1, 1),
        window_end=date(2025, 12, 31),
        data_type="Confirmed - Public",
        crm_contract_no="REAL-HELD"
    )
    
    # Even though real_held has better data_type, mock_available has better status ("available" > "held").
    # The primary rule (status) MUST win.
    result = resolve_rights(
        title_id=100,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested=None,
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[mock_available, real_held],
        rights_data_version="1.0"
    )
    assert result.rights_record_id == 1
    assert result.crm_contract_no == "MOCK-AVAIL"
    assert result.data_type == "Mock/Development"


def test_mock_rights_explanation():
    # Setup candidate with mock rights
    cand = Candidate(title_id=100, title_name="Spider-Man", semantic_match=0.9, demand_velocity=0.99)
    cand.rights_resolution_state = "AVAILABLE"
    cand.rights_data_type = "Mock/Development"
    cand.rights_timing_status = "AVAILABLE_NOW"
    
    prof = ContentProfile(title_id=100, title="Spider-Man", crm_title_name="Spider-Man", release_year=2024, genres=["Action"], semantic_match=0.9)
    demand = DemandFeatureRow(title_id=100, territory="US", composite_score=0.99, freshness_weight=1.0, adjusted_score=0.99, age_days=1, data_completeness=1.0, confidence=1.0, is_territory_specific=True)
    
    from src.engine.brief import RightsType, StructuredBrief
    brief = StructuredBrief(territory="US", platform=RightsType.SVOD)
    
    reasons = generate_explanations(cand, prof, demand, brief, None)
    
    # Check that mock rights are explicitly described as mock
    assert "[MOCK/DEVELOPMENT DATA] These rights are simulated and not commercially confirmed." in reasons
    # Check it still shows basic availability logic (Eligible title)
    assert any("Eligible title" in r or "Strong fit" in r for r in reasons)

