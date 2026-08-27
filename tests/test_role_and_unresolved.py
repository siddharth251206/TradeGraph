import pytest
from src.engine.types import Candidate
from src.engine.brief import StructuredBrief
from src.engine.stage5_recommendation_engine import build_slate
from src.engine.buyer_intelligence import BuyerIntelligenceExtractor

@pytest.fixture
def base_brief():
    return StructuredBrief(
        territory="US",
        platform="SVOD",
        budget_max=1000000,
        max_titles=5
    )

@pytest.fixture
def base_candidate():
    def _make_candidate(title_name: str, cast_names: list[str], talent_eligible: bool = True):
        return Candidate(
            title_id=abs(hash(title_name)) % 10000,
            title_name=title_name,
            release_year=2023,
            genres=["Action"],
            semantic_match=0.1,  # Intentional low semantic score to prove it doesn't affect role
            genre_match=0.0,
            language_match=0.0,
            rights_timing_status="AVAILABLE_NOW",
            demand_velocity=1.0,
            star_power=1.0,
            asset_readiness=1.0,
            buyer_fit=1.0,
            budget_fit=1.0,
            price=100000,
            final_score=0.9,
            currency="USD",
            talent_eligible=talent_eligible,
            matched_talent=cast_names, # For explicit matching, these populate if matched
            unmatched_talent=[]
        )
    return _make_candidate

def test_role_classification_explicit_talent_all(base_brief, base_candidate):
    # Query: "Shah Rukh Khan movies"
    base_brief.requested_talent = ["Shah Rukh Khan"]
    base_brief.talent_match_type = "ALL"
    
    cand1 = base_candidate("Pathaan", cast_names=["Shah Rukh Khan"])
    cand1.matched_talent = ["Shah Rukh Khan"]
    cand1.unmatched_talent = []
    
    cand2 = base_candidate("Jawan", cast_names=["Shah Rukh Khan"])
    cand2.matched_talent = ["Shah Rukh Khan"]
    cand2.unmatched_talent = []
    
    # Non-SRK title is filtered out before stage 5, but we can simulate it by setting talent_eligible = False
    # Stage 5 should drop it entirely
    cand3 = base_candidate("Kalki 2898 AD", cast_names=["Prabhas"], talent_eligible=False)
    
    from src.engine.types import Slate
    from src.engine.brief import StructuredBrief
    from src.engine.stage4_demand_intelligence import ScoringConfig
    
    buyer_brief = StructuredBrief(territory="US", platform="SVOD", max_titles=5, raw_text="", requested_talent=["Shah Rukh Khan"], talent_match_type="ALL")
    from uuid import uuid4
    slate = Slate(request_id=uuid4(), buyer_account_id=None, profile_mode="cold_start")
    slate = build_slate(
        candidates=[cand1, cand2, cand3],
        brief=buyer_brief,
        slate=slate,
        scoring_config=ScoringConfig()
    )
    
    # Assert non-SRK title is completely removed
    assert len(slate.titles) == 2
    assert slate.titles[0].title_name == "Pathaan"
    assert slate.titles[0].slate_role == "direct_match"
    assert slate.titles[1].title_name == "Jawan"
    assert slate.titles[1].slate_role == "direct_match"

def test_role_classification_explicit_talent_and(base_brief, base_candidate):
    # Query: "Shah Rukh Khan and Salman Khan movies"
    base_brief.requested_talent = ["Shah Rukh Khan", "Salman Khan"]
    base_brief.talent_match_type = "ALL"
    
    # Matches both
    cand1 = base_candidate("Pathaan Tiger Cross", cast_names=["Shah Rukh Khan", "Salman Khan"])
    cand1.matched_talent = ["Shah Rukh Khan", "Salman Khan"]
    cand1.unmatched_talent = []
    
    # Matches one (should have been rejected by hard gate, so talent_eligible=False)
    cand2 = base_candidate("Pathaan", cast_names=["Shah Rukh Khan"], talent_eligible=False)
    
    from src.engine.types import Slate
    from src.engine.brief import StructuredBrief
    from src.engine.stage4_demand_intelligence import ScoringConfig
    buyer_brief = StructuredBrief(territory="US", platform="SVOD", max_titles=5, raw_text="", requested_talent=["Shah Rukh Khan", "Salman Khan"], talent_match_type="ALL")
    from uuid import uuid4
    slate = Slate(request_id=uuid4(), buyer_account_id=None, profile_mode="cold_start")
    slate = build_slate(
        candidates=[cand1, cand2],
        brief=buyer_brief,
        slate=slate,
        scoring_config=ScoringConfig()
    )
    
    # Assert only the fully matched title is included
    assert len(slate.titles) == 1
    assert slate.titles[0].title_name == "Pathaan Tiger Cross"
    assert slate.titles[0].slate_role == "direct_match"

def test_role_classification_explicit_talent_any(base_brief, base_candidate):
    # Query: "Shah Rukh Khan or Salman Khan movies"
    base_brief.requested_talent = ["Shah Rukh Khan", "Salman Khan"]
    base_brief.talent_match_type = "ANY"
    
    # Matches SRK
    cand1 = base_candidate("Pathaan", cast_names=["Shah Rukh Khan"])
    cand1.matched_talent = ["Shah Rukh Khan"]
    cand1.unmatched_talent = ["Salman Khan"]
    
    # Matches Salman
    cand2 = base_candidate("Tiger 3", cast_names=["Salman Khan"])
    cand2.matched_talent = ["Salman Khan"]
    cand2.unmatched_talent = ["Shah Rukh Khan"]
    
    from src.engine.types import Slate
    from src.engine.brief import StructuredBrief
    from src.engine.stage4_demand_intelligence import ScoringConfig
    buyer_brief = StructuredBrief(territory="US", platform="SVOD", max_titles=5, raw_text="", requested_talent=["Shah Rukh Khan", "Salman Khan"], talent_match_type="ANY")
    from uuid import uuid4
    slate = Slate(request_id=uuid4(), buyer_account_id=None, profile_mode="cold_start")
    slate = build_slate(
        candidates=[cand1, cand2],
        brief=buyer_brief,
        slate=slate,
        scoring_config=ScoringConfig()
    )
    
    # Assert both are included and BOTH are DIRECT_MATCH
    assert len(slate.titles) == 2
    assert slate.titles[0].slate_role == "direct_match"
    assert slate.titles[1].slate_role == "direct_match"

def test_unresolved_diagnostics_optional_fields_missing():
    # Simulate an LLM extraction JSON where optional fields are missing
    raw_llm_json = {
        "positive_preferences": [],
        "negative_preferences": [],
        "requested_talent": ["Allu Arjun"],
        "talent_match_type": "ALL",
        "genres": [],
        "budget_currency": "USD",
        "max_titles": 10,
        "unresolved": [],
        "optional_fields_missing": [
            "territory", "platform", "language", "budget", "release_year_min", "release_year_max", "exclusivity"
        ],
        "confidence": 0.95
    }
    
    from src.engine.buyer_intelligence import _validate_extraction
    
    # Call the internal validation method directly to test the new schema logic
    brief, errors, unresolved, opt_missing, prov = _validate_extraction(raw_llm_json)
    
    assert len(errors) == 0
    # Unresolved should NOT be inflated by missing optional dimensions
    assert len(unresolved) == 0
    # The new optional_fields_missing list should capture them
    assert len(opt_missing) == 7
    assert "territory" in opt_missing
