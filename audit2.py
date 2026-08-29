from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import Title, RightsUnit, RightsTypeLookup

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

# 1. Stree 2 Check
stree2 = session.query(Title).filter(Title.title.ilike("%Stree 2%")).first()
if stree2:
    print(f"Stree 2 -> Genres: {stree2.genres}, Content Rating: {stree2.content_rating}")
else:
    print("Stree 2 not found.")

# 2. Rights Distribution for missing scenarios
# Scenario 2: UK, LINEAR, Exclusivity.
# Let's count elements that match
def count_rights(territory, code, excl=None):
    rt = session.query(RightsTypeLookup).filter_by(code=code).first()
    if not rt: return 0
    q = session.query(RightsUnit).filter_by(territory=territory, rights_type_id=rt.id)
    if excl is not None:
        q = q.filter_by(exclusivity=excl)
    return q.count()

print("UK LINEAR EXCL:", count_rights('UK', 'LINEAR', True))
print("UK AVOD:", count_rights('UK', 'AVOD'))
print("MX SVOD:", count_rights('MX', 'SVOD'))
print("AU LINEAR:", count_rights('AU', 'LINEAR'))
print("BR SVOD:", count_rights('BR', 'SVOD'))
print("US SVOD Window Valid_From / Valid_To info:")
rt = session.query(RightsTypeLookup).filter_by(code='SVOD').first()
us_svod = session.query(RightsUnit).filter_by(territory='US', rights_type_id=rt.id).all()
from datetime import date
now = date.today()
print("Total US SVOD units:", len(us_svod))
valid_now = [r for r in us_svod if r.valid_from and r.valid_to and r.valid_from <= now <= r.valid_to]
print("Currently valid US SVOD units:", len(valid_now))
