import pytest
from datetime import date
from sqlalchemy.orm import Session
from src.db.models import RightsUnit, Title, RightsRecord, RightsTypeLookup, Territory, Platform
from src.engine.rights_intelligence import resolve_rights
from src.engine.types import Candidate
from src.engine.brief import StructuredBrief, BudgetConstraintType
from src.engine.stage4_demand_intelligence import score_budget_fit
from src.engine.hard_constraints import validate_hard_constraints
from src.engine.content_profile import ContentProfile
from src.engine.stage4_demand_intelligence import ScoringConfig


from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB

@compiles(JSONB, 'sqlite')
def compile_jsonb_sqlite(type_, compiler, **kw):
    return 'VARCHAR'

from sqlalchemy import create_engine
from src.db.models import Base

@pytest.fixture
def mock_db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import sessionmaker
    SessionLocal = sessionmaker(bind=engine)
    db_session = SessionLocal()
    
    title = Title(id=999, title="Price Lineage Test Title", crm_title_name="CRM Test Title")
    territory = Territory(id=1, code="US", name="United States")
    platform = Platform(id=1, code="SVOD", name="SVOD Platform")
    rights_type = RightsTypeLookup(id=1, code="SVOD", category="DIGITAL")
    
    db_session.add_all([title, territory, platform, rights_type])
    db_session.commit()
    
    yield db_session
    
    db_session.close()

def test_1_rights_unit_persistence(mock_db_session):
    unit = RightsUnit(
        title_id=999,
        contract_id="TEST-1",
        territory_id=1,
        rights_type_id=1,
        status="available",
        price=100000.0,
        currency="USD",
        valid_from=date(2025, 1, 1),
        valid_to=date(2026, 1, 1)
    )
    mock_db_session.add(unit)
    mock_db_session.commit()
    
    fetched = mock_db_session.query(RightsUnit).filter_by(contract_id="TEST-1").first()
    assert fetched.price == 100000.0
    assert fetched.currency == "USD"

class CanonicalRightsRecord:
    """
    Minimal canonical rights record matching the RightsProxy contract used
    by the production path (RightsUnit → RightsProxy → resolve_rights).

    The legacy RightsRecord model stores price in .total_amount, NOT .price.
    The resolver reads .price via getattr.  Production always wraps RightsUnit
    rows in RightsProxy which correctly maps unit.price → self.price.
    These fixtures replicate that canonical shape for unit-level resolver tests.
    """
    def __init__(
        self, id, title_id, crm_contract_no, status,
        price, currency, window_start, window_end,
        data_type=None, exclusivity=None,
        from_episode=None, to_episode=None, restriction=None,
        buyer_licensee=None, source_rights_id=None,
    ):
        self.id = id
        self.title_id = title_id
        self.crm_contract_no = crm_contract_no
        self.status = status
        self.price = price
        self.total_amount = price   # mirror for any legacy readers
        self.currency = currency
        self.window_start = window_start
        self.window_end = window_end
        self.data_type = data_type
        self.exclusivity = exclusivity
        self.from_episode = from_episode
        self.to_episode = to_episode
        self.restriction = restriction
        self.buyer_licensee = buyer_licensee
        self.source_rights_id = source_rights_id


def test_2_rights_evaluation_lineage():
    """RightsUnit commercial price survives into RightsEvaluation.price."""
    unit = CanonicalRightsRecord(
        id=1,
        title_id=999,
        crm_contract_no="TEST-1",
        status="available",
        price=100000.0,
        currency="USD",
        window_start=date(2025, 1, 1),
        window_end=date(2026, 1, 1),
    )

    eval_res = resolve_rights(
        title_id=999,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[unit],
        rights_data_version="1.0"
    )

    assert eval_res.price == 100000.0
    assert eval_res.currency == "USD"
    assert eval_res.rights_record_id == 1

def test_3_candidate_lineage():
    """Selected RightsUnit price/currency flows through to Candidate, matching pipeline logic."""
    unit = CanonicalRightsRecord(
        id=1,
        title_id=999,
        crm_contract_no="TEST-1",
        status="available",
        price=100000.0,
        currency="USD",
        window_start=date(2025, 1, 1),
        window_end=date(2026, 1, 1),
    )
    rights_eval = resolve_rights(
        title_id=999,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[unit],
        rights_data_version="1.0"
    )
    profile = ContentProfile(title_id=999, title="Test", crm_title_name="Test")

    # Replicate pipeline.py Candidate construction: prefer rights_eval price when present
    cand = Candidate(
        title_id=999,
        price=rights_eval.price if rights_eval else profile.price,
        currency=rights_eval.currency if rights_eval else profile.currency
    )

    assert cand.price == 100000.0
    assert cand.currency == "USD"
    # profile.price is always None — confirm rights evaluation is the source, not ContentProfile
    assert profile.price is None

def test_4_historical_price_isolation():
    """
    historical_deal_price_cr must NOT be substituted for the selected commercial
    rights price.  Even when a ContentProfile carries a historical price, the
    Candidate must receive the RightsUnit commercial price.
    """
    profile = ContentProfile(title_id=999, title="Test", crm_title_name="Test", historical_deal_price_cr=50.0)
    unit = CanonicalRightsRecord(
        id=1,
        title_id=999,
        crm_contract_no="TEST-1",
        status="available",
        price=100000.0,
        currency="USD",
        window_start=date(2025, 1, 1),
        window_end=date(2026, 1, 1),
    )
    rights_eval = resolve_rights(
        title_id=999,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[unit],
        rights_data_version="1.0"
    )

    cand = Candidate(
        title_id=999,
        price=rights_eval.price if rights_eval else profile.price,
        currency=rights_eval.currency if rights_eval else profile.currency
    )

    # Must be commercial rights price, not historical
    assert cand.price == 100000.0
    assert cand.currency == "USD"
    # Explicitly: the Candidate price is the rights price, not the historical benchmark
    assert cand.price != profile.historical_deal_price_cr

def test_5_matching_currency_budget():
    brief = StructuredBrief(budget_max=200000, budget_currency="USD", budget_type=BudgetConstraintType.HARD_CAP)
    cand = Candidate(title_id=999, price=100000, currency="USD")
    profile = ContentProfile(title_id=999, title="Test", crm_title_name="Test")
    scoring_config = ScoringConfig()
    
    is_eligible, reason = validate_hard_constraints(cand, profile, brief, scoring_config)
    assert is_eligible is True
    
    score = score_budget_fit(cand.price, brief.budget_max, cand.currency, brief.budget_currency)
    assert score == 1.0  # Under budget

def test_6_mismatched_currency_hard_cap():
    brief = StructuredBrief(budget_max=200000, budget_currency="USD", budget_type=BudgetConstraintType.HARD_CAP)
    cand = Candidate(title_id=999, price=100000, currency="INR")
    profile = ContentProfile(title_id=999, title="Test", crm_title_name="Test")
    scoring_config = ScoringConfig()
    
    is_eligible, reason = validate_hard_constraints(cand, profile, brief, scoring_config)
    assert is_eligible is False
    assert "Candidate currency (INR) does not match budget currency (USD)" in reason
    
    score = score_budget_fit(cand.price, brief.budget_max, cand.currency, brief.budget_currency)
    assert score == 0.5  # Fallback due to mismatch

def test_7_missing_candidate_currency_hard_cap():
    brief = StructuredBrief(budget_max=200000, budget_currency="USD", budget_type=BudgetConstraintType.HARD_CAP)
    cand = Candidate(title_id=999, price=100000, currency=None)
    profile = ContentProfile(title_id=999, title="Test", crm_title_name="Test")
    scoring_config = ScoringConfig()
    
    is_eligible, reason = validate_hard_constraints(cand, profile, brief, scoring_config)
    assert is_eligible is False
    assert "Candidate currency (None) does not match budget currency (USD)" in reason

def test_8_existing_price_fallback():
    brief = StructuredBrief(budget_max=200000, budget_currency="USD", budget_type=BudgetConstraintType.HARD_CAP)
    cand = Candidate(title_id=999, price=None, currency=None)
    profile = ContentProfile(title_id=999, title="Test", crm_title_name="Test")
    scoring_config = ScoringConfig()
    
    is_eligible, reason = validate_hard_constraints(cand, profile, brief, scoring_config)
    assert is_eligible is True  # No price data, ignores hard constraint
    
    score = score_budget_fit(cand.price, brief.budget_max, cand.currency, brief.budget_currency)
    assert score == 0.5  # Neutral

def test_9_multiple_rights_unit_selection():
    """
    When multiple canonical rights records are eligible, price must belong to
    the SAME unit identified by rights_record_id (widest window wins).
    """
    unit1 = CanonicalRightsRecord(
        id=1,
        title_id=999,
        crm_contract_no="TEST-1",
        status="available",
        price=100000.0,
        currency="USD",
        window_start=date(2025, 1, 1),
        window_end=date(2026, 1, 1),
    )
    unit2 = CanonicalRightsRecord(
        id=2,
        title_id=999,
        crm_contract_no="TEST-2",
        status="available",
        price=50000.0,
        currency="GBP",
        window_start=date(2025, 1, 1),
        window_end=date(2027, 1, 1),
    )

    # unit2 has wider window (2 years vs 1 year) → selected by existing deterministic logic
    eval_res = resolve_rights(
        title_id=999,
        title_name="Test Title",
        territory="US",
        platform="SVOD",
        rights_type_requested="SVOD",
        window_start_requested=None,
        window_end_requested=None,
        episode_from_requested=None,
        episode_to_requested=None,
        rights_records=[unit1, unit2],
        rights_data_version="1.0"
    )

    # Price must belong to the SAME unit chosen (unit2, wider window)
    assert eval_res.price == 50000.0
    assert eval_res.currency == "GBP"
    assert eval_res.rights_record_id == 2
