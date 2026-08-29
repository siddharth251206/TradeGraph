import pytest
from unittest.mock import MagicMock
from src.engine.rights_intelligence import RightsIntelligenceService, ResolutionState
from src.engine.brief import StructuredBrief, RightsType, ExclusivityType
from src.db.models import RightsUnit, RightsAvailability, Title, Territory, RightsTypeLookup

# We will mock the database session.
class MockSession:
    def __init__(self, records):
        self.records = records
        self.terr = Territory(id=1, code="AE")
        self.rtypes = {
            "SVOD": RightsTypeLookup(id=1, code="SVOD"),
            "AVOD": RightsTypeLookup(id=2, code="AVOD"),
            "FAST": RightsTypeLookup(id=3, code="FAST"),
            "LINEAR": RightsTypeLookup(id=4, code="LINEAR"),
        }
        self.titles = {
            1: Title(id=1, crm_title_name="Movie 1")
        }

    def query(self, *entities):
        mock_query = MagicMock()
        # Handle Territory
        if getattr(entities[0], 'class_', entities[0]) is Territory:
            def filter_terr(*args):
                mock_q2 = MagicMock()
                if args[0].right.value == "AE":
                    mock_q2.first.return_value = self.terr
                else:
                    mock_q2.first.return_value = None
                return mock_q2
            mock_query.filter.side_effect = filter_terr
            return mock_query
        
        # Handle RightsTypeLookup
        if getattr(entities[0], 'class_', entities[0]) is RightsTypeLookup:
            def filter_lookup(*args):
                code = args[0].right.value
                mock_q2 = MagicMock()
                mock_q2.first.return_value = self.rtypes.get(code)
                return mock_q2
            mock_query.filter.side_effect = filter_lookup
            return mock_query
            
        # Handle Title
        if getattr(entities[0], 'class_', entities[0]) is Title:
            mock_query.filter.return_value.all.return_value = list(self.titles.values())
            return mock_query
            
        # Handle RightsUnit, RightsAvailability
        if getattr(entities[0], 'class_', entities[0]) is RightsUnit:
            def all_func():
                results = []
                for r in self.records:
                    req_code = r.get("req_code")
                    is_all = (req_code == "ALL")
                    
                    if not is_all and r["rights_type_id"] != self.rtypes.get(req_code).id:
                        continue
                        
                    if r.get("territory_id") != 1:
                        continue
                        
                    unit = RightsUnit(
                        id=r["id"],
                        title_id=r["title_id"],
                        territory_id=r["territory_id"],
                        rights_type_id=r["rights_type_id"],
                        contract_id=r["contract_id"],
                        valid_from=r.get("valid_from"),
                        valid_to=r.get("valid_to"),
                        exclusivity=r.get("exclusivity"),
                    )
                    avail = RightsAvailability(
                        rights_id=unit.id,
                        availability_status=r.get("availability_status", "available")
                    )
                    results.append((unit, avail))
                return results
            
            mock_query.outerjoin.return_value.filter.return_value.all = all_func
            
            def filter_func(*args):
                mock_q2 = MagicMock()
                
                # Check for additional filters like exclusivity
                exclusivity_filter = False
                for arg in args:
                    if "exclusivity = true" in str(arg).lower():
                        exclusivity_filter = True
                
                def filtered_all():
                    results = all_func()
                    if exclusivity_filter:
                        results = [(u, a) for u, a in results if u.exclusivity is True]
                    return results
                
                mock_q2.all = filtered_all
                mock_q2.filter.side_effect = filter_func  # allow chaining
                return mock_q2
                
            mock_query.outerjoin.return_value.filter.side_effect = filter_func
            return mock_query

        return mock_query


def make_test_record(id, title_id, rt_code, req_code, territory_id=1, availability_status="available", exclusivity=None):
    return {
        "id": id,
        "title_id": title_id,
        "territory_id": territory_id,
        "rights_type_id": 1 if rt_code == "SVOD" else (2 if rt_code == "AVOD" else 3),
        "req_code": req_code,
        "contract_id": f"CTR-{id}",
        "availability_status": availability_status,
        "exclusivity": exclusivity,
    }


def test_svod_request_avod_record():
    records = [make_test_record(1, 1, "AVOD", "SVOD")]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.NO_RIGHTS


def test_svod_request_svod_record():
    records = [make_test_record(1, 1, "SVOD", "SVOD")]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_svod_request_two_records_one_compatible():
    records = [
        make_test_record(1, 1, "AVOD", "SVOD"),
        make_test_record(2, 1, "SVOD", "SVOD")
    ]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_svod_request_two_incompatible_records():
    records = [
        make_test_record(1, 1, "AVOD", "SVOD"),
        make_test_record(2, 1, "FAST", "SVOD")
    ]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.NO_RIGHTS


# --- ALL behavior tests ---

def test_all_request_svod_record():
    records = [make_test_record(1, 1, "SVOD", "ALL")]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.ALL)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_all_request_avod_record():
    records = [make_test_record(1, 1, "AVOD", "ALL")]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.ALL)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_all_request_fast_record():
    records = [make_test_record(1, 1, "FAST", "ALL")]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.ALL)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_all_request_multiple_rights_types():
    records = [
        make_test_record(1, 1, "SVOD", "ALL"),
        make_test_record(2, 1, "AVOD", "ALL")
    ]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.ALL)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_all_request_wrong_territory_rejected():
    records = [make_test_record(1, 1, "SVOD", "ALL", territory_id=999)]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.ALL)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.NO_RIGHTS


def test_all_request_otherwise_invalid_date_window_or_status():
    records = [make_test_record(1, 1, "SVOD", "ALL", availability_status="sold")]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.ALL)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.SOLD


# --- EXCLUSIVITY behavior tests ---

def test_exclusive_buyer_exclusive_rights_eligible():
    records = [make_test_record(1, 1, "SVOD", "SVOD", exclusivity=True)]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD, exclusivity=ExclusivityType.EXCLUSIVE)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_exclusive_buyer_non_exclusive_rights_rejected():
    records = [make_test_record(1, 1, "SVOD", "SVOD", exclusivity=False)]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD, exclusivity=ExclusivityType.EXCLUSIVE)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.NO_RIGHTS


def test_exclusive_buyer_null_exclusivity_rejected():
    records = [make_test_record(1, 1, "SVOD", "SVOD", exclusivity=None)]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD, exclusivity=ExclusivityType.EXCLUSIVE)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.NO_RIGHTS


def test_exclusive_buyer_multiple_rights_units_one_exclusive_eligible():
    records = [
        make_test_record(1, 1, "SVOD", "SVOD", exclusivity=False),
        make_test_record(2, 1, "SVOD", "SVOD", exclusivity=True)
    ]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD, exclusivity=ExclusivityType.EXCLUSIVE)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE


def test_exclusive_buyer_multiple_rights_units_non_exclusive_and_null_rejected():
    records = [
        make_test_record(1, 1, "SVOD", "SVOD", exclusivity=False),
        make_test_record(2, 1, "SVOD", "SVOD", exclusivity=None)
    ]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD, exclusivity=ExclusivityType.EXCLUSIVE)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 0
    assert universe.evaluations[0].resolution_state == ResolutionState.NO_RIGHTS


def test_non_exclusive_buyer_non_exclusive_rights_remains_unchanged():
    records = [make_test_record(1, 1, "SVOD", "SVOD", exclusivity=False)]
    db = MockSession(records)
    svc = RightsIntelligenceService(engine_session=db)
    brief = StructuredBrief(territory="AE", platform=RightsType.SVOD, exclusivity=ExclusivityType.NON_EXCLUSIVE)
    
    universe = svc.evaluate(brief, all_title_ids=[1])
    assert len(universe.eligible_title_ids) == 1
    assert universe.evaluations[0].resolution_state == ResolutionState.AVAILABLE
