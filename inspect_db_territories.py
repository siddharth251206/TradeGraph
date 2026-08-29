from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("--- territories ---")
    terr = conn.execute(text("SELECT id, name, code, region FROM territory LIMIT 5")).fetchall()
    for row in terr:
        print(row)
