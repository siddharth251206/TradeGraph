from src.db.session import SessionLocal
from src.db.models import RightsUnit
import random

db = SessionLocal()
units = db.query(RightsUnit).all()

for u in units:
    u.price = round(random.uniform(5000, 150000), 2)
    u.currency = 'USD'

db.commit()
print(f'Updated prices for {len(units)} rights units.')
