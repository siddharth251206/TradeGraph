from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief, ExclusivityType
from src.engine.rights_intelligence import RightsIntelligenceService
from src.db.models import Title

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

brief = StructuredBrief(
    territory="IN",
    platform="SVOD",
    exclusivity=ExclusivityType.EXCLUSIVE,
    rights_start=date(2026, 10, 1),
    rights_end=date(2029, 9, 30),
    budget_max=100000.0,
    budget_currency="USD"
)
all_titles = [t.id for t in db.query(Title).all()]
svc = RightsIntelligenceService(db)
res = svc.evaluate(brief, all_titles)
print("Eligible:", res.total_eligible)
print(res.exclusion_summary())

# Specifically look at title 364 which we know has SVOD IN Exclusivity=True
title_364 = [e for e in res.evaluations if e.title_id == 364]
if title_364:
    ev = title_364[0]
    print(f"Title 364: {ev.resolution_state.value} - {ev.resolution_reason}")

