from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    res = conn.execute(text("""
        SELECT r.title_id, t.code as territory, rt.code as platform, r.exclusivity 
        FROM rights_units r
        JOIN territories t ON r.territory_id = t.id
        JOIN rights_type_lookup rt ON r.rights_type_id = rt.id
        WHERE t.code = 'IN' 
        LIMIT 20
    """))
    for row in res:
        print(row)
