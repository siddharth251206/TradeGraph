from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import RightsTypeLookup

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

for rt in session.query(RightsTypeLookup).all():
    print(f"Platform {rt.id} -> {rt.code}")
