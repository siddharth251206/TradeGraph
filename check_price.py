from src.db.session import SessionLocal
from src.db.models import Title, RightsAvailability
from src.engine.content_profile import load_content_profiles
db = SessionLocal()
titles = db.query(Title).limit(10).all()
profiles = load_content_profiles([t.id for t in titles], db)
for p in profiles.values():
    print(f'{p.title}: price={getattr(p, "price", None)} currency={getattr(p, "currency", None)}')

rights = db.query(RightsAvailability).limit(10).all()
for r in rights:
    print(f'Rights ID {r.id}: price={getattr(r, "price", None)} currency={getattr(r, "currency", None)}')
