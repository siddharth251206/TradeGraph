from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    print("Total UK AVOD title entries in DB:", conn.execute(text("SELECT count(distinct title_id) from rights_units where territory_id=19 and rights_type_id=3")).scalar())
    print("Available UK AVOD titles:", conn.execute(text("""
        SELECT count(distinct u.title_id) 
        FROM rights_units u 
        JOIN rights_availability a ON u.id = a.rights_id 
        WHERE u.territory_id=19 AND u.rights_type_id=3 AND a.availability_status = 'available'
    """)).scalar())
