import json
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
Session = sessionmaker(bind=engine)
session = Session()

print("--- TERRITORY & PLATFORM COVERAGE ---")
res = session.execute(text("""
    SELECT territory_id, rights_type_id, COUNT(*) 
    FROM rights_units 
    GROUP BY territory_id, rights_type_id
    ORDER BY territory_id, rights_type_id
""")).fetchall()
for row in res:
    print(f"Territory: {row[0]}, Platform/Rights: {row[1]}, Count: {row[2]}")

print("\n--- SPECIFIC TITLE INVESTIGATION ---")
# Check Stree 2
res = session.execute(text("SELECT title_name, genres, is_family_friendly FROM titles WHERE title_name ILIKE '%Stree 2%'")).fetchone()
print(f"Stree 2 -> Genres: {res[1]}, Family Friendly: {res[2]}")

print("\n--- US SVOD RIGHTS DATES ---")
res = session.execute(text("""
    SELECT MIN(valid_from), MAX(valid_to)
    FROM rights_units 
    WHERE territory_id='US' AND rights_type_id='SVOD'
""")).fetchone()
print(f"US SVOD Date Range: {res[0]} to {res[1]}")
