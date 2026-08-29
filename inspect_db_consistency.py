import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("=== BASIC COUNTS ===")
    titles_count = conn.execute(text("SELECT COUNT(*) FROM titles")).scalar()
    rights_count = conn.execute(text("SELECT COUNT(*) FROM rights_units")).scalar()
    demand_f_count = conn.execute(text("SELECT COUNT(*) FROM demand_features")).scalar()
    demand_s_count = conn.execute(text("SELECT COUNT(*) FROM demand_signals")).scalar()
    
    print(f"Titles: {titles_count}")
    print(f"Rights Units: {rights_count}")
    print(f"Demand Features: {demand_f_count}")
    print(f"Demand Signals: {demand_s_count}")

    print("\n=== FOREIGN KEY / DEPENDENCY CHECKS ===")
    
    # Check if demand points to non-existent titles
    demand_orphans = conn.execute(text("""
        SELECT COUNT(*) FROM demand_features df 
        LEFT JOIN titles t ON df.title_id = t.id 
        WHERE t.id IS NULL
    """)).scalar()
    print(f"Demand Features pointing to missing titles: {demand_orphans}")

    # Check if rights point to non-existent titles
    rights_orphans = conn.execute(text("""
        SELECT COUNT(*) FROM rights_units ru 
        LEFT JOIN titles t ON ru.title_id = t.id 
        WHERE t.id IS NULL
    """)).scalar()
    print(f"Rights Units pointing to missing titles: {rights_orphans}")

    print("\n=== COVERAGE ALIGNMENT (DEMAND vs RIGHTS) ===")
    
    # Titles with Demand
    titles_with_demand = conn.execute(text("SELECT COUNT(DISTINCT title_id) FROM demand_features")).scalar()
    
    # Titles with Rights
    titles_with_rights = conn.execute(text("SELECT COUNT(DISTINCT title_id) FROM rights_units")).scalar()
    
    # Intersection: Titles that have BOTH Demand AND Rights
    intersection_count = conn.execute(text("""
        SELECT COUNT(DISTINCT ru.title_id) 
        FROM rights_units ru
        JOIN demand_features df ON ru.title_id = df.title_id
    """)).scalar()
    
    print(f"Titles with Demand: {titles_with_demand} / {titles_count}")
    print(f"Titles with Rights: {titles_with_rights} / {titles_count}")
    print(f"Titles with BOTH Demand and Rights: {intersection_count}")
    
    print("\n=== MOCK RIGHTS vs DEMAND TERRITORY ALIGNMENT ===")
    # The mock rights script feeds rights data. Let's see if the territories align with the demand data's territories.
    # Because demand data is from the CEO (final), we want to make sure the seeded mock rights actually overlap 
    # to create valid recommendations instead of being in completely unrelated territories.
    
    territory_alignment = conn.execute(text("""
        SELECT 
            df.territory as demand_territory, 
            ru.territory as rights_territory,
            COUNT(*) as combination_count
        FROM demand_features df
        JOIN rights_units ru ON df.title_id = ru.title_id
        GROUP BY df.territory, ru.territory
        ORDER BY combination_count DESC
    """)).fetchall()
    
    exact_match = 0
    global_demand_match = 0
    mismatch = 0
    
    for dt, rt, count in territory_alignment:
        if dt == rt:
            exact_match += count
        elif dt == 'GLOBAL': # Global demand applies everywhere
            global_demand_match += count
        else:
            mismatch += count
            
    print(f"Combinations where Demand Territory exactly matches Rights Territory: {exact_match}")
    print(f"Combinations where Demand is GLOBAL overlapping with Rights: {global_demand_match}")
    print(f"Combinations where Demand Territory and Rights Territory DO NOT match for the same title: {mismatch}")
    
    if mismatch > 0:
        print("\nTop 5 Territory Mismatches (Demand Territory vs Rights Territory for same title):")
        for dt, rt, count in territory_alignment:
            if dt != rt and dt != 'GLOBAL':
                print(f"  Demand: {dt} | Rights: {rt} | Count: {count}")
                mismatch -= 1
                if mismatch <= 0:
                    break

