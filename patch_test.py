import re

def fix_test_file():
    with open('tests/test_price_lineage.py', 'r', encoding='utf-8') as f:
        content = f.read()

    # Remove the @pytest.mark.skip
    content = content.replace('@pytest.mark.skip(reason="SQLite memory DB doesn\'t support JSONB")\n', '')
    
    # Add the JSONB compiler override right after imports
    compiler_code = """
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB

@compiles(JSONB, 'sqlite')
def compile_jsonb_sqlite(type_, compiler, **kw):
    return 'VARCHAR'
"""
    if "compile_jsonb_sqlite" not in content:
        content = content.replace('from sqlalchemy import create_engine', compiler_code + '\nfrom sqlalchemy import create_engine')
        
    with open('tests/test_price_lineage.py', 'w', encoding='utf-8') as f:
        f.write(content)
        
fix_test_file()
print("Fixed.")
