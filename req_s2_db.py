from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    print("Total UK LINEAR titles:", conn.execute(text("SELECT count(distinct title_id) from rights_units where territory_id=19 and rights_type_id=5")).scalar())
    print("Which ones are Exclusive?", conn.execute(text("SELECT count(distinct title_id) from rights_units where territory_id=19 and rights_type_id=5 and exclusivity=true")).scalar())

