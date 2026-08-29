import pytest
from fastapi.testclient import TestClient
from local_ui import app

client = TestClient(app)

def test_seller_endpoint_renders_html():
    response = client.get("/seller")
    assert response.status_code == 200
    assert "Sales Workspace - Recommendation Engine" in response.text
    assert "RECOMMEND NOW" in response.text
    assert "AUTO RECOMMEND" in response.text

def test_seller_run_with_verification_contract():
    brief_data = {
        "territory": "US",
        "platform": "SVOD",
        "genres": ["Action"],
        "exclusivity": "Non-Exclusive"
    }

    response = client.post("/run_with_verification", json=brief_data)
    assert response.status_code == 200

    data = response.json()
    assert "slate" in data
    assert "funnel" in data

    if len(data["slate"]) > 0:
        first_card = data["slate"][0]
        # Verify all required seller UI data points
        assert "title_name" in first_card
        assert "final_score" in first_card
        assert "slate_role" in first_card
        assert "headline" in first_card
        assert "rights_timing_status" in first_card
        assert "demand_velocity" in first_card
        assert "demand_is_territory_specific" in first_card
        assert "price" in first_card
        assert "currency" in first_card
        assert "rights_data_type" in first_card
        assert "semantic_fallback" in first_card
        
        # Verify forensic trace structure
        assert "rights_unit_id" in first_card
        assert "rights_availability_id" in first_card
        assert "rights_source_id" in first_card
        assert "semantic_match" in first_card
        assert "genre_match" in first_card

def test_seller_bundle_contract():
    brief_data = {
        "territory": "AE",
        "platform": "SVOD",
        "bundle_intent": True,
        "max_titles": 3,
        "budget_type": "hard_budget_cap",
        "budget_max": 200000.0,
        "budget_currency": "USD"
    }

    response = client.post("/run_with_verification", json=brief_data)
    assert response.status_code == 200

    data = response.json()
    
    # Must have bundle metrics
    assert "bundle_info" in data
    bi = data["bundle_info"]
    assert bi["bundle_intent"] is True
    assert "total_price" in bi
    assert bi["budget_cap"] == 200000.0
    assert bi["currency"] == "USD"
