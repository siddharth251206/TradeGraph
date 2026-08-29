from sqlalchemy import create_engine, inspect

engine = create_engine("postgresql://rec_user:changeme@localhost:5432/rec_engine")
inspector = inspect(engine)

for table_name in ["demand_features", "rights_units", "titles"]:
    print(f"\n--- {table_name} columns ---")
    for column in inspector.get_columns(table_name):
        print(f"{column['name']} ({column['type']})")
