from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("--- Rights Units Nulls ---")
    res = conn.execute(text("""
        SELECT 
            SUM(CASE WHEN contract_id IS NULL THEN 1 ELSE 0 END) as contract_id_nulls,
            SUM(CASE WHEN window_type IS NULL THEN 1 ELSE 0 END) as window_type_nulls,
            SUM(CASE WHEN language IS NULL THEN 1 ELSE 0 END) as language_nulls,
            SUM(CASE WHEN duration_years IS NULL THEN 1 ELSE 0 END) as duration_years_nulls,
            SUM(CASE WHEN holdback_days IS NULL THEN 1 ELSE 0 END) as holdback_days_nulls,
            SUM(CASE WHEN licensee_type IS NULL THEN 1 ELSE 0 END) as licensee_type_nulls,
            SUM(CASE WHEN licensee_company_id IS NULL THEN 1 ELSE 0 END) as licensee_company_id_nulls
        FROM rights_units
    """)).fetchone()
    print(res)

    print("\n--- Buyer Profiles ---")
    buyer_res = conn.execute(text("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'buyer_profiles'")).fetchall()
    for b in buyer_res: print(b)
    
    print("\n--- Buyer Accounts ---")
    acct_res = conn.execute(text("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'buyer_accounts'")).fetchall()
    for a in acct_res: print(a)
    
    print("\n--- Buyer Intelligence / Request History ---")
    req_res = conn.execute(text("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'recommendation_requests'")).fetchall()
    for r in req_res: print(r)
