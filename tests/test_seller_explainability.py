from src.engine.types import Candidate
from src.engine.brief import StructuredBrief
from src.engine.content_profile import ContentProfile
from src.engine.explainer import generate_seller_pitch, generate_bundle_pitch
from dataclasses import dataclass

@dataclass
class MockDemandRow:
    title_id: int
    territory: str
    is_territory_specific: bool
    is_missing: bool = False

def test_generate_seller_pitch_strong_match():
    candidate = Candidate(
        title_id=1,
        title_name="Hero of the Action",
        semantic_match=0.8, # Strong fit
        demand_velocity=0.6,
        price=20000.0,
        currency="USD",
        rights_timing_status="AVAILABLE_NOW",
        semantic_fallback=False
    )
    profile = ContentProfile(title_id=1, title="Hero of the Action", crm_title_name="Hero of the Action", genres=["Action", "Adventure"])
    brief = StructuredBrief(territory="US", platform="SVOD", genres=["Action"], budget_max=50000.0, budget_currency="USD")
    demand = MockDemandRow(title_id=1, territory="US", is_territory_specific=True)

    pitch = generate_seller_pitch(candidate, profile, demand, brief, None)

    assert "Action" in pitch["why_this_title"]

    sp = pitch["selling_points"]
    assert any("Solid current commercial demand specifically in US" in p for p in sp)
    assert any("Clear US SVOD rights available immediately" in p for p in sp)
    assert any("Priced at 20,000 USD against the buyer's 50,000 USD budget cap (leaves 30,000 USD)" in p for p in sp)

    assert not pitch["caveats"]

def test_generate_bundle_pitch_mechanics():
    brief = StructuredBrief(territory="IN", budget_max=100000.0, budget_currency="USD")
    c1 = Candidate(title_id=1, title_name="Anchor Title", price=50000.0, slate_role="ANCHOR", demand_velocity=0.8)
    c2 = Candidate(title_id=2, title_name="Volume Title", price=20000.0, slate_role="VOLUME_FILLER", demand_velocity=0.6)
    c3 = Candidate(title_id=3, title_name="Local Hit", price=30000.0, slate_role="VOLUME_FILLER", demand_velocity=0.7, rights_timing_status="EXPIRING_SOON")

    pitch = generate_bundle_pitch(brief, [c1, c2, c3], total_price=100000.0)

    assert "aggressively maximizing your 100,000 USD budget cap" in pitch["economics"]
    assert "Anchored by 'Anchor Title'" in pitch["anchor_analysis"]
    assert "2 volume titles" in pitch["volume_analysis"]

    pp = pitch["positioning_points"]
    assert any("3 titles proving high current commercial demand" in p for p in pp)
    assert any("1 title(s) with closing availability windows" in p for p in pp)

def test_generate_seller_pitch_does_not_hallucinate_demand():
    candidate = Candidate(
        title_id=1,
        semantic_match=0.2, # poor match
        demand_velocity=0.5,
        price=100.0,
        currency="USD",
        demand_is_fallback=True
    )
    profile = ContentProfile(title_id=1, title="Test", crm_title_name="Test", genres=["Horror"])
    brief = StructuredBrief(territory="GB", genres=["Drama"]) # No match
    # No demand object supplied

    pitch = generate_seller_pitch(candidate, profile, None, brief, None)

    sp = pitch["selling_points"]
    assert not any("demand" in p.lower() for p in sp)
    assert len(sp) <= 1 # Priced at 100.00 USD.
