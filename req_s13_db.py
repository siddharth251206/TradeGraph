from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    print("Rights Distribution AU LINEAR:")
    res = conn.execute(text("SELECT count(*) FROM rights_units WHERE territory_id=27 and rights_type_id=5"))
    print(res.scalar())
