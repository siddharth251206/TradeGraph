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
    exclusivity=ExclusivityType.NON_EXCLUSIVE,
    rights_start=date(2026, 8, 28),
    rights_end=date(2026, 9, 30),
    budget_max=100000.0,
    budget_currency="USD"
)
all_titles = [t.id for t in db.query(Title).all()]
res = RightsIntelligenceService(db).evaluate(brief, all_titles)
print("Eligible:", res.total_eligible)
print(res.exclusion_summary())

brief2 = StructuredBrief(
    territory="IN",
    platform="SVOD",
    exclusivity=None,
    rights_start=None,
    rights_end=None,
    budget_max=100000.0,
    budget_currency="USD"
)
res2 = RightsIntelligenceService(db).evaluate(brief2, all_titles)
print("Eligible (no window, no exclusivity):", res2.total_eligible)
print(res2.exclusion_summary())

