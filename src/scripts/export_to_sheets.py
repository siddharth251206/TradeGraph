"""
Export all PostgreSQL database tables to CSV and Excel format for Google Sheets.

Features:
- Exports individual .csv files for every table into exports/sheets_csv/
- Generates a consolidated multi-tab Excel file: exports/b2b_database_all_tables.xlsx
- Summarizes large embedding columns (e.g. 64KB ColBERT vectors in `titles.embedding_json`)
  so they do not exceed Google Sheets' 50,000 characters-per-cell limit.
"""

from pathlib import Path
import json
import pandas as pd
from sqlalchemy import text
from src.db.session import engine

OUTPUT_DIR = Path("exports/sheets_csv")
EXCEL_PATH = Path("exports/b2b_database_all_tables.xlsx")


def format_cell_for_sheets(val):
    """Ensure values are friendly for spreadsheet cells and within limits."""
    if val is None:
        return ""
    if isinstance(val, (dict, list)):
        s = json.dumps(val)
        # Google Sheets cell limit is 50,000 characters
        if len(s) > 40000:
            if isinstance(val, list):
                return f"[Vector/Array: {len(val)} items — omitted for spreadsheet limits]"
            return f"[JSON payload {len(s)} chars — truncated]"
        return s
    return val


def export_all_tables():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    EXCEL_PATH.parent.mkdir(parents=True, exist_ok=True)

    with engine.connect() as conn:
        tables_query = text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename;")
        table_names = [row[0] for row in conn.execute(tables_query)]

        print(f"Found {len(table_names)} tables in PostgreSQL database:")
        
        # We will also build an Excel writer with one sheet per table
        with pd.ExcelWriter(EXCEL_PATH, engine="openpyxl") as excel_writer:
            summary = []

            for tbl in table_names:
                df = pd.read_sql_table(tbl, conn)
                row_count = len(df)
                
                # Check for large embedding/JSON columns to prevent Google Sheets error
                for col in df.columns:
                    if col in ("embedding_json", "colbert_embedding"):
                        df[col] = df[col].apply(
                            lambda x: f"[ColBERT Multi-Vector: {len(x) if isinstance(x, list) else 'present'}]" if x is not None else ""
                        )
                    else:
                        df[col] = df[col].apply(format_cell_for_sheets)

                # 1. Save individual CSV for Google Sheets import
                csv_file = OUTPUT_DIR / f"{tbl}.csv"
                df.to_csv(csv_file, index=False, encoding="utf-8")

                # 2. Save sheet to consolidated Excel workbook (sheet name max 31 chars)
                sheet_title = tbl[:31]
                df.to_excel(excel_writer, sheet_name=sheet_title, index=False)

                summary.append({"table": tbl, "rows": row_count, "csv": csv_file.name})
                print(f"  [OK] {tbl:30} : {row_count:6d} rows -> {csv_file.name}")

    print("\n" + "=" * 60)
    print("EXPORT COMPLETE!")
    print(f"1. Individual CSVs: {OUTPUT_DIR.resolve()}")
    print(f"2. Unified Workbook: {EXCEL_PATH.resolve()}")
    print("=" * 60)


if __name__ == "__main__":
    export_all_tables()
