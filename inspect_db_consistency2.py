from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("=== MOCK RIGHTS vs DEMAND TERRITORY ALIGNMENT ===")
    
    territory_alignment = conn.execute(text("""
        SELECT 
            df.territory_code as demand_territory, 
            terr.code as rights_territory,
            COUNT(*) as combination_count
        FROM demand_features df
        JOIN rights_units ru ON df.title_id = ru.title_id
        JOIN territories terr ON ru.territory_id = terr.id
        GROUP BY df.territory_code, terr.code
        ORDER BY combination_count DESC
    """)).fetchall()
    
    exact_match = 0
    global_demand_match = 0
    mismatch = 0
    
    for dt, rt, count in territory_alignment:
        if dt == rt:
            exact_match += count
        elif dt == 'GLOBAL' or dt == 'ALL': # Global demand applies everywhere
            global_demand_match += count
        else:
            mismatch += count
            
    print(f"Combinations where Demand Territory exactly matches Rights Territory: {exact_match}")
    print(f"Combinations where Demand is GLOBAL overlapping with Rights: {global_demand_match}")
    print(f"Combinations where Demand Territory and Rights Territory DO NOT match for the same title: {mismatch}")
    
    if mismatch > 0:
        print("\nTeritory Mismatches (Demand Territory vs Rights Territory for same title):")
        for dt, rt, count in territory_alignment:
            if dt != rt and dt != 'GLOBAL' and dt != 'ALL':
                print(f"  Demand: {dt} | Rights: {rt} | Count: {count}")
                
