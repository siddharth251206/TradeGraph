from src.db.session import SessionLocal
from src.db.models import Title, RightsUnit, RightsAvailability, Territory, RightsTypeLookup
from sqlalchemy import func

db = SessionLocal()

titles_count = db.query(Title).filter(Title.status == 'active').count()
ru_count = db.query(RightsUnit).count()
ra_count = db.query(RightsAvailability).count()
titles_with_rights = db.query(RightsUnit.title_id).distinct().count()

print(f"Active Titles: {titles_count}")
print(f"RightsUnit Rows: {ru_count}")
print(f"RightsAvailability Rows: {ra_count}")
print(f"Titles with at least one RightsUnit: {titles_with_rights}")

territories = db.query(Territory).all()
rights_types = db.query(RightsTypeLookup).all()

print(f"\nTerritories: {[t.code for t in territories]}")
print(f"RightsTypes: {[r.code for r in rights_types]}")

db.close()
