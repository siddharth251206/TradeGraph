from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import Territory, RightsTypeLookup

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

for t in session.query(Territory).all():
    print(f"Territory {t.id} -> {t.code}")
