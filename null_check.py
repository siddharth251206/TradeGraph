from src.db.session import SessionLocal
from sqlalchemy import text
db = SessionLocal()
res = db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_name LIKE '%rights%'"))
for row in res:
    print(row)
