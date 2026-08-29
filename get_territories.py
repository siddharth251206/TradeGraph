from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import TerritoryLookup, RightsTypeLookup

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

for t in session.query(TerritoryLookup).all():
    print(f"Territory {t.id} -> {t.code} ({t.name})")

for rt in session.query(RightsTypeLookup).all():
    print(f"Platform {rt.id} -> {rt.code}")
