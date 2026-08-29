from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief
from src.engine.pipeline import RecommendationPipeline
from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
session = sessionmaker(bind=engine)()
load_embedding_model()
load_title_embeddings(session)

pline = RecommendationPipeline(session)

# S5
b5 = StructuredBrief(territory="US", platform="SVOD", window_start="2026-08-29")
r5 = pline.run(b5)
print("S5 candidates:", len(r5.slate.titles))
print("S5 stage5 rejects:", len(getattr(r5.slate, 'stage5_rejected_candidates', [])))
print("S5 bundle rejects:", len(getattr(r5.slate, 'bundle_rejected_candidates', [])))
if len(r5.slate.titles) == 0:
    for rc in getattr(r5.slate, 'stage5_rejected_candidates', [])[:2]:
        print(f"S5 reject reason: {rc.get('reason')}")

# S9
b9 = StructuredBrief(territory="US", platform="SVOD", bundle_intent=True, budget_max=150000.0, budget_currency="USD", budget_type="hard_budget_cap", max_titles=8)
r9 = pline.run(b9)
print("S9 bundle candidate generation:")
if r9.bundle:
    print(f"S9 Bundle items: {len(r9.bundle.titles)}")
else:
    print(f"S9 Slate items: {len(r9.slate.titles)}")
    for rc in getattr(r9.slate, 'bundle_rejected_candidates', [])[:2]:
        print(f"S9 bundle reject reason: {rc.get('reason')}")
    for rc in getattr(r9.slate, 'stage5_rejected_candidates', [])[:2]:
        print(f"S9 stg5 reason: {rc.get('reason')}")

