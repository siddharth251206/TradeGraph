import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("--- Demand Signals ---")
    signals = conn.execute(text("SELECT title_id, territory_code, source, signal_type, value FROM demand_signals LIMIT 10")).fetchall()
    for s in signals:
        print(s)
        
    print("\n--- Demand Features ---")
    features = conn.execute(text("SELECT title_id, territory_code, search_velocity_7d, rating_imdb, composite_demand_score FROM demand_features LIMIT 10")).fetchall()
    for f in features:
        print(f)
        
    print("\n--- Orphan Checks ---")
    # Orphan rights
    orph_ru = conn.execute(text("SELECT COUNT(*) FROM rights_units WHERE title_id NOT IN (SELECT id FROM titles)")).scalar()
    orph_df = conn.execute(text("SELECT COUNT(*) FROM demand_features WHERE title_id NOT IN (SELECT id FROM titles)")).scalar()
    orph_ds = conn.execute(text("SELECT COUNT(*) FROM demand_signals WHERE title_id NOT IN (SELECT id FROM titles)")).scalar()
    print(f"Orphaned Rights Units: {orph_ru}")
    print(f"Orphaned Demand Features: {orph_df}")
    print(f"Orphaned Demand Signals: {orph_ds}")
    
    # Are there any demand features that don't have ANY rights available?
    df_no_rights = conn.execute(text("""
        SELECT COUNT(DISTINCT df.title_id) 
        FROM demand_features df
        LEFT JOIN rights_units ru ON df.title_id = ru.title_id
        WHERE ru.id IS NULL
    """)).scalar()
    print(f"Titles with Demand but NO Rights: {df_no_rights}")
    
    # Do all "demand" titles have embeddings?
    df_no_embeddings = conn.execute(text("""
        SELECT COUNT(DISTINCT df.title_id) 
        FROM demand_features df
        JOIN titles t ON df.title_id = t.id
        WHERE t.embedding_json IS NULL
    """)).scalar()
    print(f"Titles with Demand but NO Embeddings: {df_no_embeddings}")

