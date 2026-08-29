from sqlalchemy import create_engine, text

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")

with engine.connect() as conn:
    print("--- Rights Units Nulls (Mock Data) ---")
    res = conn.execute(text("""
        SELECT 
            SUM(CASE WHEN contract_id IS NULL THEN 1 ELSE 0 END) as contract_id_nulls,
            SUM(CASE WHEN window_type IS NULL THEN 1 ELSE 0 END) as window_type_nulls,
            SUM(CASE WHEN duration_years IS NULL THEN 1 ELSE 0 END) as duration_years_nulls,
            SUM(CASE WHEN holdback_days IS NULL THEN 1 ELSE 0 END) as holdback_days_nulls,
            SUM(CASE WHEN licensee_type IS NULL THEN 1 ELSE 0 END) as licensee_type_nulls,
            SUM(CASE WHEN licensee_company_id IS NULL THEN 1 ELSE 0 END) as licensee_company_id_nulls
        FROM rights_units
        WHERE data_type = 'Estimated - Mock/Development'
    """)).fetchone()
    print(res)
