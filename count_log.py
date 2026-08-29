from sqlalchemy import create_engine, text
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
with engine.connect() as conn:
    res = conn.execute(text("SELECT request_id FROM rights_evaluation_log ORDER BY eval_time DESC LIMIT 1"))
    req_id = res.scalar()
    print("latest request_id:", req_id)
    if req_id:
        res = conn.execute(text(f"SELECT resolution_state, count(*) FROM rights_evaluation_log WHERE request_id='{req_id}' GROUP BY resolution_state"))
        for row in res:
            print(row)
