from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db.models import Title

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

t = session.query(Title).filter(Title.title.ilike("%Stree 2%")).first()
if t: print(f"Stree 2 Genres: {t.genres}")
