from src.db.session import SessionLocal
from sqlalchemy import text
db = SessionLocal()
res = db.execute(text("SELECT t.title, u.price FROM titles t JOIN rights_records r ON t.id = r.title_id JOIN rights_units u ON r.id = u.rights_record_id WHERE t.title IN ('RRR', 'Salaar: Part 1 - Ceasefire', 'Devara: Part 1')"))
for row in res:
    print(row[0], row[1])
