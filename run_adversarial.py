import os
import sys
import json
from datetime import date
from sqlalchemy import text
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief, BudgetConstraintType, RightsType

db = SessionLocal()
pipeline = RecommendationPipeline(db)

def run_scenario(name, brief, raw_text=""):
    print(f"\n{'='*60}\nSCENARIO: {name}\n{'='*60}")
    result = pipeline.recommend_now(brief=brief, raw_text=raw_text)
    print(f"Total Eligible: {result.total_eligible}")
    print(f"Total Excluded (Stage 1): {result.total_catalog - result.total_eligible}")
    print(f"Slate Size: {len(result.slate.titles)}")
    print("Rejections summary:")
    # Group rejections
    rej_counts = {}
    for r in result.rights_exclusions:
        st = r['state']
        rej_counts[st] = rej_counts.get(st, 0) + 1
    for k, v in rej_counts.items():
        print(f"  {k}: {v}")
    
    print("\nSelected Titles:")
    for t in result.slate.titles[:5]:  # Top 5
        print(f"  ID: {t.title_id}, Score: {t.final_score:.4f}, Price: {t.price}, Explanations: {t.explanations}")
    return result

scenarios = []

# 1. Unknown territory
scenarios.append(("Unknown territory", StructuredBrief(territory="XX", platform="SVOD", genres=["Action"])))
# 3. Exclusive when no exclusive rights exist (or very few)
scenarios.append(("Exclusive when no exclusive rights exist", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], exclusivity="Exclusive")))
# 5. Future rights with flag false
scenarios.append(("Future rights false", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], future_availability_ok=False)))
# 6. Future rights with flag true
scenarios.append(("Future rights true", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], future_availability_ok=True)))
# 7. Zero budget
scenarios.append(("Zero budget", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], budget_max=0, budget_type="hard_budget_cap")))
# 8. HARD_CAP aggregate budget
scenarios.append(("HARD_CAP 50k", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], budget_max=50000.0, budget_type="hard_budget_cap", bundle_intent=True)))
# 9. Currency mismatch
scenarios.append(("Currency mismatch", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], budget_max=300000.0, budget_currency="EUR", budget_type="hard_budget_cap")))
# 10. Negative genres
scenarios.append(("Negative genres (Action)", StructuredBrief(territory="IN", platform="SVOD", negative_preferences=["Action"])))
# 11. ANY talent
scenarios.append(("ANY talent", StructuredBrief(territory="IN", platform="SVOD", requested_talent=["Shah Rukh Khan", "Tom Cruise"], talent_match_type="ANY")))
# 12. ALL talent
scenarios.append(("ALL talent", StructuredBrief(territory="IN", platform="SVOD", requested_talent=["Shah Rukh Khan", "Tom Cruise"], talent_match_type="ALL")))
# 19. bundle_intent=true
scenarios.append(("bundle_intent=true", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], budget_max=300000.0, budget_type="hard_budget_cap", bundle_intent=True)))
# 20. bundle_intent=false
scenarios.append(("bundle_intent=false", StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], budget_max=300000.0, budget_type="hard_budget_cap", bundle_intent=False)))

for name, brief in scenarios:
    run_scenario(name, brief)

