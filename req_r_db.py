from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    print("Territory Codes:")
    for row in conn.execute(text("SELECT id, name, code FROM territories WHERE code IN ('UK', 'MX', 'AU', 'BR', 'GB')")):
        print(row)
