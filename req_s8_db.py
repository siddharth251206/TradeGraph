from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    res = conn.execute(text("SELECT title, genres FROM titles WHERE title = 'Stree 2'"))
    for row in res:
        print(row)
