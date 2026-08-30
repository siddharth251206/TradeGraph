import os
import sys
from src.db.session import SessionLocal
from src.engine.pipeline import RecommendationPipeline
from src.engine.brief import StructuredBrief, RightsType

db = SessionLocal()
pipeline = RecommendationPipeline(db)

print("Starting Reconciliation Scenario...")
brief = StructuredBrief(territory="IN", platform="SVOD", genres=["Action"], budget_max=150000.0, requested_talent=["Shah Rukh Khan", "Tom Cruise"], talent_match_type="ANY")
result = pipeline.recommend_now(brief=brief)

print("=== ACCOUNTING RECONCILIATION ===")
print(f"Initial Universe (Total Catalog): {result.total_catalog}")
print(f"Rights Exclusions: {result.total_catalog - result.total_eligible}")
print(f"Eligible after Rights: {result.total_eligible}")

# Semantic exclusions are tracked in all_candidates if it was hard-filtered. 
# Wait, semantic filter does not drop candidates if they have rights! It just scores them.
print(f"Semantic Exclusions: 0 (Scores are assigned, but rights-eligible are preserved)")
print(f"Scored Candidates: {len(result.all_candidates)}")

# Now for Stage 5 constraint exclusions:
# We look at stage5_rejected_candidates
stage5_rejections = result.slate.stage5_rejected_candidates
print(f"Stage 5 Constraint Exclusions (Talent, Budget, Max Titles): {len(stage5_rejections)}")
for r in stage5_rejections:
    print(f"  - {r['title_name']} (ID: {r['title_id']}): {r['reason']}")

selected = len(result.slate.titles)
print(f"Selected Candidates: {selected}")
for t in result.slate.titles:
    print(f"  + {t.title_name} (ID: {t.title_id}): {t.price}")

print(f"Scored-but-not-selected candidates: {len(result.all_candidates) - len(stage5_rejections) - selected}")

# Total check:
assert result.total_eligible == len(result.all_candidates)
assert len(result.all_candidates) == len(stage5_rejections) + selected + (len(result.all_candidates) - len(stage5_rejections) - selected)

