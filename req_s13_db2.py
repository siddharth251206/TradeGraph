from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    print("Rights Distribution AU LINEAR Availability:")
    res = conn.execute(text("""
        SELECT u.title_id, a.availability_status 
        FROM rights_units u 
        JOIN rights_availability a ON u.id = a.rights_id 
        WHERE u.territory_id=27 and u.rights_type_id=5
    """))
    for r in res: print(r)
