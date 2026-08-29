from sqlalchemy.orm import Session
from src.db.session import SessionLocal
from src.db.models import Title, RightsUnit
from src.engine.brief import StructuredBrief
from src.engine.rights_intelligence import RightsIntelligenceService
from src.config.settings import settings

db = SessionLocal()
brief = StructuredBrief(territory="IN", platform="SVOD")
rights_svc = RightsIntelligenceService(db, "TEST", settings.rights_expiry_soon_days)
all_titles = [t.id for t in db.query(Title).all()]
res = rights_svc.evaluate(brief, all_title_ids=all_titles)
eligible_ids = [e.title_id for e in res.evaluations]
titles = db.query(Title).filter(Title.id.in_(eligible_ids)).all()
horror = [t for t in titles if "horror" in [g.lower() for g in t.genres]]
print(f"Horror titles in 86 eligible: {len(horror)}")
