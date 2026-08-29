from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.brief import StructuredBrief, RightsType
from src.engine.rights_intelligence import RightsIntelligenceService

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
session = sessionmaker(bind=engine)()
evaluator = RightsIntelligenceService(session)

b = StructuredBrief(territory="UK", platform=RightsType.AVOD)
all_ids = list(range(1, 300))
res = evaluator.evaluate(b, all_ids)
print("Eligible:", len(res.eligible_title_ids))
print("Exclusions (first 5):", res.exclusions[:5])
