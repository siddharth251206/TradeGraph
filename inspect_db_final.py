from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("\n--- Demand Title Overlap ---")
    
    # Do all titles have at least one rights unit?
    rights_cov = conn.execute(text("SELECT COUNT(DISTINCT title_id) FROM rights_units")).scalar()
    total_titles = conn.execute(text("SELECT COUNT(*) FROM titles")).scalar()
    print(f"Titles with rights: {rights_cov} / {total_titles}")
    
