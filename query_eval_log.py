from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    res = conn.execute(text("SELECT title_id, resolution_state, resolution_reason FROM rights_evaluation_log WHERE request_id='0fd49be6-1743-41eb-ac4e-a3e6ee5b68c7' LIMIT 10"))
    for row in res:
        print(row)
    if res.rowcount == 0: # rowcount is often -1 for select
        print("No rows retrieved.")
