import re

def fix_test3():
    with open('tests/test_price_lineage.py', 'r', encoding='utf-8') as f:
        content = f.read()
        
    content = content.replace('platform = Platform(id=1, code="SVOD")', 'platform = Platform(id=1, code="SVOD", name="SVOD Platform")')
    
    with open('tests/test_price_lineage.py', 'w', encoding='utf-8') as f:
        f.write(content)

fix_test3()
print("Fixed.")
