from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    print(list(conn.execute(text("SELECT primary_cast, directors FROM titles WHERE primary_cast IS NOT NULL LIMIT 5;"))))
