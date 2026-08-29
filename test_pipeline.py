import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

# Scenario 5
b5 = StructuredBrief(territory="US", platform="SVOD", window_start="2026-08-29")
pline = RecommendationPipeline(session)
r5 = pline.run(b5)
print("S5 candidates before rights:", len(r5.slate.titles)) 
print("Wait, let's just see why 0 candidates. Rights evaluated:", r5.metadata.titles_after_rights_filter)

# Scenario 9 (strategic bundle) - rights filtered was 66, semantic 34, Recs 0
b9 = StructuredBrief(territory="US", platform="SVOD", bundle_intent=True, budget_max=150000.0, budget_currency="USD", budget_type="hard_budget_cap", max_titles=8)
r9 = pline.run(b9)
print("S9 selected:", len(r9.bundle.titles) if r9.bundle else len(r9.slate.titles))
print("S9 reasons:", [r.get('reason') for r in getattr(r9.slate, 'bundle_rejected_candidates', [])][:2])

# Scenario 8
b8 = StructuredBrief(territory="US", platform="SVOD", negative_preferences=["Action", "Drama", "Thriller"])
r8 = pline.run(b8)
print("S8 Selected:", [(t.title, getattr(t, 'score_breakdown', None)) for t in r8.slate.titles])
