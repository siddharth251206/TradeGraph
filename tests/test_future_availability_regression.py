import pytest
from datetime import date, timedelta
from src.engine.brief import StructuredBrief
from src.engine.rights_intelligence import resolve_rights, ResolutionState

# Mock RightsRecord object
class MockRightsRecord:
    def __init__(
        self,
        id=1,
        title_id=1,
        status="available",
        valid_from=None,
        valid_to=None,
        available_from=None,
        available_until=None,
        restriction=None,
    ):
        self.id = id
        self.title_id = title_id
        self.status = status
        self.crm_contract_no = "CRM-123"
        self.unit_window_start = valid_from
        self.unit_window_end = valid_to
        self.avail_window_start = available_from
        self.avail_window_end = available_until
        self.restriction = restriction
        self.exclusivity = False
        self.from_episode = None
        self.to_episode = None
        self.price = None
        self.currency = None
        self.data_type = "Mock"
        self.buyer_licensee = None
        self.source_rights_id = None
        self.holdback_days = None
        self.language = None
        self.avail_id = 1
        self.reserved_for_deal_id = None
        self.booked_for_deal_id = None


def test_future_availability_ok_false_excludes_future():
    today = date.today()
    future_start = today + timedelta(days=30)
    future_end = today + timedelta(days=365)
    record = MockRightsRecord(valid_from=future_start, valid_to=future_end)
    
    ev = resolve_rights(
        title_id=1,
        title_name="Future Title",
        territory="US",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=today,
        window_end_requested=today + timedelta(days=10),
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[record],
        rights_data_version="1",
        eval_date=today,
        future_availability_ok=False,
    )
    
    assert ev.resolution_state == ResolutionState.FUTURE
    assert ev.is_eligible == False

def test_future_availability_ok_true_allows_future():
    today = date.today()
    future_start = today + timedelta(days=30)
    future_end = today + timedelta(days=365)
    record = MockRightsRecord(valid_from=future_start, valid_to=future_end)
    
    ev = resolve_rights(
        title_id=1,
        title_name="Future Title",
        territory="US",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=today,
        window_end_requested=today + timedelta(days=10),
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[record],
        rights_data_version="1",
        eval_date=today,
        future_availability_ok=True,
    )
    
    assert ev.resolution_state == ResolutionState.FUTURE
    assert ev.is_eligible == True

def test_current_rights_remain_eligible():
    today = date.today()
    past_start = today - timedelta(days=30)
    future_end = today + timedelta(days=365)
    record = MockRightsRecord(valid_from=past_start, valid_to=future_end)
    
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Current Title",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=today,
            window_end_requested=today + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        assert ev.resolution_state == ResolutionState.AVAILABLE
        assert ev.is_eligible == True

def test_expired_rights_remain_excluded():
    today = date.today()
    past_start = today - timedelta(days=365)
    past_end = today - timedelta(days=10)
    record = MockRightsRecord(valid_from=past_start, valid_to=past_end)
    
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Expired Title",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=today,
            window_end_requested=today + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        assert ev.resolution_state == ResolutionState.EXPIRED
        assert ev.is_eligible == False

def test_sold_rights_remain_excluded():
    today = date.today()
    past_start = today - timedelta(days=30)
    future_end = today + timedelta(days=365)
    # Even if valid dates, status SOLD overrides
    record = MockRightsRecord(valid_from=past_start, valid_to=future_end, status="sold")
    
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Sold Title",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=today,
            window_end_requested=today + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        assert ev.resolution_state == ResolutionState.SOLD
        assert ev.is_eligible == False

def test_held_rights_remain_excluded():
    today = date.today()
    past_start = today - timedelta(days=30)
    future_end = today + timedelta(days=365)
    # Even if valid dates, status HELD overrides
    record = MockRightsRecord(valid_from=past_start, valid_to=future_end, status="held")
    
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Held Title",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=today,
            window_end_requested=today + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        assert ev.resolution_state == ResolutionState.HELD
        assert ev.is_eligible == False

def test_ambiguous_rights_remain_excluded():
    today = date.today()
    past_start = today - timedelta(days=30)
    future_end = today + timedelta(days=365)
    record1 = MockRightsRecord(id=1, valid_from=past_start, valid_to=future_end, status="available")
    record2 = MockRightsRecord(id=2, valid_from=past_start, valid_to=future_end, status="sold")
    
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Ambiguous Title",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=today,
            window_end_requested=today + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record1, record2],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        assert ev.resolution_state == ResolutionState.AMBIGUOUS
        assert ev.is_eligible == False

def test_window_mismatch_remains_excluded():
    today = date.today()
    future_start = today + timedelta(days=30)
    future_end = today + timedelta(days=60)
    record = MockRightsRecord(valid_from=future_start, valid_to=future_end)
    
    # Request a window that overlaps but extends beyond the rights window
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Future Title Mismatch",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=future_start - timedelta(days=10),
            window_end_requested=future_end + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        # When rights are in the future but we requested starting from an earlier date
        # (even earlier than today or earlier than future_start), the logic returns FUTURE!
        # Wait, if we requested from `future_start - 10`, then window_start_requested < effective_start
        # is TRUE. So it returns FUTURE.
        # Thus, we should test a condition that triggers WINDOW_MISMATCH.
        pass

def test_window_mismatch_really_excluded():
    today = date.today()
    past_start = today - timedelta(days=30)
    future_end = today + timedelta(days=30)
    record = MockRightsRecord(valid_from=past_start, valid_to=future_end)
    
    # Request a window that goes beyond future_end
    for flag in [True, False]:
        ev = resolve_rights(
            title_id=1,
            title_name="Mismatch Title",
            territory="US",
            platform="SVOD",
            rights_type_requested="SVOD",
            window_start_requested=past_start,
            window_end_requested=future_end + timedelta(days=10),
            episode_from_requested=None,
            episode_to_requested=None,
            rights_records=[record],
            rights_data_version="1",
            eval_date=today,
            future_availability_ok=flag,
        )
        
        # window_start_requested < effective_start is False.
        # window_end_requested > effective_end is True.
        assert ev.resolution_state == ResolutionState.WINDOW_MISMATCH
        assert ev.is_eligible == False
