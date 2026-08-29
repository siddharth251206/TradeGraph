from datetime import date
from sqlalchemy.orm import Session
from src.db.session import SessionLocal
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage4_demand_intelligence import ScoringConfig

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
      "content_preferences": "High-octane, visually impressive blockbusters with a fast pace. Something similar in energy to Pathaan or RRR.",
      "negative_preferences": ["Horror", "Documentary", "Slow burn"],
      "positive_preferences": ["Recognizable A-list cast", "Big visual effects"],
      "requested_talent": ["Shah Rukh Khan"],
      "talent_match_type": "ANY",
      "release_year_min": 2018,
      "max_titles": 4,
      "bundle_intent": True,
      "bundle_size_preference": 4,
      "similarity_titles": ["Pathaan", "RRR"],
      "semantic_intent": "Patriotic action thriller or global spy aesthetics.",
      "urgency": "near_term",
      "include_buyer_history": False
    }
    
    db = SessionLocal()
    brief = StructuredBrief(**brief_data)
    
    pipeline = RecommendationPipeline(db_session=db, scoring_config=ScoringConfig(yaml_path=None))
    
    print("--- TRACE START ---")
    print(f"Brief ID: {brief.territory}/{brief.platform} | Budget: {brief.budget_max} {brief.budget_currency} ({brief.budget_type})")
    
    # Trace Stage 1 (Rights)
    from src.engine.rights_intelligence import RightsIntelligenceService
    from src.engine.types import Candidate
    
    rights_service = RightsIntelligenceService(db_session=db)
    evaluation_results = rights_service.evaluate(brief)
    
    eligible = evaluation_results.eligible_titles
    print(f"\n[Stage 1] Rights Initial Eligible: {len(eligible)}")
    
    # Check Jawan specifically
    jawan = next((t for t in eligible if t.title_name == 'Jawan'), None)
    if jawan:
        print(f"   Jawan in Stage 1! Rights status: {jawan.rights_timing_status}")
        print(f"   Jawan Rights Unit details: Excl={jawan.exclusivity}, Lang={jawan.rights_language}, Price={jawan.price} {jawan.currency}, Data_Type={jawan.rights_data_type}")
    else:
        print("   Jawan EXCLUDED at Stage 1!")
        
    candidates = [Candidate.from_rights_evaluation(e) for e in eligible]
    
    # Trace Stage 2 (Content)
    from src.engine.content_intelligence import ContentIntelligenceService
    content_service = ContentIntelligenceService(db_session=db)
    candidates, c_meta = content_service.enrich(candidates, brief)
    print(f"\n[Stage 2] Content Enrichment (candidates: {len(candidates)})")
    
    # Log Jawan
    jawan_c = next((c for c in candidates if c.title_name == 'Jawan'), None)
    if jawan_c:
        print(f"   Jawan after Stage 2: semantic_match={jawan_c.semantic_match}, features={len(jawan_c.content_features)}, talent={[jawan_c.cast, jawan_c.directors]}")
    
    # Trace Stage 3 (Demand)
    from src.engine.demand_features import DemandIntelligenceService
    demand_service = DemandIntelligenceService(db_session=db)
    candidates, d_meta = demand_service.enrich(candidates)
    print(f"\n[Stage 3] Demand Enrichment (candidates: {len(candidates)})")
    
    jawan_d = next((c for c in candidates if c.title_name == 'Jawan'), None)
    if jawan_d:
        print(f"   Jawan after Stage 3: demand_velocity={jawan_d.demand_velocity}, is_fallback={jawan_d.demand_is_fallback}, geo={jawan_d.demand_region}")
        
    # Trace Pipeline constraints and scoring
    # We will simulate what pipeline.recommend_now does natively without duplicating it entirely
    # Let's run the actual pipeline for stages 4 and 5, logging what happens
    result = pipeline.recommend_now(brief=brief)
    
    print("\n[Pipeline Result / Bundle]")
    s = result.slate
    print(f"   Titles out of rights: {s.titles_after_rights}")
    print(f"   Titles out of semantic: {s.titles_after_semantic}")
    print(f"   Final Slate Length: {len(s.titles)}")
    print(f"   Bundle Mode: {s.bundle_selection_mode}")
    print(f"   Fallback Warning: {s.fallback_warning}")
    
    for t in s.titles:
        print(f"\n   --- SLATE ITEM: {t.title_name} ---")
        print(f"   Score: {t.final_score}")
        print(f"   Role: {t.slate_role} / Talent: {getattr(t, 'matched_talent', None)}")
        print(f"   Price: {t.price} {t.currency}")
        print(f"   Demand: {t.demand_velocity} ({getattr(t, 'demand_region', 'unknown')})")
        print(f"   Semantic Fallback: {t.semantic_fallback}")
        if hasattr(t, 'bundle_value'):
            print(f"   Bundle Value: {getattr(t, 'bundle_value')}")
            print(f"   Bundle Comps: {getattr(t, 'bundle_value_components', {})}")
        print(f"   Explanations: {t.explanations}")
        
    
    db.close()

if __name__ == "__main__":
    run_trace()
