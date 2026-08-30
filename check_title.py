from src.db.session import SessionLocal
from src.db.models import Title

db = SessionLocal()
titles = db.query(Title).filter(Title.director_names.contains('Nag Ashwin')).all()
for t in titles:
    print(f"Title: {t.title_name} ID: {t.id} Directors: {t.director_names}")
