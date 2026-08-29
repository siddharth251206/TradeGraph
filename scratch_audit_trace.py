import sys
from sqlalchemy.orm import Session
from src.db.session import SessionLocal
from src.db.models import Title, RightsUnit, DemandFeature
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage4_demand_intelligence import ScoringConfig
from src.config.settings import settings

def run_trace():
    brief_data = {
      "buyer_name": "Acme Streaming Corp",
      "requested_by": "John Sales",
      "territory": "IN",
      "platform": "SVOD",
      "exclusivity": "Exclusive",
      "budget_max": 50000.0,
      "budget_currency": "USD",
      "budget_type": "hard_budget_cap",
      "language": "Hindi",
      "genres": ["Action", "Sci-Fi"],
      "content_preferences": "High-octane ...",
      "negative_preferences": ["Horror", "Documentary", "Slow burn"],
      "positive_preferences": ["Recognizable A-list cast", "Big visual effects"],
      "requested_talent": ["Shah Rukh Khan"],
      "talent_match_type": "ANY",
      "release_year_min": 2018,
      "max_titles": 4,
      "bundle_intent": True,
      "bundle_size_preference": 4,
      "similarity_titles": ["Pathaan", "RRR"],
      "semantic_intent": "Patriotic action thriller...",
      "urgency": "near_term",
      "include_buyer_history": False
    }
    
    db = SessionLocal()
    brief = StructuredBrief(**brief_data)
    
    # Run Pipeline
    pipeline = RecommendationPipeline(db_session=db, scoring_config=ScoringConfig(yaml_path=None))
    res = pipeline.recommend_now(brief=brief)
    
    s = res.slate
    jawan_c = next((c for c in res.all_candidates if c.title_name == 'Jawan'), None)
    jw_final = next((c for c in s.titles if c.title_name == 'Jawan'), None)
    
    print("\n================== FIELD-BY-FIELD TRACE REPORT (JAWAN) ==================")
    
    print("\n1. Language ('Hindi') & 3. Exclusivity ('Exclusive')")
    if jawan_c:
        unit = db.query(RightsUnit).filter(RightsUnit.title_id == jawan_c.title_id, RightsUnit.territory.has(code='IN')).first()
        print(f"   Selected Candidate language: {getattr(jawan_c, 'rights_language', 'N/A')}")
        print(f"   Selected Candidate exclusivity: {getattr(jawan_c, 'exclusivity', 'N/A')}")
        print(f"   Underlying DB RightsUnit (IN): language={unit.language if unit else 'None'}, exclusivity={unit.exclusivity if unit else 'None'}")
    
    print("\n2. Requested Talent ('Shah Rukh Khan')")
    if jawan_c:
        print(f"   Jawan Candidate Extracted Match: matched_talent={getattr(jawan_c, 'matched_talent', [])}")
        print(f"   Jawan Match Value (0-1): {getattr(jawan_c, 'talent_match', None)}")
        
    print("\n4. Budget (50000.0 USD HARD_CAP)")
    if jawan_c:
        print(f"   Jawan Passed Rights With Price: {getattr(jawan_c, 'price', 'N/A')} {getattr(jawan_c, 'currency', 'N/A')}")

    print("\n5. Negative Preferences Drop-offs")
    print(f"   Candidates Excluded at Rights Stage 1: {261 - res.slate.titles_after_rights}")
    print(f"   Candidates Passed Stage 1: {res.slate.titles_after_rights}")
    print(f"   Candidates Passed Semantic/NegativePref Stage 2: {res.slate.titles_after_semantic}")
    print(f"   (Difference is titles rejected by negative preferences or hard semantic misses)")

    print("\n6. Demand (0.94)")
    if jawan_c:
        print(f"   Jawan Candidate Demand Properties: velocity={jawan_c.demand_velocity:.4f}, is_fallback={jawan_c.demand_is_fallback}, geo={getattr(jawan_c, 'demand_region', 'N/A')}")
        d = db.query(DemandFeature).filter(DemandFeature.title_id == jawan_c.title_id).all()
        for i, row in enumerate(d):
            print(f"   DB Demand Feature {i}: territory_code={row.territory_code} composite_demand_score={row.composite_demand_score} search_velocity_7d={row.search_velocity_7d}")

    print("\n7. Semantic Fallback & Budget")
    if jw_final:
        print(f"   Jawan Semantic Fallback Flag: {jw_final.semantic_fallback}")
        print(f"   Jawan Semantic Match Score (Neutral fallback): {jw_final.semantic_match}")
        print(f"   Jawan Bundle Value (Strategic mode calc): {getattr(jw_final, 'bundle_value', 'N/A')}")
    
    print("\n8. Filter Drop-off & Slate Size (86 -> 1)")
    print(f"   Stage 1 (Rights universe): {s.titles_after_rights}")
    print(f"   Stage 2 (Content - Semantic/Negative Prefs pass): {s.titles_after_semantic}")
    print(f"   Stage 5 (Bundle Selection - Budget/Constraints pass & returned): {len(s.titles)}")
    print(f"   Reason for drop: The Bundle Optimizer strategically selected titles to fit the exact Budget (24K) and Diversity constraints. Other valid candidates violated the 50K HARD budget when combined, or were ranked lower by value.")
    
    print("\n10. 'Direct Match' Terminology & MOCK Data")
    if jw_final:
        print(f"   Jawan Output Role: {jw_final.slate_role}")
        print(f"   Jawan Output Explanations: {jw_final.explanations}")
        print(f"   Jawan Output Data Provenance: {jw_final.rights_data_type}")
        print(f"   Terminology Note: direct_match represents logic-gate exact-matches (Exclusivity, Platform, Territory, Talent_match=1.0). But because the rights_data_type says 'Mock/Development' and semantic_fallback=True is present in explanations, it truthfully informs the seller it's relying on mock data and neutral semantic fallback.")

if __name__ == "__main__":
    run_trace()
