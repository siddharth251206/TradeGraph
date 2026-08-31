import pytest
from src.engine.brief import StructuredBrief, ExclusivityType, BudgetConstraintType, UrgencyType, RightsType
from src.engine.buyer_intelligence import BuyerIntelligenceExtractor

@pytest.fixture
def extractor():
    return BuyerIntelligenceExtractor(provider="omniroute", llm_first=True)

def mock_llm_response(mocker, response_dict):
    mocker.patch(
        'src.engine.buyer_intelligence._extract_with_openai_compatible',
        return_value=response_dict
    )

def test_extract_basic_territory_platform(extractor, mocker):
    mock_llm_response(mocker, {
        "territory": "US",
        "platform": "SVOD"
    })
    res = extractor.extract("Fake transcript")
    assert res.structured_brief.territory == "US"
    assert res.structured_brief.platform == RightsType.SVOD

def test_extract_budget_hard_cap(extractor, mocker):
    mock_llm_response(mocker, {
        "budget_max": 4000000.0,
        "budget_currency": "USD",
        "budget_type": "hard_budget_cap"
    })
    res = extractor.extract("Fake transcript")
    assert res.structured_brief.budget_max == 4000000.0
    assert res.structured_brief.budget_currency == "USD"
    assert res.structured_brief.budget_type == BudgetConstraintType.HARD_CAP

def test_extract_empty_talent(extractor, mocker):
    mock_llm_response(mocker, {
        "requested_talent": []
    })
    res = extractor.extract("Fake transcript")
    assert res.structured_brief.requested_talent == []

def test_extract_similarity_titles_caps_at_5(extractor, mocker):
    mock_llm_response(mocker, {
        "similarity_titles": ["A", "B", "C", "D", "E", "F"]
    })
    res = extractor.extract("Fake transcript")
    assert len(res.structured_brief.similarity_titles) == 5

def test_extract_semantic_intent_preserves(extractor, mocker):
    mock_llm_response(mocker, {
        "semantic_intent": "mind-bending philosophical sci-fi"
    })
    res = extractor.extract("Fake transcript")
    assert res.structured_brief.semantic_intent == "mind-bending philosophical sci-fi"

def test_extract_booleans_omitted(extractor, mocker):
    # If the LLM omits them, they should default to False in the schema
    mock_llm_response(mocker, {})
    res = extractor.extract("Fake transcript")
    assert res.structured_brief.future_availability_ok is False
    assert res.structured_brief.bundle_intent is False
    assert res.structured_brief.rights_expiry_interest is False

