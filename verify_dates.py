from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.engine.rights_intelligence import RightsIntelligenceService
from src.engine.brief import StructuredBrief

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
session = sessionmaker(bind=engine)()
rs = RightsIntelligenceService(session)
all_ids = list(range(1, 400))

print("Is US SVOD today valid?")
b5 = StructuredBrief(territory="US", platform="SVOD", window_start=date.today())
res5 = rs.evaluate(b5, all_ids)
print("S5 eligible:", len(res5.eligible_title_ids))

b5_test = StructuredBrief(territory="US", platform="SVOD", window_start=date(2025, 1, 1))
res_test = rs.evaluate(b5_test, all_ids)
print("S5 (2025) eligible:", len(res_test.eligible_title_ids))
