from sqlalchemy import create_engine, inspect
engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
inspector = inspect(engine)
print(inspector.get_table_names())
