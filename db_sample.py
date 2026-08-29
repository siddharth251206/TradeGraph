import json
from src.db.session import SessionLocal
from src.db.models import Title, RightsAvailability
from src.engine.content_profile import load_content_profiles

db = SessionLocal()
all_titles = db.query(Title).limit(50).all()
title_ids = [t.id for t in all_titles]

profiles = load_content_profiles(title_ids, db)

for tid, p in list(profiles.items())[:15]:
    print(f'Title: {p.title}')
    print(f'  Genres: {p.genres}')
    print(f'  Cast: {getattr(p, "cast_names", [])}')
    print(f'  Release: {p.release_year}')
    print(f'  Language: {p.language}')

print('\n--- Rights ---')
rights = db.query(RightsAvailability).filter(RightsAvailability.title_id.in_(title_ids)).limit(20).all()
for r in rights:
    print(f'Title ID: {r.title_id}, Territory: {r.territory_code}, Platform: {r.rights_type}, Available: {r.availability_start} to {r.availability_end}')
