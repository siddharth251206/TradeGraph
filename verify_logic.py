from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import Territory
from src.engine.rights_intelligence import RightsIntelligenceService
from src.engine.brief import StructuredBrief

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

t = session.query(Territory).filter(Territory.code == 'UK').first()
print("Does territory 'UK' exist?", t is not None)

t_gb = session.query(Territory).filter(Territory.code == 'GB').first()
print("Does territory 'GB' exist?", t_gb is not None)

t_au = session.query(Territory).filter(Territory.code == 'AU').first()
print("Does AU exist?", t_au is not None)

t_mx = session.query(Territory).filter(Territory.code == 'MX').first()
print("Does MX exist?", t_mx is not None)

t_br = session.query(Territory).filter(Territory.code == 'BR').first()
print("Does BR exist?", t_br is not None)

# Run explicit checks for Scenarios 2, 11, 13 (where territory exists but evaluation was 0? Wait, AU is 27. Let's see)
rights_service = RightsIntelligenceService(session)
all_ids = list(range(1, 300))

# S2
res2 = rights_service.evaluate(StructuredBrief(territory="UK", platform="LINEAR", exclusivity="Exclusive"), all_ids)
print("S2 (UK LINEAR):", len(res2.eligible_title_ids))

res2_gb = rights_service.evaluate(StructuredBrief(territory="GB", platform="LINEAR", exclusivity="Exclusive"), all_ids)
print("S2 but GB (GB LINEAR):", len(res2_gb.eligible_title_ids))

# Wait, res2_gb was also zero? Let's see!
