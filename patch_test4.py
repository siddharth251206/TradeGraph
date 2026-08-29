import re

def fix_test4():
    with open('tests/test_price_lineage.py', 'r', encoding='utf-8') as f:
        content = f.read()
        
    content = content.replace('rights_type = RightsTypeLookup(id=1, code="SVOD")', 'rights_type = RightsTypeLookup(id=1, code="SVOD", category="DIGITAL")')
    
    with open('tests/test_price_lineage.py', 'w', encoding='utf-8') as f:
        f.write(content)

fix_test4()
print("Fixed.")
